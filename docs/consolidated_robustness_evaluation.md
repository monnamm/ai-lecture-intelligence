# Consolidated Topic Grouping Robustness Evaluation

## Executive summary

This report consolidates chronology, regression, explanation noise and semantic ambiguity evaluations of AI-assisted lecture topic grouping.

Model: `gemini-3.5-flash-lite`

Leading candidate: `v3_timestamp_hidden`

Production configuration selected: **No**.

## Experimental coverage

| Metric | Total |
|---|---:|
| Evaluation suites | 6 |
| Successful experiments | 119 |
| Concept instances | 1,146 |
| Evaluated concept pairs | 4,989 |
| Ambiguity reference-pair comparisons | 1,620 |

Reference-pair comparisons are reported separately and are not added to the evaluated-pair total.

| Suite | Experiments | Concepts | Pairs |
|---|---:|---:|---:|
| Controlled chronology comparison | 27 | 252 | 1053 |
| Original synthetic regression | 6 | 56 | 234 |
| Real lecture regression | 2 | 26 | 156 |
| Held-out academic evaluation | 6 | 72 | 396 |
| Explanation noise robustness | 60 | 560 | 2340 |
| Semantic ambiguity robustness | 18 | 180 | 810 |

## Configuration coverage

| Configuration | Experiments | Concepts | Pairs |
|---|---:|---:|---:|
| `v1_baseline` | 55 | 531 | 2319 |
| `v2_semantic_first` | 9 | 84 | 351 |
| `v3_timestamp_hidden` | 55 | 531 | 2319 |

## Comparative performance

| Evaluation | V1 mean F1 | V3 mean F1 | Difference |
|---|---:|---:|---:|
| Controlled chronology comparison | 69.01% | 89.67% | +20.66 pp |
| Original synthetic regression | 100.00% | 100.00% | +0.00 pp |
| Real lecture regression | 100.00% | 100.00% | +0.00 pp |
| Held-out academic evaluation | 100.00% | 96.97% | -3.03 pp |
| Explanation noise robustness | 97.70% | 99.09% | +1.39 pp |
| Semantic ambiguity — strict | 81.85% | 91.67% | +9.81 pp |
| Semantic ambiguity — best reference | 82.96% | 100.00% | +17.04 pp |

The two ambiguity scoring rows describe the same experiments. No pooled overall F1 is calculated.

## Chronology robustness

- Semantic-first prompting improvement: +16.18 pp.
- Additional timestamp removal improvement: +4.48 pp.
- Total candidate improvement: +20.66 pp.
- False-positive reduction: 88.89%.
- False-negative reduction: 50.00%.

These are descriptive contrasts between tested configurations, not isolated causal estimates.

## Explanation noise robustness

| Noise level | V1 mean F1 | V3 mean F1 | Difference |
|---|---:|---:|---:|
| Clean | 100.00% | 100.00% | +0.00 pp |
| Light | 100.00% | 98.99% | -1.01 pp |
| Moderate | 93.33% | 98.99% | +5.66 pp |
| Heavy | 98.99% | 98.99% | +0.00 pp |

## Semantic ambiguity robustness

| Metric | V1 | V3 |
|---|---:|---:|
| Primary exact matches | 4 | 6 |
| Alternative exact matches | 0 | 3 |
| No exact match | 5 | 0 |
| Mean best-reference F1 | 82.96% | 100.00% |
| Mean inter-run F1 | 81.48% | 100.00% |

An exact alternative-reference match is accepted only when it matches a reference defined before live evaluation.

## Negative findings and trade-offs

- Held-out mean F1 difference: -3.03 pp.
- Noise regression (light): -1.01 pp.
- Noise subject regression (Psychology): -1.82 pp.
- Noise exact partitions: V1=28, V3=27.
- Ambiguity mean latency: V1=1.960s, V3=2.821s.
- Relative ambiguity latency change: +43.92%.

## Consolidated engineering checks

| Check | Status |
|---|---|
| Chronology engineering checks | PASS |
| Noise acceptance | PASS |
| Semantic ambiguity acceptance | PASS |
| Reported mean concept retention | PASS |
| Source production decisions remain unselected | PASS |

## Source provenance

### Chronology

- Path: `data/evaluation_results/prompt_comparison/chronology_robustness_report.json`
- SHA-256: `87bd9f023e418cd1eb4b97f8f581c1b09cb9ec9f8f81b266f494d9e6f42f8e2b`

### Noise

- Path: `data/evaluation_results/noise_robustness/noise_robustness_report.json`
- SHA-256: `23cc03ff8c5d8c104e0040716d28e71a7185be59b489aee63ee2f89845b9ac09`

### Ambiguity

- Path: `data/evaluation_results/ambiguity_robustness/ambiguity_robustness_report.json`
- SHA-256: `97fa4045819bd21728aa3c5ce995d27e1df4095fd5a75fc4306b434c0cfbcdbb`

<!-- CONSOLIDATED_FIGURES_START -->

## Consolidated visualisations

### Overall robustness performance

![Overall robustness performance](figures/consolidated_robustness/overall_robustness_performance.png)

### Improvements and regressions

![Robustness improvements and regressions](figures/consolidated_robustness/robustness_improvements_regressions.png)

### Experimental coverage

![Experimental coverage](figures/consolidated_robustness/experimental_coverage.png)

### Chronology configuration evolution

![Chronology configuration evolution](figures/consolidated_robustness/chronology_configuration_evolution.png)

<!-- CONSOLIDATED_FIGURES_END -->

## Limitations

- The six suites are heterogeneous and do not support a universal pooled F1 score.
- Repeated runs, reused concepts and perturbed datasets are not independent observations.
- The chronology development set informed prompt configuration design.
- The real lecture reference is a keyword-based baseline, not independent academic annotation.
- Synthetic explanation noise does not reproduce the complete distribution of real ASR errors.
- Noise perturbations can change meaning rather than merely introducing surface corruption.
- Ambiguity references received provisional assistant-assisted review, not independent expert validation.
- Best-reference scoring accepts only the frozen alternatives and is not exhaustive academic ground truth.
- Timestamp-hidden prompts retain sequential concept identifiers and input ordering.
- The evaluation measures topic grouping of extracted concepts, not end-to-end lecture summarisation accuracy.
- Latency observations are descriptive and may depend on API and service conditions.
- Selected successful experiments are not the same as total underlying API requests.
- The consolidated report validates source fingerprints and aggregate consistency; it does not rerun every historical prediction.

## Conclusion

V3 remains the leading candidate and is eligible for a separate production selection review. The consolidated evidence supports further integration work, subject to the documented limitations and trade-offs.

**No production configuration has been selected.**
