import { Clock, ChevronDown } from 'lucide-react'
import MathText from '../ui/MathText'
import TranscriptEvidence from './TranscriptEvidence'
import '../../styles/math.css'
import type { StudyGuideConcept } from '../../types/studyGuide'

interface Props {
  concept: StudyGuideConcept
  transcriptId: string
}

export default function ConceptCard({ concept, transcriptId }: Props) {
  return (
    <article className="sg-concept">
      <div className="sg-concept-header">
        <span className="sg-timestamp">
          <Clock size={14} />
          {concept.timestamp}
        </span>

        <span className={`sg-classification ${concept.classification}`}>
          {concept.classification}
        </span>
      </div>

      <h3 dir="auto">
        <MathText text={concept.concept} />
      </h3>

      <p className="sg-explanation" dir="auto">
        <MathText text={concept.explanation} />
      </p>

      <details className="sg-evidence">
        <summary>
          Classification and source evidence
          <ChevronDown size={15} />
        </summary>

        <p dir="auto">
          <MathText
            text={concept.classification_reasoning ||
              'No classification reasoning provided.'}
          />
        </p>

        <div className="sg-source">
          <Clock size={14} />
          Evidence timestamp:
          {' '}
          {concept.evidence_timestamp ?? 'Not available'}
          {' · '}
          Source chunk {concept.source_chunk}
        </div>
      </details>

      <TranscriptEvidence
        key={`${transcriptId}-${concept.concept_id}-${concept.evidence_timestamp}`}
        transcriptId={transcriptId}
        timestamp={concept.evidence_timestamp}
      />
    </article>
  )
}
