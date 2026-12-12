import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_ID,
  LECTURE_PATH,
  SECOND_LECTURE_ID,
  SECOND_LECTURE_PATH,
} from '../helpers/mockLectureApi'

const LOCK_NAME =
  'lecture-intelligence:ai-generation'

function generateButton(page: Page) {
  return page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })
}

function busyNotice(page: Page) {
  return page.getByTestId('generation-busy')
}

async function generate(page: Page) {
  await expect(generateButton(page)).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generateButton(page).click()
}

async function expectSaved(page: Page) {
  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()
}

async function browserLockHeld(page: Page) {
  return page.evaluate(async (name) => {
    const snapshot = await navigator.locks.query()

    return (snapshot.held ?? []).some(
      (lock) => lock.name === name,
    )
  }, LOCK_NAME)
}

async function expectBusy(page: Page) {
  await expect(busyNotice(page)).toBeVisible()

  await expect(busyNotice(page)).toContainText(
    'Another AI generation is running',
  )

  await expect(generateButton(page)).toBeDisabled()
}

for (const scenario of [
  {
    title: 'same lecture is protected across tabs',
    secondPath: LECTURE_PATH,
  },
  {
    title: 'different lectures are protected across tabs',
    secondPath: SECOND_LECTURE_PATH,
  },
]) {
  test(scenario.title, async ({ page, context }) => {
    const api = await installMockLectureApi(context, {
      multipleLectures: true,
    })

    const secondPage = await context.newPage()

    let release!: () => void

    const gate = new Promise<void>((resolve) => {
      release = resolve
    })

    let intercepted = 0

    await page.route(
      `**/api/transcripts/${LECTURE_ID}/study-guide`,
      async (route) => {
        intercepted++

        await gate
        await route.fallback()
      },
    )

    await page.goto(LECTURE_PATH)
    await secondPage.goto(scenario.secondPath)

    await expect(generateButton(secondPage)).toBeEnabled()

    try {
      await generate(page)

      await expect.poll(
        () => intercepted,
      ).toBe(1)

      await expect.poll(
        () => browserLockHeld(secondPage),
      ).toBe(true)

      await expectBusy(secondPage)

      expect(api.counters.generation).toBe(0)

      await expect(
        page.getByRole('heading', {
          name: 'Generating study guide',
          exact: true,
        }),
      ).toBeVisible()

    } finally {
      release()
    }

    await expectSaved(page)

    await expect(busyNotice(secondPage)).toHaveCount(0)

    await expect.poll(
      () => browserLockHeld(secondPage),
    ).toBe(false)

    expect(api.generationRequests).toEqual([
      LECTURE_ID,
    ])

    expect(api.unexpectedRequests).toEqual([])
  })
}

test('new tab observes an active generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    multipleLectures: true,
  })

  let release!: () => void

  const gate = new Promise<void>((resolve) => {
    release = resolve
  })

  let intercepted = 0

  await page.route(
    `**/api/transcripts/${LECTURE_ID}/study-guide`,
    async (route) => {
      intercepted++
      await gate
      await route.fallback()
    },
  )

  await page.goto(LECTURE_PATH)

  try {
    await generate(page)

    await expect.poll(
      () => intercepted,
    ).toBe(1)

    const secondPage = await context.newPage()

    await secondPage.goto(SECOND_LECTURE_PATH)

    await expectBusy(secondPage)

    expect(api.counters.generation).toBe(0)

  } finally {
    release()
  }

  await expectSaved(page)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
  ])

  expect(api.unexpectedRequests).toEqual([])
})

test('manual generation succeeds after lock release', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    multipleLectures: true,
  })

  const secondPage = await context.newPage()

  let release!: () => void

  const gate = new Promise<void>((resolve) => {
    release = resolve
  })

  let intercepted = 0

  await page.route(
    `**/api/transcripts/${LECTURE_ID}/study-guide`,
    async (route) => {
      intercepted++
      await gate
      await route.fallback()
    },
  )

  await page.goto(LECTURE_PATH)
  await secondPage.goto(SECOND_LECTURE_PATH)

  try {
    await generate(page)

    await expect.poll(
      () => intercepted,
    ).toBe(1)

    await expectBusy(secondPage)

  } finally {
    release()
  }

  await expectSaved(page)

  await expect(
    generateButton(secondPage),
  ).toBeEnabled()

  expect(api.counters.generation).toBe(1)

  await generate(secondPage)
  await expectSaved(secondPage)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
    SECOND_LECTURE_ID,
  ])

  expect(api.unexpectedRequests).toEqual([])
})

