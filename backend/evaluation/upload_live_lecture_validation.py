
import json

from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import UUID, uuid4

from evaluation.panopto_loader import (
    load_panopto_transcript,
)

from lecture_pipeline import (
    prepare_transcript_segments,
)

from lecture_processing_limits import (
    validate_lecture_processing_limits,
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

EXPECTED_PREPARATION_SHA256 = (
    "35a5c549bf9cb3c8785156aa7dc4a2d22"
    "beadcf46137766b2030643fe5b37e64"
)

BASE_URL = "http://127.0.0.1:8000"

HTTP_TIMEOUT = 30


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def request_json(path, method="GET", data=None, headers=None):

    request = Request(
        url=BASE_URL + path,
        data=data,
        headers=headers or {},
        method=method,
    )

    try:

        with urlopen(
            request,
            timeout=HTTP_TIMEOUT,
        ) as response:

            status = response.status

            result = json.loads(
                response.read().decode("utf-8")
            )

    except HTTPError as error:

        raise RuntimeError(
            f"{method} {path} failed "
            f"with HTTP {error.code}"
        ) from error

    if status != 200:

        raise RuntimeError(
            f"Unexpected HTTP status: {status}"
        )

    return result


def upload_transcript(transcript_path):

    boundary = uuid4().hex

    header = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; '
        'name="file"; '
        f'filename="{transcript_path.name}"\r\n'
        "Content-Type: text/plain\r\n"
        "\r\n"
    ).encode("utf-8")

    footer = (
        f"\r\n--{boundary}--\r\n"
    ).encode("utf-8")

    body = (
        header
        + transcript_path.read_bytes()
        + footer
    )

    return request_json(
        "/transcripts/upload",
        method="POST",
        data=body,
        headers={
            "Content-Type": (
                "multipart/form-data; "
                f"boundary={boundary}"
            ),
        },
    )


def verify_retrieved_transcript(
    record,
    transcript_id,
    transcript_path,
    preparation,
):

    if record["id"] != transcript_id:
        raise RuntimeError(
            "Transcript identifier mismatch."
        )

    if record["language"] != preparation["language"]:
        raise RuntimeError(
            "Transcript language mismatch."
        )

    if record["lecture_title"] != transcript_path.stem:
        raise RuntimeError(
            "Uploaded lecture title mismatch."
        )

    retrieved_bytes = record[
        "original_transcript"
    ].encode("utf-8")

    retrieved_hash = sha256(
        retrieved_bytes
    ).hexdigest()

    if retrieved_hash != preparation[
        "prepared_transcript_sha256"
    ]:
        raise RuntimeError(
            "Retrieved transcript content mismatch."
        )

    expected_segments = prepare_transcript_segments(
        load_panopto_transcript(
            transcript_path
        )
    )

    retrieved_segments = prepare_transcript_segments(
        record["segments"]
    )

    if retrieved_segments != expected_segments:
        raise RuntimeError(
            "Retrieved segment records differ."
        )

    if record["segment_count"] != preparation[
        "segment_count"
    ]:
        raise RuntimeError(
            "Stored segment count mismatch."
        )

    if len(record["segments"]) != preparation[
        "segment_count"
    ]:
        raise RuntimeError(
            "Actual segment count mismatch."
        )

    limits = validate_lecture_processing_limits(
        record
    )

    if limits != preparation["processing_limits"]:
        raise RuntimeError(
            "Processing safeguards metadata mismatch."
        )

    return {
        "transcript_id_valid": True,
        "language_preserved": True,
        "lecture_title_valid": True,
        "transcript_content_preserved": True,
        "segment_records_preserved": True,
        "segment_count_valid": True,
        "processing_limits_verified": True,
        "retrieved_transcript_sha256": (
            retrieved_hash
        ),
    }


