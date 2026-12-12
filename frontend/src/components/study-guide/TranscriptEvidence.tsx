import { useState } from 'react'
import { FileSearch, Clock, ChevronDown } from 'lucide-react'
import { getEvidenceLecture } from '../../services/transcriptEvidence'
import { findTranscriptEvidence } from '../../utils/transcriptEvidence'

interface Props {
  transcriptId: string
  timestamp: string | null
}

type Evidence = ReturnType<typeof findTranscriptEvidence>

export default function TranscriptEvidence({
  transcriptId,
  timestamp,
}: Props) {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [evidence, setEvidence] = useState<Evidence | null>(null)

  async function loadEvidence() {
    if (!timestamp || loading) return

    setLoading(true)
    setError('')

    try {
      const lecture = await getEvidenceLecture(transcriptId)

      setEvidence(
        findTranscriptEvidence(
          lecture.segments,
          timestamp,
        ),
      )
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to retrieve transcript evidence.',
      )
    } finally {
      setLoading(false)
    }
  }

  function toggleEvidence() {
    const next = !open
    setOpen(next)

    if (next && !evidence && !loading) {
      void loadEvidence()
    }
  }

  if (!timestamp) {
    return (
      <p className="sg-note">
        No evidence timestamp was supplied for this concept.
      </p>
    )
  }

  return (
    <div className="te-container">
      <button
        type="button"
        className="te-toggle"
        aria-expanded={open}
        onClick={toggleEvidence}
      >
        <FileSearch size={17} />
        <span>
          View transcript evidence · {timestamp}
        </span>
        <ChevronDown
          size={16}
          className={open ? 'te-rotated' : ''}
        />
      </button>

      {open && (
        <div className="te-body">
          {loading && (
            <p role="status">
              Retrieving original transcript...
            </p>
          )}

          {error && (
            <div role="alert">
              <p>{error}</p>
              <button
                type="button"
                className="te-retry"
                onClick={() => void loadEvidence()}
              >
                Retry retrieval
              </button>
            </div>
          )}

          {evidence && !evidence.found && (
            <p role="status">
              No exact timestamp match was found.
              No substitute evidence has been selected.
            </p>
          )}

          {evidence?.found && (
            <>
              <p className="sg-note">
                {evidence.matchCount} exact timestamp
                {evidence.matchCount === 1 ? ' match' : ' matches'}
                {' · Original transcript with surrounding context'}
              </p>

              {evidence.excerpts.map((segment) => (
                <div
                  key={segment.index}
                  className={
                    `te-segment ${segment.isMatch ? 'te-match' : ''}`
                  }
                >
                  <div className="te-segment-header">
                    <span>
                      <Clock size={13} />
                      {segment.timestamp}
                    </span>

                    {segment.isMatch && (
                      <strong>Exact match</strong>
                    )}
                  </div>

                  <p dir="auto">{segment.text}</p>
                </div>
              ))}

              <p className="sg-note">
                Timestamp matching does not independently
                verify academic correctness.
              </p>
            </>
          )}
        </div>
      )}
    </div>
  )
}
