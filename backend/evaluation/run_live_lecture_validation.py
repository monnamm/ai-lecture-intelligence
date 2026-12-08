
import argparse
import json
import re
import time

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import UUID

from evaluation.upload_live_lecture_validation import (
    verify_retrieved_transcript,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "live_lecture_validation"
)

PREPARATION_MANIFEST = (
    OUTPUT_DIR / "preparation_manifest.json"
)

UPLOAD_MANIFEST = (
    OUTPUT_DIR / "upload_manifest.json"
)

RESPONSE_PATH = (
    OUTPUT_DIR / "live_study_guide_response.json"
)

EXECUTION_MANIFEST = (
    OUTPUT_DIR / "execution_manifest.json"
)

EXPECTED_PREPARATION_SHA256 = (
    "35a5c549bf9cb3c8785156aa7dc4a2d22"
    "beadcf46137766b2030643fe5b37e64"
)

EXPECTED_UPLOAD_SHA256 = (
    "52a0f90f9ba48a31ac164b507444297"
    "a03ad271232140086486ca04864d1b251"
)

BASE_URL = "http://127.0.0.1:8000"

HTTP_TIMEOUT = 900
RUNNER_VERSION = "2.0.0"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, content, exclusive=False):

    if exclusive:
        with path.open("x", encoding="utf-8") as file:
            json.dump(
                content,
                file,
                ensure_ascii=False,
                indent=2,
            )
            file.write("\n")

        return

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            content,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    temporary_path.replace(path)


def request_json(path, method="GET"):

    request = Request(
        BASE_URL + path,
        method=method,
        data=b"" if method == "POST" else None,
    )

    with urlopen(
        request,
        timeout=HTTP_TIMEOUT,
    ) as response:

        status = response.status

        raw_response = response.read()

    return status, raw_response


def verify_preflight():

    if hash_file(PREPARATION_MANIFEST) != (
        EXPECTED_PREPARATION_SHA256
    ):
        raise RuntimeError(
            "Preparation manifest fingerprint mismatch."
        )

    if hash_file(UPLOAD_MANIFEST) != (
        EXPECTED_UPLOAD_SHA256
    ):
        raise RuntimeError(
            "Upload manifest fingerprint mismatch."
        )

    preparation = load_json(PREPARATION_MANIFEST)

    upload = load_json(UPLOAD_MANIFEST)

    source_path = (
        BACKEND_DIR / preparation["source_path"]
    )

    transcript_path = (
        BACKEND_DIR
        / preparation["prepared_transcript_path"]
    )

    if hash_file(source_path) != preparation[
        "source_sha256"
    ]:
        raise RuntimeError(
            "Original transcript fingerprint mismatch."
        )

    if hash_file(transcript_path) != preparation[
        "prepared_transcript_sha256"
    ]:
        raise RuntimeError(
            "Prepared transcript fingerprint mismatch."
        )

    print("[PASS] Preparation manifest fingerprint")
    print("[PASS] Upload manifest fingerprint")
    print("[PASS] Original transcript fingerprint")
    print("[PASS] Prepared transcript fingerprint")

    status, raw = request_json("/health")

    health = json.loads(raw)

    if status != 200 or health.get("status") != "ok":
        raise RuntimeError(
            "FastAPI health check failed."
        )

    if health["version"] != upload["server_version"]:
        raise RuntimeError(
            "Server version mismatch."
        )

    print("[PASS] Live FastAPI server")

    transcript_id = upload["transcript_id"]

    UUID(transcript_id)

    status, raw = request_json(
        f"/transcripts/{transcript_id}"
    )

    if status != 200:
        raise RuntimeError(
            "Transcript retrieval failed."
        )

    record = json.loads(raw)

    verification = verify_retrieved_transcript(
        record,
        transcript_id,
        transcript_path,
        preparation,
    )

    if verification != upload["verification"]:
        raise RuntimeError(
            "Transcript verification differs."
        )

    print("[PASS] Stored transcript integrity")
    print("[PASS] Production processing safeguards")

    return preparation, upload



