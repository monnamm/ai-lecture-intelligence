# Backend Final Evaluation

## Release milestone

- Pipeline version: 1.1.0
- Concept merger: 2.1.0-experimental
- Merger method: conservative
- Topic grouping: v3_timestamp_hidden
- Model: gemini-3.5-flash-lite
- Status: Accepted for frontend MVP integration
- Evaluation date: 2026-12-01

## Automated regression testing

227 automated regression tests passed.

The regression suite covers pipeline orchestration,
API validation, retry resilience, request pacing,
checkpoint recovery, concept merging, mathematical
identity preservation, versioning and live-runner isolation.

## Controlled concept-merging evaluation

The synthetic benchmark contains 48 labelled cases
across six academic domains.

| Metric | Original merger | Conservative merger |
|---|---:|---:|
| Precision | 48.28% | 100% |
| Recall | 77.78% | 66.67% |
| F1 | 59.57% | 80.00% |
| Accuracy | 60.42% | 87.50% |
| Knowledge preservation | 50% | 100% |
| Incorrect removals | 15 | 0 |

The conservative merger prioritises preserving distinct
academic information over removing semantic paraphrases.

The benchmark is synthetic and was developed alongside
the implementation. It is not an independent held-out
assessment.

## Controlled real-lecture replay

Using the same 15 previously extracted concepts:

- Original merger retained 12 concepts.
- Conservative merger retained all 15 concepts.
- Two incorrectly removed academic concepts were restored.
- No additional AI requests were required.

## Live end-to-end validation

Both executions processed the same 30-minute Hebrew
lecture transcript containing 229 segments and six chunks.

| Metric | Attempt 004 | Attempt 005 |
|---|---:|---:|
| Pipeline version | 1.0.0 | 1.1.0 |
| Extracted concepts | 15 | 14 |
| Retained concepts | 12 | 14 |
| Removed concepts | 3 | 0 |
| Post-extraction retention | 80% | 100% |
| Topic grouping retention | 100% | 100% |
| Topic sections | 3 | 3 |
| Logical AI operations | 19 | 21 |
| HTTP elapsed seconds | 109.376 | 121.284 |
| HTTP status | 200 | 200 |

Attempt 005 completed without classification retries
or automatic fallback. All 21 logical operations were
executed and checkpointed successfully.

Actual provider network requests were not instrumented.

The live executions generated different initial summaries.
Consequently, differences between them cannot be attributed
exclusively to the merger.

## Preliminary academic quality assessment

The 14 retained concepts from Attempt 005 received
the following qualitative assessments:

- Correct: 6
- Mostly correct: 3
- Incomplete but fundamentally sound: 5
- Fundamentally incorrect: 0

All 14 concept timestamps were judged semantically relevant.

The recursive definition of the extended transition
function and its concatenation theorem were preserved
as independent academic concepts.

The language definition that was previously vague
was expressed more precisely.

The three generated topic sections were academically
coherent, with no obvious misplaced concepts.

This assessment is an AI-assisted qualitative review
of one lecture, not an independent expert evaluation.

## Robustness evaluation

The consolidated topic-grouping evaluation contains
119 selected experiments, 1,146 concept instances
and 4,989 concept pairs.

The timestamp-hidden configuration was selected based
on chronology robustness, transcription-noise robustness,
semantic ambiguity evaluation and regression checks.

These experiments evaluate topic grouping, not complete
end-to-end academic accuracy.

## Known limitations

1. Formal mathematical notation is not consistently generated.
2. Some definitions and proofs lack essential details.
3. Transcription errors can propagate into summaries.
4. Hebrew language quality requires further improvement.
5. Classification reasoning may mix Hebrew and English.
6. Live processing latency is approximately two minutes
   for the evaluated 30-minute lecture.
7. Semantic paraphrases may remain as separate concepts.
8. Exact provider network request counting is unavailable.
9. Authentication, distributed concurrency and deployment
   hardening remain outside the current local MVP scope.
10. Academic accuracy has not been independently validated.

## Privacy and reproducibility

Private lecture transcripts, raw study-guide responses,
credentials, checkpoints and execution logs remain local
and excluded from public version control.

Historical evaluation evidence is preserved separately
from subsequent pipeline versions.

The original merger and experimental grouping
implementations remain available for reproducibility.

## Acceptance decision

Pipeline 1.1.0 is accepted as the backend baseline
for frontend MVP integration.

This decision does not establish universal academic
accuracy, production-scale reliability or deployment readiness.

Further improvements must be versioned and evaluated
without overwriting historical evidence.
