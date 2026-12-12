import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Upload,
  FileText,
  Library,
  ArrowRight,
  Trash2,
  LoaderCircle,
  CheckCircle,
  AlertCircle,
} from 'lucide-react'
import { getLecture, uploadLecture } from '../services/lectures'
import {
  readLibrary,
  addToLibrary,
  removeFromLibrary,
} from '../services/library'
import type { UploadStatus } from '../types/lecture'

export default function Lectures() {
  const [library, setLibrary] = useState(readLibrary)
  const [file, setFile] = useState<File | null>(null)
  const [lectureId, setLectureId] = useState('')
  const [status, setStatus] = useState<UploadStatus>('idle')
  const [message, setMessage] = useState('')

  const busy = status === 'uploading'

  function selectFile(selected: File | null) {
    setFile(null)
    setMessage('')
    setStatus('idle')

    if (!selected) return

    if (!selected.name.toLowerCase().endsWith('.txt')) {
      setStatus('error')
      setMessage('Please select a TXT transcript file.')
      return
    }

    if (selected.size === 0) {
      setStatus('error')
      setMessage('The selected file is empty.')
      return
    }

    if (selected.size > 1024 * 1024) {
      setStatus('error')
      setMessage('The file exceeds the 1 MB upload limit.')
      return
    }

    setFile(selected)
  }

  async function handleUpload() {
    if (!file || busy) return

    setStatus('uploading')
    setMessage('Uploading and parsing transcript...')

    try {
      const lecture = await uploadLecture(file)
      setLibrary(addToLibrary(lecture))
      setStatus('success')
      setMessage(
        `Lecture uploaded: ${lecture.segment_count} segments.`,
      )
      setFile(null)
    } catch (error) {
      setStatus('error')
      setMessage(
        error instanceof Error
          ? error.message
          : 'Upload failed.',
      )
    }
  }

  async function handleImport() {
    const id = lectureId.trim()

    if (!id || busy) return

    setStatus('uploading')
    setMessage('Retrieving existing lecture...')

    try {
      const lecture = await getLecture(id)
      setLibrary(addToLibrary(lecture))
      setLectureId('')
      setStatus('success')
      setMessage('Existing lecture added to your library.')
    } catch (error) {
      setStatus('error')
      setMessage(
        error instanceof Error
          ? error.message
          : 'Lecture import failed.',
      )
    }
  }

  function handleRemove(id: string) {
    try {
      setLibrary(removeFromLibrary(id))
      setStatus('success')
      setMessage('Lecture removed from your local library.')
    } catch {
      setStatus('error')
      setMessage('Could not update your local library.')
    }
  }

  return (
    <div className="lecture-page">
      <section className="welcome">
        <p className="eyebrow">YOUR LECTURE LIBRARY</p>
        <h1>My lectures</h1>
        <p>Import and organise your academic lectures.</p>
      </section>

      <section className="lecture-panel">
        <h2>Upload a transcript</h2>
        <p className="panel-description">
          Select a timestamped TXT file exported from Panopto.
        </p>

        <label className="file-picker">
          <Upload size={32} strokeWidth={1.5} />
          <strong>
            {file ? file.name : 'Choose a transcript file'}
          </strong>
          <span>
            {file
              ? `${(file.size / 1024).toFixed(1)} KB`
              : 'TXT files only · Maximum 1 MB'}
          </span>
          <input
            type="file"
            accept=".txt,text/plain"
            disabled={busy}
            onChange={(event) => {
              selectFile(event.target.files?.[0] ?? null)
              event.target.value = ''
            }}
          />
        </label>

        <button
          className="primary-button"
          disabled={!file || busy}
          onClick={handleUpload}
        >
          {busy
            ? <LoaderCircle size={17} className="spin" />
            : <Upload size={17} />}
          Upload lecture
        </button>

        <p className="upload-note">
          Uploading does not generate an AI study guide.
        </p>
      </section>

      <section className="lecture-panel">
        <h2>Import an existing lecture</h2>
        <p className="panel-description">
          Already stored a transcript? Enter its lecture ID.
        </p>

        <div className="import-row">
          <input
            className="text-input"
            aria-label="Existing lecture ID"
            placeholder="Enter lecture ID"
            value={lectureId}
            disabled={busy}
            onChange={(event) => setLectureId(event.target.value)}
          />

          <button
            className="secondary-button"
            disabled={!lectureId.trim() || busy}
            onClick={handleImport}
          >
            Import lecture
          </button>
        </div>
      </section>

      {message && (
        <div
          className={`feedback-message ${status}`}
          role={status === 'error' ? 'alert' : 'status'}
        >
          {status === 'error'
            ? <AlertCircle size={19} />
            : status === 'success'
              ? <CheckCircle size={19} />
              : <LoaderCircle size={19} className="spin" />}
          <span>{message}</span>
        </div>
      )}

      <section className="recent-section">
        <h2>My library ({library.length})</h2>

        {library.length === 0 ? (
          <div className="empty-state">
            <Library size={32} />
            <h3>No lectures added yet</h3>
            <p>Upload or import your first lecture.</p>
          </div>
        ) : (
          <div className="lecture-list">
            {library.map((lecture) => (
              <article className="lecture-row" key={lecture.id}>
                <div className="lecture-file-icon">
                  <FileText size={23} />
                </div>

                <div className="lecture-row-info">
                  <h3 dir="auto">{lecture.lecture_title}</h3>
                  <p>
                    {lecture.segment_count} segments
                    {' · '}
                    {lecture.language === 'he'
                      ? 'Hebrew'
                      : lecture.language === 'en'
                        ? 'English'
                        : lecture.language}
                  </p>
                </div>

                <Link
                  className="lecture-link"
                  to={`/lectures/${encodeURIComponent(lecture.id)}`}
                >
                  View lecture <ArrowRight size={16} />
                </Link>

                <button
                  className="icon-button"
                  aria-label="Remove from local library"
                  title="Remove from local library"
                  disabled={busy}
                  onClick={() => handleRemove(lecture.id)}
                >
                  <Trash2 size={17} />
                </button>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
