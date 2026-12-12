import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

function navigationDialog(page: Page) {
  return page.getByRole('dialog')
}

function overviewLink(page: Page) {
  return page.getByRole('link', {
    name: 'Overview',
    exact: true,
  })
}

function generateButton(page: Page) {
  return page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })
}

async function generate(page: Page) {
  await expect(generateButton(page)).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generateButton(page).click()
}

async function expectRunning(page: Page) {
  await expect(
    page.getByRole('heading', {
      name: 'Generating study guide',
      exact: true,
    }),
  ).toBeVisible()
}

async function expectSaved(page: Page) {
  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()
}

async function expectBlocked(page: Page) {
  await expect(navigationDialog(page)).toBeVisible()

  await expect(
    navigationDialog(page).getByRole('heading', {
      name: 'Leave this page?',
      exact: true,
    }),
  ).toBeVisible()

  expect(new URL(page.url()).pathname).toBe(
    LECTURE_PATH,
  )
}

async function stay(page: Page) {
  await navigationDialog(page).getByRole('button', {
    name: 'Stay on page',
    exact: true,
  }).click()

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()
}

async function beforeUnloadPrevented(page: Page) {
  return page.evaluate(() => {
    const event = new Event('beforeunload', {
      cancelable: true,
    })

    window.dispatchEvent(event)

    return event.defaultPrevented
  })
}

