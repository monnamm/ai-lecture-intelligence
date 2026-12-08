# ADR 0002: Conservative Concept Merging

## Status

Accepted for production integration.
Offline validation completed.
Live end-to-end validation pending.

## Context

Alias-based concept merging incorrectly removed
distinct academic records during real lecture processing.

For an educational system, irreversible knowledge loss
is considered more harmful than moderate redundancy.

## Decision

Adopt the V2.1 conservative merger as the default
production implementation.

Preserve the original V1 implementation for historical
reproducibility and controlled rollback.

Require matching normalised concept names and
explanations before removing records within the
configured temporal window.

Preserve mathematical distinctions and prevent
transitive suppression through discarded occurrences.

Include the new implementation in checkpoint
identity fingerprints.

## Alternatives Considered

### Original alias-based merger

Rejected as the production default because related
concepts may be incorrectly treated as duplicates.

### Conservative deterministic merger

Selected because it prioritises knowledge preservation,
requires no additional AI requests and is reproducible.

### AI-assisted semantic deduplication

Deferred because it introduces additional model
variability, latency, cost and validation requirements.

## Evidence

The selected implementation achieved:

- 100% precision on the labelled benchmark
- 100% preservation of labelled distinct records
- 80% duplicate detection F1
- Zero incorrect removals across 30 preservation cases
- Restoration of two critical academic records
  in the real lecture replay
- 213 passing combined regression tests

## Consequences

Positive:

- Reduced risk of academic information loss
- Deterministic merger behaviour
- No additional AI requests during merging
- Historical reproducibility

Negative:

- Reduced duplicate detection recall
- Retention of semantic paraphrases
- Potentially increased downstream classification cost
- Existing checkpoints cannot be reused under the
  changed implementation identity

## Rollback

Restore the original merger import in lecture_pipeline.py
through a controlled source change.

Revalidate checkpoint identity and rerun the complete
regression suite before activating the rollback.

No automatic fallback is introduced.

## References

- docs/concept_merging_evaluation.md
- backend/lecture_merger.py
- backend/lecture_merger_experimental.py
- backend/evaluation/evaluate_concept_mergers.py
- backend/evaluation/evaluate_real_lecture_merger.py
