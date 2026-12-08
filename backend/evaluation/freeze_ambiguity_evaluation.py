
import json
import hashlib
import unittest

from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

from lecture_topic_grouper import (
    build_concept_index,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
)

from evaluation.generate_ambiguity_datasets import (
    build_ai_input,
    validate_dataset,
)

from evaluation.test_ambiguity_datasets import (
    load_manifest,
    load_datasets,
    TestAmbiguityDatasets,
)

from evaluation.test_multi_reference_evaluator import (
    TestMultiReferenceEvaluator,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "ambiguity_datasets"
)

SOURCE_MANIFEST_PATH = (
    DATASET_DIR / "manifest.json"
)

FROZEN_MANIFEST_PATH = (
    DATASET_DIR
    / "frozen_evaluation_manifest.json"
)

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)

EXPECTED_MODEL = "gemini-3.5-flash-lite"

REPETITIONS = 3

SOURCE_FILES = (
    "lecture_topic_grouper.py",
    "lecture_topic_grouper_experimental.py",
    "lecture_summariser.py",
    "evaluation/evaluate_topic_grouping.py",
    "evaluation/multi_reference_evaluator.py",
    "evaluation/test_multi_reference_evaluator.py",
    "evaluation/generate_ambiguity_datasets.py",
    "evaluation/test_ambiguity_datasets.py",
    "evaluation/test_topic_grouping_reproducibility.py",
    "evaluation/freeze_ambiguity_evaluation.py",
)


ACADEMIC_REVIEW = {
    "artificial_intelligence": {
        "ambiguous_concept":
            "Exploration and exploitation",

        "primary_rationale":
            "The exploration-exploitation trade-off "
            "governs learning and action selection "
            "in reinforcement learning.",

        "alternative_rationale":
            "The trade-off also belongs to sequential "
            "decision-making under uncertainty, "
            "particularly multi-armed bandit problems.",

        "assessment":
            "both_references_defensible",

        "caveat":
            "Reinforcement learning and uncertain "
            "decision-making have overlapping "
            "disciplinary boundaries.",
    },

    "cognitive_psychology": {
        "ambiguous_concept":
            "Working memory",

        "primary_rationale":
            "Working memory maintains and manipulates "
            "information temporarily.",

        "alternative_rationale":
            "Working memory supports goal-directed "
            "cognitive control and is commonly "
            "treated as an executive function.",

        "assessment":
            "both_references_defensible",

        "caveat":
            "The appropriate organisation depends "
            "on the theoretical framework and "
            "lecture objectives.",
    },

    "computational_biology": {
        "ambiguous_concept":
            "Principal component analysis",

        "primary_rationale":
            "PCA is a linear dimensionality "
            "reduction technique.",

        "alternative_rationale":
            "PCA is also an exploratory method "
            "for investigating variation and "
            "sample structure in gene expression data.",

        "assessment":
            "both_references_defensible",

        "caveat":
            "The distinction reflects mathematical "
            "methodology versus biological application.",
    },
}


ACCEPTANCE_CRITERIA = {
    "required_successful_experiments": 18,

    "required_concept_retention": 1.0,

    "maximum_missing_concepts": 0,

    "maximum_unknown_concepts": 0,

    "maximum_duplicate_concepts": 0,

    "maximum_modified_records": 0,

    "minimum_candidate_mean_best_f1": 0.90,

    "maximum_candidate_degradation_pp": 5.0,

    "required_fingerprint_integrity": True,

    "required_reference_isolation": True,
}


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def hash_prompt(prompt):

    return hashlib.sha256(
        prompt.encode("utf-8")
    ).hexdigest()


def relative_path(path):

    return str(
        path.relative_to(BACKEND_DIR)
    )


def run_preflight_tests():

    suite = unittest.TestSuite()

    loader = unittest.defaultTestLoader

    suite.addTests(
        loader.loadTestsFromTestCase(
            TestMultiReferenceEvaluator
        )
    )

    suite.addTests(
        loader.loadTestsFromTestCase(
            TestAmbiguityDatasets
        )
    )

    result = unittest.TextTestRunner(
        verbosity=1
    ).run(suite)

    if not result.wasSuccessful():

        raise RuntimeError(
            "Preflight tests failed."
        )

    if result.testsRun != 39:

        raise RuntimeError(
            "Unexpected preflight test count."
        )

    return result.testsRun


def validate_model():

    settings = dotenv_values(
        BACKEND_DIR / ".env"
    )

    model = settings.get(
        "GEMINI_MODEL"
    )

    if model != EXPECTED_MODEL:

        raise ValueError(
            f"Expected model {EXPECTED_MODEL}, "
            f"found {model!r}."
        )

    return model


