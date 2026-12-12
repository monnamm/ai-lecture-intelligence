export interface TranscriptSegment {
  timestamp: string
  start_seconds: number
  text: string
}

export interface LectureMetadata {
  id: string
  lecture_title: string
  language: string
  segment_count: number
}

export interface Lecture extends LectureMetadata {
  original_transcript: string
  segments: TranscriptSegment[]
}

export interface LectureLibraryEntry extends LectureMetadata {
  added_at: string
}

export type UploadStatus =
  | 'idle'
  | 'uploading'
  | 'success'
  | 'error'
