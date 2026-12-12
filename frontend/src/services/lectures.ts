import type { Lecture } from '../types/lecture'

const API_BASE = '/api'

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

async function readResponse(
  response: Response,
): Promise<unknown> {
  const data: unknown = await response.json().catch(() => null)

  if (!response.ok) {
    const detail =
      isRecord(data) && typeof data.detail === 'string'
        ? data.detail
        : `Request failed (${response.status})`

    throw new Error(detail)
  }

  return data
}

function isLecture(value: unknown): value is Lecture {
  if (!isRecord(value)) return false

  return (
    typeof value.id === 'string' &&
    typeof value.lecture_title === 'string' &&
    typeof value.language === 'string' &&
    typeof value.original_transcript === 'string' &&
    typeof value.segment_count === 'number' &&
    Array.isArray(value.segments) &&
    value.segment_count === value.segments.length &&
    value.segments.every(
      (segment: unknown) =>
        isRecord(segment) &&
        typeof segment.timestamp === 'string' &&
        typeof segment.start_seconds === 'number' &&
        typeof segment.text === 'string',
    )
  )
}

export async function getLecture(
  id: string,
  signal?: AbortSignal,
): Promise<Lecture> {
  const response = await fetch(
    `${API_BASE}/transcripts/${encodeURIComponent(id)}`,
    { signal },
  )

  const data = await readResponse(response)

  if (!isLecture(data)) {
    throw new Error('Unexpected lecture response structure.')
  }

  return data
}

export async function uploadLecture(
  file: File,
): Promise<Lecture> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(
    `${API_BASE}/transcripts/upload`,
    {
      method: 'POST',
      body: formData,
    },
  )

  const data = await readResponse(response)

  if (!isRecord(data)) {
    throw new Error('Unexpected upload response.')
  }

  const id =
    typeof data.transcript_id === 'string'
      ? data.transcript_id
      : typeof data.id === 'string'
        ? data.id
        : null

  if (!id) {
    throw new Error('Upload response did not contain a lecture ID.')
  }

  return getLecture(id)
}
