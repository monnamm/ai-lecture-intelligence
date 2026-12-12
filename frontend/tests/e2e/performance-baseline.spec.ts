import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

import {
  legacyStudyGuide,
  seedStoredRecord,
} from '../helpers/studyGuideStorage'

const SAMPLE_COUNT = 5

async function collectMetrics(page: Page) {
  return page.evaluate(async () => {
    await document.fonts.ready

    const navigation = (
      performance.getEntriesByType('navigation')[0]
    ) as PerformanceNavigationTiming

    const resources = performance
      .getEntriesByType('resource')
      .map(
        (entry) =>
          entry as PerformanceResourceTiming,
      )

    const scripts = resources.filter(
      (entry) =>
        /\.m?js(?:\?|$)/.test(entry.name),
    )

    const styles = resources.filter(
      (entry) =>
        /\.css(?:\?|$)/.test(entry.name),
    )

    const fonts = resources.filter(
      (entry) =>
        /\.(woff2?|ttf|otf)(?:\?|$)/.test(
          entry.name,
        ),
    )

    const sum = (
      entries: PerformanceResourceTiming[],
      key:
        | 'transferSize'
        | 'encodedBodySize'
        | 'decodedBodySize',
    ) =>
      entries.reduce(
        (total, entry) => total + entry[key],
        0,
      )

    return {
      domContentLoaded:
        navigation.domContentLoadedEventEnd,

      load:
        navigation.loadEventEnd,

      measuredAt:
        performance.now(),

      scriptRequests: scripts.length,

      scriptTransferBytes:
        sum(scripts, 'transferSize'),

      scriptEncodedBytes:
        sum(scripts, 'encodedBodySize'),

      scriptDecodedBytes:
        sum(scripts, 'decodedBodySize'),

      cssRequests: styles.length,

      cssDecodedBytes:
        sum(styles, 'decodedBodySize'),

      fontRequests: fonts.length,

      fontDecodedBytes:
        sum(fonts, 'decodedBodySize'),

      scripts: scripts.map((entry) => ({
        name: new URL(entry.name).pathname,
        decodedBytes: entry.decodedBodySize,
      })),
    }
  })
}

function median(values: number[]) {
  const ordered = [...values].sort(
    (a, b) => a - b,
  )

  const middle = Math.floor(
    ordered.length / 2,
  )

  return ordered.length % 2
    ? ordered[middle]
    : (
        ordered[middle - 1] +
        ordered[middle]
      ) / 2
}

const scenarios = [
  {
    name: 'Dashboard',
    path: '/',
    savedGuide: false,
  },
  {
    name: 'Lectures',
    path: '/lectures',
    savedGuide: false,
  },
  {
    name: 'Lecture details',
    path: LECTURE_PATH,
    savedGuide: false,
  },
  {
    name: 'Study guides - empty',
    path: '/study-guides',
    savedGuide: false,
  },
  {
    name: 'Study guides - populated',
    path: '/study-guides',
    savedGuide: true,
  },
]

for (const scenario of scenarios) {
  test(
    `PERF-BASELINE: ${scenario.name}`,
    async ({ browser }, testInfo) => {
      const results: Awaited<
        ReturnType<typeof collectMetrics>
      >[] = []

      for (
        let sample = 0;
        sample < SAMPLE_COUNT;
        sample++
      ) {
        const context =
          await browser.newContext({
            baseURL: testInfo.project.use.baseURL,
          })

        try {
          const api =
            await installMockLectureApi(context)

          const page = await context.newPage()

          const errors: string[] = []

          page.on('pageerror', (error) => {
            errors.push(error.message)
          })

          // Disable the browser HTTP cache so each
          // measurement includes asset loading.

          const session =
            await context.newCDPSession(page)

          await session.send(
            'Network.enable',
          )

          await session.send(
            'Network.setCacheDisabled',
            { cacheDisabled: true },
          )

          if (scenario.savedGuide) {
            await page.goto('/')

            await seedStoredRecord(
              page,
              legacyStudyGuide(),
            )
          }

          await page.goto(scenario.path, {
            waitUntil: 'load',
          })

          await expect(
            page.locator('.app-shell'),
          ).toBeVisible()

          if (scenario.savedGuide) {
            await expect(
              page.getByRole('heading', {
                name: 'My study guides (1)',
                exact: true,
              }),
            ).toBeVisible()

            await expect(
              page.getByText(
                'Showing 14 of 14 concepts',
                { exact: true },
              ),
            ).toBeVisible()
          }

          await page.waitForLoadState(
            'networkidle',
          )

          const metrics =
            await collectMetrics(page)

          results.push(metrics)

          expect(errors).toEqual([])

          expect(
            api.counters.generation,
          ).toBe(0)

          expect(
            api.unexpectedRequests,
          ).toEqual([])

          expect(
            metrics.scriptDecodedBytes,
          ).toBeGreaterThan(0)
        } finally {
          await context.close()
        }
      }

      const fields = [
        'domContentLoaded',
        'load',
        'scriptRequests',
        'scriptTransferBytes',
        'scriptEncodedBytes',
        'scriptDecodedBytes',
        'cssRequests',
        'cssDecodedBytes',
        'fontRequests',
        'fontDecodedBytes',
      ] as const

      const summary = Object.fromEntries(
        fields.map((field) => [
          field,
          Number(
            median(
              results.map(
                (result) => result[field],
              ),
            ).toFixed(2),
          ),
        ]),
      )

      const report = {
        scenario: scenario.name,
        samples: SAMPLE_COUNT,
        median: summary,
        resources: results[0].scripts,
        measurements: results,
      }

      console.log(
        '\nPERFORMANCE BASELINE\n' +
        JSON.stringify({
          scenario: report.scenario,
          samples: report.samples,
          median: report.median,
          resources: report.resources,
        }, null, 2),
      )

      await testInfo.attach(
        'performance-baseline.json',
        {
          body: JSON.stringify(
            report,
            null,
            2,
          ),
          contentType: 'application/json',
        },
      )
    },
  )
}
