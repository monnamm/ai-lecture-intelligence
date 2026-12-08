
import json
import hashlib
import unittest

from copy import deepcopy
from pathlib import Path

from lecture_topic_grouper import (
    build_concept_index,
    reconstruct_topic_sections,
    validate_topic_grouping,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
)

from evaluation.generate_ambiguity_datasets import (
    build_ai_input,
    reconstruct_references,
    validate_dataset,
)

from evaluation.multi_reference_evaluator import (
    evaluate_against_references,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "ambiguity_datasets"
)

MANIFEST_PATH = DATASET_DIR / "manifest.json"

EXPECTED_MANIFEST_SHA256 = (
    "ac8edd372b91200a79686f5c38d38a686"
    "21656644c58c4e1a8b24d64e7a77612"
)

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_manifest():

    if hash_file(MANIFEST_PATH) != (
        EXPECTED_MANIFEST_SHA256
    ):

        raise ValueError(
            "Ambiguity manifest fingerprint changed."
        )

    return load_json(MANIFEST_PATH)


def load_datasets():

    manifest = load_manifest()

    datasets = []

    for entry in manifest["datasets"]:

        path = (
            BACKEND_DIR
            / entry["dataset_path"]
        )

        if hash_file(path) != (
            entry["dataset_sha256"]
        ):

            raise ValueError(
                f"Dataset fingerprint changed: {path}"
            )

        dataset = load_json(path)

        datasets.append((entry, dataset))

    return datasets


def make_prediction(groups, concept_index):

    response = {
        "sections": [
            {
                "title": f"Control section {index}",
                "concept_ids": list(group),
            }
            for index, group in enumerate(
                groups, start=1
            )
        ]
    }

    validation = validate_topic_grouping(
        response,
        concept_index,
    )

    if not validation["valid"]:

        raise ValueError(
            validation["errors"]
        )

    return reconstruct_topic_sections(
        response,
        concept_index,
    )


def get_groups(reference):

    return [
        list(section["concept_ids"])
        for section in reference["sections"]
    ]


def move_concept(
    groups,
    concept_id,
    destination,
):

    updated = deepcopy(groups)

    for group in updated:

        if concept_id in group:

            group.remove(concept_id)

    updated[destination].append(
        concept_id
    )

    return [
        group
        for group in updated
        if group
    ]


def build_negative_controls(dataset):

    concept_index, references = (
        reconstruct_references(dataset)
    )

    primary_groups = get_groups(
        dataset["reference_partitions"][0]
    )

    alternative_groups = get_groups(
        dataset["reference_partitions"][1]
    )

    ambiguous_id = dataset[
        "ambiguity_metadata"
    ]["ambiguous_concept_ids"][0]

    primary_location = next(
        index
        for index, group in enumerate(
            primary_groups
        )
        if ambiguous_id in group
    )

    alternative_location = next(
        index
        for index, group in enumerate(
            alternative_groups
        )
        if ambiguous_id in group
    )

    unrelated_location = next(
        index
        for index in range(len(primary_groups))
        if index not in (
            primary_location,
            alternative_location,
        )
    )

    isolated_groups = deepcopy(
        primary_groups
    )

    isolated_groups[
        primary_location
    ].remove(ambiguous_id)

    isolated_groups.append(
        [ambiguous_id]
    )

    unrelated_groups = move_concept(
        primary_groups,
        ambiguous_id,
        unrelated_location,
    )

    unambiguous_id = next(
        concept_id
        for concept_id in primary_groups[
            primary_location
        ]
        if concept_id != ambiguous_id
    )

    incorrect_groups = move_concept(
        primary_groups,
        unambiguous_id,
        unrelated_location,
    )

    controls = {
        "exact_primary": primary_groups,

        "exact_alternative":
            alternative_groups,

        "all_merged": [
            list(concept_index)
        ],

        "all_separated": [
            [concept_id]
            for concept_id in concept_index
        ],

        "ambiguous_isolated":
            isolated_groups,

        "ambiguous_unrelated":
            unrelated_groups,

        "unambiguous_moved":
            incorrect_groups,
    }

    results = {}

    for name, groups in controls.items():

        prediction = make_prediction(
            groups,
            concept_index,
        )

        result = evaluate_against_references(
            prediction,
            references,
        )

        results[name] = result

    return results