def validate_checkpoint_accounting(guide, maximum_operations):

    metadata = guide["processing_metadata"]
    recovery = metadata["checkpoint_recovery"]
    retry = metadata["retry_telemetry"]

    def require(condition, message):
        if not condition:
            raise RuntimeError(message)

    def count(value):
        require(
            type(value) is int and value >= 0,
            "Invalid operation counter.",
        )
        return value

    require(
        metadata["cache_enabled"] is True
        and recovery["enabled"] is True,
        "Checkpoint recovery must be enabled.",
    )

    require(
        recovery["checkpoint_version"] == 1,
        "Unsupported checkpoint version.",
    )

    require(
        isinstance(recovery["execution_fingerprint"], str)
        and re.fullmatch(
            r"[0-9a-f]{64}",
            recovery["execution_fingerprint"],
        ) is not None,
        "Invalid execution fingerprint.",
    )

    expected = {
        "summarisation": guide["chunk_count"],
        "classification": guide["total_concepts"],
        "topic_grouping": 1,
    }

    stages = recovery["stages"]

    require(
        set(stages) == set(expected),
        "Unexpected checkpoint stages.",
    )

    totals = {
        "recovered": 0,
        "executed": 0,
        "saved": 0,
    }

    for stage, logical_count in expected.items():

        require(
            count(metadata[f"{stage}_operations"])
            == logical_count,
            f"Logical operation mismatch: {stage}",
        )

        counters = stages[stage]

        require(
            set(counters) == set(totals),
            f"Unexpected counters: {stage}",
        )

        recovered = count(counters["recovered"])
        executed = count(counters["executed"])
        saved = count(counters["saved"])

        require(
            recovered + executed == logical_count,
            f"Operation reconciliation failed: {stage}",
        )

        require(
            saved == executed,
            f"Unsaved completed operations: {stage}",
        )

        for key in totals:
            totals[key] += counters[key]

    for key, value in totals.items():
        require(
            count(recovery[f"total_{key}"]) == value,
            f"Checkpoint total mismatch: {key}",
        )

    logical_operations = sum(expected.values())

    require(
        logical_operations <= maximum_operations,
        "Logical AI operation estimate exceeded.",
    )

    classification_executed = stages[
        "classification"
    ]["executed"]

    require(
        retry["scope"] == "concept_classification",
        "Unexpected retry telemetry scope.",
    )

    require(
        count(retry["operations_started"])
        == classification_executed,
        "Classification execution count mismatch.",
    )

    require(
        count(retry["successful_operations"])
        == classification_executed,
        "Classification success count mismatch.",
    )

    require(
        count(retry["failed_operations"]) == 0
        and count(retry["incomplete_operations"]) == 0,
        "Incomplete classification operations.",
    )

    require(
        count(retry["operation_attempts"])
        == classification_executed
        + count(retry["retry_count"]),
        "Classification retry accounting mismatch.",
    )

    require(
        count(retry["immediate_successes"])
        + count(retry["recovered_operations"])
        == classification_executed,
        "Classification recovery accounting mismatch.",
    )

    require(
        retry["actual_provider_requests"] is None
        and retry["provider_request_counting_enabled"]
        is False,
        "Unexpected provider request instrumentation.",
    )

    return {
        "logical_ai_operations": logical_operations,
        "newly_executed_operations": totals["executed"],
        "recovered_checkpoint_operations": totals["recovered"],
        "saved_checkpoint_operations": totals["saved"],
        "classification_attempts": retry["operation_attempts"],
        "classification_retries": retry["retry_count"],
        "execution_fingerprint": recovery["execution_fingerprint"],
        "execution_mode": (
            "cold"
            if totals["recovered"] == 0
            else "fully_recovered"
            if totals["executed"] == 0
            else "partially_recovered"
        ),
        "actual_provider_requests": None,
    }


