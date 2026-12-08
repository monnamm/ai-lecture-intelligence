
import argparse
import hashlib
import json
import os
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values
from google import genai
from google.genai import errors

from lecture_summariser import (
    AIServiceUnavailableError,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
    discover_experimental_topics,
)

from evaluation.generate_ambiguity_datasets import (
    build_ai_input,
    reconstruct_references,
)

from evaluation.multi_reference_evaluator import (
    evaluate_against_references,
)

from evaluation.test_topic_grouping_reproducibility import (
    verify_concept_integrity,
)

from evaluation.freeze_ambiguity_evaluation import (
    freeze_or_verify,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

FROZEN_PATH = (
    BACKEND_DIR
    / "evaluation"
    / "ambiguity_datasets"
    / "frozen_evaluation_manifest.json"
)

EXPECTED_MANIFEST_SHA256 = (
    "a28abdb1431a0e61c05fbd32aaf6084a5"
    "e7cf5b0eca35ff8e572e69466ebc8e3"
)

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "ambiguity_robustness"
)

ATTEMPT_DIR = OUTPUT_DIR / "attempts"

CHECKPOINT_PATH = (
    OUTPUT_DIR / "checkpoint.json"
)

EXECUTION_PATH = (
    OUTPUT_DIR / "execution_manifest.json"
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

    temporary = path.with_name(
        f".{path.name}.{uuid.uuid4().hex}.tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

        file.write("\n")
        file.flush()

        os.fsync(file.fileno())

    temporary.replace(path)


def verify_frozen_manifest():

    if not FROZEN_PATH.is_file():

        raise FileNotFoundError(
            "Frozen manifest is missing."
        )

    if hash_file(FROZEN_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Frozen manifest fingerprint changed."
        )

    manifest = freeze_or_verify()

    if hash_file(FROZEN_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Frozen manifest changed during verification."
        )

    return manifest


def verify_frozen_files(manifest):

    if hash_file(FROZEN_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Frozen manifest changed."
        )

    for filename, expected_hash in (
        manifest["source_file_hashes"].items()
    ):

        path = BACKEND_DIR / filename

        if hash_file(path) != expected_hash:

            raise ValueError(
                f"Frozen source changed: {filename}"
            )

    source_manifest = (
        BACKEND_DIR
        / manifest["source_manifest_path"]
    )

    if hash_file(source_manifest) != (
        manifest["source_manifest_sha256"]
    ):

        raise ValueError(
            "Source manifest changed."
        )

    for entry in manifest["datasets"]:

        path = (
            BACKEND_DIR
            / entry["dataset_path"]
        )

        if hash_file(path) != (
            entry["dataset_sha256"]
        ):

            raise ValueError(
                f"Frozen dataset changed: {path}"
            )


def prepare_datasets(manifest):

    datasets = {}

    for entry in manifest["datasets"]:

        path = (
            BACKEND_DIR
            / entry["dataset_path"]
        )

        dataset = load_json(path)

        concept_index, references = (
            reconstruct_references(dataset)
        )

        ai_input = build_ai_input(dataset)

        if len(concept_index) != (
            entry["concept_count"]
        ):

            raise ValueError(
                "Concept count mismatch."
            )

        for configuration in (
            manifest["configurations"]
        ):

            prompt = (
                build_experimental_grouping_prompt(
                    concept_index,
                    configuration,
                )
            )

            expected = entry[
                "prompt_fingerprints"
            ][configuration]

            if hash_prompt(prompt) != (
                expected["prompt_sha256"]
            ):

                raise ValueError(
                    "Frozen prompt fingerprint mismatch."
                )

            if len(prompt) != (
                expected["prompt_characters"]
            ):

                raise ValueError(
                    "Frozen prompt length mismatch."
                )

        datasets[entry["dataset_key"]] = {
            "entry": entry,
            "ai_input": ai_input,
            "concept_index": concept_index,
            "references": references,
        }

    return datasets


def is_transient_error(error):

    if isinstance(
        error,
        AIServiceUnavailableError,
    ):

        return True

    if isinstance(
        error,
        (
            errors.ClientError,
            errors.ServerError,
        ),
    ):

        return getattr(
            error,
            "code",
            None,
        ) in (
            429,
            500,
            502,
            503,
            504,
        )

    return False


def validate_attempt_identity(
    record,
    item,
    manifest,
    dataset,
):

    expected = {
        "experiment_key":
            item["experiment_key"],

        "dataset_key":
            item["dataset_key"],

        "configuration":
            item["configuration"],

        "repetition":
            item["repetition"],

        "model":
            manifest["model"],

        "prompt_sha256":
            item["prompt_sha256"],

        "dataset_sha256":
            dataset["entry"]["dataset_sha256"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,
    }

    for key, value in expected.items():

        if record.get(key) != value:

            raise ValueError(
                f"Attempt identity mismatch: {key}"
            )

    started = datetime.fromisoformat(
        record["started_at"]
    )

    frozen = datetime.fromisoformat(
        manifest["frozen_at"]
    )

    if started < frozen:

        raise ValueError(
            "Attempt predates experimental freeze."
        )


def validate_success(
    record,
    item,
    manifest,
    dataset,
):

    validate_attempt_identity(
        record,
        item,
        manifest,
        dataset,
    )

    if record["status"] != "success":

        raise ValueError(
            "Record is not successful."
        )

    integrity = verify_concept_integrity(
        record["prediction"],
        dataset["concept_index"],
    )

    if not integrity["valid"]:

        raise ValueError(
            "Saved prediction failed integrity checks."
        )

    if integrity != record["integrity"]:

        raise ValueError(
            "Saved integrity metrics changed."
        )

    metrics = evaluate_against_references(
        record["prediction"],
        dataset["references"],
    )

    if metrics != record["metrics"]:

        raise ValueError(
            "Saved evaluation metrics changed."
        )

    if record["references"] != (
        dataset["references"]
    ):

        raise ValueError(
            "Saved references differ from frozen references."
        )

    if record["processing_time_seconds"] < 0:

        raise ValueError(
            "Invalid processing time."
        )


def discover_attempts(
    manifest,
    datasets,
):

    plan = {
        item["experiment_key"]: item
        for item in manifest["execution_plan"]
    }

    grouped = {
        key: []
        for key in plan
    }

    if ATTEMPT_DIR.exists():

        for path in sorted(
            ATTEMPT_DIR.glob("*.json")
        ):

            record = load_json(path)

            key = record["experiment_key"]

            if key not in plan:

                raise ValueError(
                    f"Unknown experiment: {key}"
                )

            if path.stem != record["attempt_id"]:

                raise ValueError(
                    "Attempt filename mismatch."
                )

            item = plan[key]

            dataset = datasets[
                item["dataset_key"]
            ]

            validate_attempt_identity(
                record,
                item,
                manifest,
                dataset,
            )

            status = record["status"]

            if status not in (
                "running",
                "success",
                "failed",
            ):

                raise ValueError(
                    f"Unknown attempt status: {status}"
                )

            if status == "success":

                validate_success(
                    record,
                    item,
                    manifest,
                    dataset,
                )

            grouped[key].append({
                "path": path,
                "record": record,
            })

    successes = {}
    failures = []
    interrupted = []

    maximum_attempts = manifest[
        "evaluation_policy"
    ][
        "maximum_logical_attempts_per_experiment"
    ]

    for key, attempts in grouped.items():

        attempts.sort(
            key=lambda item: (
                item["record"]["attempt_number"]
            )
        )

        numbers = [
            item["record"]["attempt_number"]
            for item in attempts
        ]

        if numbers != list(
            range(1, len(numbers) + 1)
        ):

            raise ValueError(
                f"Invalid attempt sequence: {key}"
            )

        if len(attempts) > maximum_attempts:

            raise ValueError(
                f"Attempt limit exceeded: {key}"
            )

        for index, attempt in enumerate(
            attempts
        ):

            record = attempt["record"]

            if index > 0:

                previous = attempts[
                    index - 1
                ]["record"]

                if not (
                    previous["status"] == "failed"
                    and previous.get("retryable") is True
                ):

                    raise ValueError(
                        f"Unauthorised retry: {key}"
                    )

            if record["status"] == "success":

                if key in successes:

                    raise ValueError(
                        f"Multiple successes: {key}"
                    )

                successes[key] = attempt

            elif record["status"] == "failed":

                failures.append(attempt)

            else:

                interrupted.append(attempt)

    return (
        grouped,
        successes,
        failures,
        interrupted,
    )


def execute_attempt(
    item,
    dataset,
    manifest,
    client,
    attempt_number,
):

    attempt_id = uuid.uuid4().hex

    path = (
        ATTEMPT_DIR
        / f"{attempt_id}.json"
    )

    record = {
        "attempt_id": attempt_id,

        "attempt_number": attempt_number,

        "experiment_key":
            item["experiment_key"],

        "dataset_key":
            item["dataset_key"],

        "dataset_name":
            dataset["entry"]["dataset_name"],

        "subject":
            dataset["entry"]["subject"],

        "configuration":
            item["configuration"],

        "repetition":
            item["repetition"],

        "model":
            manifest["model"],

        "prompt_sha256":
            item["prompt_sha256"],

        "dataset_sha256":
            dataset["entry"]["dataset_sha256"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "runner_sha256":
            hash_file(Path(__file__).resolve()),

        "started_at": utc_now(),

        "status": "running",
    }

    save_json(path, record)

    started = time.perf_counter()

    stage = "topic_discovery"

    try:

        prediction = discover_experimental_topics(
            organised_summary=dataset["ai_input"],
            client=client,
            model=manifest["model"],
            configuration=item["configuration"],
        )

        record["processing_time_seconds"] = round(
            time.perf_counter() - started,
            3,
        )

        record["prediction"] = prediction

        stage = "concept_integrity"

        integrity = verify_concept_integrity(
            prediction,
            dataset["concept_index"],
        )

        record["integrity"] = integrity

        if not integrity["valid"]:

            raise ValueError(
                "Prediction failed concept integrity."
            )

        stage = "multi_reference_evaluation"

        metrics = evaluate_against_references(
            prediction,
            dataset["references"],
        )

        record["references"] = (
            dataset["references"]
        )

        record["metrics"] = metrics

        stage = "result_validation"

        record["status"] = "success"

        validate_success(
            record,
            item,
            manifest,
            dataset,
        )

    except Exception as error:

        record["status"] = "failed"

        record["failure_stage"] = stage

        record["error_type"] = (
            type(error).__name__
        )

        record["retryable"] = (
            stage == "topic_discovery"
            and is_transient_error(error)
        )

        record["processing_time_seconds"] = round(
            time.perf_counter() - started,
            3,
        )

    record["completed_at"] = utc_now()

    save_json(path, record)

    return record


def record_pointer(attempt):

    return {
        "experiment_key":
            attempt["record"]["experiment_key"],

        "attempt_id":
            attempt["record"]["attempt_id"],

        "result_path":
            str(
                attempt["path"].relative_to(
                    BACKEND_DIR
                )
            ),

        "result_sha256":
            hash_file(attempt["path"]),
    }


def save_checkpoint(
    manifest,
    successes,
    failures,
    interrupted,
):

    completed = sorted(successes)

    pending = [
        item["experiment_key"]
        for item in manifest["execution_plan"]
        if item["experiment_key"] not in successes
    ]

    checkpoint = {
        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "updated_at": utc_now(),

        "planned_experiments":
            len(manifest["execution_plan"]),

        "successful_experiments":
            len(completed),

        "remaining_experiments":
            len(pending),

        "failed_attempts":
            len(failures),

        "interrupted_attempts":
            len(interrupted),

        "completed_keys": completed,

        "pending_keys": pending,

        "production_configuration_selected":
            False,
    }

    save_json(
        CHECKPOINT_PATH,
        checkpoint,
    )


def save_execution_manifest(
    manifest,
    successes,
    failures,
    interrupted,
):

    if len(successes) != len(
        manifest["execution_plan"]
    ):

        raise ValueError(
            "Execution is incomplete."
        )

    result = {
        "experiment_type":
            "frozen_semantic_ambiguity_execution",

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "frozen_at":
            manifest["frozen_at"],

        "model":
            manifest["model"],

        "successful_experiments":
            len(successes),

        "failed_attempts":
            len(failures),

        "interrupted_attempts":
            len(interrupted),

        "concept_instances":
            manifest["totals"][
                "planned_concept_instances"
            ],

        "evaluated_pairs":
            manifest["totals"][
                "planned_pairwise_decisions"
            ],

        "reference_pair_comparisons":
            manifest["totals"][
                "planned_reference_pair_comparisons"
            ],

        "selected_records": [
            record_pointer(
                successes[item["experiment_key"]]
            )
            for item in manifest["execution_plan"]
        ],

        "failed_records": [
            record_pointer(attempt)
            for attempt in failures
        ],

        "interrupted_records": [
            record_pointer(attempt)
            for attempt in interrupted
        ],

        "acceptance_criteria":
            manifest["acceptance_criteria"],

        "acceptance_evaluated": False,

        "production_configuration_selected":
            False,
    }

    if EXECUTION_PATH.exists():

        existing = load_json(EXECUTION_PATH)

        comparable = {
            key: value
            for key, value in existing.items()
            if key != "completed_at"
        }

        if comparable != result:

            raise ValueError(
                "Existing execution manifest differs."
            )

        print("[VERIFIED] Execution manifest")

        return

    result["completed_at"] = utc_now()

    save_json(
        EXECUTION_PATH,
        result,
    )

    print("[CREATED] Execution manifest")


def print_progress(
    manifest,
    successes,
    failures,
    interrupted,
):

    total = len(
        manifest["execution_plan"]
    )

    print("\nEXECUTION PROGRESS")
    print("=" * 65)

    print("Planned experiments:", total)

    print(
        "Successful experiments:",
        len(successes),
    )

    print(
        "Remaining experiments:",
        total - len(successes),
    )

    print(
        "Failed attempts:",
        len(failures),
    )

    print(
        "Interrupted attempts:",
        len(interrupted),
    )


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

    if args.delay < 0:

        parser.error(
            "--delay cannot be negative."
        )

    print("FROZEN SEMANTIC AMBIGUITY EVALUATION")
    print("=" * 65)

    manifest = verify_frozen_manifest()

    verify_frozen_files(manifest)

    datasets = prepare_datasets(manifest)

    (
        grouped,
        successes,
        failures,
        interrupted,
    ) = discover_attempts(
        manifest,
        datasets,
    )

    print("[PASS] Frozen manifest")
    print("[PASS] Frozen source fingerprints")
    print("[PASS] Dataset fingerprints")
    print("[PASS] All six prompt fingerprints")
    print("[PASS] Existing attempt validation")

    print_progress(
        manifest,
        successes,
        failures,
        interrupted,
    )

    if args.dry_run:

        print("\nFROZEN EXECUTION PLAN")

        for index, item in enumerate(
            manifest["execution_plan"],
            start=1,
        ):

            key = item["experiment_key"]

            status = (
                "COMPLETE"
                if key in successes
                else "PENDING"
            )

            print(
                f"{index:02d}. "
                f"[{status}] {key}"
            )

        print("\nDry run completed.")
        print("API requests: 0")
        print("Result files written: 0")

        return

    if interrupted:

        raise RuntimeError(
            "Interrupted attempts require manual review. "
            "Automatic reruns are disabled."
        )

    if any(grouped.values()) and not args.resume:

        raise RuntimeError(
            "Existing attempts found. Use --resume."
        )

    if len(successes) == len(
        manifest["execution_plan"]
    ):

        save_execution_manifest(
            manifest,
            successes,
            failures,
            interrupted,
        )

        print("All experiments already completed.")
        print("New API requests: 0")

        return

    maximum_attempts = manifest[
        "evaluation_policy"
    ][
        "maximum_logical_attempts_per_experiment"
    ]

    for key, attempts in grouped.items():

        if key in successes or not attempts:

            continue

        last = attempts[-1]["record"]

        if (
            not last.get("retryable", False)
            or len(attempts) >= maximum_attempts
        ):

            raise RuntimeError(
                f"Experiment blocked by previous failure: {key}"
            )

    settings = dotenv_values(
        BACKEND_DIR / ".env"
    )

    api_key = settings.get(
        "GEMINI_API_KEY"
    )

    if not api_key:

        raise RuntimeError(
            "GEMINI_API_KEY is missing."
        )

    client = genai.Client(
        api_key=api_key
    )

    completed_this_run = 0

    for item in manifest["execution_plan"]:

        key = item["experiment_key"]

        if key in successes:

            continue

        if (
            args.max_experiments is not None
            and completed_this_run >= args.max_experiments
        ):

            break

        dataset = datasets[
            item["dataset_key"]
        ]

        attempt_number = len(
            grouped[key]
        ) + 1

        while attempt_number <= maximum_attempts:

            verify_frozen_files(manifest)

            print(
                f"\n[RUN] {key} | "
                f"attempt {attempt_number}",
                flush=True,
            )

            record = execute_attempt(
                item,
                dataset,
                manifest,
                client,
                attempt_number,
            )

            (
                grouped,
                successes,
                failures,
                interrupted,
            ) = discover_attempts(
                manifest,
                datasets,
            )

            save_checkpoint(
                manifest,
                successes,
                failures,
                interrupted,
            )

            if record["status"] == "success":

                metrics = record["metrics"]

                print(
                    "[PASS] Strict F1: "
                    f"{metrics['primary_reference_f1']:.2%}"
                )

                print(
                    "[PASS] Best F1: "
                    f"{metrics['best_reference_f1']:.2%}"
                )

                print(
                    "Outcome:",
                    metrics["outcome"],
                )

                print(
                    "Concept retention: "
                    f"{record['integrity']['concept_retention']:.2%}"
                )

                completed_this_run += 1

                break

            print(
                "[FAIL]",
                record["error_type"],
                "| stage:",
                record["failure_stage"],
            )

            if (
                not record["retryable"]
                or attempt_number >= maximum_attempts
            ):

                raise RuntimeError(
                    "Experiment stopped. "
                    "Failure record preserved."
                )

            wait_seconds = max(
                args.delay,
                5 * (2 ** (attempt_number - 1)),
            )

            print(
                f"Transient failure. "
                f"Retrying in {wait_seconds}s."
            )

            time.sleep(wait_seconds)

            attempt_number += 1

        if len(successes) < len(
            manifest["execution_plan"]
        ):

            time.sleep(args.delay)

    verify_frozen_files(manifest)

    print_progress(
        manifest,
        successes,
        failures,
        interrupted,
    )

    if len(successes) == len(
        manifest["execution_plan"]
    ):

        save_execution_manifest(
            manifest,
            successes,
            failures,
            interrupted,
        )

        print("\nAll planned experiments completed.")

    else:

        print("\nPartial execution completed.")
        print("Use --resume to continue.")

    print(
        "Successful experiments this run:",
        completed_this_run,
    )

    print("Frozen files unchanged: PASS")

    print(
        "Production configuration selected: False"
    )

    print("\nResults directory:")
    print(OUTPUT_DIR)


if __name__ == "__main__":

    main()
