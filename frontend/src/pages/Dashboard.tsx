import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  getStudyGuideStatistics,
} from '../services/studyGuideLibrary'
import {
  Library,
  FileText,
  BookOpen,
  Upload,
  ArrowRight,
} from 'lucide-react'
import { readLibrary } from '../services/library'

export default function Dashboard() {
  const library = readLibrary()

  const [guideStats, setGuideStats] = useState<{
    guideCount: number
    conceptCount: number
    topicCount: number
    invalidRecordCount: number
  } | null>(null)

  const [guideStatsError, setGuideStatsError] =
    useState(false)

  useEffect(() => {
    let active = true

    getStudyGuideStatistics()
      .then((statistics) => {
        if (active) setGuideStats(statistics)
      })
      .catch(() => {
        if (active) setGuideStatsError(true)
      })

    return () => {
      active = false
    }
  }, [])

  const totalSegments = library.reduce(
    (total, lecture) => total + lecture.segment_count,
    0,
  )

  const statistics = [
    {
      label: 'Lectures',
      value: library.length.toLocaleString(),
      description: 'In your local library',
      icon: Library,
    },
    {
      label: 'Transcript segments',
      value: totalSegments.toLocaleString(),
      description: 'Across your lectures',
      icon: FileText,
    },
    {
      label: 'Study guides',
      value:
        guideStats?.guideCount.toLocaleString() ?? '—',
      description: guideStatsError
        ? 'Storage unavailable'
        : guideStats
          ? `${guideStats.conceptCount.toLocaleString()} key concepts` +
            (
              guideStats.invalidRecordCount > 0
                ? ` · ${guideStats.invalidRecordCount} invalid ` +
                  (
                    guideStats.invalidRecordCount === 1
                      ? 'record excluded'
                      : 'records excluded'
                  )
                : ''
            )
          : 'Loading saved guides...',
      icon: BookOpen,
    },
  ]

  const recentLectures = [...library]
    .sort(
      (a, b) =>
        Date.parse(b.added_at) - Date.parse(a.added_at),
    )
    .slice(0, 5)

  return (
    <div className="dashboard">
      <section className="welcome">
        <p className="eyebrow">
          YOUR ACADEMIC WORKSPACE
        </p>
        <h1>Learn with clarity.</h1>
        <p>
          Transform your lectures into structured,
          meaningful knowledge.
        </p>
      </section>

      <section className="statistics-grid">
        {statistics.map(
          ({ label, value, description, icon: Icon }) => (
            <article className="stat-card" key={label}>
              <div className="stat-heading">
                <span>{label}</span>
                <div className="stat-icon">
                  <Icon size={19} />
                </div>
              </div>
              <strong>{value}</strong>
              <small>{description}</small>
            </article>
          ),
        )}
      </section>

      <section className="upload-banner">
        <div>
          <p className="eyebrow">
            LECTURE INTELLIGENCE
          </p>
          <h2>Start your next lecture</h2>
          <p>
            Turn timestamped lecture transcripts into
            organised academic study guides.
          </p>
          <Link
            className="primary-button"
            to="/lectures"
          >
            <Upload size={17} />
            Upload transcript
            <ArrowRight size={16} />
          </Link>
        </div>

        <div
          className="banner-illustration"
          aria-hidden="true"
        >
          <BookOpen size={100} strokeWidth={0.8} />
        </div>
      </section>

      <section className="recent-section">
        <div className="section-heading">
          <h2>Recent lectures</h2>
          <Link
            className="lecture-link"
            to="/lectures"
          >
            View all <ArrowRight size={15} />
          </Link>
        </div>

        {recentLectures.length === 0 ? (
          <div className="empty-state">
            <Library size={32} />
            <h3>Your lecture workspace</h3>
            <p>
              Upload or import your first lecture.
            </p>
            <Link to="/lectures">
              Go to lectures
            </Link>
          </div>
        ) : (
          <div className="lecture-list">
            {recentLectures.map((lecture) => (
              <article
                className="lecture-row"
                key={lecture.id}
              >
                <div className="lecture-file-icon">
                  <FileText size={23} />
                </div>

                <div className="lecture-row-info">
                  <h3>
                    <bdi>{lecture.lecture_title}</bdi>
                  </h3>
                  <p>
                    {lecture.segment_count.toLocaleString()}
                    {' segments · '}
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
                  View lecture
                  <ArrowRight size={16} />
                </Link>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
