import { z } from 'zod'

const timestamp = z.string().regex(
  /^\d{2}:[0-5]\d:[0-5]\d$/,
)

const count = z.number().int().nonnegative()
const nonempty = z.string().trim().min(1)

const classification = z.enum([
  'explained',
  'mentioned',
  'uncertain',
])

const conceptSchema = z.object({
  concept_id: nonempty,
  concept: nonempty,
  explanation: nonempty,
  timestamp,
  source_chunk: z.number().int().positive(),
  classification,
  classification_reasoning: z.string(),
  evidence_timestamp: timestamp.nullable(),
})

const sectionSchema = z.object({
  section_id: nonempty,
  title: nonempty,
  concept_count: count,
  start_timestamp: timestamp,
  last_concept_timestamp: timestamp,
  concepts: z.array(conceptSchema).min(1),
})

const integritySchema = z.object({
  valid: z.literal(true),
  expected_concepts: count,
  retained_concepts: count,
  missing_concepts: z.literal(0),
  unknown_concepts: z.literal(0),
  duplicate_concepts: z.literal(0),
  modified_concept_records: z.literal(0),
  concept_retention: z.literal(1),
})

const chunkSchema = z.object({
  chunk_id: z.number().int().positive(),
  start_timestamp: timestamp,
  end_timestamp: timestamp,
  segment_count: count,
  lecture_summary: nonempty,
  key_concepts: z.array(z.object({
    concept: nonempty,
    explanation: nonempty,
    timestamp,
  })),
  processing_time_seconds: z.number().nonnegative(),
})

const guideSchema = z.object({
  pipeline_version: nonempty,
  status: z.literal('success'),
  model: nonempty,
  configuration: nonempty,
  transcript: z.object({
    segment_count: count,
    first_timestamp: timestamp,
    last_timestamp: timestamp,
  }),
  chunk_count: count,
  chunk_summaries: z.array(chunkSchema),
  total_concepts: count,
  classification_counts: z.object({
    explained: count,
    mentioned: count,
    uncertain: count,
  }),
  section_count: count,
  sections: z.array(sectionSchema),
  validation: z.object({
    all_concept_timestamps_valid: z.literal(true),
    all_non_null_evidence_timestamps_valid: z.literal(true),
    validated_concepts: count,
    missing_evidence_count: count,
    concept_integrity: integritySchema,
  }),
  processing_metadata: z.object({
    merger_version: nonempty,
    merger_method: nonempty,
    total_processing_time_seconds: z.number().nonnegative(),
  }),
})

const responseSchema = z.object({
  transcript_id: z.uuid(),
  lecture_title: nonempty,
  language: nonempty,
  processing_limits: z.record(z.string(), z.unknown()),
  study_guide: guideSchema,
})

export function validateStudyGuide(input: unknown) {
  const result = responseSchema.safeParse(input)

  if (!result.success) {
    const issue = result.error.issues[0]

    throw new Error(
      `Invalid study guide: ${issue.path.join('.')} — ${issue.message}`,
    )
  }

  const data = result.data
  const guide = data.study_guide
  const concepts = guide.sections.flatMap(
    (section) => section.concepts,
  )

  function require(condition: boolean, message: string) {
    if (!condition) {
      throw new Error(message)
    }
  }

  require(
    guide.sections.length === guide.section_count,
    'Section count mismatch.',
  )

  require(
    concepts.length === guide.total_concepts,
    'Concept count mismatch.',
  )

  require(
    guide.chunk_summaries.length === guide.chunk_count,
    'Chunk count mismatch.',
  )

  require(
    new Set(concepts.map((c) => c.concept_id)).size
      === concepts.length,
    'Duplicate concept IDs detected.',
  )

  require(
    new Set(guide.sections.map((s) => s.section_id)).size
      === guide.sections.length,
    'Duplicate section IDs detected.',
  )

  const chunkIds = new Set(
    guide.chunk_summaries.map((chunk) => chunk.chunk_id),
  )

  require(
    chunkIds.size === guide.chunk_count,
    'Duplicate chunk IDs detected.',
  )

  for (const section of guide.sections) {
    require(
      section.concepts.length === section.concept_count,
      `Concept count mismatch in ${section.section_id}.`,
    )
  }

  for (const concept of concepts) {
    require(
      chunkIds.has(concept.source_chunk),
      `Unknown source chunk for ${concept.concept_id}.`,
    )

    for (const time of [
      concept.timestamp,
      concept.evidence_timestamp,
    ]) {
      if (time !== null) {
        require(
          time >= guide.transcript.first_timestamp &&
          time <= guide.transcript.last_timestamp,
          `Timestamp outside transcript range: ${time}.`,
        )
      }
    }
  }

  for (const label of classification.options) {
    require(
      concepts.filter((c) => c.classification === label).length
        === guide.classification_counts[label],
      `Classification count mismatch: ${label}.`,
    )
  }

  const integrity = guide.validation.concept_integrity

  require(
    integrity.expected_concepts === concepts.length &&
    integrity.retained_concepts === concepts.length &&
    guide.validation.validated_concepts === concepts.length,
    'Concept integrity count mismatch.',
  )

  require(
    concepts.filter((c) => c.evidence_timestamp === null).length
      === guide.validation.missing_evidence_count,
    'Missing evidence count mismatch.',
  )

  return data
}
