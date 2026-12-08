# AI Lecture Intelligence

## Topic Grouping Reproducibility Evaluation

### Experimental objective

Evaluate the consistency of AI-generated topic partitions across repeated requests using fixed benchmark inputs.

**Model:** `gemini-3.5-flash-lite`

**Session:** `20261130T201447Z_74095ac1`

### Experimental methodology

- Four academic datasets.
- Five repeated requests per dataset.
- Identical inputs within each dataset.
- Fixed topic discovery implementation.
- Pairwise reference agreement and inter-run agreement.
- Structural validation and concept integrity checks.
- Individual experiment results preserved.

### Results by academic subject

| Subject | Successful runs | Mean F1 | Exact partition rate | Inter-run Rand index | Mean latency |
|---|---:|---:|---:|---:|---:|
| Automata Theory | 5/5 | 100.00% | 100.00% | 100.00% | 1.142 s |
| Machine Learning | 5/5 | 100.00% | 100.00% | 100.00% | 0.993 s |
| Operating Systems | 5/5 | 100.00% | 100.00% | 100.00% | 0.954 s |
| Psychology | 5/5 | 98.18% | 80.00% | 98.22% | 1.057 s |

### Aggregate results

| Metric | Result |
|---|---:|
| Attempted runs | 20 |
| Successful runs | 20 |
| Failed runs | 0 |
| Distinct benchmark concepts | 41 |
| Evaluated concept instances | 205 |
| Evaluated concept pairs | 975 |
| Mean run F1 | 99.55% |
| Micro precision | 100.00% |
| Micro recall | 99.23% |
| Micro F1 | 99.61% |
| Pooled Rand index | 99.79% |
| Exact partition rate | 95.00% |
| Mean concept retention | 100.00% |
| Mean inter-run Rand index | 99.56% |
| Mean processing latency | 1.036 s |

### Disagreement analysis

#### Psychology — Run 1

- Disagreement type: `over_segmentation`
- Pairwise F1: 90.91%
- False positives: 0
- False negatives: 2
- Reference sections: 3
- Predicted sections: 4

### Qualitative review

Psychology Run 1 separated cognitive dissonance (C010) into a standalone section concerning attitudes and psychological conflict. This produced two false negative concept pairs and no false positives. All concepts were preserved. The alternative grouping is academically defensible, although more granular than the authored reference. No prompt modification was made in response to this disagreement.

### Limitations

- The evaluation covers a small set of benchmark concepts.
- Three datasets are synthetic.
- The real lecture uses a keyword-based reference grouping.
- Reference agreement does not establish academic correctness.
- Alternative topic granularities may be academically valid.
- Section title quality is not quantitatively evaluated.
- Five repetitions per dataset provide preliminary evidence.
- Processing latency excludes the rest of the lecture pipeline.

### Conclusion

The results provide preliminary evidence of topic grouping consistency on the evaluated datasets. Further testing with noisy, ambiguous and unseen lecture content is required.