def main():

    print("LIVE FASTAPI UPLOAD VALIDATION")
    print("=" * 65)

    if hash_file(PREPARATION_MANIFEST) != (
        EXPECTED_PREPARATION_SHA256
    ):
        raise RuntimeError(
            "Preparation manifest fingerprint mismatch."
        )

    preparation = json.loads(
        PREPARATION_MANIFEST.read_text(
            encoding="utf-8"
        )
    )

    transcript_path = (
        BACKEND_DIR
        / preparation["prepared_transcript_path"]
    )

    if hash_file(transcript_path) != preparation[
        "prepared_transcript_sha256"
    ]:
        raise RuntimeError(
            "Prepared transcript fingerprint mismatch."
        )

    source_path = (
        BACKEND_DIR
        / preparation["source_path"]
    )

    if hash_file(source_path) != preparation[
        "source_sha256"
    ]:
        raise RuntimeError(
            "Original lecture fingerprint mismatch."
        )

    print("[PASS] Preparation manifest fingerprint")
    print("[PASS] Prepared transcript fingerprint")
    print("[PASS] Original lecture fingerprint")

    health = request_json("/health")

    if health.get("status") != "ok":
        raise RuntimeError(
            "FastAPI server is not healthy."
        )

    print("[PASS] Live FastAPI health endpoint")

    existing_manifest = None

    if UPLOAD_MANIFEST.exists():

        existing_manifest = json.loads(
            UPLOAD_MANIFEST.read_text(
                encoding="utf-8"
            )
        )

        transcript_id = existing_manifest[
            "transcript_id"
        ]

        print("[REUSE] Existing uploaded transcript")

    else:

        upload_response = upload_transcript(
            transcript_path
        )

        transcript_id = upload_response[
            "transcript_id"
        ]

        print("[PASS] HTTP transcript upload")

    UUID(transcript_id)

    print("[PASS] Valid transcript UUID")

    record = request_json(
        f"/transcripts/{transcript_id}"
    )

    print("[PASS] HTTP transcript retrieval")

    verification = verify_retrieved_transcript(
        record,
        transcript_id,
        transcript_path,
        preparation,
    )

    for name, value in verification.items():

        if value is True:
            print(f"[PASS] {name}")

    manifest = {
        "experiment_type": (
            "live_fastapi_upload_validation"
        ),
        "status": "success",
        "server_url": BASE_URL,
        "server_version": health["version"],
        "transcript_id": transcript_id,
        "lecture_title": record["lecture_title"],
        "language": record["language"],
        "segment_count": record["segment_count"],
        "preparation_manifest_sha256": (
            EXPECTED_PREPARATION_SHA256
        ),
        "prepared_transcript_sha256": preparation[
            "prepared_transcript_sha256"
        ],
        "expected_model": preparation["model"],
        "expected_configuration": preparation[
            "configuration"
        ],
        "processing_limits": preparation[
            "processing_limits"
        ],
        "verification": verification,
        "study_guide_requested": False,
        "gemini_api_requests": 0,
    }

    if existing_manifest is not None:

        if manifest != existing_manifest:
            raise RuntimeError(
                "Existing upload manifest differs."
            )

        print("[VERIFIED] upload_manifest.json")

    else:

        with UPLOAD_MANIFEST.open(
            "x",
            encoding="utf-8",
        ) as file:

            json.dump(
                manifest,
                file,
                ensure_ascii=False,
                indent=2,
            )

            file.write("\n")

        print("[CREATED] upload_manifest.json")

    print("\nUPLOAD VALIDATION RESULTS")
    print("=" * 65)

    print("HTTP server:", BASE_URL)
    print("Transcript ID:", transcript_id)
    print("Lecture title:", record["lecture_title"])
    print("Language:", record["language"])
    print("Segments:", record["segment_count"])

    print(
        "Chunks:",
        manifest["processing_limits"]["chunk_count"],
    )

    print("Transcript content preserved: YES")
    print("Segment records preserved: YES")
    print("Processing safeguards passed: YES")
    print("Study guide requested: NO")
    print("Gemini API requests: 0")

    print("\nUpload manifest:")
    print(UPLOAD_MANIFEST)

    print("\nUpload manifest SHA-256:")
    print(hash_file(UPLOAD_MANIFEST))

    print("\nLive FastAPI upload validation completed.")


if __name__ == "__main__":
    main()
