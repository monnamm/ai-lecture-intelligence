# Knowledge-Preserving Concept Merging

## Executive Summary

The original concept merger used alias-based concept
identification and temporal proximity to remove duplicates.

Real lecture validation revealed that this approach could
incorrectly remove distinct academic knowledge associated
with the same underlying concept.

A conservative replacement, V2.1, was developed, evaluated
and integrated into the production lecture pipeline.

## 1. Root Cause

Two independent failure mechanisms were identified:

1. Alias collisions between related but academically
   distinct concepts.
2. Transitive suppression caused by previously discarded
   occurrences participating in later duplicate decisions.

The original implementation remains available for
historical reproducibility.

## 2. Conservative Merger Design

V2.1 prioritises information preservation.

Duplicate removal requires matching normalised concept
names and explanations within the configured temporal
window.

Mathematical distinctions are preserved, and previously
discarded occurrences cannot suppress later records.

The implementation is deterministic and requires no
additional language-model requests.

## 3. Labelled Benchmark

The benchmark contains 48 synthetic cases across:

- Computability
- Machine learning
- Operating systems
- Psychology
- Economics
- Computational biology

The dataset contains 18 duplicate cases and 30 cases
requiring preservation.

Both algorithms were evaluated against identical inputs,
producing 96 algorithm-case evaluations.

### Comparative Results

| Metric | V1 | V2.1 |
|---|---:|---:|
| True positives | 14 | 12 |
| False positives | 15 | 0 |
| False negatives | 4 | 6 |
| True negatives | 15 | 30 |
| Precision | 48.28% | 100.00% |
| Recall | 77.78% | 66.67% |
| F1 | 59.57% | 80.00% |
| Accuracy | 60.42% | 87.50% |
| Knowledge preservation | 50.00% | 100.00% |
| False removal rate | 50.00% | 0.00% |

Knowledge preservation is defined as the proportion
of labelled preservation cases correctly retained.

V2.1 prevented all 15 incorrect removals observed
under V1, at the cost of retaining additional
semantic paraphrases.

All five benchmark acceptance checks passed.

## 4. Real Lecture Regression

The original concept extraction from live Attempt 004
was replayed without additional AI requests.

Source characteristics:

- 30-minute university tutorial
- 229 transcript segments
- 6 lecture chunks
- 15 extracted concept records

| Metric | V1 | V2.1 |
|---|---:|---:|
| Extracted records | 15 | 15 |
| Retained records | 12 | 15 |
| Removed records | 3 | 0 |
| Projected logical AI operations | 19 | 22 |

Two academically distinct records incorrectly removed
by V1 were restored:

- Recursive definition of the extended transition function
- Concatenation theorem for the extended transition function

A repeated explanation of the extended transition
function was also retained.

No previously retained records were lost.

All nine real lecture regression acceptance checks passed.

The replay isolates merger behaviour from variability
in language-model extraction.

## 5. Production Integration

The production pipeline now imports the conservative
merger from lecture_merger_experimental.py.

The original lecture_merger.py implementation remains
unchanged.

Checkpoint implementation fingerprints include the
conservative merger, preventing incompatible historical
checkpoints from being silently reused.

The topic-grouping algorithms remain unchanged.

## 6. Regression Validation

- 22 dedicated merger and mathematical identity tests
- 7 dedicated production merger integration tests
- 213 combined regression tests passed
- 6 checkpoint identity isolation checks passed
- 14 historical evidence fingerprints verified
- 5 labelled benchmark acceptance checks passed
- 9 real lecture regression acceptance checks passed

Production integration tests used mocked AI operations.

## 7. Operational Impact

The conservative merger itself requires no AI requests.

Retaining additional records can increase downstream
classification operations.

For the frozen real lecture extraction, the projected
logical operation count increased from 19 to 22,
remaining within the original budget of 25.

Logical operation counts are not equivalent to actual
provider request counts.

## 8. Limitations

- The benchmark is synthetic and was not independently
  annotated by academic experts.
- The real lecture was used to identify the original
  defect and is not an independent held-out evaluation.
- Semantic paraphrases are not reliably deduplicated.
- Record preservation does not establish academic
  correctness of extracted explanations.
- Additional retained records may increase processing
  latency and AI usage.
- The integrated V2.1 pipeline has passed offline
  validation but has not yet completed a new live
  end-to-end execution.

## 9. Reproducibility

From the backend directory:

    python -m evaluation.evaluate_concept_mergers

    python -m evaluation.evaluate_real_lecture_merger

    python -m unittest \
      evaluation.test_conservative_merger \
      evaluation.test_merger_mathematical_identity \
      evaluation.test_merger_production_integration -v

The real lecture replay requires the private historical
Attempt 004 response, which is not distributed publicly.

### Evidence Fingerprints

Labelled benchmark:

    d65b6801c3254ba76ae7f9873a1dd350797098da18e85fcfe325c1cc0d576fbd

Comparative report:

    3c727600746a295999c5849108b6155bc9b5760d79bd6ad2bc870b9c25ac53c4

Real lecture regression report:

    2ab39c4a95ba37739d54251862ca074f1186674eabe24626fb913bf6753ec1df

## 10. Conclusion

V2.1 is the selected production merger based on
knowledge preservation, deterministic behaviour,
regression compatibility and operational feasibility.

Offline production acceptance is complete.
Live end-to-end validation remains pending.
