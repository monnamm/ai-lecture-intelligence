import {
  GenerationBusyError,
} from '../services/generationConcurrency'

import type {
  ProcessingEligibility,
} from '../types/processingEligibility'

import {
  StudyGuideApiError,
} from '../services/studyGuideGeneration'

export function formatDuration(seconds: number): string {
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const remaining = Math.floor(seconds % 60)

  return [
    hours > 0 ? `${hours}h` : '',
    minutes > 0 ? `${minutes}m` : '',
    `${remaining}s`,
  ].filter(Boolean).join(' ')
}

export function describeEligibility(
  eligibility: ProcessingEligibility,
): string {
  if (eligibility.eligible) {
    return 'This lecture is within all processing limits.'
  }

  const reason = eligibility.reason

  if (
    reason.limit === 'last_timestamp_seconds' &&
    reason.observed !== undefined &&
    reason.maximum !== undefined
  ) {
    return (
      `The last transcript timestamp is ` +
      `${formatDuration(reason.observed)}. ` +
      `The maximum supported timestamp is ` +
      `${formatDuration(reason.maximum)}. ` +
      'Please split the lecture into shorter parts ' +
      'with timestamps starting from zero.'
    )
  }

  if (reason.limit === 'transcript_segments') {
    return (
      'This lecture contains too many transcript segments. ' +
      'Please split it into smaller lectures.'
    )
  }

  if (reason.limit === 'transcript_characters') {
    return (
      'The transcript exceeds the supported text size. ' +
      'Please split it into smaller lectures.'
    )
  }

  if (reason.code === 'invalid_transcript') {
    return (
      'The transcript contains invalid processing data. ' +
      'Please check its timestamps and content.'
    )
  }

  return reason.message
}

export function describeGenerationError(
  error: unknown,
): string {
  if (error instanceof GenerationBusyError) {
    return (
      'Another AI generation is already running. ' +
      'Please try again after it finishes.'
    )
  }

  if (error instanceof StudyGuideApiError) {
    if (error.status === 409) {
      return (
        'The server is already processing another AI request. ' +
        'Please try again after it finishes.'
      )
    }

    switch (error.status) {
      case 404:
        return 'The lecture could not be found.'

      case 413:
        return (
          'This lecture does not meet the processing limits. ' +
          error.message
        )

      case 422:
        return 'The lecture contains invalid transcript data.'

      case 429:
      case 503:
        return (
          'The AI service is temporarily unavailable. ' +
          'Please wait before trying again. ' +
          'Previously saved processing checkpoints may be reused.'
        )

      case 502:
        return (
          'The AI response could not be processed successfully. ' +
          'Please try again later.'
        )

      case 500:
        return (
          'The backend encountered an internal error. ' +
          'Please check the server logs.'
        )

      default:
        return error.message
    }
  }

  if (error instanceof TypeError) {
    return (
      'Communication with the backend failed. ' +
      'Check the server before retrying. ' +
      'Processing may still be running on the backend.'
    )
  }

  return error instanceof Error
    ? error.message
    : 'An unexpected generation error occurred.'
}
