"""
Offline regression evaluation of the production concept merger.

Reuses the frozen concept extraction from live Attempt 004.
No external AI operations are performed.
"""

import json

from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from collections import Counter

import lecture_pipeline

from lecture_merger import merge_chunk_summaries

from lecture_merger_experimental import (
    MERGER_VERSION,
    merge_chunk_summaries_conservative,
)


ROOT = Path(__file__).resolve().parent.parent

LIVE_ROOT = (
    ROOT
    / "data"
    / "evaluation_results"
    / "live_lecture_validation"
)

RESPONSE = LIVE_ROOT / "live_study_guide_response.json"

EXPECTED_RESPONSE_HASH = (
    "5e8f678e0feef900e234473d53f65326351f0fe8eaa3f1f588a050de74effeda"
)

OUTPUT = (
    ROOT
    / "data"
    / "evaluation_results"
    / "concept_merging"
    / "real_lecture_regression_v1.json"
)

CRITICAL_RECORDS = {
    (
        "הגדרה רקורסיבית של דלתא סטאר",
        "00:05:33",
    ),
    (
        "טענת השרשור עבור דלתא סטאר",
        "00:07:06",
    ),
}


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def record_identity(record):
    return (
        record["concept"],
        record["explanation"],
        record["timestamp"],
        record["source_chunk"],
    )


def academic_identity(record):
    return (
        record["concept"],
        record["timestamp"],
    )


def extract_records(chunks):
    return [
        {
            **concept,
            "source_chunk": chunk["chunk_id"],
        }
        for chunk in chunks
        for concept in chunk["key_concepts"]
    ]


def validate_retained_records(result, source_records):
    retained = result["key_concepts"]

    assert result["concept_count"] == len(retained)

    available = Counter(
        record_identity(item)
        for item in source_records
    )

    observed = Counter(
        record_identity(item)
        for item in retained
    )

    assert not (observed - available), (
        "Modified or unexpected retained records"
    )

    timestamps = [
        item["timestamp"]
        for item in retained
    ]

    assert timestamps == sorted(timestamps)

    return observed