def validate_response(response, preparation, upload):

    if response["transcript_id"] != upload[
        "transcript_id"
    ]:
        raise RuntimeError(
            "Response transcript identifier mismatch."
        )

    if response["lecture_title"] != upload[
        "lecture_title"
    ]:
        raise RuntimeError(
            "Response lecture title mismatch."
        )

    if response["language"] != upload["language"]:
        raise RuntimeError(
            "Response language mismatch."
        )

    if response["processing_limits"] != preparation[
        "processing_limits"
    ]:
        raise RuntimeError(
            "Response processing limits mismatch."
        )

    guide = response["study_guide"]

    if guide["status"] != "success":
        raise RuntimeError(
            "Lecture pipeline did not complete."
        )

    if guide["model"] != preparation["model"]:
        raise RuntimeError(
            "Unexpected effective Gemini model."
        )

    if guide["configuration"] != preparation[
        "configuration"
    ]:
        raise RuntimeError(
            "Unexpected effective configuration."
        )

    if guide["chunk_count"] != 6:
        raise RuntimeError(
            "Unexpected number of processed chunks."
        )

    if guide["transcript"]["segment_count"] != 229:
        raise RuntimeError(
            "Unexpected processed segment count."
        )

    if guide["total_concepts"] <= 0:
        raise RuntimeError(
            "No concepts generated."
        )

    if guide["section_count"] <= 0:
        raise RuntimeError(
            "No topic sections generated."
        )

    if len(guide["sections"]) != guide["section_count"]:
        raise RuntimeError(
            "Section count mismatch."
        )

    validation = guide["validation"]

    if not validation["all_concept_timestamps_valid"]:
        raise RuntimeError(
            "Invalid concept timestamps."
        )

    if not validation[
        "all_non_null_evidence_timestamps_valid"
    ]:
        raise RuntimeError(
            "Invalid evidence timestamps."
        )

    integrity = validation["concept_integrity"]

    if not integrity["valid"]:
        raise RuntimeError(
            "Concept integrity validation failed."
        )

    if integrity["concept_retention"] != 1.0:
        raise RuntimeError(
            "Concept retention below 100 percent."
        )

    metadata = guide["processing_metadata"]

    grouping = metadata["topic_grouping"]

    if grouping["fallback_used"]:
        raise RuntimeError(
            "Unexpected configuration fallback."
        )

    if grouping["automatic_fallback_enabled"]:
        raise RuntimeError(
            "Automatic fallback unexpectedly enabled."
        )

    if grouping["effective_configuration"] != (
        preparation["configuration"]
    ):
        raise RuntimeError(
            "Effective grouping configuration mismatch."
        )

    accounting = validate_checkpoint_accounting(
        guide,
        preparation["processing_limits"][
            "estimated_operations"
        ]["maximum_logical_ai_operations"],
    )

    return {
        "response_metadata_valid": True,
        "pipeline_completed": True,
        "model_verified": True,
        "configuration_verified": True,
        "chunk_count_valid": True,
        "segment_count_valid": True,
        "concept_timestamps_valid": True,
        "non_null_evidence_timestamps_valid": True,
        "concept_integrity_valid": True,
        "concept_retention": 1.0,
        "fallback_used": False,
        "cache_enabled": True,
        "checkpoint_accounting_valid": True,
        "checkpoint_accounting": accounting,
    }


