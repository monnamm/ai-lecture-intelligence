# Explanation Noise Robustness Evaluation

## Experimental design

This evaluation compares the original topic-grouping configuration (V1) with the semantic-first, timestamp-hidden configuration (V3).

- Model: `gemini-3.5-flash-lite`
- Successful experiments: 60
- Failed attempts: 0
- Interrupted attempts: 0
- Distinct source concepts: 28
- Concept instances: 560
- Pairwise decisions: 2340

## Overall performance

| Metric | V1 | V3 |
|---|---:|---:|
| Mean pairwise F1 | 97.70% | 99.09% |
| Micro F1 | 95.36% | 98.99% |
| Micro precision | 91.69% | 100.00% |
| Micro recall | 99.33% | 98.00% |
| Pooled Rand index | 97.52% | 99.49% |
| Minimum F1 | 40.00% | 90.91% |
| Exact partition rate | 93.33% | 90.00% |
| Concept retention | 100.00% | 100.00% |
| Exact partitions | 28/30 | 27/30 |
| False-positive pairs | 27 | 0 |
| False-negative pairs | 2 | 6 |
| Mean latency | 0.965s | 0.997s |

Mean F1 difference: **+1.39 pp**.

## Performance by noise severity

| Noise | V1 mean F1 | V3 mean F1 | V3 - V1 (pp) | V3 degradation from clean (pp) |
|---|---:|---:|---:|---:|
| Clean | 100.00% | 100.00% | +0.00 | 0.00 |
| Light | 100.00% | 98.99% | -1.01 | 1.01 |
| Moderate | 93.33% | 98.99% | +5.66 | 1.01 |
| Heavy | 98.99% | 98.99% | +0.00 | 1.01 |

## Performance by subject

| Subject | V1 mean F1 | V3 mean F1 | Difference (pp) |
|---|---:|---:|---:|
| Machine Learning | 100.00% | 100.00% | +0.00 |
| Operating Systems | 94.00% | 100.00% | +6.00 |
| Psychology | 99.09% | 97.27% | -1.82 |

## Subject-level noise sensitivity

| Subject | Noise | V1 F1 | V3 F1 |
|---|---|---:|---:|
| Machine Learning | Clean | 100.00% | 100.00% |
| Machine Learning | Light | 100.00% | 100.00% |
| Machine Learning | Moderate | 100.00% | 100.00% |
| Machine Learning | Heavy | 100.00% | 100.00% |
| Operating Systems | Clean | 100.00% | 100.00% |
| Operating Systems | Light | 100.00% | 100.00% |
| Operating Systems | Moderate | 80.00% | 100.00% |
| Operating Systems | Heavy | 100.00% | 100.00% |
| Psychology | Clean | 100.00% | 100.00% |
| Psychology | Light | 100.00% | 96.97% |
| Psychology | Moderate | 100.00% | 96.97% |
| Psychology | Heavy | 96.97% | 96.97% |

## Paired configuration comparison

- Candidate wins: 2
- Baseline wins: 3
- Ties: 25

## Error analysis

### Operating Systems — moderate — seed 42

Configuration: `v1_baseline`

Pairwise F1: 40.00%

**Reference sections**

- ניהול ותזמון תהליכים: תהליך; תזמון תהליכים; החלפת הקשר
- ניהול זיכרון וירטואלי: זיכרון וירטואלי; טבלת דפים; תקלה בדף Page Fault
- סנכרון וגישה למשאבים משותפים: מצב מרוץ; מנעול Mutex; סמפור

**Predicted sections**

- ניהול תהליכים ומערכות הפעלה: תהליך; זיכרון וירטואלי; מצב מרוץ; תזמון תהליכים; טבלת דפים; מנעול Mutex; החלפת הקשר; תקלה בדף Page Fault; סמפור

Incorrectly grouped pairs: 27
Incorrectly separated pairs: 0

### Psychology — light — seed 123

Configuration: `v3_timestamp_hidden`

Pairwise F1: 90.91%

**Reference sections**

- תהליכים קוגניטיביים וזיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- למידה התנהגותית והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית ועמדות: קונפורמיות; השפעה חברתית נורמטיבית; דיסוננס קוגניטיבי

**Predicted sections**

- תהליכים קוגניטיביים ומערכות זיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- תהליכי למידה והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית והשפעה קבוצתית: קונפורמיות; השפעה חברתית נורמטיבית
- עמדות וקונפליקט פסיכולוגי: דיסוננס קוגניטיבי

Incorrectly grouped pairs: 0
Incorrectly separated pairs: 2

### Psychology — moderate — seed 2026

Configuration: `v3_timestamp_hidden`

Pairwise F1: 90.91%

**Reference sections**

