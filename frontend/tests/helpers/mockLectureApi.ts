import { readFileSync } from 'node:fs'
import type { BrowserContext } from '@playwright/test'

export const LECTURE_ID =
  '00000000-0000-4000-8000-000000000101'

export const LECTURE_PATH =
  `/lectures/${LECTURE_ID}`

export const SECOND_LECTURE_ID =
  '00000000-0000-4000-8000-000000000002'

export const SECOND_LECTURE_PATH =
  `/lectures/${SECOND_LECTURE_ID}`

function readFixture(name: string) {
  return JSON.parse(
    readFileSync(
      new URL(
        `../fixtures/${name}`,
        import.meta.url,
      ),
      'utf8',
    ),
  )
}

export type GenerationScenario =
  | 'success'
  | 'replacement-success'
  | 'delayed'
  | 'controlled'
  | 'invalid-response'
  | 'identity-mismatch'
  | 'service-unavailable'
  | 'network-failure'
  | 'server-busy'

interface MockOptions {
  scenario?: GenerationScenario
  delayMs?: number
  eligible?: boolean
  failureStatus?: 429 | 503
  retryAfter?: string | null
  multipleLectures?: boolean
}

export async function installMockLectureApi(
  context: BrowserContext,
  options: MockOptions = {},
) {
  const lecture = readFixture(
    'automata_lecture.json',
  )

  const eligibility = readFixture(
    'automata_eligibility.json',
  )

  const guide = readFixture(
    'automata_study_guide.json',
  )

  const secondLecture = options.multipleLectures
    ? readFixture('concurrency_lecture_b.json')
    : null

  const secondEligibility = options.multipleLectures
    ? readFixture('concurrency_eligibility_b.json')
    : null

  const secondGuide = options.multipleLectures
    ? readFixture('concurrency_study_guide_b.json')
    : null

  const generationRequests: string[] = []

  const counters = {
    health: 0,
    lecture: 0,
    eligibility: 0,
    generation: 0,
    blocked: 0,
  }

  let scenario = options.scenario ?? 'success'

  let releaseControlledResponse:
    (() => void) | null = null

  const unexpectedRequests: string[] = []

  await context.route('**/api/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const method = request.method()
    const path = url.pathname

    const secondPath =
      `/api/transcripts/${SECOND_LECTURE_ID}`

    const isSecond =
      options.multipleLectures === true &&
      (
        path === secondPath ||
        path.startsWith(`${secondPath}/`)
      )

    const currentId = isSecond
      ? SECOND_LECTURE_ID
      : LECTURE_ID

    const transcriptPath =
      `/api/transcripts/${currentId}`

    const currentLecture = isSecond
      ? secondLecture
      : lecture

    const currentEligibility = isSecond
      ? secondEligibility
      : eligibility

    const currentGuide = isSecond
      ? secondGuide
      : guide

    if (path === '/api/health' && method === 'GET') {
      counters.health++

      await route.fulfill({
        status: 200,
        json: {
          status: 'ok',
          service: 'AI Lecture Intelligence',
          version: '0.1.0',
        },
      })

      return
    }

    if (path === transcriptPath && method === 'GET') {
      counters.lecture++

      await route.fulfill({
        status: 200,
        json: currentLecture,
      })

      return
    }

    if (
      path === `${transcriptPath}/processing-eligibility` &&
      method === 'GET'
    ) {
      counters.eligibility++

      await route.fulfill({
        status: 200,
        json: options.eligible === false
          ? {
              transcript_id: currentId,
              eligible: false,
              processing_limits: null,
              reason: {
                code: 'processing_limit_exceeded',
                limit: 'last_timestamp_seconds',
                observed: 10198,
                maximum: 7200,
                message: 'Lecture exceeds duration limit.',
              },
            }
          : currentEligibility,
      })

      return
    }

    if (
      path === `${transcriptPath}/study-guide` &&
      method === 'POST'
    ) {
      counters.generation++
      generationRequests.push(currentId)

      if (options.eligible === false) {
        unexpectedRequests.push(
          'Generation requested for ineligible lecture',
        )

        await route.fulfill({
          status: 413,
          json: {
            detail: 'Lecture exceeds processing limits.',
          },
        })

        return
      }

      switch (scenario) {
        case 'controlled': {
          await new Promise<void>((resolve) => {
            releaseControlledResponse = resolve
          })

          releaseControlledResponse = null

          await route.fulfill({
            status: 200,
            json: currentGuide,
          })

          return
        }

        case 'delayed':
          await new Promise<void>((resolve) => {
            setTimeout(
              resolve,
              options.delayMs ?? 2500,
            )
          })

          await route.fulfill({
            status: 200,
            json: currentGuide,
          })

          return

        case 'invalid-response':
          await route.fulfill({
            status: 200,
            json: {
              transcript_id: currentId,
              study_guide: {
                status: 'success',
              },
            },
          })

          return

        case 'identity-mismatch':
          await route.fulfill({
            status: 200,
            json: {
              ...currentGuide,
              transcript_id:
                '00000000-0000-4000-8000-000000000001',
            },
          })

          return

        case 'service-unavailable':
          await route.fulfill({
            status: options.failureStatus ?? 503,
            headers: options.retryAfter === null
              ? {}
              : {
                  'Retry-After':
                    options.retryAfter ?? '60',
                },
            json: {
              detail:
                'AI service temporarily unavailable.',
            },
          })

          return

        case 'server-busy':
          await route.fulfill({
            status: 409,
            json: {
              detail: {
                code: 'ai_processing_busy',
                message: 'Another AI operation is running.',
              },
            },
          })

          return

        case 'network-failure':
          await route.abort('failed')
          return

        case 'replacement-success': {
          const replacement = structuredClone(currentGuide)

          replacement.study_guide.sections[0].concepts[0].explanation +=
            ' [ATOMIC REPLACEMENT TEST]'

          await route.fulfill({
            status: 200,
            json: replacement,
          })

          return
        }

        case 'success':
          await route.fulfill({
            status: 200,
            json: currentGuide,
          })

          return
      }
    }

    counters.blocked++

    unexpectedRequests.push(`${method} ${path}`)

    await route.abort('blockedbyclient')
  })

  return {
    counters,
    unexpectedRequests,
    generationRequests,

    isGenerationHeld() {
      return releaseControlledResponse !== null
    },

    releaseGeneration() {
      if (!releaseControlledResponse) {
        throw new Error(
          'No controlled generation is waiting.',
        )
      }

      releaseControlledResponse()
    },

    setScenario(next: GenerationScenario) {
      scenario = next
    },
  }
}
