
import argparse
import hashlib
import json
import math
import os
import time
import uuid
import fcntl

from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv

from evaluation.freeze_noise_evaluation import (
    FROZEN_MANIFEST_PATH,
    freeze_or_verify,
)

from evaluation.test_experimental_topic_grouping import (
    prepare_dataset,
    run_experiment,
)

from evaluation.test_topic_grouping_reproducibility import (
    verify_concept_integrity,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "noise_robustness"
)

ATTEMPTS_DIR = OUTPUT_DIR / "attempts"

CHECKPOINT_PATH = OUTPUT_DIR / "checkpoint.json"

EXECUTION_PATH = (
    OUTPUT_DIR / "execution_manifest.json"
)

EXPECTED_MANIFEST_SHA256 = (
    "fa5eaa56caeac83731fadd37dec53ce890"
    "df024212121662266666834538ed0c"
)


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def hash_prompt(prompt):

    return hashlib.sha256(
        prompt.encode("utf-8")
    ).hexdigest()


def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = path.with_name(
        path.name + ".tmp"
    )

    with temporary_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2,
        )

        file.flush()

        os.fsync(file.fileno())

    temporary_path.replace(path)


def relative_path(path):

    return str(
        path.relative_to(BACKEND_DIR)
    )


def verify_frozen_manifest():

    assert FROZEN_MANIFEST_PATH.is_file()

    assert hash_file(
        FROZEN_MANIFEST_PATH
    ) == EXPECTED_MANIFEST_SHA256

    manifest = freeze_or_verify()

    assert hash_file(
        FROZEN_MANIFEST_PATH
    ) == EXPECTED_MANIFEST_SHA256

    return manifest


def verify_frozen_files(manifest):

    assert hash_file(
        FROZEN_MANIFEST_PATH
    ) == EXPECTED_MANIFEST_SHA256

    for filename, expected_hash in manifest[
        "source_file_hashes"
    ].items():

        assert hash_file(
            BACKEND_DIR / filename
        ) == expected_hash, filename

    assert hash_file(
        BACKEND_DIR
        / manifest["source_manifest_path"]
    ) == manifest["source_manifest_sha256"]

    for entry in manifest["datasets"]:

        assert hash_file(
            BACKEND_DIR / entry["source_path"]
        ) == entry["source_sha256"]

        assert hash_file(
            BACKEND_DIR / entry["dataset_path"]
        ) == entry["dataset_sha256"]


def experiment_key(entry, configuration):

    return (
        f"{entry['dataset_name']}"
        f"__{configuration}"
    )


def build_execution_plan(manifest):

    plan = []

    for entry in manifest["datasets"]:

        dataset_path = (
            BACKEND_DIR / entry["dataset_path"]
        )

        dataset = prepare_dataset(
            dataset_path
        )

        assert dataset["dataset_name"] == (
            entry["dataset_name"]
        )

        assert len(
            dataset["concept_index"]
        ) == entry["concept_count"]

        for configuration in manifest[
            "configurations"
        ]:

            prompt = build_experimental_grouping_prompt(
                dataset["concept_index"],
                configuration,
            )

            expected = entry[
                "prompts"
            ][configuration]

            assert hash_prompt(prompt) == (
                expected["sha256"]
            )

            assert len(prompt) == (
                expected["characters"]
            )

            plan.append({
                "key": experiment_key(
                    entry,
                    configuration,
                ),
                "entry": entry,
                "dataset": dataset,
                "configuration": configuration,
            })

    assert len(plan) == 60

    assert len({
        item["key"]
        for item in plan
    }) == 60

    return plan


