import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

async function installStorageFailure(page: Page) {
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
}

async function restoreStorage(page: Page) {
  await page.evaluate(() => {
    const testWindow = window as Window & {
      __restoreStorage: () => void
    }

    testWindow.__restoreStorage()
  })
}

async function generateGuide(page: Page) {
  const generate = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(generate).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generate.click()
}

function retryButton(page: Page) {
  return page.getByRole('button', {
    name: 'Retry saving',
    exact: true,
  })
}

async function expectStorageFailure(page: Page) {
  await expect(
    page.locator('.generation-panel [role="alert"]'),
  ).toContainText(
    'Generation succeeded, but saving failed.',
  )

  await expect(retryButton(page)).toBeEnabled()

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toHaveCount(0)
}

test('retains generated response after storage failure', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await installStorageFailure(page)

  await generateGuide(page)

  await expectStorageFailure(page)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('retry saving recovers without additional AI generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await installStorageFailure(page)

  await generateGuide(page)

  await expectStorageFailure(page)

  await restoreStorage(page)

  await retryButton(page).click()

  await expect(
    page.getByText(
      'Your study guide has been saved.',
      { exact: true },
    ),
  ).toBeVisible()

  await expect(retryButton(page)).toHaveCount(0)

  expect(api.counters.generation).toBe(1)

  await page.reload()

  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('repeated storage failures retain recoverable response', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await installStorageFailure(page)

  await generateGuide(page)

  await expectStorageFailure(page)

  for (let attempt = 0; attempt < 3; attempt++) {
    await retryButton(page).click()

    await expect(
      page.locator('.generation-panel [role="alert"]'),
    ).toContainText(
      'Saving is still unavailable.',
    )

    await expect(retryButton(page)).toBeEnabled()

    expect(api.counters.generation).toBe(1)
  }

  await restoreStorage(page)

  await retryButton(page).click()

  await expect(
    page.getByText(
      'Your study guide has been saved.',
      { exact: true },
    ),
  ).toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('storage recovery remains available during AI cooldown', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await installStorageFailure(page)
  await generateGuide(page)
  await expectStorageFailure(page)

  expect(api.counters.generation).toBe(1)

  api.setScenario('service-unavailable')

  const secondPage = await context.newPage()

  await secondPage.goto(LECTURE_PATH)
  await generateGuide(secondPage)

  await expect(
    secondPage.getByTestId('generation-cooldown'),
  ).toBeVisible()

  await expect(
    page.getByTestId('generation-cooldown'),
  ).toBeVisible()

  await expect(retryButton(page)).toBeEnabled()

  expect(api.counters.generation).toBe(2)

  await restoreStorage(page)
  await retryButton(page).click()

  await expect(
    page.getByText(
      'Your study guide has been saved.',
      { exact: true },
    ),
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeDisabled()

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})
