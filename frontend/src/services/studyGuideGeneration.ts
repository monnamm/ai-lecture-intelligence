import {
  processingEligibilitySchema,
} from '../types/processingEligibility'

import type {
  ProcessingEligibility,
} from '../types/processingEligibility'

import type {
  StudyGuideResponse,
} from '../types/studyGuide'

import {
  validateStudyGuide,
} from './studyGuideValidation'

import {
  activateCooldown,
  assertGenerationAllowed,
} from './generationCooldown'

import {
  withExclusiveGeneration,
} from './generationConcurrency'

const API_BASE = '/api'

const activeGenerations = new Set<string>()

export class StudyGuideApiError extends Error {
  readonly status: number
  readonly retryAfter: string | null

  constructor(
    message: string,
    status: number,
    retryAfter: string | null = null,
  ) {
    super(message)

    this.name = 'StudyGuideApiError'
    this.status = status
    this.retryAfter = retryAfter
  }
}

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

async function readResponse(
  response: Response,
): Promise<unknown> {
  const data: unknown =
    await response.json().catch(() => null)

  if (!response.ok) {
    const detail = isRecord(data)
      ? data.detail
      : null

    const message =
      typeof detail === 'string'
        ? detail
        : isRecord(detail) &&
            typeof detail.message === 'string'
          ? detail.message
          : `Request failed (${response.status}).`

    throw new StudyGuideApiError(
      message,
      response.status,
      response.headers.get('Retry-After'),
    )
  }

  return data
}

function transcriptUrl(transcriptId: string): string {
  if (!transcriptId.trim()) {
    throw new Error('A transcript ID is required.')
  }

  return (
    `${API_BASE}/transcripts/` +
    encodeURIComponent(transcriptId)
  )
}

export async function getProcessingEligibility(
  transcriptId: string,
  signal?: AbortSignal,
): Promise<ProcessingEligibility> {
  const response = await fetch(
    `${transcriptUrl(transcriptId)}/processing-eligibility`,
    { signal, cache: 'no-store' },
  )

  const data = await readResponse(response)

  const validated =
    processingEligibilitySchema.parse(data)

  if (validated.transcript_id !== transcriptId) {
    throw new Error('Eligibility transcript identity mismatch.')
  }

  return validated
}

export function isGenerationActive(
  transcriptId: string,
): boolean {
  return activeGenerations.has(transcriptId)
}

export async function generateStudyGuide(
  transcriptId: string,
): Promise<StudyGuideResponse> {
  if (activeGenerations.has(transcriptId)) {
    throw new Error(
      'Study-guide generation is already running.',
    )
  }

  return withExclusiveGeneration(async () => {
    assertGenerationAllowed()

    activeGenerations.add(transcriptId)

    try {
      const eligibility =
        await getProcessingEligibility(transcriptId)

      if (!eligibility.eligible) {
        throw new StudyGuideApiError(
          eligibility.reason.message,
          413,
        )
      }

      assertGenerationAllowed()

      const response = await fetch(
        `${transcriptUrl(transcriptId)}/study-guide`,
        {
          method: 'POST',
        },
      )

      const data = await readResponse(response)

      const validated = validateStudyGuide(data)

      if (validated.transcript_id !== transcriptId) {
        throw new Error(
          'Generated study-guide identity mismatch.',
        )
      }

      return validated
    } catch (error) {
      if (
        error instanceof StudyGuideApiError &&
        (error.status === 429 || error.status === 503)
      ) {
        activateCooldown(error.retryAfter)
      }

      throw error
    } finally {
      activeGenerations.delete(transcriptId)
    }
  })
}
