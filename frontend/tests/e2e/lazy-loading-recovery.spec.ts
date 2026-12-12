import { test as base, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
} from '../helpers/mockLectureApi'

import {
  legacyStudyGuide,
  seedStoredRecord,
  readStoredRecords,
} from '../helpers/studyGuideStorage'

const STUDY_GUIDES_CHUNK =
  /\/assets\/StudyGuides-[^/]+\.js(?:\?.*)?$/

const MATH_CHUNK =
  /\/assets\/MathExpression-[^/]+\.js(?:\?.*)?$/

const INLINE_EXPRESSION = '$x^2 + y^2$'
const DISPLAY_EXPRESSION =
  '$$\\frac{a}{b}$$'

const INVALID_EXPRESSION =
  '$\\notARealLatexCommand$'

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

function createGate() {
  let release!: () => void

  const promise = new Promise<void>((resolve) => {
    release = resolve
  })

  return { promise, release }
}

async function expectRouteFailure(page: Page) {
  await expect(
    page.getByRole('heading', {
      name: 'Unable to load this page',
      exact: true,
    }),
  ).toBeVisible()
}

async function expectGuide(page: Page) {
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
  mode: 'plain' | 'math' | 'invalid' = 'math',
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

  const first = sections[0].concepts[0]

  if (mode === 'math') {
    first.explanation =
      `Inline example ${INLINE_EXPRESSION} ` +
      `and display example ${DISPLAY_EXPRESSION}.`
  }

  if (mode === 'invalid') {
    first.explanation =
      `Invalid example ${INVALID_EXPRESSION}.`
  }

  await seedStoredRecord(page, record)

  return record
}

test('LR-01: delayed route shows loading feedback', async ({
  page,
}) => {
  const gate = createGate()
  let requests = 0

  await page.route(
    STUDY_GUIDES_CHUNK,
    async (route) => {
      requests++
      await gate.promise
      await route.continue()
    },
  )

  try {
    await page.goto('/study-guides', {
      waitUntil: 'domcontentloaded',
    })

    await expect(
      page.getByRole('heading', {
        name: 'Loading page...',
        exact: true,
      }),
    ).toBeVisible()

    await expect(
      page.locator('.sidebar'),
    ).toBeVisible()

    expect(requests).toBeGreaterThan(0)
  } finally {
    gate.release()
  }

  await expect(
    page.getByRole('heading', {
      name: 'Loading page...',
      exact: true,
    }),
  ).toHaveCount(0)

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)
})

test('LR-02: failed route displays recovery interface', async ({
  page,
}) => {
  let failures = 0

  await page.route(
    STUDY_GUIDES_CHUNK,
    async (route) => {
      failures++
      await route.abort('failed')
    },
  )

  await page.goto('/study-guides')
  await expectRouteFailure(page)

  expect(failures).toBeGreaterThan(0)

  await expect(
    page.getByRole('button', {
      name: 'Reload page',
      exact: true,
    }),
  ).toBeVisible()

  await expect(
    page.getByText(
      'Reloading may discard unsaved changes.',
      { exact: true },
    ),
  ).toBeVisible()
})

test('LR-03: sidebar remains available after route failure', async ({
  page,
}) => {
  await page.route(
    STUDY_GUIDES_CHUNK,
    (route) => route.abort('failed'),
  )

  await page.goto('/study-guides')
  await expectRouteFailure(page)

  const sidebar = page.locator('.sidebar')

  await expect(sidebar).toBeVisible()

  for (const name of [
    'Overview',
    'My lectures',
    'Study guides',
  ]) {
    await expect(
      sidebar.getByRole('link', {
        name,
        exact: true,
      }),
    ).toBeVisible()
  }

  await expect(
    page.locator('.topbar'),
  ).toBeVisible()
})

test('LR-04: healthy navigation clears route failure', async ({
  page,
}) => {
  await page.route(
    STUDY_GUIDES_CHUNK,
    (route) => route.abort('failed'),
  )

  await page.goto('/study-guides')
  await expectRouteFailure(page)

  await page.getByRole('link', {
    name: 'Return to overview',
    exact: true,
  }).click()

  await expect(page).toHaveURL(/\/$/)

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)

  await page.locator('.sidebar')
    .getByRole('link', {
      name: 'My lectures',
      exact: true,
    }).click()

  await expect(page).toHaveURL(/\/lectures$/)

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)

  await expect(
    page.getByRole('heading', {
      name: 'Loading page...',
      exact: true,
    }),
  ).toHaveCount(0)
})

test('LR-05: manual reload restores temporarily unavailable route', async ({
  page,
}) => {
  const record = await seedGuide(page)

  await page.route(
    STUDY_GUIDES_CHUNK,
    (route) => route.abort('failed'),
  )

  await page.goto('/study-guides')
  await expectRouteFailure(page)

  await page.unroute(STUDY_GUIDES_CHUNK)

  await page.getByRole('button', {
    name: 'Reload page',
    exact: true,
  }).click()

  await expectGuide(page)

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)

  expect(
    await readStoredRecords(page),
  ).toEqual([record])
})

test('LR-06: failed mathematics download preserves expressions', async ({
  page,
}) => {
  await seedGuide(page)

  let failures = 0

  await page.route(
    MATH_CHUNK,
    async (route) => {
      failures++
      await route.abort('failed')
    },
  )

  await page.goto('/study-guides')
  await expectGuide(page)

  const fallback =
    page.locator('.math-unavailable')

  await expect(fallback).toHaveCount(2)

  await expect(
    fallback.filter({
      hasText: INLINE_EXPRESSION,
    }),
  ).toBeVisible()

  await expect(
    fallback.filter({
      hasText: DISPLAY_EXPRESSION,
    }),
  ).toBeVisible()

  expect(failures).toBeGreaterThan(0)
})

