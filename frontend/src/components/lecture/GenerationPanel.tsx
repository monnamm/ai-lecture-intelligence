import {
  isBrowserGenerationActive,
  isLocalGenerationActive,
} from '../../services/generationConcurrency'

import {
  getCooldownRemainingSeconds,
  isCooldownActive,
} from '../../services/generationCooldown'

import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import NavigationGuard from '../ui/NavigationGuard'

import {
  Sparkles,
  Clock,
  CheckCircle2,
  AlertCircle,
  Loader2,
  BookOpen,
} from 'lucide-react'

import {
  getProcessingEligibility,
  generateStudyGuide,
  isGenerationActive,
} from '../../services/studyGuideGeneration'

import {
  getSavedStudyGuide,
  saveStudyGuide,
  sameSavedStudyGuide,
  StudyGuideConflictError,
} from '../../services/studyGuideLibrary'

import type {
  SavedStudyGuide,
} from '../../services/studyGuideLibrary'

import {
  subscribeToStudyGuideChanges,
} from '../../services/studyGuideNotifications'

import {
  formatDuration,
  describeEligibility,
  describeGenerationError,
} from '../../utils/processingMessages'

import type {
  ProcessingEligibility,
} from '../../types/processingEligibility'

import type {
  StudyGuideResponse,
} from '../../types/studyGuide'

import '../../styles/generation-panel.css'

interface Props {
  transcriptId: string
}

