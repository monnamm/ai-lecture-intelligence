import type {
  LectureMetadata,
  LectureLibraryEntry,
} from '../types/lecture'

const STORAGE_KEY = 'lecture-intelligence.library.v1'

export function readLibrary(): LectureLibraryEntry[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)

    if (!raw) return []

    const data: unknown = JSON.parse(raw)

    if (!Array.isArray(data)) return []

    return data.filter(
      (entry): entry is LectureLibraryEntry =>
        typeof entry === 'object' &&
        entry !== null &&
        typeof entry.id === 'string' &&
        typeof entry.lecture_title === 'string' &&
        typeof entry.language === 'string' &&
        typeof entry.segment_count === 'number' &&
        typeof entry.added_at === 'string',
    )
  } catch {
    return []
  }
}

export function addToLibrary(
  lecture: LectureMetadata,
): LectureLibraryEntry[] {
  const library = readLibrary()

  const entry: LectureLibraryEntry = {
    id: lecture.id,
    lecture_title: lecture.lecture_title,
    language: lecture.language,
    segment_count: lecture.segment_count,
    added_at: new Date().toISOString(),
  }

  const updated = [
    entry,
    ...library.filter((item) => item.id !== entry.id),
  ]

  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify(updated),
  )

  return updated
}

export function removeFromLibrary(
  id: string,
): LectureLibraryEntry[] {
  const updated = readLibrary().filter(
    (lecture) => lecture.id !== id,
  )

  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify(updated),
  )

  return updated
}
