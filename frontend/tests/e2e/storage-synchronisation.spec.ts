import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_ID,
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

async function generate(page: Page) {
  await expect(generateButton(page)).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generateButton(page).click()
}

test('saved guide state synchronises across existing tabs', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const secondPage = await context.newPage()

  await page.goto(LECTURE_PATH)
  await secondPage.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()
  await expect(generateButton(secondPage)).toBeEnabled()

  await generate(page)

  await expect(regenerateButton(page)).toBeEnabled()

  expect(api.generationRequests).toEqual([
    LECTURE_ID,
  ])

  // Both tabs should recognise the committed guide.
  // This assertion is expected to expose stale state.
  await expect(
    regenerateButton(secondPage),
  ).toBeEnabled({ timeout: 5000 })

  await expect(
    secondPage.getByRole('link', {
      name: 'View saved study guides',
    }),
  ).toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('second tab requires explicit replacement consent', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const secondPage = await context.newPage()

  await page.goto(LECTURE_PATH)
  await secondPage.goto(LECTURE_PATH)

  await expect(generateButton(page)).toBeEnabled()
  await expect(generateButton(secondPage)).toBeEnabled()

  await generate(page)

  await expect(regenerateButton(page)).toBeEnabled()

  const action = secondPage.getByRole('button', {
    name: /^(Generate|Regenerate) study guide$/,
  })

  await expect(action).toBeEnabled()

  let confirmationMessage = ''

  secondPage.once('dialog', async (dialog) => {
    confirmationMessage = dialog.message()

    await dialog.dismiss()
  })

  await action.click()

  await expect.poll(
    () => confirmationMessage,
  ).not.toBe('')

  expect(confirmationMessage).toContain(
    'A saved study guide already exists',
  )

  expect(confirmationMessage).toContain(
    'Generate a replacement?',
  )

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})