def validate_success(result, item, manifest):

    entry = item["entry"]

    configuration = item["configuration"]

    dataset = item["dataset"]

    assert result["status"] == "success"

    assert result["dataset_name"] == (
        entry["dataset_name"]
    )

    assert result["subject"] == (
        entry["subject"]
    )

    assert result["dataset_type"] == (
        entry["dataset_type"]
    )

    assert result["configuration"] == (
        configuration
    )

    assert result["model"] == (
        manifest["model"]
    )

    assert result["prompt_sha256"] == (
        entry["prompts"][configuration]["sha256"]
    )

    assert result["prompt_characters"] == (
        entry["prompts"][configuration]["characters"]
    )

    started_at = datetime.fromisoformat(
        result["started_at"]
    )

    frozen_at = datetime.fromisoformat(
        manifest["frozen_at"]
    )

    assert started_at >= frozen_at

    assert result["reference"] == (
        dataset["reference"]
    )

    integrity = verify_concept_integrity(
        result["prediction"],
        dataset["concept_index"],
    )

    assert integrity["valid"]

    assert integrity["concept_retention"] == 1.0

    assert not integrity["missing_ids"]

    assert not integrity["unknown_ids"]

    assert integrity["duplicate_concepts"] == 0

    assert integrity["modified_concept_records"] == 0

    assert integrity == result["integrity"]

    metrics = evaluate_grouping(
        dataset["reference"],
        result["prediction"],
    )

    assert metrics == result["metrics"]

    assert metrics["total_concepts"] == (
        entry["concept_count"]
    )

    assert metrics["total_pairs"] == (
        entry["reference_pairs"]
    )

    f1 = metrics["pairwise_f1"]

    assert f1 is not None

    assert math.isfinite(f1)

    assert 0.0 <= f1 <= 1.0

    return metrics


def discover_saved_attempts(plan, manifest):

    plan_by_key = {
        item["key"]: item
        for item in plan
    }

    successes = {}

    failures = []

    interrupted = []

    if not ATTEMPTS_DIR.exists():

        return successes, failures, interrupted

    records = []

    for path in ATTEMPTS_DIR.glob("*.json"):

        record = load_json(path)

        assert record["frozen_manifest_sha256"] == (
            EXPECTED_MANIFEST_SHA256
        )

        assert record["experiment_key"] in (
            plan_by_key
        )

        records.append((path, record))

    records.sort(
        key=lambda pair: (
            pair[1]["started_at"],
            pair[1]["attempt_id"],
        )
    )

    for path, record in records:

        key = record["experiment_key"]

        item = plan_by_key[key]

        status = record["status"]

        if status == "success":

            validate_success(
                record["result"],
                item,
                manifest,
            )

            # Keep the first validated success.
            if key not in successes:

                successes[key] = {
                    "experiment_key": key,
                    "attempt_id": record["attempt_id"],
                    "result_path": relative_path(path),
                    "result_sha256": hash_file(path),
                    "result": record["result"],
                }

        elif status == "failed":

            failures.append({
                "experiment_key": key,
                "attempt_id": record["attempt_id"],
                "result_path": relative_path(path),
                "result_sha256": hash_file(path),
            })

        elif status == "running":

            interrupted.append({
                "experiment_key": key,
                "attempt_id": record["attempt_id"],
                "result_path": relative_path(path),
                "result_sha256": hash_file(path),
            })

        else:

            raise ValueError(
                f"Unknown attempt status: {status}"
            )

    return successes, failures, interrupted


def write_checkpoint(
    plan,
    successes,
    failures,
    interrupted,
):

    pending = [
        item["key"]
        for item in plan
        if item["key"] not in successes
    ]

    checkpoint = {
        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "updated_at": utc_now(),

        "planned_experiments": len(plan),

        "successful_experiments": len(successes),

        "remaining_experiments": len(pending),

        "failed_attempts": len(failures),

        "interrupted_attempts": len(interrupted),

        "completed_keys": list(successes),

        "pending_keys": pending,

        "production_configuration_selected": False,
    }

    save_json(
        CHECKPOINT_PATH,
        checkpoint,
    )

    return checkpoint