def build_source_fingerprints():

    fingerprints = {}

    for filename in SOURCE_FILES:

        path = BACKEND_DIR / filename

        if not path.is_file():

            raise FileNotFoundError(path)

        fingerprints[filename] = (
            hash_file(path)
        )

    return fingerprints


def build_dataset_entries():

    entries = []

    for source_entry, dataset in load_datasets():

        dataset_key = source_entry[
            "dataset_key"
        ]

        if dataset_key not in ACADEMIC_REVIEW:

            raise ValueError(
                f"Missing academic review: {dataset_key}"
            )

        validation = validate_dataset(dataset)

        if validation != source_entry["validation"]:

            raise ValueError(
                "Dataset validation differs "
                "from source manifest."
            )

        ai_input = build_ai_input(dataset)

        concept_index = build_concept_index(
            ai_input
        )

        prompt_fingerprints = {}

        for configuration in CONFIGURATIONS:

            prompt = (
                build_experimental_grouping_prompt(
                    concept_index,
                    configuration,
                )
            )

            prompt_fingerprints[
                configuration
            ] = {
                "prompt_sha256":
                    hash_prompt(prompt),

                "prompt_characters":
                    len(prompt),
            }

        entries.append({
            "dataset_key":
                dataset_key,

            "dataset_name":
                dataset["dataset_name"],

            "subject":
                dataset["subject"],

            "dataset_path":
                source_entry["dataset_path"],

            "dataset_sha256":
                source_entry["dataset_sha256"],

            "concept_count":
                validation["concept_count"],

            "possible_pairs":
                validation["possible_pairs"],

            "reference_count":
                validation["reference_count"],

            "reference_ids": [
                reference["reference_id"]
                for reference in dataset[
                    "reference_partitions"
                ]
            ],

            "prompt_fingerprints":
                prompt_fingerprints,

            "qualitative_review":
                ACADEMIC_REVIEW[dataset_key],
        })

    return entries


def build_execution_plan(entries):

    plan = []

    for entry in entries:

        for repetition in range(
            1, REPETITIONS + 1
        ):

            # Alternate execution order to reduce
            # systematic ordering effects.
            configurations = (
                CONFIGURATIONS
                if repetition % 2 == 1
                else tuple(reversed(CONFIGURATIONS))
            )

            for configuration in configurations:

                experiment_key = (
                    f"{entry['dataset_key']}"
                    f"__{configuration}"
                    f"__run_{repetition:02d}"
                )

                plan.append({
                    "experiment_key":
                        experiment_key,

                    "dataset_key":
                        entry["dataset_key"],

                    "configuration":
                        configuration,

                    "repetition":
                        repetition,

                    "prompt_sha256":
                        entry["prompt_fingerprints"][
                            configuration
                        ]["prompt_sha256"],
                })

    keys = [
        item["experiment_key"]
        for item in plan
    ]

    if len(keys) != len(set(keys)):

        raise ValueError(
            "Duplicate experiment keys."
        )

    return plan


