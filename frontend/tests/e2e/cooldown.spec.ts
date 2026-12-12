import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

function generateButton(page: Page) {
  return page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })
}

function regenerateButton(page: Page) {
  return page.getByRole('button', {
    name: 'Regenerate study guide',
    exact: true,
  })
}

function cooldown(page: Page) {
  return page.getByTestId('generation-cooldown')
}

function timer(page: Page) {
  return page.getByRole('timer', {
    name: 'Generation cooldown remaining',
  })
}

async function generate(
  page: Page,
  replacement = false,
) {
  const button = replacement
    ? regenerateButton(page)
    : generateButton(page)

  await expect(button).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await button.click()
}

async function expectCooldown(page: Page) {
  await expect(cooldown(page)).toBeVisible()
  await expect(generateButton(page)).toBeDisabled()
  await expect(timer(page)).toBeVisible()
}

test('HTTP 429 activates generation cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
    failureStatus: 429,
  })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('custom numeric Retry-After controls cooldown duration', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
    retryAfter: '12',
  })

  await page.clock.install()
  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  await page.clock.fastForward(5000)

  await expectCooldown(page)

  await page.clock.fastForward(8000)

  await expect(cooldown(page)).toHaveCount(0)
  await expect(generateButton(page)).toBeEnabled()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('HTTP-date Retry-After controls cooldown duration', async ({
  page,
  context,
}) => {
  const now = new Date('2026-12-08T12:00:00Z')

  const retryAfter = new Date(
    now.getTime() + 30000,
  ).toUTCString()

  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
    retryAfter,
  })

  await page.clock.install({ time: now })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  await page.clock.fastForward(10000)

  await expectCooldown(page)

  await page.clock.fastForward(21000)

  await expect(cooldown(page)).toHaveCount(0)
  await expect(generateButton(page)).toBeEnabled()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

for (const scenario of [
  { name: 'missing', header: null },
  { name: 'malformed', header: 'invalid-duration' },
]) {
  test(`${scenario.name} Retry-After uses default cooldown`, async ({
    page,
    context,
  }) => {
    const api = await installMockLectureApi(context, {
      scenario: 'service-unavailable',
      retryAfter: scenario.header,
    })

    await page.clock.install()

    await page.goto(LECTURE_PATH)
    await generate(page)

    await expectCooldown(page)

    await page.clock.fastForward(30000)

    await expectCooldown(page)

    await page.clock.fastForward(31000)

    await expect(cooldown(page)).toHaveCount(0)
    await expect(generateButton(page)).toBeEnabled()

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  })
}

test('countdown changes as time passes', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
    retryAfter: '45',
  })

  await page.clock.install()

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  const initialText = await timer(page).innerText()

  await page.clock.fastForward(10000)

  await expect(timer(page)).not.toHaveText(initialText)

  await expectCooldown(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('cooldown synchronises between open browser tabs', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
  })

  const secondPage = await context.newPage()

  await page.goto(LECTURE_PATH)
  await secondPage.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()
  await expect(generateButton(secondPage)).toBeEnabled()

  await generate(page)

  await expectCooldown(page)
  await expectCooldown(secondPage)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('new browser tab inherits existing cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
  })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  const secondPage = await context.newPage()

  await secondPage.goto(LECTURE_PATH)

  await expectCooldown(secondPage)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('navigation does not bypass active cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'service-unavailable',
  })

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expectCooldown(page)

  await page.getByRole('link', {
    name: 'Overview',
    exact: true,
  }).click()

  await expect(page).toHaveURL(/\/$/)

  await page.goto(LECTURE_PATH)

  await expectCooldown(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('saved study guide remains accessible during cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)
  await generate(page)

  await expect(regenerateButton(page)).toBeEnabled()

  api.setScenario('service-unavailable')

  await generate(page, true)

  await expect(cooldown(page)).toBeVisible()
  await expect(regenerateButton(page)).toBeDisabled()

  const savedGuideLink = page.getByRole('link', {
    name: 'View saved study guides',
  })

  await expect(savedGuideLink).toBeVisible()

  await savedGuideLink.click()

  await expect(page).toHaveURL(/\/study-guides$/)

  await page.goto(LECTURE_PATH)

  await expect(cooldown(page)).toBeVisible()
  await expect(regenerateButton(page)).toBeDisabled()
  await expect(savedGuideLink).toBeVisible()

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})
