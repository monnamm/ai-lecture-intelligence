
import json
import hashlib

from pathlib import Path
from collections import Counter


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "robustness_datasets"
    / "noise"
)

MANIFEST_PATH = DATASET_DIR / "manifest.json"

EXPECTED_MANIFEST_SHA256 = (
    "6bb9bdcff95b971e72b99251f2d8123843"
    "b5789caf988082416462831ec6b065"
)

REVIEW_SEED = 42

NOISE_LEVELS = (
    "light",
    "moderate",
    "heavy",
)

SAMPLES_PER_VARIANT = 3


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def verify_manifest():

    assert MANIFEST_PATH.is_file()

    actual_hash = hash_file(MANIFEST_PATH)

    assert actual_hash == EXPECTED_MANIFEST_SHA256

    manifest = load_json(MANIFEST_PATH)

    assert manifest["variant_count"] == 30

    assert manifest["total_noise_operations"] == 864

    return manifest


def verify_dataset(entry):

    source_path = (
        BACKEND_DIR / entry["source_path"]
    )

    variant_path = (
        BACKEND_DIR / entry["variant_path"]
    )

    assert hash_file(source_path) == (
        entry["source_sha256"]
    )

    assert hash_file(variant_path) == (
        entry["variant_sha256"]
    )

    variant = load_json(variant_path)

    assert variant["dataset_name"] == (
        entry["dataset_name"]
    )

    assert variant["perturbation"]["seed"] == (
        entry["seed"]
    )

    assert variant["perturbation"]["noise_level"] == (
        entry["noise_level"]
    )

    return variant


def classify_recorded_operation(change):

    operation = change["operation"]

    original = change["original"]

    replacement = change["replacement"]

    if operation == "character_transposition":

        if len(replacement) == len(original) - 1:

            return "transposition_fallback_deletion"

    return operation


def audit_operations(manifest):

    recorded_operations = Counter()

    effective_operations = Counter()

    checked_variants = 0

    for entry in manifest["datasets"]:

        variant = verify_dataset(entry)

        metadata = variant["perturbation"]

        for record in metadata["concept_changes"]:

            for change in record["changes"]:

                recorded_operations[
                    change["operation"]
                ] += 1

                effective_operations[
                    classify_recorded_operation(change)
                ] += 1

        checked_variants += 1

    assert checked_variants == 30

    assert dict(recorded_operations) == (
        manifest["operation_distribution"]
    )

    assert sum(recorded_operations.values()) == 864

    assert sum(effective_operations.values()) == 864

    return {
        "checked_variants": checked_variants,
        "recorded_operations": recorded_operations,
        "effective_operations": effective_operations,
    }


def select_review_samples(variant):

    changes = variant[
        "perturbation"
    ]["concept_changes"]

    modified = [
        record
        for record in changes
        if record["applied_operations"] > 0
    ]

    # Prioritise character corruption because it
    # may alter academic terminology more severely
    # than repetition or filler insertion.

    def risk_score(record):

        character_changes = sum(
            change["operation"] in (
                "character_deletion",
                "character_transposition",
            )
            for change in record["changes"]
        )

        return (
            character_changes,
            record["realised_noise_rate"],
            record["applied_operations"],
        )

    ranked = sorted(
        modified,
        key=risk_score,
        reverse=True,
    )

    return ranked[:SAMPLES_PER_VARIANT]


def print_sample(record, sample_number):

    print(f"\nSAMPLE {sample_number}")

    print("-" * 60)

    print("Concept:", record["concept"])

    print("Timestamp:", record["timestamp"])

    print(
        "Realised noise:",
        f"{record['realised_noise_rate']:.2%}",
    )

    print(
        "Operations:",
        record["applied_operations"],
    )

    print("\nORIGINAL:")

    print(record["original_text"])

    print("\nNOISY:")

    print(record["perturbed_text"])

    print("\nMODIFICATIONS:")

    for change in record["changes"]:

        effective_operation = (
            classify_recorded_operation(change)
        )

        print(
            f"  {effective_operation}: "
            f"{change['original']} -> "
            f"{change['replacement']}"
        )


def inspect_subjects(manifest):

    reviewed_variants = 0

    displayed_samples = 0

    for entry in manifest["datasets"]:

        if entry["noise_level"] not in NOISE_LEVELS:

            continue

        if entry["seed"] != REVIEW_SEED:

            continue

        variant = verify_dataset(entry)

        print("\n" + "=" * 60)

        print(
            f"{entry['subject'].upper()} | "
            f"{entry['noise_level'].upper()}"
        )

        print("=" * 60)

        print(
            "Dataset realised noise:",
            f"{entry['realised_noise_rate']:.2%}",
        )

        samples = select_review_samples(variant)

        for sample_number, record in enumerate(
            samples,
            start=1,
        ):

            print_sample(
                record,
                sample_number,
            )

            displayed_samples += 1

        reviewed_variants += 1

    assert reviewed_variants == 9

    return reviewed_variants, displayed_samples


def main():

    print("QUALITATIVE NOISE INSPECTION")

    print("=" * 60)

    manifest = verify_manifest()

    print("[PASS] Manifest fingerprint")

    audit = audit_operations(manifest)

    print("[PASS] All dataset fingerprints")

    print("\nRECORDED OPERATION DISTRIBUTION")

    print("=" * 60)

    for operation, count in sorted(
        audit["recorded_operations"].items()
    ):

        print(f"{operation}: {count}")

    print("\nEFFECTIVE OPERATION DISTRIBUTION")

    print("=" * 60)

    for operation, count in sorted(
        audit["effective_operations"].items()
    ):

        print(f"{operation}: {count}")

    fallbacks = audit[
        "effective_operations"
    ].get(
        "transposition_fallback_deletion",
        0,
    )

    print(
        "\nTransposition fallback deletions:",
        fallbacks,
    )

    variants, samples = inspect_subjects(
        manifest
    )

    assert hash_file(MANIFEST_PATH) == (
        EXPECTED_MANIFEST_SHA256
    )

    print("\nFINAL INSPECTION VALIDATION")

    print("=" * 60)

    print(
        "Dataset fingerprints verified:",
        audit["checked_variants"],
    )

    print(
        "Noise operations audited:",
        sum(audit["effective_operations"].values()),
    )

    print("Review seed:", REVIEW_SEED)

    print("Variants sampled:", variants)

    print("Explanation samples displayed:", samples)

    print("Manifest fingerprint unchanged: PASS")

    print("Dataset files modified: 0")

    print("API requests: 0")

    print(
        "Semantic review status: "
        "PENDING QUALITATIVE ASSESSMENT"
    )

    print("\nNoise inspection completed.")


if __name__ == "__main__":

    main()
