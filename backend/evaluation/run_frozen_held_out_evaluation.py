
import json
import subprocess
import sys
import time

from pathlib import Path

from evaluation.freeze_held_out_evaluation import (
    freeze_or_verify,
    hash_file,
    MANIFEST_PATH,
)

from evaluation.test_experimental_topic_grouping import (
    prepare_dataset,
)

from evaluation.test_topic_grouping_reproducibility import (
    verify_concept_integrity,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "prompt_comparison"
)

EXPECTED_MANIFEST_SHA256 = (
    "32c57045bdb0297f428316a6e0a02d008"
    "fd6b6f19984e3f6ab366d9a19d7fc48"
)

OUTPUT_PATH = (
    RESULTS_DIR
    / "held_out_execution_manifest.json"
)


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def verify_frozen_inputs():

    if not MANIFEST_PATH.is_file():

        raise FileNotFoundError(
            "Frozen evaluation manifest is missing."
        )

    if hash_file(MANIFEST_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Frozen manifest fingerprint changed."
        )

    manifest = freeze_or_verify()

    if hash_file(MANIFEST_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Manifest changed during verification."
        )

    return manifest


def find_experiment_records(
    dataset_name,
    configuration,
):

    records = []

    for path in sorted(
        RESULTS_DIR.glob("*/session_summary.json")
    ):

        summary = load_json(path)

        if summary["dataset_name"] != dataset_name:
            continue

        for result in summary["results"]:

            if result["configuration"] != configuration:
                continue

            result_path = (
                path.parent
                / f"{configuration}.json"
            )

            saved_result = load_json(result_path)

            if saved_result != result:

                raise ValueError(
                    f"Inconsistent saved result: {result_path}"
                )

            records.append({
                "session_id": summary["session_id"],
                "result_path": str(
                    result_path.relative_to(BACKEND_DIR)
                ),
                "result": result,
            })

    records.sort(
        key=lambda record: (
            record["result"]["started_at"],
            record["session_id"],
        )
    )

    return records


def validate_successful_record(
    record,
    entry,
    configuration,
    model,
):

    result = record["result"]

    assert result["status"] == "success"

    assert result["dataset_name"] == (
        entry["dataset_name"]
    )

    assert result["configuration"] == configuration

    assert result["model"] == model

    assert result["prompt_sha256"] == (
        entry["prompts"][configuration]["sha256"]
    )

    assert result["prompt_characters"] == (
        entry["prompts"][configuration]["characters"]
    )

    dataset = prepare_dataset(
        BACKEND_DIR / entry["dataset_path"]
    )

    assert result["reference"] == dataset["reference"]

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

    assert metrics["pairwise_f1"] is not None

    return record


def save_execution_manifest(report):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = OUTPUT_PATH.with_suffix(
        ".tmp"
    )

    temporary_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(OUTPUT_PATH)