test('HTTP 409 permits manual retry without cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'server-busy',
  })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toContainText(
    'The server is already processing another AI request',
  )

  await expect(generateButton(page)).toBeEnabled()

  await expect.poll(
    () => browserLockHeld(page),
  ).toBe(false)

  expect(api.counters.generation).toBe(1)

  api.setScenario('success')

  await generate(page)
  await expectSaved(page)

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})

test('atomic acquisition protects against stale interface state', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    multipleLectures: true,
  })

  const secondPage = await context.newPage()

  // Deliberately hide external lock observations.
  // Real lock acquisition remains unchanged.
  await secondPage.addInitScript(() => {
    Object.defineProperty(navigator.locks, 'query', {
      configurable: true,
      value: async () => ({
        held: [],
        pending: [],
      }),
    })
  })

  let release!: () => void

  const gate = new Promise<void>((resolve) => {
    release = resolve
  })

  let intercepted = 0

  await page.route(
    `**/api/transcripts/${LECTURE_ID}/study-guide`,
    async (route) => {
      intercepted++
      await gate
      await route.fallback()
    },
  )

  await page.goto(LECTURE_PATH)
  await secondPage.goto(SECOND_LECTURE_PATH)

  try {
    await generate(page)

    await expect.poll(
      () => intercepted,
    ).toBe(1)

    // The second interface incorrectly appears available.
    await expect(
      generateButton(secondPage),
    ).toBeEnabled()

    await generate(secondPage)

    await expect(
      secondPage.locator(
        '.generation-panel [role="alert"]',
      ),
    ).toContainText(
      'Another AI generation is already running',
    )

    expect(api.counters.generation).toBe(0)
    expect(intercepted).toBe(1)

    await expect.poll(
      () => browserLockHeld(page),
    ).toBe(true)

  } finally {
    release()
  }

  await expectSaved(page)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
  ])

  await generate(secondPage)
  await expectSaved(secondPage)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
    SECOND_LECTURE_ID,
  ])

  expect(api.unexpectedRequests).toEqual([])
})

test('failed generation releases lock for another lecture', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    multipleLectures: true,
    scenario: 'invalid-response',
  })

  const secondPage = await context.newPage()

  let release!: () => void

  const gate = new Promise<void>((resolve) => {
    release = resolve
  })

  let intercepted = 0

  await page.route(
    `**/api/transcripts/${LECTURE_ID}/study-guide`,
    async (route) => {
      intercepted++
      await gate
      await route.fallback()
    },
  )

  await page.goto(LECTURE_PATH)
  await secondPage.goto(SECOND_LECTURE_PATH)

  try {
    await generate(page)

    await expect.poll(
      () => intercepted,
    ).toBe(1)

    await expectBusy(secondPage)

  } finally {
    release()
  }

  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toBeVisible()

  await expect.poll(
    () => browserLockHeld(secondPage),
  ).toBe(false)

  await expect(
    generateButton(secondPage),
  ).toBeEnabled()

  expect(api.counters.generation).toBe(1)

  api.setScenario('success')

  await generate(secondPage)
  await expectSaved(secondPage)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
    SECOND_LECTURE_ID,
  ])

  expect(api.unexpectedRequests).toEqual([])
})

test('network failure releases browser concurrency lock', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    multipleLectures: true,
    scenario: 'network-failure',
  })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toContainText(
    'Communication with the backend failed',
  )

  await expect.poll(
    () => browserLockHeld(page),
  ).toBe(false)

  const secondPage = await context.newPage()

  await secondPage.goto(SECOND_LECTURE_PATH)

  await expect(
    generateButton(secondPage),
  ).toBeEnabled()

  expect(api.counters.generation).toBe(1)

  api.setScenario('success')

  await generate(secondPage)
  await expectSaved(secondPage)

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
    SECOND_LECTURE_ID,
  ])

  expect(api.unexpectedRequests).toEqual([])
})

test('unsupported Web Locks browser retains server conflict handling', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'server-busy',
  })

  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'locks', {
      configurable: true,
      value: undefined,
    })
  })

  await page.goto(LECTURE_PATH)

  expect(
    await page.evaluate(
      () => typeof navigator.locks,
    ),
  ).toBe('undefined')

  await generate(page)

  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toContainText(
    'The server is already processing another AI request',
  )

  await expect(generateButton(page)).toBeEnabled()

  expect(api.counters.generation).toBe(1)

  api.setScenario('success')

  await generate(page)
  await expectSaved(page)

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})
