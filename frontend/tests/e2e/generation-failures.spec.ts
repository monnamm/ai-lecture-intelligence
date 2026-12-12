import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

import type {
  GenerationScenario,
} from '../helpers/mockLectureApi'

async function generateGuide(page: Page) {
  const button = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(button).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await button.click()
}

async function expectNoSavedGuide(page: Page) {
  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await expect(
    page.getByRole('link', {
      name: 'View saved study guides',
    }),
  ).toHaveCount(0)
}

async function expectSavedGuide(page: Page) {
  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await expect(
    page.getByRole('link', {
      name: 'View saved study guides',
    }),
  ).toBeVisible()
}

const failureScenarios: {
  scenario: GenerationScenario
  title: string
  message?: string
}[] = [
  {
    scenario: 'invalid-response',
    title: 'rejects structurally invalid AI responses',
  },
  {
    scenario: 'identity-mismatch',
    title: 'rejects responses belonging to another lecture',
    message: 'identity mismatch',
  },
  {
    scenario: 'service-unavailable',
    title: 'handles temporary AI service failures',
    message: 'temporarily unavailable',
  },
  {
    scenario: 'network-failure',
    title: 'handles network interruptions',
    message: 'Communication with the backend failed',
  },
]

for (const failure of failureScenarios) {
  test(failure.title, async ({ page, context }) => {
    const api = await installMockLectureApi(context, {
      scenario: failure.scenario,
    })

    await page.goto(LECTURE_PATH)

    await generateGuide(page)

    const error = page.locator(
      '.generation-panel [role="alert"]',
    )

    await expect(error).toBeVisible()

    if (failure.message) {
      await expect(error).toContainText(
        failure.message,
      )
    }

    if (failure.scenario === 'service-unavailable') {
      const generate = page.getByRole('button', {
        name: 'Generate study guide',
        exact: true,
      })

      await expect(generate).toBeDisabled()

      await expect(
        page.getByTestId('generation-cooldown'),
      ).toBeVisible()

      await expect(
        page.getByRole('link', {
          name: 'View saved study guides',
        }),
      ).toHaveCount(0)

      await page.reload()

      await expect(
        page.getByTestId('generation-cooldown'),
      ).toBeVisible()

      await expect(generate).toBeDisabled()
    } else {
      await expectNoSavedGuide(page)

      await page.reload()

      await expectNoSavedGuide(page)
    }

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  })
}

test('cancelling replacement preserves the saved guide', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await generateGuide(page)

  await expectSavedGuide(page)

  const regenerate = page.getByRole('button', {
    name: 'Regenerate study guide',
    exact: true,
  })

  const dialogMessage = page.waitForEvent('dialog')

  const click = regenerate.click()

  const dialog = await dialogMessage

  expect(dialog.message()).toContain(
    'A saved study guide already exists',
  )

  await dialog.dismiss()

  await click

  await expectSavedGuide(page)

  expect(api.counters.generation).toBe(1)

  await page.reload()

  await expectSavedGuide(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('failed regeneration preserves the existing guide', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await generateGuide(page)

  await expectSavedGuide(page)

  api.setScenario('invalid-response')

  page.once('dialog', (dialog) => dialog.accept())

  await page.getByRole('button', {
    name: 'Regenerate study guide',
    exact: true,
  }).click()

  await expect(
    page.locator(
      '.generation-panel [role="alert"]',
    ),
  ).toBeVisible()

  await expectSavedGuide(page)

  expect(api.counters.generation).toBe(2)

  await page.reload()

  await expectSavedGuide(page)

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})

test('explicit retry succeeds after temporary AI failure', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
  })

  await page.clock.install()

  await page.goto(LECTURE_PATH)

  await generateGuide(page)

  await expect(
    page.locator(
      '.generation-panel [role="alert"]',
    ),
  ).toContainText('temporarily unavailable')

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeDisabled()

  await expect(
    page.getByTestId('generation-cooldown'),
  ).toBeVisible()

  expect(api.counters.generation).toBe(1)

  api.setScenario('success')

  await page.clock.fastForward(61000)

  await expect(
    page.getByTestId('generation-cooldown'),
  ).toHaveCount(0)

  await expectNoSavedGuide(page)

  // Expiry must not automatically trigger generation.
  expect(api.counters.generation).toBe(1)

  await generateGuide(page)

  await expectSavedGuide(page)

  await expect(
    page.getByText(
      'Your AI study guide has been generated and saved successfully.',
      { exact: true },
    ),
  ).toBeVisible()

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})

test('rapid repeated clicks cannot start duplicate generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'delayed',
    delayMs: 3500,
  })

  await page.goto(LECTURE_PATH)

  const generate = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(generate).toBeEnabled()

  await page.evaluate(() => {
    window.confirm = () => true
  })

  await generate.evaluate((element) => {
    const button = element as HTMLButtonElement

    button.click()
    button.click()
  })

  await expect(
    page.getByRole('heading', {
      name: 'Generating study guide',
      exact: true,
    }),
  ).toBeVisible()

  await expectSavedGuide(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})