def print_results(response, manifest):

    guide = response["study_guide"]

    metadata = guide["processing_metadata"]

    print("\nLIVE STUDY-GUIDE RESULTS")
    print("=" * 65)

    print("HTTP status:", manifest["http_status"])
    print("Model:", guide["model"])
    print("Configuration:", guide["configuration"])
    print("Chunks:", guide["chunk_count"])

    print(
        "Extracted concepts:",
        metadata["extracted_concept_count"],
    )

    print(
        "Merged concepts:",
        metadata["merged_concept_count"],
    )

    print(
        "Removed duplicates:",
        metadata["removed_duplicate_count"],
    )

    print("Total concepts:", guide["total_concepts"])

    print(
        "Classification counts:",
        guide["classification_counts"],
    )

    print("Topic sections:", guide["section_count"])

    print("\nGENERATED TOPICS")
    print("-" * 65)

    for section in guide["sections"]:

        print(
            section["section_id"],
            "|",
            section["title"],
            "|",
            section["concept_count"],
            "concepts",
        )

    print("\nPROCESSING OPERATIONS")
    print("-" * 65)

    for key in (
        "summarisation_operations",
        "classification_operations",
        "topic_grouping_operations",
    ):
        print(f"{key}: {metadata[key]}")

    print(
        "Total logical AI operations:",
        manifest["logical_ai_operations"],
    )

    print(
        "HTTP elapsed seconds:",
        manifest["http_elapsed_seconds"],
    )

    print(
        "Pipeline processing seconds:",
        metadata["total_processing_time_seconds"],
    )

    print("Concept retention: 100%")
    print("All concept timestamps valid: YES")
    print("All non-null evidence timestamps valid: YES")
    print("Automatic fallback used: NO")
    accounting = validate_checkpoint_accounting(
        guide,
        manifest["maximum_estimated_logical_ai_operations"],
    )

    print("Checkpoint recovery enabled: YES")
    print("Execution mode:", accounting["execution_mode"])

    for key in (
        "newly_executed_operations",
        "recovered_checkpoint_operations",
        "saved_checkpoint_operations",
        "classification_attempts",
        "classification_retries",
    ):
        print(f"{key}: {accounting[key]}")

    print(
        "Actual provider request count:",
        "Not instrumented",
    )

    print("\nResponse file:")
    print(RESPONSE_PATH)

    print("\nResponse SHA-256:")
    print(hash_file(RESPONSE_PATH))

    print("\nExecution manifest:")
    print(EXECUTION_MANIFEST)