class TestAmbiguityDatasets(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.manifest = load_manifest()

        cls.datasets = load_datasets()

        cls.original_hashes = {
            MANIFEST_PATH:
                hash_file(MANIFEST_PATH)
        }

        for entry, dataset in cls.datasets:

            path = (
                BACKEND_DIR
                / entry["dataset_path"]
            )

            cls.original_hashes[path] = (
                hash_file(path)
            )

    @classmethod
    def tearDownClass(cls):

        for path, original_hash in (
            cls.original_hashes.items()
        ):

            if hash_file(path) != original_hash:

                raise AssertionError(
                    f"File modified during tests: {path}"
                )

    def test_manifest_fingerprint(self):

        self.assertEqual(
            hash_file(MANIFEST_PATH),
            EXPECTED_MANIFEST_SHA256,
        )

    def test_manifest_totals(self):

        expected = {
            "dataset_count": 3,
            "total_concepts": 30,
            "total_reference_partitions": 6,
            "total_possible_pairs": 135,
            "total_changed_pair_relationships": 18,
        }

        for key, value in expected.items():

            self.assertEqual(
                self.manifest[key],
                value,
            )

    def test_dataset_fingerprints(self):

        for entry, dataset in self.datasets:

            with self.subTest(
                subject=dataset["subject"]
            ):

                path = (
                    BACKEND_DIR
                    / entry["dataset_path"]
                )

                self.assertEqual(
                    hash_file(path),
                    entry["dataset_sha256"],
                )

    def test_dataset_validation_reproducibility(self):

        for entry, dataset in self.datasets:

            with self.subTest(
                subject=dataset["subject"]
            ):

                self.assertEqual(
                    validate_dataset(dataset),
                    entry["validation"],
                )

    def test_reference_metadata_isolation(self):

        allowed_keys = {
            "chunk_count",
            "explained_concepts",
            "mentioned_concepts",
            "uncertain_concepts",
        }

        for entry, dataset in self.datasets:

            ai_input = build_ai_input(dataset)

            self.assertEqual(
                set(ai_input),
                allowed_keys,
            )

            self.assertNotIn(
                "reference_partitions",
                ai_input,
            )

            self.assertNotIn(
                "reference_sections",
                ai_input,
            )

            self.assertNotIn(
                "ambiguity_metadata",
                ai_input,
            )

    def test_prompt_reference_isolation(self):

        for entry, dataset in self.datasets:

            original_index = build_concept_index(
                build_ai_input(dataset)
            )

            modified = deepcopy(dataset)

            modified["reference_sections"] = []

            modified["reference_partitions"] = [
                {
                    "reference_id":
                        "REFERENCE_LEAK_SENTINEL",

                    "rationale":
                        "PRIVATE_REFERENCE_SENTINEL",

                    "sections": [],
                }
            ]

            modified["ambiguity_metadata"] = {
                "sentinel":
                    "PRIVATE_AMBIGUITY_SENTINEL"
            }

            modified_index = build_concept_index(
                build_ai_input(modified)
            )

            for configuration in CONFIGURATIONS:

                with self.subTest(
                    subject=dataset["subject"],
                    configuration=configuration,
                ):

                    original_prompt = (
                        build_experimental_grouping_prompt(
                            original_index,
                            configuration,
                        )
                    )

                    modified_prompt = (
                        build_experimental_grouping_prompt(
                            modified_index,
                            configuration,
                        )
                    )

                    self.assertEqual(
                        original_prompt,
                        modified_prompt,
                    )

                    for sentinel in (
                        "REFERENCE_LEAK_SENTINEL",
                        "PRIVATE_REFERENCE_SENTINEL",
                        "PRIVATE_AMBIGUITY_SENTINEL",
                    ):

                        self.assertNotIn(
                            sentinel,
                            original_prompt,
                        )

    def test_reference_concept_integrity(self):

        for entry, dataset in self.datasets:

            concept_index, references = (
                reconstruct_references(dataset)
            )

            for reference in references:

                concepts = [
                    concept
                    for section in reference[
                        "summary"
                    ]["sections"]
                    for concept in section["concepts"]
                ]

                self.assertEqual(
                    len(concepts),
                    len(concept_index),
                )

                actual = {
                    concept["concept_id"]: concept
                    for concept in concepts
                }

                self.assertEqual(
                    actual,
                    concept_index,
                )

    def test_negative_controls(self):

        expected_scores = {
            "exact_primary": 1.0,
            "exact_alternative": 1.0,
            "all_merged": 24 / 57,
            "all_separated": 0.0,
            "ambiguous_isolated": 18 / 21,
            "ambiguous_unrelated": 0.75,
        }

        for entry, dataset in self.datasets:

            results = build_negative_controls(
                dataset
            )

            for name, expected in (
                expected_scores.items()
            ):

                with self.subTest(
                    subject=dataset["subject"],
                    control=name,
                ):

                    self.assertAlmostEqual(
                        results[name][
                            "best_reference_f1"
                        ],
                        expected,
                    )

            self.assertLess(
                results["unambiguous_moved"][
                    "best_reference_f1"
                ],
                1.0,
            )

    def test_exact_match_classification(self):

        for entry, dataset in self.datasets:

            results = build_negative_controls(
                dataset
            )

            self.assertTrue(
                results["exact_primary"][
                    "primary_exact_match"
                ]
            )

            self.assertTrue(
                results["exact_alternative"][
                    "alternative_exact_match"
                ]
            )

            for name in (
                "all_merged",
                "all_separated",
                "ambiguous_isolated",
                "ambiguous_unrelated",
                "unambiguous_moved",
            ):

                self.assertFalse(
                    results[name]["any_exact_match"]
                )

    def test_alternative_adjustment(self):

        for entry, dataset in self.datasets:

            result = build_negative_controls(
                dataset
            )["exact_alternative"]

            self.assertAlmostEqual(
                result["primary_reference_f1"],
                0.75,
            )

            self.assertAlmostEqual(
                result["best_reference_f1"],
                1.0,
            )

            self.assertAlmostEqual(
                result["ambiguity_adjustment_pp"],
                25.0,
            )

    def test_inputs_remain_unchanged(self):

        for entry, dataset in self.datasets:

            original = deepcopy(dataset)

            build_negative_controls(dataset)

            self.assertEqual(
                dataset,
                original,
            )

    def test_review_status_not_prematurely_approved(self):

        self.assertEqual(
            self.manifest["reference_review_status"],
            "pending_qualitative_review",
        )

        self.assertFalse(
            self.manifest[
                "production_configuration_selected"
            ]
        )


def print_control_report():

    print("\nAMBIGUITY NEGATIVE CONTROL REPORT")
    print("=" * 70)

    total_controls = 0

    for entry, dataset in load_datasets():

        print(f"\n{dataset['subject']}")
        print("-" * 70)

        results = build_negative_controls(
            dataset
        )

        print(
            f"{'Control':<25}"
            f"{'Strict F1':>12}"
            f"{'Best F1':>12}"
            f"{'Exact':>10}"
        )

        for name, result in results.items():

            strict = result[
                "primary_reference_f1"
            ]

            best = result[
                "best_reference_f1"
            ]

            exact = (
                "YES"
                if result["any_exact_match"]
                else "NO"
            )

            print(
                f"{name:<25}"
                f"{strict:>12.2%}"
                f"{best:>12.2%}"
                f"{exact:>10}"
            )

            total_controls += 1

    print("\nFINAL VALIDATION")
    print("=" * 70)

    print("Datasets validated: 3")
    print("Reference partitions validated: 6")
    print("Negative-control predictions:", total_controls)
    print("Approved exact predictions: 6")
    print("Unapproved predictions: 15")
    print("Prompt isolation checks: 6")
    print("Manifest fingerprint: PASS")
    print("Dataset fingerprints: PASS")
    print("Dataset files modified: 0")
    print("API requests: 0")
    print("Academic reference review: PENDING")


if __name__ == "__main__":

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        TestAmbiguityDatasets
    )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    if not result.wasSuccessful():

        raise SystemExit(1)

    print_control_report()