export default function GenerationPanel({
  transcriptId,
}: Props) {
  const [eligibility, setEligibility] =
    useState<ProcessingEligibility | null>(null)

  const [checking, setChecking] = useState(true)
  const [running, setRunning] = useState(false)
  const [saved, setSaved] = useState(false)
  const [storageReady, setStorageReady] = useState(false)
  const [elapsed, setElapsed] = useState(0)

  const [cooldownRemaining, setCooldownRemaining] =
    useState(getCooldownRemainingSeconds)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [revision, setRevision] = useState(0)

  const [pendingResponse, setPendingResponse] =
    useState<StudyGuideResponse | null>(null)

  const pendingExpectedRecord =
    useRef<SavedStudyGuide | null>(null)

  const busyRef = useRef(false)

  const [generationBusy, setGenerationBusy] =
    useState(false)

  useEffect(() => {
    let disposed = false
    let checkingLock = false

    async function refreshGenerationState() {
      if (checkingLock || disposed) return

      checkingLock = true

      try {
        const active = await isBrowserGenerationActive()

        if (!disposed) {
          setGenerationBusy(active)
        }
      } finally {
        checkingLock = false
      }
    }

    void refreshGenerationState()

    const timer = window.setInterval(
      refreshGenerationState,
      500,
    )

    window.addEventListener(
      'focus',
      refreshGenerationState,
    )

    return () => {
      disposed = true
      window.clearInterval(timer)

      window.removeEventListener(
        'focus',
        refreshGenerationState,
      )
    }
  }, [])

  useEffect(() => {
    function refreshCooldown() {
      setCooldownRemaining(
        getCooldownRemainingSeconds(),
      )
    }

    const timer = window.setInterval(
      refreshCooldown,
      250,
    )

    window.addEventListener('storage', refreshCooldown)
    window.addEventListener('focus', refreshCooldown)

    return () => {
      window.clearInterval(timer)
      window.removeEventListener('storage', refreshCooldown)
      window.removeEventListener('focus', refreshCooldown)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()

    getProcessingEligibility(
      transcriptId,
      controller.signal,
    )
      .then((result) => {
        if (controller.signal.aborted) return

        setEligibility(result)
        setChecking(false)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return

        setError(describeGenerationError(error))
        setChecking(false)
      })

    return () => controller.abort()
  }, [transcriptId, revision])

  useEffect(() => {
    let disposed = false
    let requestVersion = 0

    async function refreshSavedState() {
      const version = ++requestVersion

      try {
        const existing =
          await getSavedStudyGuide(transcriptId)

        if (
          disposed ||
          version !== requestVersion
        ) {
          return
        }

        setSaved(existing !== null)
        setStorageReady(true)
      } catch {
        if (
          disposed ||
          version !== requestVersion
        ) {
          return
        }

        setStorageReady(false)
      }
    }

    const unsubscribe =
      subscribeToStudyGuideChanges((change) => {
        if (change.transcriptId === transcriptId) {
          void refreshSavedState()
        }
      })

    function refreshOnFocus() {
      void refreshSavedState()
    }

    function refreshOnVisibility() {
      if (document.visibilityState === 'visible') {
        void refreshSavedState()
      }
    }

    window.addEventListener(
      'focus',
      refreshOnFocus,
    )

    document.addEventListener(
      'visibilitychange',
      refreshOnVisibility,
    )

    void refreshSavedState()

    return () => {
      disposed = true
      unsubscribe()

      window.removeEventListener(
        'focus',
        refreshOnFocus,
      )

      document.removeEventListener(
        'visibilitychange',
        refreshOnVisibility,
      )
    }
  }, [transcriptId, revision])

  useEffect(() => {
    if (!running) return

    const started = Date.now()

    const timer = window.setInterval(() => {
      setElapsed(
        Math.floor((Date.now() - started) / 1000),
      )
    }, 1000)

    return () => window.clearInterval(timer)
  }, [running])

  useEffect(() => {
    if (!running && !pendingResponse) return

    function warnBeforeLeaving(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = ''
    }

    window.addEventListener(
      'beforeunload',
      warnBeforeLeaving,
    )

    return () => {
      window.removeEventListener(
        'beforeunload',
        warnBeforeLeaving,
      )
    }
  }, [running, pendingResponse])

  function refreshEligibility() {
    setChecking(true)
    setEligibility(null)
    setStorageReady(false)
    setError('')
    setRevision((previous) => previous + 1)
  }

  async function handleGenerate() {
    if (
      busyRef.current ||
      isLocalGenerationActive() ||
      generationBusy ||
      isCooldownActive() ||
      isGenerationActive(transcriptId) ||
      !eligibility?.eligible ||
      !storageReady ||
      pendingResponse
    ) {
      return
    }

    busyRef.current = true

    try {
      let existing

      try {
        existing = await getSavedStudyGuide(
          transcriptId,
        )
      } catch {
        setStorageReady(false)
        setError(
          'Unable to verify existing study-guide storage. ' +
          'Check storage before generating again.',
        )
        return
      }

      setSaved(existing !== null)

      if (
        isLocalGenerationActive() ||
        isCooldownActive()
      ) {
        setCooldownRemaining(
          getCooldownRemainingSeconds(),
        )
        return
      }

      const operations =
        eligibility.processing_limits
          .estimated_operations
          .maximum_logical_ai_operations

      const confirmed = window.confirm(
        existing !== null
          ? 'A saved study guide already exists. ' +
            'Generate a replacement? The existing guide ' +
            'will be preserved until the new guide is saved.'
          : `Generate an AI study guide? ` +
            `This lecture requires up to ${operations} ` +
            'logical AI operations and may take several minutes.',
      )

      if (!confirmed) return

      if (isCooldownActive()) {
        setCooldownRemaining(
          getCooldownRemainingSeconds(),
        )
        return
      }

      setRunning(true)
      setElapsed(0)
      setError('')
      setSuccess('')

      const response =
        await generateStudyGuide(transcriptId)

      pendingExpectedRecord.current = existing
      setPendingResponse(response)

      try {
        await saveStudyGuide(response, existing)

        setSaved(true)
        setPendingResponse(null)
        pendingExpectedRecord.current = null

        setSuccess(
          'Your AI study guide has been generated ' +
          'and saved successfully.',
        )
      } catch (error: unknown) {
        if (error instanceof StudyGuideConflictError) {
          setError(
            'The saved study guide changed during generation. ' +
            'Your generated response has been retained. ' +
            'Retry saving to review the current record.',
          )
        } else {
          setError(
            'Generation succeeded, but saving failed. ' +
            'Retry saving without generating again.',
          )
        }
      }
    } catch (error: unknown) {
      setCooldownRemaining(
        getCooldownRemainingSeconds(),
      )
      setError(describeGenerationError(error))
    } finally {
      busyRef.current = false
      setRunning(false)
    }
  }

  async function handleRetrySave() {
    if (!pendingResponse || busyRef.current) return

    busyRef.current = true
    setRunning(true)
    setError('')

    try {
      const current =
        await getSavedStudyGuide(transcriptId)

      let expected = pendingExpectedRecord.current

      if (!sameSavedStudyGuide(expected, current)) {
        const confirmed = window.confirm(
          current === null
            ? 'The previously saved study guide was deleted. ' +
              'Save the retained generated response as a new guide?'
            : 'The saved study guide has changed. ' +
              'Replace the current guide with your retained ' +
              'generated response?',
        )

        if (!confirmed) {
          setError(
            'Saving cancelled. Your generated response ' +
            'has been retained.',
          )
          return
        }

        expected = current
        pendingExpectedRecord.current = current
      }

      await saveStudyGuide(
        pendingResponse,
        expected,
      )

      setSaved(true)
      setPendingResponse(null)
      pendingExpectedRecord.current = null

      setSuccess('Your study guide has been saved.')
    } catch (error: unknown) {
      if (error instanceof StudyGuideConflictError) {
        setError(
          'The saved study guide changed again. ' +
          'Your generated response has been retained. ' +
          'Review the current record before retrying.',
        )
      } else {
        setError(
          'Saving is still unavailable. ' +
          'Keep this page open and try saving again.',
        )
      }
    } finally {
      busyRef.current = false
      setRunning(false)
    }
  }

  const limits =
    eligibility?.eligible
      ? eligibility.processing_limits
      : null

  return (
    <section
      className="lecture-panel generation-panel"
      aria-busy={running || checking}
    >
      <NavigationGuard
        active={running || pendingResponse !== null}
        hasUnsavedResponse={pendingResponse !== null}
      />

      <div className="gp-heading">
        <div className="gp-heading-icon">
          <Sparkles size={23} />
        </div>

        <div>
          <h2>AI study guide</h2>
          <p>
            Transform your lecture into structured
            academic learning material.
          </p>
        </div>
      </div>

      {checking && (
        <div className="gp-status" role="status">
          <Loader2 className="gp-spinner" size={18} />
          Checking processing eligibility...
        </div>
      )}

      {!checking && eligibility?.eligible && limits && (
        <>
          <div className="gp-eligible">
            <CheckCircle2 size={17} />
            Ready for AI processing
          </div>

          <div className="gp-statistics">
            <div>
              <span>Transcript span</span>
              <strong>
                {formatDuration(
                  limits.transcript_span_seconds,
                )}
              </strong>
            </div>

            <div>
              <span>Processing chunks</span>
              <strong>{limits.chunk_count}</strong>
            </div>

            <div>
              <span>Max. logical operations</span>
              <strong>
                {
                  limits.estimated_operations
                    .maximum_logical_ai_operations
                }
              </strong>
            </div>
          </div>
        </>
      )}

      {!checking &&
        eligibility &&
        !eligibility.eligible && (
          <div className="gp-warning" role="alert">
            <AlertCircle size={21} />

            <div>
              <strong>
                Lecture cannot be processed
              </strong>

              <p>
                {describeEligibility(eligibility)}
              </p>
            </div>
          </div>
        )}

      {running && (
        <div className="gp-progress" role="status">
          <Loader2
            className="gp-spinner"
            size={28}
          />

          <h3>
            {pendingResponse
              ? 'Saving study guide'
              : 'Generating study guide'}
          </h3>

          <div className="gp-timer">
            <Clock size={18} />
            {formatDuration(elapsed)}
          </div>

          <div className="gp-progress-track">
            <div />
          </div>

          <p>
            Please keep this page open.
            Processing may take several minutes.
          </p>

          <small>
            The timer shows elapsed time,
            not percentage completion.
          </small>
        </div>
      )}

      {generationBusy && !running && !pendingResponse &&
        cooldownRemaining === 0 && (
          <div
            className="gp-concurrency"
            role="status"
            data-testid="generation-busy"
          >
            <Clock size={22} />

            <div>
              <h3>Another AI generation is running</h3>
              <p>
                Please wait until the current operation
                finishes before generating another study guide.
                Generation will not restart automatically.
              </p>
            </div>
          </div>
      )}

      {cooldownRemaining > 0 && (
        <div
          className="gp-cooldown"
          data-testid="generation-cooldown"
        >
          <div className="gp-cooldown-heading">
            <Clock size={22} />

            <div>
              <h3>AI generation temporarily paused</h3>
              <p>
                Please wait before requesting another
                AI study guide.
              </p>
            </div>
          </div>

          <div
            className="gp-cooldown-timer"
            role="timer"
            aria-label="Generation cooldown remaining"
          >
            {formatDuration(cooldownRemaining)}
          </div>

          <p className="gp-cooldown-note">
            Generation becomes available when the waiting
            period ends. It will not restart automatically.
            Existing study guides remain accessible.
          </p>
        </div>
      )}

      {error && (
        <div className="gp-warning" role="alert">
          <AlertCircle size={20} />
          <p>{error}</p>
        </div>
      )}

      {success && (
        <div className="gp-success" role="status">
          <CheckCircle2 size={21} />
          <p>{success}</p>
        </div>
      )}

      {!running && (
        <div className="gp-actions">
          {pendingResponse ? (
            <button
              className="gp-primary"
              onClick={handleRetrySave}
            >
              Retry saving
            </button>
          ) : (
            <button
              className="gp-primary"
              disabled={
                checking ||
                !eligibility?.eligible ||
                !storageReady ||
                cooldownRemaining > 0 ||
                generationBusy ||
                isGenerationActive(transcriptId)
              }
              onClick={handleGenerate}
            >
              <Sparkles size={18} />

              {saved
                ? 'Regenerate study guide'
                : 'Generate study guide'}
            </button>
          )}

          {saved && (
            <Link
              className="gp-secondary"
              to="/study-guides"
            >
              <BookOpen size={17} />
              View saved study guides
            </Link>
          )}

          {!checking &&
            !pendingResponse &&
            (!eligibility || !storageReady) && (
              <button
                className="gp-secondary"
                onClick={refreshEligibility}
              >
                Retry eligibility check
              </button>
            )}
        </div>
      )}

      <p className="gp-note">
        AI-generated material should be checked
        against the original lecture. Logical operation
        estimates are not exact provider request counts.
      </p>
    </section>
  )
}