- תהליכים קוגניטיביים וזיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- למידה התנהגותית והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית ועמדות: קונפורמיות; השפעה חברתית נורמטיבית; דיסוננס קוגניטיבי

**Predicted sections**

- זיכרון, קשב ועומס קוגניטיבי: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- תהליכי למידה והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- השפעה חברתית וקונפורמיות: קונפורמיות; השפעה חברתית נורמטיבית
- קוגניציה ועמדות: דיסוננס קוגניטיבי

Incorrectly grouped pairs: 0
Incorrectly separated pairs: 2

### Psychology — heavy — seed 42

Configuration: `v3_timestamp_hidden`

Pairwise F1: 90.91%

**Reference sections**

- תהליכים קוגניטיביים וזיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- למידה התנהגותית והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית ועמדות: קונפורמיות; השפעה חברתית נורמטיבית; דיסוננס קוגניטיבי

**Predicted sections**

- תהליכים קוגניטיביים ומערכות זיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- תהליכי למידה והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית והשפעה קבוצתית: קונפורמיות; השפעה חברתית נורמטיבית
- קוגניציה ועמדות: דיסוננס קוגניטיבי

Incorrectly grouped pairs: 0
Incorrectly separated pairs: 2

### Psychology — heavy — seed 123

Configuration: `v1_baseline`

Pairwise F1: 90.91%

**Reference sections**

- תהליכים קוגניטיביים וזיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- למידה התנהגותית והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית ועמדות: קונפורמיות; השפעה חברתית נורמטיבית; דיסוננס קוגניטיבי

**Predicted sections**

- תהליכים קוגניטיביים וזיכרון: זיכרון עבודה; קשב סלקטיבי; זיכרון לטווח ארוך; עומס קוגניטיבי
- תהליכי למידה והתניה: התניה קלאסית; התניה אופרנטית; חיזוק חיובי
- פסיכולוגיה חברתית והשפעה קבוצתית: קונפורמיות; השפעה חברתית נורמטיבית
- עמדות וקונפליקט פסיכולוגי: דיסוננס קוגניטיבי

Incorrectly grouped pairs: 0
Incorrectly separated pairs: 2

## Frozen acceptance criteria

| Criterion | Observed | Required | Status |
|---|---:|---:|---|
| successful_experiments | 60 | 60 | PASS |
| minimum_concept_retention | 100.00% | 100.00% | PASS |
| maximum_missing_concepts | 0 | 0 | PASS |
| maximum_unknown_concepts | 0 | 0 | PASS |
| maximum_duplicate_concepts | 0 | 0 | PASS |
| maximum_modified_records | 0 | 0 | PASS |
| candidate_mean_f1_clean | 100.00% | 95.00% | PASS |
| candidate_mean_f1_light | 98.99% | 90.00% | PASS |
| candidate_mean_f1_moderate | 98.99% | 85.00% | PASS |
| candidate_mean_f1_heavy | 98.99% | 80.00% | PASS |
| maximum_candidate_degradation_pp | 1.01 pp | 5.00 pp | PASS |

**Aggregate acceptance: PASS**

Production configuration selected: **No**.

<!-- NOISE_FIGURES_START -->

## Evaluation figures

### Noise sensitivity

![Noise sensitivity](figures/noise_robustness/noise_sensitivity.png)

### Pairwise error distribution

![Error distribution](figures/noise_robustness/noise_error_distribution.png)

### Subject-level performance

![Subject performance](figures/noise_robustness/noise_subject_performance.png)

### Paired configuration outcomes

![Paired outcomes](figures/noise_robustness/noise_paired_comparison.png)

<!-- NOISE_FIGURES_END -->

## Limitations

- Simulated explanation-level noise is not a measured Panopto transcription error rate.
- Concept names and timestamps remain clean.
- Noise levels are not cumulative.
- Reference partitions are inherited from authored development benchmarks.
- Qualitative review used a targeted sample, not independent expert annotation.
- Repeated seeds are correlated variants of the same underlying concepts.
- One successful run per configuration and variant does not measure run-to-run variance.
- The model identifier is recorded but does not guarantee immutable provider weights.
- Acceptance thresholds are project-specific engineering criteria.
- Noise robustness does not establish end-to-end transcription robustness.
- Differences between configurations are descriptive, not evidence of statistical significance.
- V1 and V3 differ in prompt instructions as well as timestamp visibility.
- Perfect partition agreement does not validate explanation accuracy or section-title quality.

## Reproducibility

Frozen manifest SHA-256:

`fa5eaa56caeac83731fadd37dec53ce890df024212121662266666834538ed0c`

Execution manifest SHA-256:

`ea3bfcf68a5478601d68e6a2001e2c34d443d799291c55e11d1d155b67128f18`
