import { test, expect } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

test('generates and automatically saves a study guide', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByText('Ready for AI processing'),
  ).toBeVisible()

  const generate = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(generate).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generate.click()

  await expect(
    page.getByText(
      'Your AI study guide has been generated and saved successfully.',
      { exact: true },
    ),
  ).toBeVisible()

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

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('displays loading state and elapsed processing time', async ({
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

  page.once('dialog', (dialog) => dialog.accept())

  await generate.click()

  await expect(
    page.getByRole('heading', {
      name: 'Generating study guide',
      exact: true,
    }),
  ).toBeVisible()

  await expect(generate).toHaveCount(0)

  await expect(
    page.locator('.gp-timer'),
  ).toHaveText(/[1-9]\d*s/)

  await expect(
    page.getByText(
      'Your AI study guide has been generated and saved successfully.',
      { exact: true },
    ),
  ).toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('generated study guide survives a page refresh', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  const generate = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(generate).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await generate.click()

  const regenerate = page.getByRole('button', {
    name: 'Regenerate study guide',
    exact: true,
  })

  await expect(regenerate).toBeEnabled()

  await page.reload()

  await expect(regenerate).toBeEnabled()

  await expect(
    page.getByRole('link', {
      name: 'View saved study guides',
    }),
  ).toBeVisible()

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})

test('ineligible lecture cannot trigger AI generation', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    eligible: false,
  })

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByText(
      'Lecture cannot be processed',
      { exact: true },
    ),
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeDisabled()

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})