test('LR-07: mathematical failure preserves content and storage', async ({
  page,
}) => {
  const record = await seedGuide(page)

  await page.route(
    MATH_CHUNK,
    (route) => route.abort('failed'),
  )

  await page.goto('/study-guides')
  await expectGuide(page)

  await expect(
    page.locator('.math-unavailable'),
  ).toHaveCount(2)

  await expect(
    page.locator('.sg-concept'),
  ).toHaveCount(14)

  await expect(
    page.getByText(
      'Ordinary explanation 2.',
      { exact: true },
    ),
  ).toBeVisible()

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)

  expect(
    await readStoredRecords(page),
  ).toEqual([record])
})

test('LR-08: delayed mathematics preserves readable original text', async ({
  page,
}) => {
  await seedGuide(page)

  const gate = createGate()

  await page.route(
    MATH_CHUNK,
    async (route) => {
      await gate.promise
      await route.continue()
    },
  )

  try {
    await page.goto('/study-guides', {
      waitUntil: 'domcontentloaded',
    })

    await expectGuide(page)

    const loading =
      page.locator('.math-loading')

    await expect(loading).toHaveCount(2)

    await expect(
      loading.filter({
        hasText: INLINE_EXPRESSION,
      }),
    ).toBeVisible()

    await expect(
      loading.first(),
    ).toHaveAttribute('aria-busy', 'true')
  } finally {
    gate.release()
  }

  await expect(
    page.locator('.math-loading'),
  ).toHaveCount(0)

  await expect(
    page.locator('.math-inline .katex'),
  ).toBeVisible()

  await expect(
    page.locator('.math-display .katex'),
  ).toBeVisible()
})

test('LR-09: invalid LaTeX retains safe original-text fallback', async ({
  page,
}) => {
  await seedGuide(page, 'invalid')

  await page.goto('/study-guides')
  await expectGuide(page)

  const fallback = page.locator(
    '.math-fallback:not(.math-unavailable)',
  )

  await expect(fallback).toHaveCount(1)

  await expect(fallback).toHaveText(
    INVALID_EXPRESSION,
  )

  await expect(fallback).toHaveAttribute(
    'title',
    'Mathematical expression could not be rendered',
  )

  await expect(
    page.locator('.route-load-error'),
  ).toHaveCount(0)
})

test('LR-10: plain-text guides do not download KaTeX', async ({
  page,
}) => {
  await seedGuide(page, 'plain')

  const requests: string[] = []

  page.on('request', (request) => {
    if (MATH_CHUNK.test(request.url())) {
      requests.push(request.url())
    }
  })

  await page.goto('/study-guides')
  await expectGuide(page)

  await expect(
    page.locator('.sg-concept'),
  ).toHaveCount(14)

  await page.waitForLoadState('networkidle')

  expect(requests).toEqual([])

  await expect(
    page.locator('.katex'),
  ).toHaveCount(0)

  const mathematicalAssets =
    await page.evaluate(() =>
      performance
        .getEntriesByType('resource')
        .map((entry) => entry.name)
        .filter((name) =>
          /MathExpression-|KaTeX_/i.test(name),
        ),
    )

  expect(mathematicalAssets).toEqual([])
})

test('LR-11: valid inline mathematics renders', async ({
  page,
}) => {
  await seedGuide(page)

  await page.goto('/study-guides')
  await expectGuide(page)

  const inline = page.locator('.math-inline')

  await expect(inline).toHaveCount(1)

  await expect(
    inline.locator('.katex-html'),
  ).toBeVisible()

  await expect(
    inline.locator('math'),
  ).toHaveCount(1)

  await expect(inline).toHaveAttribute(
    'dir',
    'ltr',
  )

  await expect(
    page.locator('.math-fallback'),
  ).toHaveCount(0)
})

test('LR-12: valid display mathematics renders', async ({
  page,
}) => {
  await seedGuide(page)

  await page.goto('/study-guides')
  await expectGuide(page)

  const display = page.locator('.math-display')

  await expect(display).toHaveCount(1)

  await expect(
    display.locator('.katex-display'),
  ).toBeVisible()

  await expect(
    display.locator('math'),
  ).toHaveCount(1)

  await expect(display).toHaveAttribute(
    'dir',
    'ltr',
  )

  await expect(
    page.locator('.math-fallback'),
  ).toHaveCount(0)
})

test('LR-13: same-route navigation preserves expanded evidence', async ({
  page,
}) => {
  await seedGuide(page, 'plain')

  await page.goto('/study-guides')
  await expectGuide(page)

  const evidence = page.locator(
    '.sg-concept .sg-evidence',
  ).first()

  await evidence.locator('summary').click()

  await expect(evidence).toHaveAttribute(
    'open',
    '',
  )

  const previousKey = await page.evaluate(
    () => window.history.state?.key,
  )

  await page.locator('.sidebar')
    .getByRole('link', {
      name: 'Study guides',
      exact: true,
    }).click()

  await expect.poll(
    () => page.evaluate(
      () => window.history.state?.key,
    ),
  ).not.toBe(previousKey)

  await expectGuide(page)

  await expect(evidence).toHaveAttribute(
    'open',
    '',
  )
})
