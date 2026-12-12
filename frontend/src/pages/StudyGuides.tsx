import { useEffect, useState } from 'react'
import {
  BookOpen,
  Upload,
  Search,
  ChevronDown,
  ShieldCheck,
  FileText,
  Brain,
  Layers,
} from 'lucide-react'

import {
  saveStudyGuide,
  getSavedStudyGuide,
  StudyGuideConflictError,
  readStudyGuideLibrary,
  deleteStudyGuide,
} from '../services/studyGuideLibrary'

import type {
  SavedStudyGuide,
} from '../services/studyGuideLibrary'

import ConceptCard from '../components/study-guide/ConceptCard'
import { validateStudyGuide } from '../services/studyGuideValidation'

import type {
  StudyGuideResponse,
  ConceptClassification,
} from '../types/studyGuide'

import '../styles/study-guide.css'

type Filter = 'all' | ConceptClassification

export default function StudyGuides() {
  const [response, setResponse] =
    useState<StudyGuideResponse | null>(null)

  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [loading, setLoading] = useState(false)

  const [savedGuides, setSavedGuides] =
    useState<SavedStudyGuide[]>([])

  const [libraryLoading, setLibraryLoading] =
    useState(true)

  const [libraryError, setLibraryError] =
    useState('')

  const [invalidRecordCount, setInvalidRecordCount] =
    useState(0)

  useEffect(() => {
    let active = true

    readStudyGuideLibrary()
      .then(({ records, invalidRecordCount }) => {
        if (!active) return

        setInvalidRecordCount(invalidRecordCount)
        setSavedGuides(records)

        if (records.length > 0) {
          setResponse(records[0].response)
        }
      })
      .catch((err: unknown) => {
        if (!active) return

        setLibraryError(
          err instanceof Error
            ? err.message
            : 'Unable to restore saved study guides.',
        )
      })
      .finally(() => {
        if (active) setLibraryLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  function openSavedGuide(record: SavedStudyGuide) {
    setResponse(record.response)
    setQuery('')
    setFilter('all')
    setError('')
  }

  async function removeSavedGuide(
    record: SavedStudyGuide,
  ) {
    if (loading || libraryLoading) return

    const confirmed = window.confirm(
      'Remove this saved study guide? ' +
      'The original lecture will not be deleted.',
    )

    if (!confirmed) return

    setLoading(true)
    setLibraryError('')

    try {
      await deleteStudyGuide(
        record.transcript_id,
        record,
      )

      const updated = savedGuides.filter(
        (item) =>
          item.transcript_id !== record.transcript_id,
      )

      setSavedGuides(updated)

      if (
        response?.transcript_id === record.transcript_id
      ) {
        setResponse(updated[0]?.response ?? null)
        setQuery('')
        setFilter('all')
      }
    } catch (err) {
      if (err instanceof StudyGuideConflictError) {
        try {
          const {
            records,
            invalidRecordCount,
          } = await readStudyGuideLibrary()

          setInvalidRecordCount(invalidRecordCount)
          setSavedGuides(records)

          setResponse(
            records.find(
              (item) =>
                item.transcript_id === response?.transcript_id,
            )?.response ??
            records[0]?.response ??
            null,
          )

          setQuery('')
          setFilter('all')

          setLibraryError(
            'The saved study guide changed. ' +
            'Nothing was deleted. Review the updated ' +
            'library before trying again.',
          )
        } catch {
          setLibraryError(
            'The saved study guide changed. ' +
            'Nothing was deleted. Refresh the page ' +
            'before trying again.',
          )
        }
      } else {
        setLibraryError(
          err instanceof Error
            ? err.message
            : 'Unable to remove study guide.',
        )
      }
    } finally {
      setLoading(false)
    }
  }

  async function loadFile(file: File) {
    setError('')
    setLoading(true)

    try {
      if (!file.name.toLowerCase().endsWith('.json')) {
        throw new Error('Please select a JSON study-guide file.')
      }

      if (file.size > 5 * 1024 * 1024) {
        throw new Error('Study-guide file exceeds 5 MB.')
      }

      const raw: unknown = JSON.parse(await file.text())
      const validated = validateStudyGuide(raw)

      const existing = await getSavedStudyGuide(
        validated.transcript_id,
      )

      if (
        existing &&
        !window.confirm(
          'Replace the saved guide for this lecture?',
        )
      ) {
        return
      }

      const saved = await saveStudyGuide(
        validated,
        existing,
      )

      setSavedGuides((previous) => [
        saved,
        ...previous.filter(
          (record) =>
            record.transcript_id !== saved.transcript_id,
        ),
      ])

      setResponse(saved.response)
      setQuery('')
      setFilter('all')
    } catch (err) {
      if (err instanceof StudyGuideConflictError) {
        try {
          const {
            records,
            invalidRecordCount,
          } = await readStudyGuideLibrary()

          setInvalidRecordCount(invalidRecordCount)
          setSavedGuides(records)

          setResponse(
            records.find(
              (item) =>
                item.transcript_id === response?.transcript_id,
            )?.response ??
            records[0]?.response ??
            null,
          )

          setQuery('')
          setFilter('all')
        } catch {
          setLibraryError(
            'Unable to refresh the library. Reload the page.',
          )
        }

        setError(
          'The saved study guide changed during import. ' +
          'Nothing was overwritten. Select the JSON file ' +
          'again to retry.',
        )
      } else {
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load study guide.',
        )
      }
    } finally {
      setLoading(false)
    }
  }

  const guide = response?.study_guide

  const sections = guide?.sections.map((section) => ({
    ...section,
    concepts: section.concepts.filter((concept) => {
      const text = [
        section.title,
        concept.concept,
        concept.explanation,
        concept.timestamp,
      ].join(' ').toLowerCase()

      return (
        text.includes(query.trim().toLowerCase()) &&
        (filter === 'all' || concept.classification === filter)
      )
    }),
  })).filter((section) => section.concepts.length > 0) ?? []

  const visibleCount = sections.reduce(
    (total, section) => total + section.concepts.length,
    0,
  )

  return (
    <div className="sg-page">
      <header className="sg-heading">
        <div className="sg-eyebrow">YOUR ACADEMIC KNOWLEDGE</div>
        <h1>Study guides</h1>
        <p>Explore structured knowledge from your lectures.</p>
      </header>

      <section className="sg-panel">
        <div className="sg-import">
          <div>
            <h2>Import a study guide</h2>
            <p>Load an existing AI-generated study guide.</p>
          </div>

          <label className="sg-upload">
            <Upload size={17} />
            {loading ? 'Validating...' : 'Choose JSON file'}

            <input
              type="file"
              accept=".json,application/json"
              disabled={loading || libraryLoading || Boolean(libraryError)}
              onChange={(event) => {
                const file = event.target.files?.[0]
                event.target.value = ''

                if (file) void loadFile(file)
              }}
            />
          </label>
        </div>

        <p className="sg-note">
          Validated guides are saved in this browser.
          No AI requests are made.
        </p>

        {error && (
          <div className="sg-error" role="alert">
            {error}
          </div>
        )}
      </section>

      <section className="sg-panel">
        <div className="sg-library-heading">
          <h2>My study guides ({savedGuides.length})</h2>
          <BookOpen size={20} />
        </div>

        <p className="sg-note">
          Saved locally on this browser.
        </p>

        {libraryLoading && (
          <p className="sg-note">
            Restoring your study guides...
          </p>
        )}

        {invalidRecordCount > 0 && (
          <div
            className="sg-storage-warning"
            role="alert"
          >
            <strong>
              {invalidRecordCount}{' '}
              {invalidRecordCount === 1
                ? 'invalid study-guide record detected.'
                : 'invalid study-guide records detected.'}
            </strong>

            <p>
              Invalid records have been preserved in
              storage. Valid study guides remain
              available.
            </p>
          </div>
        )}

        {libraryError && (
          <div className="sg-error" role="alert">
            {libraryError}
            <button
              type="button"
              onClick={() => window.location.reload()}
            >
              Reload page
            </button>
          </div>
        )}

        {!libraryLoading &&
          !libraryError &&
          invalidRecordCount === 0 &&
          savedGuides.length === 0 && (
            <p className="sg-note">
              Import a study guide to start your library.
            </p>
          )}

        <div className="sg-library-list">
          {savedGuides.map((record) => (
            <article
              key={record.transcript_id}
              className={
                'sg-library-item' +
                (response?.transcript_id ===
                  record.transcript_id
                  ? ' active'
                  : '')
              }
            >
              <div className="sg-library-info">
                <h3>
                  <bdi>
                    {record.response.lecture_title}
                  </bdi>
                </h3>

                <p>
                  {record.response.study_guide.total_concepts}
                  {' concepts · '}
                  {record.response.study_guide.section_count}
                  {' topics'}
                </p>

                <small>
                  Saved{' '}
                  {new Date(record.saved_at)
                    .toLocaleDateString()}
                </small>
              </div>

              <div className="sg-library-actions">
                <button
                  type="button"
                  className="sg-library-open"
                  disabled={loading || libraryLoading}
                  onClick={() => openSavedGuide(record)}
                >
                  {response?.transcript_id ===
                    record.transcript_id
                    ? 'Viewing'
                    : 'Open'}
                </button>

                <button
                  type="button"
                  className="sg-library-remove"
                  disabled={loading || libraryLoading}
                  onClick={() =>
                    void removeSavedGuide(record)
                  }
                >
                  Remove
                </button>
              </div>
            </article>
          ))}
        </div>
      </section>

      {!response || !guide ? (
        <section className="sg-panel sg-empty">
          <BookOpen size={38} strokeWidth={1.3} />
          <h2>Your knowledge starts here</h2>
          <p>Import a study guide to explore its academic topics.</p>
        </section>
      ) : (
        <>
          <section className="sg-panel">
            <div className="sg-eyebrow">
              IMPORTED STUDY GUIDE
            </div>

            <h2 className="sg-lecture-title" dir="auto">
              {response.lecture_title}
            </h2>

            <div className="sg-note">
              Pipeline {guide.pipeline_version}
              {' · '}
              {guide.model}
            </div>

            <div className="sg-statistics">
              <div>
                <Layers size={19} />
                <strong>{guide.section_count}</strong>
                <span>Academic topics</span>
              </div>

              <div>
                <Brain size={19} />
                <strong>{guide.total_concepts}</strong>
                <span>Key concepts</span>
              </div>

              <div>
                <FileText size={19} />
                <strong>{guide.transcript.segment_count}</strong>
                <span>Transcript segments</span>
              </div>
            </div>

            <div className="sg-validation">
              <ShieldCheck size={19} />
              <span>
                Structural checks passed.
                Backend reports valid timestamps and concept integrity.
              </span>
            </div>

            <p className="sg-note">
              AI-generated explanations may be incomplete.
              Verify important definitions and proofs against
              the original lecture.
            </p>
          </section>

          <section className="sg-panel">
            <h2>Concept classifications</h2>

            <div className="sg-classification-summary">
              <span className="sg-classification explained">
                Explained: {guide.classification_counts.explained}
              </span>

              <span className="sg-classification mentioned">
                Mentioned: {guide.classification_counts.mentioned}
              </span>

              <span className="sg-classification uncertain">
                Uncertain: {guide.classification_counts.uncertain}
              </span>
            </div>

            <p className="sg-note">
              Classifications describe AI-assessed lecture coverage,
              not independently verified academic correctness.
            </p>
          </section>

          <div className="sg-toolbar">
            <label className="sg-search">
              <Search size={17} />
              <input
                aria-label="Search concepts"
                placeholder="Search concepts or timestamps..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>

            <select
              aria-label="Filter concepts by classification"
              value={filter}
              onChange={(event) =>
                setFilter(event.target.value as Filter)
              }
            >
              <option value="all">All classifications</option>
              <option value="explained">Explained</option>
              <option value="mentioned">Mentioned</option>
              <option value="uncertain">Uncertain</option>
            </select>
          </div>

          <p className="sg-note">
            Showing {visibleCount} of {guide.total_concepts} concepts
          </p>

          {sections.map((section) => (
            <details
              className="sg-section"
              key={`${response.transcript_id}-${section.section_id}`}
              open
            >
              <summary className="sg-section-header">
                <div>
                  <h2 dir="auto">{section.title}</h2>

                  <p>
                    {section.concepts.length} concepts
                    {' · '}
                    {section.start_timestamp}
                    {' – '}
                    {section.last_concept_timestamp}
                  </p>
                </div>

                <ChevronDown size={20} />
              </summary>

              <div className="sg-section-body">
                {section.concepts.map((concept) => (
                  <ConceptCard
                    key={concept.concept_id}
                    concept={concept}
                    transcriptId={response.transcript_id}
                  />
                ))}
              </div>
            </details>
          ))}

          {visibleCount === 0 && (
            <section className="sg-panel sg-empty">
              <Search size={30} />
              <h2>No matching concepts</h2>
              <p>Try another search or classification.</p>
            </section>
          )}
        </>
      )}
    </div>
  )
}