def main():

    manifest = verify_frozen_inputs()

    model = manifest["model"]

    configurations = manifest["configurations"]

    selected_records = []
    failed_records = []

    new_experiments = 0
    reused_experiments = 0

    print("\nLIVE HELD-OUT EVALUATION")
    print("=" * 60)

    print("Model:", model)

    print(
        "Planned experiments:",
        manifest["totals"]["planned_experiments"],
    )

    for entry in manifest["datasets"]:

        for configuration in configurations:

            print("\n" + "=" * 60)

            print("Subject:", entry["subject"])

            print("Configuration:", configuration)

            # Verify all frozen inputs before execution.

            verify_frozen_inputs()

            records = find_experiment_records(
                entry["dataset_name"],
                configuration,
            )

            successful = [
                record
                for record in records
                if record["result"]["status"] == "success"
            ]

            if successful:

                print(
                    "Existing successful experiment found."
                )

                reused_experiments += 1

            else:

                previous_failures = [
                    record
                    for record in records
                    if record["result"]["status"] == "failed"
                ]

                if previous_failures:

                    raise RuntimeError(
                        "A previous failed attempt exists. "
                        "Investigate before retrying."
                    )

                command = [
                    sys.executable,
                    "-m",
                    "evaluation.test_experimental_topic_grouping",
                    "--dataset",
                    entry["dataset_path"],
                    "--configuration",
                    configuration,
                    "--delay",
                    "0",
                ]

                completed = subprocess.run(
                    command,
                    cwd=BACKEND_DIR,
                    check=False,
                )

                new_experiments += 1

                if completed.returncode != 0:

                    raise RuntimeError(
                        "Held-out experiment failed. "
                        "Existing results have been preserved. "
                        "Inspect the failure before retrying."
                    )

                records = find_experiment_records(
                    entry["dataset_name"],
                    configuration,
                )

                successful = [
                    record
                    for record in records
                    if record["result"]["status"] == "success"
                ]

                if not successful:

                    raise RuntimeError(
                        "No successful result was saved."
                    )

                time.sleep(2)

            # Never select a result based on its F1 score.

            selected = successful[0]

            assert selected["result"]["started_at"] >= (
                manifest["frozen_at"]
            )

            selected = validate_successful_record(
                selected,
                entry,
                configuration,
                model,
            )

            selected_records.append(selected)

            failed_records.extend([
                record
                for record in records
                if record["result"]["status"] == "failed"
            ])

            metrics = selected["result"]["metrics"]

            print("\nEXPERIMENT VALIDATION")
            print("-" * 60)

            print("[PASS] Frozen prompt fingerprint")
            print("[PASS] Model consistency")
            print("[PASS] Reference preservation")
            print("[PASS] Concept integrity")
            print("[PASS] Recomputed metrics")

            print(
                "Pairwise F1:",
                f"{metrics['pairwise_f1']:.2%}",
            )

            print(
                "Identical partition:",
                metrics["identical_partition"],
            )

    # Final verification after all live requests.

    verify_frozen_inputs()

    expected_experiments = (
        manifest["totals"]["planned_experiments"]
    )

    assert len(selected_records) == expected_experiments

    experiment_keys = {
        (
            record["result"]["dataset_name"],
            record["result"]["configuration"],
        )
        for record in selected_records
    }

    assert len(experiment_keys) == expected_experiments

    concept_instances = sum(
        record["result"]["metrics"]["total_concepts"]
        for record in selected_records
    )

    evaluated_pairs = sum(
        record["result"]["metrics"]["total_pairs"]
        for record in selected_records
    )

    assert concept_instances == 72
    assert evaluated_pairs == 396

    report = {
        "experiment_type":
            "frozen_held_out_execution",

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "frozen_at": manifest["frozen_at"],

        "model": model,

        "successful_experiments":
            len(selected_records),

        "historical_failed_attempts":
            len(failed_records),

        "new_experiments_this_execution":
            new_experiments,

        "reused_experiments":
            reused_experiments,

        "concept_instances": concept_instances,

        "evaluated_pairs": evaluated_pairs,

        "acceptance_criteria":
            manifest["acceptance_criteria"],

        "selected_records": selected_records,

        "failed_records": failed_records,

        "production_configuration_selected": False,
    }

    save_execution_manifest(report)

    assert load_json(OUTPUT_PATH) == report

    print("\nHELD-OUT EXECUTION SUMMARY")
    print("=" * 60)

    for record in selected_records:

        result = record["result"]

        metrics = result["metrics"]

        print(
            f"{result['subject']} | "
            f"{result['configuration']} | "
            f"F1: {metrics['pairwise_f1']:.2%} | "
            f"Exact: {metrics['identical_partition']}"
        )

    print("\nFINAL EXECUTION VALIDATION")
    print("=" * 60)

    print("Successful experiments:", len(selected_records))

    print("New experiments:", new_experiments)

    print("Reused experiments:", reused_experiments)

    print("Historical failures:", len(failed_records))

    print("Concept instances:", concept_instances)

    print("Evaluated pairs:", evaluated_pairs)

    print("Concept retention: 100%")
    print("Missing concepts: 0")
    print("Duplicate concepts: 0")
    print("Modified records: 0")

    print("\nExecution manifest:")
    print(OUTPUT_PATH)

    print(
        "\nAll held-out experiments executed "
        "and structurally validated."
    )


if __name__ == "__main__":
    main()