def execute_attempt(item, client, manifest):

    verify_frozen_files(manifest)

    attempt_id = uuid.uuid4().hex

    path = ATTEMPTS_DIR / f"{attempt_id}.json"

    record = {
        "attempt_id": attempt_id,

        "experiment_key": item["key"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "started_at": utc_now(),

        "status": "running",

        "noise_level":
            item["entry"]["noise_level"],

        "seed":
            item["entry"]["seed"],

        "configuration":
            item["configuration"],
    }

    # Persist the attempt before contacting Gemini.
    save_json(path, record)

    try:

        result = run_experiment(
            item["dataset"],
            item["configuration"],
            client,
            manifest["model"],
        )

        record["result"] = result

        if result["status"] == "success":

            validate_success(
                result,
                item,
                manifest,
            )

            verify_frozen_files(manifest)

            record["status"] = "success"

        else:

            record["status"] = "failed"

            record["error_type"] = result.get(
                "error_type",
                "ExperimentFailure",
            )

    except KeyboardInterrupt:

        # Keep the running record for interruption
        # accounting during the next execution.
        raise

    except Exception as error:

        record["status"] = "failed"

        record["error_type"] = type(
            error
        ).__name__

    record["finished_at"] = utc_now()

    save_json(path, record)

    return record


def finalise_execution(
    manifest,
    plan,
    successes,
    failures,
    interrupted,
):

    assert len(successes) == 60

    selected_records = []

    total_concepts = 0

    total_pairs = 0

    for item in plan:

        record = successes[item["key"]]

        metrics = validate_success(
            record["result"],
            item,
            manifest,
        )

        total_concepts += metrics[
            "total_concepts"
        ]

        total_pairs += metrics[
            "total_pairs"
        ]

        selected_records.append({
            "experiment_key": item["key"],

            "dataset_name":
                item["entry"]["dataset_name"],

            "subject":
                item["entry"]["subject"],

            "noise_level":
                item["entry"]["noise_level"],

            "seed":
                item["entry"]["seed"],

            "configuration":
                item["configuration"],

            "attempt_id":
                record["attempt_id"],

            "result_path":
                record["result_path"],

            "result_sha256":
                record["result_sha256"],
        })

    assert total_concepts == 560

    assert total_pairs == 2340

    verify_frozen_files(manifest)

    execution = {
        "experiment_type":
            "frozen_noise_robustness_execution",

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "frozen_at":
            manifest["frozen_at"],

        "completed_at": utc_now(),

        "model": manifest["model"],

        "successful_experiments":
            len(successes),

        "failed_attempts":
            len(failures),

        "interrupted_attempts":
            len(interrupted),

        "concept_instances":
            total_concepts,

        "evaluated_pairs":
            total_pairs,

        "acceptance_criteria":
            manifest["acceptance_criteria"],

        "selected_records":
            selected_records,

        "failed_records":
            failures,

        "interrupted_records":
            interrupted,

        "acceptance_evaluated": False,

        "production_configuration_selected": False,
    }

    if EXECUTION_PATH.exists():

        existing = load_json(
            EXECUTION_PATH
        )

        comparison = dict(existing)

        comparison.pop("completed_at")

        current = dict(execution)

        current.pop("completed_at")

        assert comparison == current

        print("[PASS] Existing execution manifest verified")

    else:

        save_json(
            EXECUTION_PATH,
            execution,
        )

    print("\nFINAL EXECUTION VALIDATION")
    print("=" * 60)

    print("Successful experiments:", len(successes))

    print("Failed attempts:", len(failures))

    print("Interrupted attempts:", len(interrupted))

    print("Concept instances:", total_concepts)

    print("Evaluated pairs:", total_pairs)

    print("Concept retention: 100%")

    print("Missing concepts: 0")

    print("Unknown concepts: 0")

    print("Duplicate concepts: 0")

    print("Modified concept records: 0")

    print("Frozen fingerprints: PASS")

    print("Acceptance evaluated: False")

    print("Production configuration selected: False")

    print("\nExecution manifest:")

    print(EXECUTION_PATH)


def run_campaign(args, manifest, plan):

    successes, failures, interrupted = (
        discover_saved_attempts(
            plan,
            manifest,
        )
    )

    checkpoint = write_checkpoint(
        plan,
        successes,
        failures,
        interrupted,
    )

    print("\nEXECUTION STATUS")
    print("=" * 60)

    print(
        "Previously completed:",
        len(successes),
    )

    print(
        "Remaining:",
        checkpoint["remaining_experiments"],
    )

    print("Historical failures:", len(failures))

    print("Interrupted attempts:", len(interrupted))

    if len(successes) == len(plan):

        finalise_execution(
            manifest,
            plan,
            successes,
            failures,
            interrupted,
        )

        return 0

    if (
        failures or interrupted
    ) and not args.resume:

        print(
            "\nPrevious failed or interrupted attempts "
            "detected. Review them before using --resume."
        )

        return 1

    from google import genai

    load_dotenv(
        BACKEND_DIR / ".env"
    )

    api_key = os.getenv(
        "GEMINI_API_KEY"
    )

    if not api_key:

        raise RuntimeError(
            "GEMINI_API_KEY is missing."
        )

    client = genai.Client(
        api_key=api_key
    )

    new_attempts = 0

    for item in plan:

        if item["key"] in successes:

            continue

        if (
            args.max_experiments is not None
            and new_attempts >= args.max_experiments
        ):

            break

        print(
            f"\n[{len(successes) + 1}/{len(plan)}] "
            f"{item['key']}",
            flush=True,
        )

        record = execute_attempt(
            item,
            client,
            manifest,
        )

        new_attempts += 1

        successes, failures, interrupted = (
            discover_saved_attempts(
                plan,
                manifest,
            )
        )

        write_checkpoint(
            plan,
            successes,
            failures,
            interrupted,
        )

        if record["status"] != "success":

            print(
                "[FAIL]",
                record.get("error_type"),
            )

            print(
                "Attempt preserved. Campaign stopped."
            )

            print(
                "Inspect the failure before resuming."
            )

            return 1

        metrics = record["result"]["metrics"]

        print(
            f"[PASS] F1: "
            f"{metrics['pairwise_f1']:.2%}"
        )

        print(
            f"[PASS] Checkpoint: "
            f"{len(successes)}/{len(plan)}"
        )

        if (
            len(successes) < len(plan)
            and (
                args.max_experiments is None
                or new_attempts < args.max_experiments
            )
        ):

            time.sleep(args.delay)

    if len(successes) == len(plan):

        finalise_execution(
            manifest,
            plan,
            successes,
            failures,
            interrupted,
        )

    else:

        print("\nPARTIAL EXECUTION SAVED")
        print("=" * 60)

        print("Completed:", len(successes))

        print(
            "Remaining:",
            len(plan) - len(successes),
        )

        print("New attempts:", new_attempts)

        print("Checkpoint:", CHECKPOINT_PATH)

    return 0


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    parser.add_argument(
        "--resume",
        action="store_true",
    )

    parser.add_argument(
        "--max-experiments",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=3.0,
    )

    args = parser.parse_args()

    if (
        args.max_experiments is not None
        and args.max_experiments < 1
    ):

        parser.error(
            "--max-experiments must be positive."
        )

    if (
        not math.isfinite(args.delay)
        or args.delay < 0
    ):

        parser.error(
            "--delay must be finite and non-negative."
        )

    if not __debug__:

        raise RuntimeError(
            "Run without Python optimisation "
            "to preserve integrity assertions."
        )

    print("FROZEN NOISE EVALUATION RUNNER")
    print("=" * 60)

    manifest = verify_frozen_manifest()

    plan = build_execution_plan(
        manifest
    )

    if args.dry_run:

        successes, failures, interrupted = (
            discover_saved_attempts(
                plan,
                manifest,
            )
        )

        print("\nDRY-RUN VALIDATION")
        print("=" * 60)

        print("Frozen manifest: PASS")

        print("Dataset fingerprints: PASS")

        print("Source fingerprints: PASS")

        print("Prompt fingerprints:", len(plan))

        print("Planned experiments:", len(plan))

        print("Completed experiments:", len(successes))

        print(
            "Pending experiments:",
            len(plan) - len(successes),
        )

        print("Historical failures:", len(failures))

        print("Interrupted attempts:", len(interrupted))

        print("Planned concept instances: 560")

        print("Planned evaluated pairs: 2340")

        print("Result files created: 0")

        print("API requests: 0")

        print("\nDry run completed successfully.")

        return 0

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    lock_path = OUTPUT_DIR / "execution.lock"

    # macOS-compatible process lock prevents two
    # runners from executing the same campaign.

    with lock_path.open("a+") as lock_file:

        try:

            fcntl.flock(
                lock_file.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

        except BlockingIOError:

            raise RuntimeError(
                "Another evaluation runner is active."
            )

        try:

            return run_campaign(
                args,
                manifest,
                plan,
            )

        finally:

            fcntl.flock(
                lock_file.fileno(),
                fcntl.LOCK_UN,
            )


if __name__ == "__main__":

    raise SystemExit(main())
