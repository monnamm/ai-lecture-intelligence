import { test as base, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

import {
  legacyStudyGuide,
  seedStoredRecord,
} from '../helpers/studyGuideStorage'

const test = base.extend<{ isolatedApi: void }>({
  isolatedApi: [
    async ({ context }, use) => {
      const api = await installMockLectureApi(context)

      await use()

      expect(api.counters.generation).toBe(0)
      expect(api.unexpectedRequests).toEqual([])
    },
    { auto: true },
  ],
})

interface ResourceBudget {
  javascript: number
  transfer: number
  css: number
  mathematics: boolean
}

async function collectResources(page: Page) {
  return page.evaluate(async () => {
    await document.fonts.ready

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
        | 'decodedBodySize'
        | 'transferSize',
    ) =>
      entries.reduce(
        (total, entry) => total + entry[key],
        0,
      )

    return {
      javascriptBytes:
        sum(scripts, 'decodedBodySize'),

      transferBytes:
        sum(scripts, 'transferSize'),

      cssBytes:
        sum(styles, 'decodedBodySize'),

      fontBytes:
        sum(fonts, 'decodedBodySize'),

      scripts: scripts.map(
        (entry) => entry.name,
      ),

      styles: styles.map(
        (entry) => entry.name,
      ),

      fonts: fonts.map(
        (entry) => entry.name,
      ),

      mathematicalAssets: resources
        .map((entry) => entry.name)
        .filter((name) =>
          /MathExpression-|KaTeX_/i.test(name),
        ),
    }
  })
}

async function disableCache(page: Page) {
  const session = await page.context()
    .newCDPSession(page)

  await session.send('Network.enable')

  await session.send(
    'Network.setCacheDisabled',
    { cacheDisabled: true },
  )
}

async function verifyBudget(
  page: Page,
  budget: ResourceBudget,
) {
  await page.waitForLoadState('networkidle')

  const resources =
    await collectResources(page)

  console.log(
    JSON.stringify({
      path: new URL(page.url()).pathname,
      javascriptBytes: resources.javascriptBytes,
      transferBytes: resources.transferBytes,
      cssBytes: resources.cssBytes,
      fontBytes: resources.fontBytes,
      mathematicalAssets:
        resources.mathematicalAssets.length,
    }, null, 2),
  )

  expect(
    resources.javascriptBytes,
  ).toBeGreaterThan(0)

  expect(
    resources.transferBytes,
  ).toBeGreaterThan(0)

  expect(
    resources.javascriptBytes,
  ).toBeLessThanOrEqual(
    budget.javascript,
  )

  expect(
    resources.transferBytes,
  ).toBeLessThanOrEqual(
    budget.transfer,
  )

  expect(
    resources.cssBytes,
  ).toBeLessThanOrEqual(
    budget.css,
  )

  if (budget.mathematics) {
    expect(
      resources.scripts.some(
        (name) => /MathExpression-/.test(name),
      ),
    ).toBe(true)

    expect(
      resources.fontBytes,
    ).toBeGreaterThan(0)
  } else {
    expect(
      resources.mathematicalAssets,
    ).toEqual([])
  }

  expect(
    resources.scripts.some(
      (name) => /MathLab-/i.test(name),
    ),
  ).toBe(false)

  return resources
}

async function expectWorkspace(page: Page) {
  await expect(
    page.locator('.app-shell'),
  ).toBeVisible()

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)
}

async function expectSavedGuide(page: Page) {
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

async function seedGuide(
  page: Page,
  mathematics: boolean,
) {
  await page.goto('/')

  const record = legacyStudyGuide()

  const sections =
    record.response.study_guide.sections

  let index = 0

  for (const section of sections) {
    for (const concept of section.concepts) {
      index++

      concept.concept =
        `Synthetic concept ${index}`

      concept.explanation =
        `Ordinary explanation ${index}.`

      concept.classification_reasoning =
        'Synthetic classification evidence.'
    }
  }

  if (mathematics) {
    sections[0].concepts[0].explanation =
      'Inline mathematics $x^2 + y^2$ ' +
      'and display mathematics ' +
      '$$\\frac{a}{b}$$.'
  }

  await seedStoredRecord(page, record)
}

test.beforeEach(async ({ page }) => {
  await disableCache(page)
})

test('PB-01: dashboard stays within performance budget', async ({
  page,
}) => {
  await page.goto('/')
  await expectWorkspace(page)

  const resources = await verifyBudget(page, {
    javascript: 450_000,
    transfer: 150_000,
    css: 20_000,
    mathematics: false,
  })

  expect(
    resources.scripts.some(
      (name) =>
        /\/assets\/(?:Lectures|LectureDetails|StudyGuides)-/.test(
          name,
        ),
    ),
  ).toBe(false)
})

test('PB-02: lecture library stays within performance budget', async ({
  page,
}) => {
  await page.goto('/lectures')
  await expectWorkspace(page)

  await expect(
    page.getByRole('heading', {
      name: 'Loading page...',
      exact: true,
    }),
  ).toHaveCount(0)

  await verifyBudget(page, {
    javascript: 460_000,
    transfer: 155_000,
    css: 20_000,
    mathematics: false,
  })
})

test('PB-03: lecture details stay within performance budget', async ({
  page,
}) => {
  await page.goto(LECTURE_PATH)
  await expectWorkspace(page)

  await expect(
    page.getByText('Ready for AI processing'),
  ).toBeVisible()

  await verifyBudget(page, {
    javascript: 475_000,
    transfer: 160_000,
    css: 25_000,
    mathematics: false,
  })
})

test('PB-04: empty study-guide library avoids KaTeX', async ({
  page,
}) => {
  await page.goto('/study-guides')
  await expectWorkspace(page)

  await expect(
    page.getByRole('heading', {
      name: 'My study guides (0)',
      exact: true,
    }),
  ).toBeVisible()

  await verifyBudget(page, {
    javascript: 475_000,
    transfer: 160_000,
    css: 30_000,
    mathematics: false,
  })
})

test('PB-05: plain-text study guides avoid KaTeX', async ({
  page,
}) => {
  await seedGuide(page, false)

  await page.goto('/study-guides')
  await expectSavedGuide(page)

  await expect(
    page.locator('.sg-concept'),
  ).toHaveCount(14)

  await verifyBudget(page, {
    javascript: 475_000,
    transfer: 160_000,
    css: 30_000,
    mathematics: false,
  })
})

test('PB-06: mathematical study guides load renderer on demand', async ({
  page,
}) => {
  await seedGuide(page, true)

  await page.goto('/study-guides')
  await expectSavedGuide(page)

  await expect(
    page.locator('.math-inline .katex'),
  ).toBeVisible()

  await expect(
    page.locator('.math-display .katex'),
  ).toBeVisible()

  await verifyBudget(page, {
    javascript: 750_000,
    transfer: 240_000,
    css: 65_000,
    mathematics: true,
  })
})

test('PB-07: Math Lab is unavailable in production', async ({
  page,
}) => {
  await page.goto('/math-lab')
  await expectWorkspace(page)

  await expect(
    page.getByRole('heading', {
      name: 'Page not found',
      exact: true,
    }),
  ).toBeVisible()

  await verifyBudget(page, {
    javascript: 450_000,
    transfer: 150_000,
    css: 20_000,
    mathematics: false,
  })
})
