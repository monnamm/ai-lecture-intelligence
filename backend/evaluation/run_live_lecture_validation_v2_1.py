"""
Isolated live validation for pipeline 1.1.0.

Reuses historical input evidence without overwriting
the original live execution artefacts.
"""

from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json

from evaluation import run_live_lecture_validation as base


BACKEND_DIR = Path(__file__).resolve().parents[1]

HISTORICAL_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "live_lecture_validation"
)

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "live_lecture_validation_v2_1"
)

EXECUTION_MANIFEST = OUTPUT_DIR / "execution_manifest.json"

RESPONSE_PATH = OUTPUT_DIR / "live_study_guide_response.json"

EXPECTED_PIPELINE_VERSION = "1.1.0"
EXPECTED_MERGER_VERSION = "2.1.0-experimental"
EXPECTED_MERGER_METHOD = "conservative"

RUNNER_VERSION = "3.0.0"

HISTORICAL_HASHES = {
    "preparation_manifest.json":
        "35a5c549bf9cb3c8785156aa7dc4a2d22beadcf46137766b2030643fe5b37e64",

    "upload_manifest.json":
        "52a0f90f9ba48a31ac164b507444297a03ad271232140086486ca04864d1b251",

    "execution_manifest.json":
        "9cb3192d12bff29d2ac0954f7a248757543ce45d02dcec4b3226a4552d0fcf64",

    "live_study_guide_response.json":
        "5e8f678e0feef900e234473d53f65326351f0fe8eaa3f1f588a050de74effeda",

    "attempts/attempt_004_success.json":
        "9cb3192d12bff29d2ac0954f7a248757543ce45d02dcec4b3226a4552d0fcf64",
}


def verify_historical_evidence():
    for name, expected in HISTORICAL_HASHES.items():
        path = HISTORICAL_DIR / name

        actual = sha256(path.read_bytes()).hexdigest()

        if actual != expected:
            raise RuntimeError(
                f"Historical evidence changed: {name}"
            )

    return True


def validate_version_metadata(response):
    guide = response["study_guide"]
    metadata = guide["processing_metadata"]

    expected = {
        "pipeline_version": EXPECTED_PIPELINE_VERSION,
        "merger_version": EXPECTED_MERGER_VERSION,
        "merger_method": EXPECTED_MERGER_METHOD,
    }

    actual = {
        "pipeline_version": guide.get("pipeline_version"),
        "merger_version": metadata.get("merger_version"),
        "merger_method": metadata.get("merger_method"),
    }

    for name, value in expected.items():
        if actual[name] != value:
            raise ValueError(
                f"Unexpected {name}: {actual[name]!r}"
            )

    return actual


def main():
    verify_historical_evidence()

    if OUTPUT_DIR.resolve() == HISTORICAL_DIR.resolve():
        raise RuntimeError("Execution isolation violated")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if EXECUTION_MANIFEST.is_symlink():
        raise RuntimeError("Manifest cannot be a symlink")

    if RESPONSE_PATH.is_symlink():
        raise RuntimeError("Response cannot be a symlink")

    original_validator = base.validate_response

    def validate_updated_response(response, *args, **kwargs):
        versions = validate_version_metadata(response)

        result = original_validator(
            response,
            *args,
            **kwargs,
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Unexpected validation result type"
            )

        return {
            **result,
            "version_metadata": versions,
            "version_metadata_valid": True,
        }

    print("=" * 65)
    print("ISOLATED LIVE VALIDATION — PIPELINE 1.1.0")
    print("=" * 65)

    print("Historical evidence: VERIFIED")
    print("Output directory:", OUTPUT_DIR)
    print("Expected merger:", EXPECTED_MERGER_VERSION)
    print("Expected pipeline:", EXPECTED_PIPELINE_VERSION)

    try:
        with patch.multiple(
            base,
            OUTPUT_DIR=OUTPUT_DIR,
            EXECUTION_MANIFEST=EXECUTION_MANIFEST,
            RESPONSE_PATH=RESPONSE_PATH,
            RUNNER_VERSION=RUNNER_VERSION,
            validate_response=validate_updated_response,
        ):
            base.main()

    finally:
        verify_historical_evidence()

        print("\nHistorical evidence integrity: VERIFIED")


if __name__ == "__main__":
    main()
