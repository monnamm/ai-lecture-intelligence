# Held-Out Topic Grouping Evaluation

## Executive Summary

- Model: `gemini-3.5-flash-lite`
- Academic disciplines: 3
- Unique concepts: 36
- Successful experiments: 6
- Concept instances: 72
- Pairwise decisions: 396
- Frozen acceptance outcome: **PASS**

## Methodology

V1 and V3 were evaluated on three synthetic academic benchmarks not used during prompt development. Dataset files, prompt fingerprints, the model identifier and acceptance thresholds were frozen before live evaluation.

Each configuration was evaluated once per subject. The first successful validated result was retained.

## Aggregate Results

| Metric | V1 baseline | V3 candidate |
|---|---:|---:|
| Mean pairwise F1 | 100.00% | 96.97% |
| Micro precision | 100.00% | 100.00% |
| Micro recall | 100.00% | 94.44% |
| Micro F1 | 100.00% | 97.14% |
| Pooled Rand index | 100.00% | 98.48% |
| Mean concept retention | 100.00% | 100.00% |
| Exact partition rate | 100.00% | 66.67% |
| True positives | 54 | 51 |
| False positives | 0 | 0 |
| False negatives | 0 | 3 |
| True negatives | 144 | 144 |
| Mean latency | 1.247 s | 2.071 s |

## Results by Subject

| Subject | V1 F1 | V3 F1 | Difference |
|---|---:|---:|---:|
| Computational Biology | 100.00% | 100.00% | +0.00 pp |
| Economics | 100.00% | 100.00% | +0.00 pp |
| Cognitive Neuroscience | 100.00% | 90.91% | -9.09 pp |

## Disagreement Analysis

### Computational Biology

**V1:** exact_partition


**V3:** exact_partition


### Economics

**V1:** exact_partition


**V3:** exact_partition


### Cognitive Neuroscience

**V1:** exact_partition


**V3:** over_segmentation

- false_negative_pairs: היפוקמפוס — הגברה ארוכת טווח LTP
- false_negative_pairs: היפוקמפוס — גיבוש זיכרון
- false_negative_pairs: היפוקמפוס — פלסטיות סינפטית

## Frozen Acceptance Criteria

| Check | Result |
|---|---|
| successful_experiments | PASS |
| concept_retention | PASS |
| missing_concepts | PASS |
| duplicate_concepts | PASS |
| modified_records | PASS |
| minimum_candidate_mean_f1 | PASS |
| minimum_candidate_subject_f1 | PASS |
| maximum_mean_degradation | PASS |
| maximum_subject_degradation | PASS |

**Overall acceptance: PASS**

## Limitations

- Three synthetic held-out datasets.
- Reference partitions are manually authored and not independently reviewed.
- One successful run per configuration per subject.
- Alternative academically defensible partitions may be penalised.
- Section title quality is not measured.
- V3 hides explicit timestamps but retains chronological input order and sequential IDs.
- Latency includes service variability and automatic retries.
- Successful logical experiments do not imply that every API attempt succeeded.
- Evaluation measures topic grouping, not end-to-end lecture understanding.

## Engineering Decision

V3 qualifies for further robustness testing.

No production configuration has been selected.

## Reproducibility

- Frozen at: `2026-11-30T20:48:56.944264+00:00`
- Frozen manifest SHA-256:
  `32c57045bdb0297f428316a6e0a02d008fd6b6f19984e3f6ab366d9a19d7fc48`
- Execution manifest SHA-256:
  `c1a8cefb46c67082112a626b7e1e662ea92c33b0819e0062186ee841d1983efa`