test('idle navigation proceeds without warning', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()

  await overviewLink(page).click()

  await expect(page).toHaveURL(/\/$/)

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('sidebar navigation is blocked during generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await overviewLink(page).click()

  await expectBlocked(page)

  await expect(
    navigationDialog(page),
  ).toContainText(
    'currently being processed',
  )

  await stay(page)
  await expectSaved(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('staying on page preserves ongoing generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await page.getByRole('link', {
    name: 'Study guides',
    exact: true,
  }).click()

  await expectBlocked(page)

  await stay(page)

  await expectRunning(page)

  await expectSaved(page)

  expect(new URL(page.url()).pathname).toBe(
    LECTURE_PATH,
  )

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('explicit departure allows blocked navigation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await overviewLink(page).click()

  await expectBlocked(page)

  await navigationDialog(page).getByRole('button', {
    name: 'Leave page',
    exact: true,
  }).click()

  await expect(page).toHaveURL(/\/$/)

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('unsaved response blocks navigation after storage failure', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()

  await page.evaluate(() => {
    const originalPut = IDBObjectStore.prototype.put

    IDBObjectStore.prototype.put = function () {
      throw new DOMException(
        'Simulated storage failure',
        'QuotaExceededError',
      )
    }

    Object.defineProperty(window, '__restoreStorage', {
      configurable: true,
      value: () => {
        IDBObjectStore.prototype.put = originalPut
      },
    })
  })

  await generate(page)

  const retry = page.getByRole('button', {
    name: 'Retry saving',
    exact: true,
  })

  await expect(retry).toBeEnabled()

  await overviewLink(page).click()

  await expectBlocked(page)

  await expect(
    navigationDialog(page),
  ).toContainText(
    'has not been saved yet',
  )

  await stay(page)

  await expect(retry).toBeEnabled()

  expect(await beforeUnloadPrevented(page)).toBe(true)

  await page.evaluate(() => {
    const testWindow = window as Window & {
      __restoreStorage: () => void
    }

    testWindow.__restoreStorage()
  })

  await retry.click()

  await expectSaved(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('Escape safely cancels blocked navigation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await overviewLink(page).click()

  await expectBlocked(page)

  await page.keyboard.press('Escape')

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()

  expect(new URL(page.url()).pathname).toBe(
    LECTURE_PATH,
  )

  await expectSaved(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

for (const direction of ['forward'] as const) {
  test(`browser ${direction} navigation is protected`, async ({
    page,
    context,
  }) => {
    const api = await installMockLectureApi(context, {
      scenario: 'delayed',
      delayMs: 5000,
    })

    await page.goto(LECTURE_PATH)
    await expect(generateButton(page)).toBeEnabled()

    await overviewLink(page).click()
    await expect(page).toHaveURL(/\/$/)

    await page.evaluate(() => window.history.back())
    await expect(generateButton(page)).toBeEnabled()

    await generate(page)
    await expectRunning(page)

    await page.evaluate((action) => {
      window.history[action]()
    }, direction)

    await expectBlocked(page)

    await stay(page)
    await expectSaved(page)

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  })
}

test('successful saving releases navigation protection', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectSaved(page)

  await page.getByRole('link', {
    name: 'View saved study guides',
  }).click()

  await expect(page).toHaveURL(/\/study-guides$/)

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('beforeunload protection follows generation state', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()

  expect(await beforeUnloadPrevented(page)).toBe(false)

  await generate(page)
  await expectRunning(page)

  await expect.poll(
    () => beforeUnloadPrevented(page),
  ).toBe(true)

  await expectSaved(page)

  await expect.poll(
    () => beforeUnloadPrevented(page),
  ).toBe(false)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('generation completing during confirmation updates dialogue', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await overviewLink(page).click()

  await expectBlocked(page)

  await expect(
    navigationDialog(page).getByRole('heading', {
      name: 'Processing has ended',
      exact: true,
    }),
  ).toBeVisible()

  await navigationDialog(page).getByRole('button', {
    name: 'Continue',
    exact: true,
  }).click()

  await expect(page).toHaveURL(/\/$/)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('failed generation during confirmation updates dialogue accurately', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  let failedRequests = 0

  await page.route(
    '**/api/transcripts/*/study-guide',
    async (route) => {
      if (route.request().method() !== 'POST') {
        await route.fallback()
        return
      }

      failedRequests++

      await new Promise((resolve) => {
        setTimeout(resolve, 5000)
      })

      await route.fulfill({
        status: 503,
        headers: {
          'Retry-After': '60',
        },
        json: {
          detail: 'AI service temporarily unavailable.',
        },
      })
    },
  )

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectRunning(page)

  await overviewLink(page).click()

  await expectBlocked(page)

  await expect(
    navigationDialog(page).getByRole('heading', {
      name: 'Processing has ended',
      exact: true,
    }),
  ).toBeVisible()

  await expect(
    navigationDialog(page),
  ).not.toContainText(
    'Your study guide is saved',
  )

  await stay(page)

  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toContainText('temporarily unavailable')

  await expect(generateButton(page)).toBeDisabled()

  await expect(
    page.getByTestId('generation-cooldown'),
  ).toBeVisible()

  expect(await beforeUnloadPrevented(page)).toBe(false)

  expect(failedRequests).toBe(1)
  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('browser backward navigation is protected during generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 5000,
  })

  await page.addInitScript((lectureId) => {
    localStorage.setItem(
      'lecture-intelligence.library.v1',
      JSON.stringify([
        {
          id: lectureId,
          lecture_title: 'Synthetic Algorithms — Lecture A',
          language: 'he',
          segment_count: 229,
          added_at: new Date().toISOString(),
        },
      ]),
    )
  }, LECTURE_PATH.split('/').pop()!)

  await page.goto('/lectures')

  await expect(
    page.getByRole('heading', {
      name: 'My lectures',
      exact: true,
    }),
  ).toBeVisible()

  await page.getByRole('link', {
    name: 'View lecture',
    exact: true,
  }).click()

  await expect(page).toHaveURL(
    new RegExp(`${LECTURE_PATH}$`),
  )

  await generate(page)
  await expectRunning(page)

  await page.evaluate(() => {
    window.history.back()
  })

  await expectBlocked(page)

  await stay(page)

  await expectSaved(page)

  expect(new URL(page.url()).pathname).toBe(
    LECTURE_PATH,
  )

  expect(api.counters.generation).toBe(1)

  // Once saving completes, backward navigation
  // must be available again without a warning.

  await page.evaluate(() => {
    window.history.back()
  })

  await expect(page).toHaveURL(/\/lectures$/)

  await expect(
    navigationDialog(page),
  ).not.toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})
