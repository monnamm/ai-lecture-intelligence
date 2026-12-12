export type ConceptClassification =
  | 'explained'
  | 'mentioned'
  | 'uncertain'

export interface StudyGuideConcept {
  concept_id: string
  concept: string
  explanation: string
  timestamp: string
  source_chunk: number
  classification: ConceptClassification
  classification_reasoning: string
  evidence_timestamp: string | null
}

export interface StudyGuideSection {
  section_id: string
  title: string
  concept_count: number
  start_timestamp: string
  last_concept_timestamp: string
  concepts: StudyGuideConcept[]
}

export interface ClassificationCounts {
  explained: number
  mentioned: number
  uncertain: number
}

export interface ConceptIntegrity {
  valid: boolean
  expected_concepts: number
  retained_concepts: number
  missing_concepts: number
  unknown_concepts: number
  duplicate_concepts: number
  modified_concept_records: number
  concept_retention: number
}

export interface StudyGuideValidation {
  all_concept_timestamps_valid: boolean
  all_non_null_evidence_timestamps_valid: boolean
  validated_concepts: number
  missing_evidence_count: number
  concept_integrity: ConceptIntegrity
}

export interface ChunkSummary {
  chunk_id: number
  start_timestamp: string
  end_timestamp: string
  segment_count: number
  lecture_summary: string
  key_concepts: {
    concept: string
    explanation: string
    timestamp: string
  }[]
  processing_time_seconds: number
}

export interface StudyGuide {
  pipeline_version: string
  status: string
  model: string
  configuration: string
  transcript: {
    segment_count: number
    first_timestamp: string
    last_timestamp: string
  }
  chunk_count: number
  chunk_summaries: ChunkSummary[]
  total_concepts: number
  classification_counts: ClassificationCounts
  section_count: number
  sections: StudyGuideSection[]
  validation: StudyGuideValidation
  processing_metadata: {
    merger_version: string
    merger_method: string
    total_processing_time_seconds: number
  }
}

export interface StudyGuideResponse {
  transcript_id: string
  lecture_title: string
  language: string
  processing_limits: Record<string, unknown>
  study_guide: StudyGuide
}
