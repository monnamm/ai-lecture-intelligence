import { getLecture } from './lectures'
import type { Lecture } from '../types/lecture'

let cachedId: string | null = null
let cachedRequest: Promise<Lecture> | null = null

export function getEvidenceLecture(
  transcriptId: string,
): Promise<Lecture> {
  if (cachedId === transcriptId && cachedRequest) {
    return cachedRequest
  }

  const request = getLecture(transcriptId)
    .then((lecture) => {
      if (lecture.id !== transcriptId) {
        throw new Error('Transcript identity mismatch.')
      }

      return lecture
    })
    .catch((error: unknown) => {
      if (cachedRequest === request) {
        cachedId = null
        cachedRequest = null
      }

      throw error
    })

  cachedId = transcriptId
  cachedRequest = request

  return request
}
