import { z } from 'zod'

const count = z.number().int().nonnegative()

export const processingLimitsSchema = z.object({
  valid: z.literal(true),
  segment_count: count,
  original_segment_count: count,
  original_character_count: count,
  segment_character_count: count,
  first_timestamp_seconds: count,
  last_timestamp_seconds: count,
  transcript_span_seconds: count,
  chunk_minutes: z.number().int().positive(),
  chunk_count: count,

  estimated_operations: z.object({
    summarisation_operations: count,
    maximum_classification_operations: count,
    topic_grouping_operations: count,
    maximum_logical_ai_operations: count,
  }),

  limits: z.object({
    maximum_lecture_minutes: count,
    maximum_transcript_segments: count,
    maximum_transcript_characters: count,
    maximum_chunks: count,
    maximum_logical_ai_operations: count,
  }),
})

export const processingEligibilitySchema =
  z.discriminatedUnion('eligible', [
    z.object({
      transcript_id: z.string().min(1),
      eligible: z.literal(true),
      processing_limits: processingLimitsSchema,
      reason: z.null(),
    }),

    z.object({
      transcript_id: z.string().min(1),
      eligible: z.literal(false),
      processing_limits: z.null(),
      reason: z.object({
        code: z.string(),
        message: z.string(),
        limit: z.string().optional(),
        observed: count.optional(),
        maximum: count.optional(),
      }),
    }),
  ])

export type ProcessingEligibility =
  z.infer<typeof processingEligibilitySchema>

export type ProcessingLimits =
  z.infer<typeof processingLimitsSchema>