def build_manifest():

    source_manifest = load_manifest()

    tests_passed = run_preflight_tests()

    model = validate_model()

    entries = build_dataset_entries()

    plan = build_execution_plan(entries)

    source_fingerprints = (
        build_source_fingerprints()
    )

    dataset_count = len(entries)

    concept_count = sum(
        entry["concept_count"]
        for entry in entries
    )

    reference_count = sum(
        entry["reference_count"]
        for entry in entries
    )

    possible_pairs = sum(
        entry["possible_pairs"]
        for entry in entries
    )

    multiplier = (
        len(CONFIGURATIONS) * REPETITIONS
    )

    totals = {
        "datasets": dataset_count,

        "unique_source_concepts":
            concept_count,

        "reference_partitions":
            reference_count,

        "configurations":
            len(CONFIGURATIONS),

        "repetitions_per_configuration":
            REPETITIONS,

        "planned_experiments":
            len(plan),

        "planned_concept_instances":
            concept_count * multiplier,

        "planned_pairwise_decisions":
            possible_pairs * multiplier,

        "planned_reference_pair_comparisons":
            sum(
                entry["possible_pairs"]
                * entry["reference_count"]
                for entry in entries
            ) * multiplier,

        "unique_prompt_fingerprints":
            sum(
                len(entry["prompt_fingerprints"])
                for entry in entries
            ),

        "preflight_tests_passed":
            tests_passed,
    }

    assert dataset_count == 3

    assert concept_count == 30

    assert reference_count == 6

    assert len(plan) == 18

    assert totals[
        "planned_concept_instances"
    ] == 180

    assert totals[
        "planned_pairwise_decisions"
    ] == 810

    assert totals[
        "planned_reference_pair_comparisons"
    ] == 1620

    assert source_manifest[
        "production_configuration_selected"
    ] is False

    return {
        "experiment_type":
            "frozen_semantic_ambiguity_robustness",

        "manifest_version": 1,

        "model": model,

        "configurations":
            list(CONFIGURATIONS),

        "repetitions": REPETITIONS,

        "source_manifest_path":
            relative_path(SOURCE_MANIFEST_PATH),

        "source_manifest_sha256":
            hash_file(SOURCE_MANIFEST_PATH),

        "source_file_hashes":
            source_fingerprints,

        "academic_review": {
            "status":
                "provisional_qualitative_review_completed",

            "review_method":
                "assistant_assisted_academic_reasoning",

            "independent_expert_review":
                False,

            "references_defined_before_live_evaluation":
                True,

            "reference_exhaustiveness_claimed":
                False,
        },

        "datasets": entries,

        "execution_plan": plan,

        "acceptance_criteria":
            ACCEPTANCE_CRITERIA,

        "evaluation_policy": {
            "primary_reference":
                "R001",

            "alternative_reference":
                "R002",

            "reference_selection":
                "highest_pairwise_f1",

            "tie_breaking":
                "reference_list_order",

            "report_strict_and_best_f1":
                True,

            "report_all_reference_scores":
                True,

            "verify_full_concept_integrity":
                True,

            "reference_metadata_visible_to_model":
                False,

            "attempt_selection":
                "first_valid_successful_attempt",

            "preserve_failed_attempts":
                True,

            "retry_policy":
                "transient_service_failures_only",

            "retry_invalid_model_outputs":
                False,

            "maximum_logical_attempts_per_experiment":
                3,

            "allow_posthoc_reference_changes":
                False,

            "report_inter_run_consistency":
                True,

            "production_selection_automatic":
                False,
        },

        "totals": totals,

        "limitations": [
            "Synthetic academic benchmarks.",

            "No independent expert annotation.",

            "All datasets use the same structural "
            "ambiguity pattern.",

            "Alternative references may not "
            "cover every defensible partition.",

            "Some individual concepts appeared "
            "in earlier development benchmarks.",

            "Repeated model runs are not "
            "independent academic samples.",

            "Best-reference F1 may favour "
            "datasets with more alternatives.",

            "Prompt fingerprints do not freeze "
            "the remote model implementation.",

            "Acceptance thresholds are engineering "
            "criteria rather than statistical "
            "significance tests.",
        ],

        "production_configuration_selected":
            False,
    }


def freeze_or_verify():

    if not __debug__:

        raise RuntimeError(
            "Run without Python optimisation."
        )

    current = build_manifest()

    if FROZEN_MANIFEST_PATH.exists():

        existing = json.loads(
            FROZEN_MANIFEST_PATH.read_text(
                encoding="utf-8"
            )
        )

        comparable = {
            key: value
            for key, value in existing.items()
            if key != "frozen_at"
        }

        if comparable != current:

            raise ValueError(
                "Frozen experimental configuration "
                "has changed. Do not overwrite "
                "the existing manifest."
            )

        print("[VERIFIED] Frozen ambiguity manifest")

        return existing

    current["frozen_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    with FROZEN_MANIFEST_PATH.open(
        "x",
        encoding="utf-8",
    ) as file:

        json.dump(
            current,
            file,
            ensure_ascii=False,
            indent=2,
        )

        file.write("\n")

    print("[CREATED] Frozen ambiguity manifest")

    return current


def main():

    print("SEMANTIC AMBIGUITY EXPERIMENTAL FREEZE")
    print("=" * 65)

    manifest = freeze_or_verify()

    print("\nACADEMIC REVIEW")

    for entry in manifest["datasets"]:

        print(
            f"[PASS] {entry['subject']} | "
            f"{entry['qualitative_review']['assessment']}"
        )

    print("\nFROZEN SOURCE FILES")

    for filename in manifest["source_file_hashes"]:

        print(f"[PASS] {filename}")

    print("\nFINAL EXPERIMENTAL FREEZE")
    print("=" * 65)

    print("Model:", manifest["model"])

    for key, value in manifest["totals"].items():

        label = key.replace("_", " ").capitalize()

        print(f"{label}: {value}")

    print(
        "Academic review: PROVISIONAL COMPLETE"
    )

    print(
        "Independent expert review: NOT PERFORMED"
    )

    print("Reference isolation: PASS")

    print("Source fingerprints: PASS")

    print("API requests: 0")

    print("Production configuration selected: False")

    print("\nFrozen at:")
    print(manifest["frozen_at"])

    print("\nFrozen manifest:")
    print(FROZEN_MANIFEST_PATH)

    print("\nFrozen manifest SHA-256:")
    print(hash_file(FROZEN_MANIFEST_PATH))

    print("\nAmbiguity evaluation frozen successfully.")


if __name__ == "__main__":

    main()
