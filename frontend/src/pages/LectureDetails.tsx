import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Clock, Search } from 'lucide-react'
import { getLecture } from '../services/lectures'
import type { Lecture } from '../types/lecture'
import GenerationPanel from '../components/lecture/GenerationPanel'

export default function LectureDetails() {
  const { id } = useParams<{ id: string }>()
  const [lecture, setLecture] = useState<Lecture | null>(null)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')

  useEffect(() => {
    if (!id) return

    const controller = new AbortController()

    getLecture(id, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setLecture(data)
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setError(
            error instanceof Error
              ? error.message
              : 'Unable to retrieve lecture.',
          )
        }
      })

    return () => controller.abort()
  }, [id])

  const currentLecture = lecture?.id === id ? lecture : null

  if (error) {
    return (
      <section className="empty-state">
        <h1>Unable to load lecture</h1>
        <p role="alert">{error}</p>
        <Link to="/lectures">Return to lectures</Link>
      </section>
    )
  }

  if (!currentLecture) {
    return (
      <section className="empty-state" role="status">
        Loading lecture...
      </section>
    )
  }

  const query = search.trim().toLowerCase()

  const segments = currentLecture.segments.filter(
    (segment) =>
      segment.text.toLowerCase().includes(query) ||
      segment.timestamp.includes(query),
  )

  return (
    <div className="lecture-details">
      <Link className="back-link" to="/lectures">
        <ArrowLeft size={17} /> Back to lectures
      </Link>

      <section className="welcome">
        <p className="eyebrow">LECTURE DETAILS</p>
        <h1 dir="auto">{currentLecture.lecture_title}</h1>
        <p>
          {currentLecture.segment_count} transcript segments
          {' · '}
          {currentLecture.language === 'he'
            ? 'Hebrew'
            : currentLecture.language}
        </p>
      </section>

      <GenerationPanel
        key={currentLecture.id}
        transcriptId={currentLecture.id}
      />

      <section className="lecture-panel">
        <h2>Lecture transcript</h2>

        <div className="transcript-search">
          <Search size={19} />
          <input
            aria-label="Search transcript"
            placeholder="Search words or timestamps..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        <p className="panel-description">
          Showing {segments.length} of
          {' '}{currentLecture.segment_count} segments
        </p>

        <div className="transcript-list">
          {segments.map((segment, index) => (
            <article
              className="transcript-segment"
              key={`${segment.timestamp}-${index}`}
            >
              <div className="timestamp">
                <Clock size={14} />
                {segment.timestamp}
              </div>

              <p dir="auto">{segment.text}</p>
            </article>
          ))}

          {segments.length === 0 && (
            <p className="panel-description">
              No matching transcript segments.
            </p>
          )}
        </div>
      </section>
    </div>
  )
}
