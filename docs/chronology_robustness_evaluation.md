# Chronology Robustness Evaluation

## Executive Summary

- Reported model: `gemini-3.5-flash-lite`
- Evaluation suites: 4
- Successful comparison experiments: 41
- Concept instances: 406
- Pairwise decisions: 1839
- Minimum reported mean retention: 100.00%

## Experimental Configurations

| Configuration | Instructions | Explicit timestamps |
|---|---|---|
| V1 | Original | Visible |
| V2 | Semantic-first | Visible |
| V3 | Semantic-first | Hidden |

All configurations preserve original concept records through deterministic reconstruction.

## Evaluation Results

| Evaluation suite | V1 mean F1 | V3 mean F1 | Difference |
|---|---:|---:|---:|
| Controlled chronology comparison | 69.01% | 89.67% | +20.66 pp |
| Original synthetic regression | 100.00% | 100.00% | +0.00 pp |
| Real lecture regression | 100.00% | 100.00% | +0.00 pp |
| Held-out academic evaluation | 100.00% | 96.97% | -3.03 pp |

## Controlled Chronology Comparison

| Metric | V1 | V2 | V3 |
|---|---:|---:|---:|
| Mean F1 | 69.01% | 85.19% | 89.67% |
| Micro precision | 60.87% | 86.67% | 94.12% |
| Micro recall | 77.78% | 86.67% | 88.89% |
| Micro F1 | 68.29% | 86.67% | 91.43% |
| Pooled Rand index | 81.48% | 93.16% | 95.73% |
| Minimum F1 | 12.50% | 66.67% | 66.67% |
| Exact partition rate | 33.33% | 55.56% | 66.67% |

### Observed Improvements

- V1 to V2: +16.18 pp.
- V2 to V3: +4.48 pp.
- V1 to V3: +20.66 pp.
- False-positive reduction: 88.89%.
- False-negative reduction: 50.00%.

These results are descriptive comparisons on the evaluated development variants.

## Regression and Held-Out Results

### Original synthetic regression

Acceptance: **PASS**

Checks passed: 3/3

| Subject | V1 F1 | V3 F1 | Difference |
|---|---:|---:|---:|
| Machine Learning | 100.00% | 100.00% | +0.00 pp |
| Operating Systems | 100.00% | 100.00% | +0.00 pp |
| Psychology | 100.00% | 100.00% | +0.00 pp |

### Real lecture regression

Acceptance: **PASS**

Checks passed: 4/4

### Held-out academic evaluation

Acceptance: **PASS**

Checks passed: 9/9

| Subject | V1 F1 | V3 F1 | Difference |
|---|---:|---:|---:|
| Computational Biology | 100.00% | 100.00% | +0.00 pp |
| Economics | 100.00% | 100.00% | +0.00 pp |
| Cognitive Neuroscience | 100.00% | 90.91% | -9.09 pp |

**Cognitive Neuroscience disagreement:** over_segmentation

- false_negative_pairs: היפוקמפוס / הגברה ארוכת טווח LTP
- false_negative_pairs: היפוקמפוס / גיבוש זיכרון
- false_negative_pairs: היפוקמפוס / פלסטיות סינפטית

## Experimental Accounting

| Suite | Experiments | Concept instances | Pairs |
|---|---:|---:|---:|
| Controlled chronology comparison | 27 | 252 | 1053 |
| Original synthetic regression | 6 | 56 | 234 |
| Real lecture regression | 2 | 26 | 156 |
| Held-out academic evaluation | 6 | 72 | 396 |
| **Total** | **41** | **406** | **1839** |

## Engineering Decision

- chronology_improvement: **PASS**
- semantic_candidate_improvement: **PASS**
- reported_mean_concept_retention: **PASS**
- synthetic_regression: **PASS**
- real_lecture_regression: **PASS**
- held_out_acceptance: **PASS**

Leading candidate: `v3_timestamp_hidden`

The candidate remains experimental. Production integration is pending further robustness evaluation.

## Limitations

- Chronology variants reuse original concepts.
- Timestamp permutation changes chronological order and concept ID assignment together.
- V3 hides explicit timestamps but retains chronological input order and sequential IDs.
- Observed improvements do not establish a universal causal effect.
- Synthetic reference partitions are manually authored and not independently reviewed.
- The real lecture reference is a keyword baseline rather than expert ground truth.
- The real lecture evaluation uses previously extracted concepts, not raw transcripts.
- Held-out evaluation contains only three synthetic academic datasets.
- Alternative academically valid groupings may be penalised by the reference metrics.
- Section title quality is not evaluated.
- Pairwise decisions and repeated concept instances are not independent observations.
- The experiment count excludes earlier exploratory and reproducibility experiments.
- Successful logical experiments are not equivalent to individual API attempts.
- API attempt accounting is incomplete across the four source reports.
- No production deployment decision has been made.

## Source Report Fingerprints

### Controlled chronology comparison

- Source: `data/evaluation_results/prompt_comparison/consolidated_prompt_comparison.json`
- SHA-256: `469e405b0d90d5dc016d4b27c49156d5cf2e6f25b7fa3e10991a9404c2a4156a`

### Original synthetic regression

- Source: `data/evaluation_results/prompt_comparison/original_benchmark_regression_report.json`
- SHA-256: `159f5d4bb6b7a6e3b11964562fef4e61aba4753589ca75d5ee9702a486553f3e`

### Real lecture regression

- Source: `data/evaluation_results/prompt_comparison/real_lecture_regression_report.json`
- SHA-256: `4a7ab3b30315d4c3fe315a9270188b6d856578f6ba1293a0333bf9bb992ee5e1`

### Held-out academic evaluation

- Source: `data/evaluation_results/prompt_comparison/held_out_evaluation_report.json`
- SHA-256: `0fb1ca715b99109c8ba94dc43ac8cb048aa4cff6efe178489099e3f3868d0288`