def main():

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--dry-run",
        action="store_true",
    )

    mode.add_argument(
        "--execute",
        action="store_true",
    )

    args = parser.parse_args()

    print("LIVE LECTURE EXECUTION")
    print("=" * 65)

    preparation, upload = verify_preflight()

    maximum_operations = preparation[
        "processing_limits"
    ]["estimated_operations"][
        "maximum_logical_ai_operations"
    ]

    print("Expected model:", preparation["model"])

    print(
        "Expected configuration:",
        preparation["configuration"],
    )

    print(
        "Maximum estimated logical AI operations:",
        maximum_operations,
    )

    if args.dry_run:

        print("\nExecution mode: DRY RUN")

        print(
            "Existing execution manifest:",
            EXECUTION_MANIFEST.exists(),
        )

        print(
            "Existing response file:",
            RESPONSE_PATH.exists(),
        )

        print("Study-guide requests: 0")
        print("Gemini API requests: 0")

        print("\nDry run completed successfully.")

        return

    if EXECUTION_MANIFEST.exists():

        manifest = load_json(EXECUTION_MANIFEST)

        if manifest["status"] != "success":
            raise RuntimeError(
                "A previous execution did not complete "
                "successfully. Inspect the execution "
                "manifest and server logs before retrying."
            )

        if not RESPONSE_PATH.is_file():
            raise RuntimeError(
                "Successful execution response missing."
            )

        if hash_file(RESPONSE_PATH) != manifest[
            "response_sha256"
        ]:
            raise RuntimeError(
                "Saved response fingerprint mismatch."
            )

        response = load_json(RESPONSE_PATH)

        validate_response(
            response,
            preparation,
            upload,
        )

        print("[REUSE] Existing successful execution")

        print_results(response, manifest)

        print("\nNew study-guide requests: 0")
        print("New Gemini API requests: 0")

        return

    if RESPONSE_PATH.exists():
        raise RuntimeError(
            "An existing response requires inspection."
        )

    transcript_id = upload["transcript_id"]

    endpoint = (
        f"/transcripts/{transcript_id}/study-guide"
    )

    manifest = {
        "experiment_type": (
            "live_lecture_end_to_end_validation"
        ),
        "runner_version": RUNNER_VERSION,
        "checkpoint_recovery_required": True,
        "status": "running",
        "started_at": utc_now(),
        "transcript_id": transcript_id,
        "endpoint": endpoint,
        "preparation_manifest_sha256": (
            EXPECTED_PREPARATION_SHA256
        ),
        "upload_manifest_sha256": (
            EXPECTED_UPLOAD_SHA256
        ),
        "expected_model": preparation["model"],
        "expected_configuration": (
            preparation["configuration"]
        ),
        "maximum_estimated_logical_ai_operations": (
            maximum_operations
        ),
        "actual_provider_requests": None,
        "automatic_http_retry": False,
    }

    save_json(
        EXECUTION_MANIFEST,
        manifest,
        exclusive=True,
    )

    started = time.perf_counter()

    print("\nSending live study-guide request...")

    print(
        "Monitor Terminal 1 for pipeline progress.",
        flush=True,
    )

    try:

        status, raw_response = request_json(
            endpoint,
            method="POST",
        )

        manifest["http_status"] = status

        manifest["http_elapsed_seconds"] = round(
            time.perf_counter() - started,
            3,
        )

        # Preserve the original HTTP response before
        # performing structural validation.

        with RESPONSE_PATH.open("xb") as file:
            file.write(raw_response)

        manifest["response_sha256"] = hash_file(
            RESPONSE_PATH
        )

        response = json.loads(raw_response)

        if status != 200:
            raise RuntimeError(
                f"Unexpected HTTP status: {status}"
            )

        validation = validate_response(
            response,
            preparation,
            upload,
        )

        metadata = response[
            "study_guide"
        ]["processing_metadata"]

        operations = sum(
            metadata[key]
            for key in (
                "summarisation_operations",
                "classification_operations",
                "topic_grouping_operations",
            )
        )

        if operations > maximum_operations:
            raise RuntimeError(
                "Logical AI operation estimate exceeded."
            )

        manifest["logical_ai_operations"] = operations

        manifest["validation"] = validation
        manifest["checkpoint_accounting"] = (
            validation["checkpoint_accounting"]
        )

        manifest["status"] = "success"

        manifest["completed_at"] = utc_now()

        save_json(
            EXECUTION_MANIFEST,
            manifest,
        )

        print("[PASS] Live HTTP study-guide generation")

        print("[PASS] Initial structural validation")

        print_results(response, manifest)

        print("\nLive execution completed successfully.")

    except BaseException as error:

        manifest["status"] = "failed"

        manifest["completed_at"] = utc_now()

        manifest["error_type"] = type(error).__name__

        manifest["http_elapsed_seconds"] = round(
            time.perf_counter() - started,
            3,
        )

        if isinstance(error, HTTPError):

            manifest["http_status"] = error.code

            manifest["retry_after"] = (
                error.headers.get("Retry-After")
            )

            error_body = error.read()

            try:
                manifest["http_error_response"] = (
                    json.loads(error_body)
                )
            except (ValueError, UnicodeDecodeError):
                manifest["http_error_response"] = None

        save_json(
            EXECUTION_MANIFEST,
            manifest,
        )

        print("\nLive execution did not complete.")

        print("Error type:", type(error).__name__)

        print(
            "HTTP status:",
            manifest.get("http_status"),
        )

        print(
            "Inspect execution_manifest.json "
            "and the server logs."
        )

        print("No automatic retry performed.")

        raise


if __name__ == "__main__":
    main()
