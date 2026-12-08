open -a "Visual Studio Code" ../docs/topic_grouping_evaluation.md# AI Lecture Intelligence

## Topic Grouping Evaluation

### Objective

Evaluate whether an LLM can organise lecture concepts into coherent academic topics across multiple subjects while preserving original concept records and timestamps.

### Methodology

The system assigns unique concept IDs, constructs a subject-independent prompt, requests topic assignments from Gemini, validates the response, and reconstructs the original concept records.

Reference assignments are excluded from the AI input.

### Experimental Results

| Subject | Dataset type | Concepts | Pairs | Precision | Recall | F1 | Rand index | Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Automata Theory | real_lecture | 13 | 78 | 100.00% | 100.00% | 100.00% | 100.00% | 1.40 s |
| Machine Learning | synthetic | 9 | 36 | 100.00% | 100.00% | 100.00% | 100.00% | 1.16 s |
| Operating Systems | synthetic_interleaved | 9 | 36 | 100.00% | 100.00% | 100.00% | 100.00% | 1.23 s |
| Psychology | synthetic_irregular_interleaved | 10 | 45 | 100.00% | 100.00% | 100.00% | 100.00% | 1.08 s |

### Aggregate Results

| Metric | Result |
|---|---:|
| Academic subjects | 4 |
| Evaluated concepts | 41 |
| Evaluated concept pairs | 195 |
| Micro precision | 100.00% |
| Micro recall | 100.00% |
| Micro F1 | 100.00% |
| Macro F1 | 100.00% |
| Pooled Rand index | 100.00% |
| Concept retention | 100.00% |
| Missing concepts | 0 |
| Duplicate concepts | 0 |
| Modified records | 0 |
| Mean latency | 1.218 s |

### Reference Groupings

The automata experiment uses a deterministic keyword-based baseline on a real lecture.

The machine learning, operating systems, and psychology experiments use authored synthetic reference partitions.

### Limitations

- Small evaluation dataset.
- Only one real lecture evaluated.
- Synthetic references are not independently annotated.
- Alternative academically valid partitions may exist.
- Section-title quality is not quantitatively evaluated.
- Single recorded run per dataset.
- Latency excludes transcript extraction and summarisation.
- Reference agreement is not equivalent to academic accuracy.

### Conclusion

The recorded experiments provide preliminary evidence that subject-independent LLM-based topic discovery can reproduce the selected reference partitions while preserving original lecture concept records.

Further real-lecture evaluation, independent annotation and repeated robustness experiments are required before making broader generalisation claims.
