python -m evaluation.generate_ambiguity_visualisations# Semantic Ambiguity Robustness Evaluation

## Experimental design

- Model: `gemini-3.5-flash-lite`
- Three synthetic academic benchmarks.
- Two frozen reference partitions per benchmark.
- Two prompt configurations.
- Three repetitions per configuration and subject.
- Successful experiments: 18.
- Concept instances: 180.
- Pairwise decisions: 810.
- Reference pair comparisons: 1620.

## Overall performance

| Metric | V1 baseline | V3 candidate |
|---|---:|---:|
| Mean strict F1 | 81.85% | 91.67% |
| Mean best-reference F1 | 82.96% | 100.00% |
| Minimum best-reference F1 | 66.67% | 100.00% |
| Exact match rate | 44.44% | 100.00% |
| Concept retention | 100.00% | 100.00% |
| Primary exact matches | 4 | 6 |
| Alternative exact matches | 0 | 3 |
| No exact match | 5 | 0 |
| Mean ambiguity adjustment | 1.11 pp | 8.33 pp |
| Mean latency | 1.960 s | 2.821 s |

Mean best-reference F1 difference: **+17.04 pp**.

## Subject-level results

| Subject | V1 best F1 | V3 best F1 | Difference |
|---|---:|---:|---:|
| Artificial Intelligence | 71.11% | 100.00% | +28.89 pp |
| Cognitive Psychology | 100.00% | 100.00% | +0.00 pp |
| Computational Biology | 77.78% | 100.00% | +22.22 pp |

## Pairwise error analysis

| Configuration | Reference | FP | FN | Micro F1 |
|---|---|---:|---:|---:|
| v1_baseline | Primary | 49 | 5 | 79.23% |
| v1_baseline | Best | 48 | 4 | 80.00% |
| v3_timestamp_hidden | Primary | 9 | 9 | 91.67% |
| v3_timestamp_hidden | Best | 0 | 0 | 100.00% |

## Inter-run consistency

| Configuration | Mean inter-run F1 | Identical partitions |
|---|---:|---:|
| v1_baseline | 81.48% | 5/9 |
| v3_timestamp_hidden | 100.00% | 9/9 |

## Nonexact predictions

### artificial_intelligence__v1_baseline__run_01

- Strict F1: 70.00%
- Best F1: 80.00%
- Best reference: R002
- False-positive pairs: 0
- False-negative pairs: 4

### artificial_intelligence__v1_baseline__run_02

- Strict F1: 66.67%
- Best F1: 66.67%
- Best reference: R001
- False-positive pairs: 12
- False-negative pairs: 0

### artificial_intelligence__v1_baseline__run_03

- Strict F1: 66.67%
- Best F1: 66.67%
- Best reference: R001
- False-positive pairs: 12
- False-negative pairs: 0

### computational_biology__v1_baseline__run_02

- Strict F1: 66.67%
- Best F1: 66.67%
- Best reference: R001
- False-positive pairs: 12
- False-negative pairs: 0

### computational_biology__v1_baseline__run_03

- Strict F1: 66.67%
- Best F1: 66.67%
- Best reference: R001
- False-positive pairs: 12
- False-negative pairs: 0

## Predefined acceptance criteria

| Criterion | Observed | Required | Status |
|---|---:|---:|---|
| Successful experiments | 18 | 18 | PASS |
| Minimum concept retention | 1.0 | 1.0 | PASS |
| Missing concepts | 0 | 0 | PASS |
| Unknown concepts | 0 | 0 | PASS |
| Duplicate concepts | 0 | 0 | PASS |
| Modified concept records | 0 | 0 | PASS |
| Candidate mean best-reference F1 | 1.0 | 0.9 | PASS |
| Candidate degradation in percentage points | 0.0 | 5.0 | PASS |
| Frozen fingerprint integrity | True | True | PASS |
| Reference isolation preflight | True | True | PASS |

<!-- AMBIGUITY_FIGURES_START -->

## Evaluation visualisations

### Strict versus best-reference F1

![Strict versus best-reference F1](figures/ambiguity_robustness/strict_vs_best_f1.png)

### Reference match distribution

![Reference match distribution](figures/ambiguity_robustness/reference_match_distribution.png)

### Subject-level performance

![Subject-level performance](figures/ambiguity_robustness/ambiguity_subject_performance.png)

### Pairwise error distribution

![Pairwise error distribution](figures/ambiguity_robustness/ambiguity_pairwise_errors.png)

All figures were generated offline from the verified ambiguity robustness report.

<!-- AMBIGUITY_FIGURES_END -->

## Limitations

- Synthetic academic benchmarks.
- No independent expert annotation.
- All datasets use the same structural ambiguity pattern.
- Alternative references may not cover every defensible partition.
- Some individual concepts appeared in earlier development benchmarks.
- Repeated model runs are not independent academic samples.
- Best-reference F1 may favour datasets with more alternatives.
- Prompt fingerprints do not freeze the remote model implementation.
- Acceptance thresholds are engineering criteria rather than statistical significance tests.
- Best-reference metrics select the highest-scoring frozen reference separately for each prediction.
- A nonexact prediction is not necessarily academically invalid.
- Logical attempt counts do not capture internal API retries.
- Latency includes internal service retry delays where applicable.

## Reproducibility

Frozen manifest SHA-256:

`a28abdb1431a0e61c05fbd32aaf6084a5e7cf5b0eca35ff8e572e69466ebc8e3`

The evaluation was generated offline from validated, previously saved predictions.

Independent expert review was not performed.

No production configuration was selected automatically by this evaluation.
