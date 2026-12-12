import type { Lecture } from '../types/lecture'

export function findTranscriptEvidence(
  segments: Lecture['segments'],
  timestamp: string,
  contextSize = 2,
) {
  const matches = segments
    .map((segment, index) => ({ segment, index }))
    .filter(({ segment }) => segment.timestamp === timestamp)

  if (matches.length === 0) {
    return {
      found: false,
      matchCount: 0,
      excerpts: [],
    }
  }

  const indices = new Set<number>()

  for (const match of matches) {
    const start = Math.max(0, match.index - contextSize)
    const end = Math.min(
      segments.length - 1,
      match.index + contextSize,
    )

    for (let index = start; index <= end; index++) {
      indices.add(index)
    }
  }

  const excerpts = [...indices]
    .sort((a, b) => a - b)
    .map((index) => ({
      ...segments[index],
      index,
      isMatch: segments[index].timestamp === timestamp,
    }))

  return {
    found: true,
    matchCount: matches.length,
    excerpts,
  }
}
