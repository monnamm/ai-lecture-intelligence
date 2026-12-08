# ADR 0001 — Production Topic Grouping Configuration

**Date:** 2026-12-01  
**Status:** Proposed — pending integration validation  
**Project:** AI Lecture Intelligence  
**Component:** Lecture topic discovery  
**Evaluated model:** gemini-3.5-flash-lite

## 1. Context

The original AI topic grouping configuration demonstrated sensitivity to chronological ordering, semantic overlap and topic granularity.

Three configurations were investigated:

- V1: Baseline topic grouping.
- V2: Semantic-first topic grouping.
- V3: Semantic-first topic grouping with explicit timestamps hidden from the model.

The objective was to improve semantic topic organisation whilst preserving all original concept records and source timestamps.

## 2. Supporting evidence

The consolidated robustness evaluation includes:

- Six evaluation suites.
- 119 selected successful experiments.
- 1,146 evaluated concept instances.
- 4,989 evaluated concept pairs.
- 1,620 ambiguity reference-pair comparisons, reported separately.
- 100% reported mean concept retention.
- Five out of five consolidated engineering checks passed.

These experiments include repeated runs and reused concepts and must not be interpreted as independent observations.

### Comparative results

| Evaluation | V1 | V3 | Difference |
|---|---:|---:|---:|
| Chronology robustness | 69.01% | 89.67% | +20.66 pp |
| Original synthetic regression | 100.00% | 100.00% | 0.00 pp |
| Real lecture regression | 100.00% | 100.00% | 0.00 pp |
| Held-out evaluation | 100.00% | 96.97% | -3.03 pp |
| Explanation noise robustness | 97.70% | 99.09% | +1.39 pp |
| Semantic ambiguity — strict | 81.85% | 91.67% | +9.81 pp |
| Semantic ambiguity — best reference | 82.96% | 100.00% | +17.04 pp |

All performance values represent mean pairwise F1 under the corresponding evaluation protocol.

No universal pooled F1 score is calculated.

## 3. Proposed decision

Adopt `v3_timestamp_hidden` as the default production topic grouping configuration, subject to successful integration validation.

Retain `v1_baseline` as a configurable rollback and fallback option.

Retain `v2_semantic_first` for experimental comparisons.

The existing frozen evaluation implementations must remain unchanged.

Production integration should use a separate orchestration layer that delegates to the evaluated implementation.

## 4. Rationale

V3 provides the strongest overall engineering evidence across the evaluated robustness settings.

Its principal advantages include:

- Reduced sensitivity to chronological perturbation.
- Improved semantic topic boundary resolution.
- Improved mean explanation-noise robustness.
- Improved agreement with predefined ambiguity references.
- Improved reproducibility within the ambiguity evaluation.
- Preservation of all evaluated concept records.

V3 achieved exact matches against at least one frozen ambiguity reference in all nine ambiguity experiments.

## 5. Alternatives considered

### Retain V1 as the default

Advantages:

- Existing baseline implementation.
- Perfect mean F1 on the held-out benchmark.
- Lower observed latency in the ambiguity evaluation.

Disadvantages:

- Greater sensitivity to chronology perturbation.
- Recurring excessive merging under semantic overlap.
- Lower ambiguity-reference agreement.

### Adopt V2 as the default

Advantages:

- Semantic-first instructions.
- Improved chronology robustness relative to V1.

Disadvantages:

- Lower chronology benchmark performance than V3.
- Less extensive regression and robustness evaluation.

## 6. Negative findings and trade-offs

V3 does not outperform V1 in every evaluation setting.

Observed regressions include:

- Held-out mean F1: -3.03 percentage points.
- Light explanation noise: -1.01 percentage points.
- Psychology noise benchmark: -1.82 percentage points.
- Noise exact partitions: 27/30 compared with V1's 28/30.

Observed ambiguity evaluation mean latency increased from 1.960 seconds to 2.821 seconds.

Latency differences are descriptive and cannot be attributed exclusively to prompt design.

## 7. Production requirements

The production grouping layer must:

1. Preserve every original concept record.
2. Preserve original timestamps and explanations.
3. Reject missing, unknown or duplicate concept identifiers.
4. Validate the model response before reconstruction.
5. Support explicit configuration selection.
6. Record the requested and effective configuration.
7. Apply bounded and observable fallback behaviour.
8. Avoid silently returning invalid grouping results.
9. Preserve frozen evaluation source files.
10. Support rollback without modifying historical evaluation results.

## 8. Fallback policy

V1 should remain available as an explicit rollback configuration.

Automatic fallback may be introduced for clearly defined recoverable failures, subject to bounded request limits.

Invalid grouping results must never bypass structural validation.

Service outages should not trigger uncontrolled repeated requests across configurations.

Fallback events must be recorded in production metadata.

The final fallback


## 9. Validation requirements

Before activating V3 as the production default:

- Offline production orchestration tests must pass.
- Configuration selection must be validated.
- Concept integrity must be verified.
- Empty input behaviour must be tested.
- Invalid model response handling must be tested.
- Fallback and rollback behaviour must be tested.
- A real lecture integration smoke test must pass.
- Frozen source fingerprints must remain unchanged.

## 10. Research limitations

The evaluated datasets are limited in size and academic coverage.

The real lecture reference is keyword-based rather than independently annotated.

The synthetic noise model does not reproduce all real automatic speech recognition errors.

Ambiguity references were provisionally reviewed but were not independently validated by academic experts.

Timestamp-hidden prompts retain sequential concept identifiers and input ordering.

The evaluation measures grouping of extracted concepts rather than complete end-to-end lecture summarisation accuracy.

Consequently, this decision represents a provisional engineering choice for the current application and evaluated model.

## 11. Evidence and provenance

Primary supporting report:

[Consolidated robustness evaluation](../consolidated_robustness_evaluation.md)

Additional supporting reports:

- [Chronology robustness evaluation](../chronology_robustness_evaluation.md)
- [Noise robustness evaluation](../noise_robustness_evaluation.md)
- [Semantic ambiguity evaluation](../ambiguity_robustness_evaluation.md)

Consolidated JSON report SHA-256:

`beb651ad366d5f8329c9c009ce4e6a1c2ed56626d306d5a808fb1aee5004aea7`

## 12. Decision lifecycle

The status remains Proposed until the production integration requirements have been satisfied.

Following successful integration validation, this record may be updated to Accepted.

Future model or prompt changes should be evaluated before replacing the selected configuration.