def main():
    assert fingerprint(RESPONSE) == EXPECTED_RESPONSE_HASH

    assert MERGER_VERSION == "2.1.0-experimental"

    assert (
        lecture_pipeline.merge_chunk_summaries
        is merge_chunk_summaries_conservative
    )

    response = json.loads(
        RESPONSE.read_text(encoding="utf-8")
    )

    guide = response["study_guide"]

    chunks = deepcopy(guide["chunk_summaries"])
    original_chunks = deepcopy(chunks)

    assert len(chunks) == 6
    assert guide["transcript"]["segment_count"] == 229

    source_records = extract_records(chunks)

    assert len(source_records) == 15

    window = guide["processing_metadata"][
        "merge_window_seconds"
    ]

    assert window == 300

    baseline = merge_chunk_summaries(
        chunks,
        merge_window_seconds=window,
    )

    candidate = lecture_pipeline.merge_chunk_summaries(
        chunks,
        merge_window_seconds=window,
    )

    assert chunks == original_chunks

    baseline_records = validate_retained_records(
        baseline,
        source_records,
    )

    candidate_records = validate_retained_records(
        candidate,
        source_records,
    )

    historical_records = Counter(
        record_identity(concept)
        for section in guide["sections"]
        for concept in section["concepts"]
    )

    assert baseline_records == historical_records, (
        "Historical merger output not reproduced"
    )

    lost = baseline_records - candidate_records
    restored = candidate_records - baseline_records

    restored_records = [
        {
            "concept": identity[0],
            "timestamp": identity[2],
            "source_chunk": identity[3],
        }
        for identity in sorted(
            restored.elements(),
            key=lambda item: item[2],
        )
    ]

    candidate_academic_ids = {
        academic_identity(item)
        for item in candidate["key_concepts"]
    }

    baseline_academic_ids = {
        academic_identity(item)
        for item in baseline["key_concepts"]
    }

    critical_restored = (
        CRITICAL_RECORDS
        & candidate_academic_ids
        - baseline_academic_ids
    )

    baseline_count = baseline["concept_count"]
    candidate_count = candidate["concept_count"]

    baseline_operations = (
        len(chunks) + baseline_count + 1
    )

    candidate_operations = (
        len(chunks) + candidate_count + 1
    )

    maximum_operations = 25

    acceptance = {
        "historical_baseline_reproduced": (
            baseline_records == historical_records
        ),
        "all_previous_records_preserved": not lost,
        "critical_academic_records_restored": (
            critical_restored == CRITICAL_RECORDS
        ),
        "all_extracted_records_preserved": (
            candidate_count == len(source_records)
        ),
        "source_provenance_preserved": True,
        "input_unchanged": chunks == original_chunks,
        "production_merger_verified": (
            lecture_pipeline.merge_chunk_summaries
            is merge_chunk_summaries_conservative
        ),
        "logical_operation_budget_respected": (
            candidate_operations <= maximum_operations
        ),
        "historical_response_integrity": (
            fingerprint(RESPONSE)
            == EXPECTED_RESPONSE_HASH
        ),
    }

    report = {
        "evaluation_version": "1.0.0",
        "evaluation_type": "offline_real_lecture_replay",
        "source_attempt": 4,
        "source_response_sha256": EXPECTED_RESPONSE_HASH,
        "candidate_version": MERGER_VERSION,
        "implementation_sha256": {
            name: fingerprint(ROOT / name)
            for name in (
                "lecture_merger.py",
                "lecture_merger_experimental.py",
                "lecture_pipeline.py",
                "evaluation/evaluate_real_lecture_merger.py",
            )
        },
        "segment_count": 229,
        "chunk_count": len(chunks),
        "merge_window_seconds": window,
        "extracted_concepts": len(source_records),
        "baseline_retained": baseline_count,
        "candidate_retained": candidate_count,
        "baseline_removed": len(source_records) - baseline_count,
        "candidate_removed": len(source_records) - candidate_count,
        "restored_records": restored_records,
        "previously_retained_records_lost": sum(lost.values()),
        "critical_records_restored": len(critical_restored),
        "critical_records_expected": len(CRITICAL_RECORDS),
        "baseline_logical_operations": baseline_operations,
        "projected_candidate_logical_operations": candidate_operations,
        "maximum_logical_operations": maximum_operations,
        "acceptance_checks": acceptance,
        "all_acceptance_checks_passed": all(
            acceptance.values()
        ),
        "external_ai_requests": 0,
        "live_pipeline_executed": False,
    }

    print("=" * 65)
    print("REAL LECTURE PRODUCTION MERGER REGRESSION")
    print("=" * 65)

    print("Source attempt: 004")
    print("Transcript segments: 229")
    print("Lecture chunks:", len(chunks))
    print("Extracted concepts:", len(source_records))
    print("V1 retained:", baseline_count)
    print("V2.1 retained:", candidate_count)

    print("\nRESTORED RECORDS")

    for record in restored_records:
        print(
            f"[RESTORED] {record['timestamp']} | "
            f"{record['concept']}"
        )

    print(
        "\nCritical academic records restored:",
        f"{len(critical_restored)}/{len(CRITICAL_RECORDS)}",
    )

    print(
        "Previously retained records lost:",
        sum(lost.values()),
    )

    print("\nLOGICAL OPERATION ACCOUNTING")

    print("Historical operations:", baseline_operations)
    print("Projected V2.1 operations:", candidate_operations)
    print("Maximum operations:", maximum_operations)

    print("\nACCEPTANCE CHECKS")

    for name, passed in acceptance.items():
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}")

    content = (
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"
    ).encode("utf-8")

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT.exists():
        assert OUTPUT.read_bytes() == content, (
            "Existing regression report differs. "
            "Do not overwrite historical evidence."
        )
    else:
        with OUTPUT.open("xb") as file:
            file.write(content)

    print("\nReport:", OUTPUT)
    print("Report SHA-256:", fingerprint(OUTPUT))
    print("Historical response fingerprint: VERIFIED")
    print("Gemini API requests: 0")

    if not all(acceptance.values()):
        raise SystemExit("REGRESSION VALIDATION FAILED")

    print("\nALL REAL LECTURE ACCEPTANCE CHECKS PASSED")


if __name__ == "__main__":
    main()
