import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_ID,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

import type {
  SavedStudyGuide,
} from '../../src/services/studyGuideLibrary'

const MARKER = '[ATOMIC REPLACEMENT TEST]'

async function readStoredRecords(
  page: Page,
): Promise<SavedStudyGuide[]> {
  return page.evaluate(() => {
    return new Promise<SavedStudyGuide[]>(
      (resolve, reject) => {
        const request = indexedDB.open(
          'lecture-intelligence',
          1,
        )

        request.onerror = () => reject(request.error)

        request.onsuccess = () => {
          const database = request.result

          const transaction = database.transaction(
            'study-guides',
            'readonly',
          )

          const records = transaction
            .objectStore('study-guides')
            .getAll()

          transaction.oncomplete = () => {
            database.close()
            resolve(records.result)
          }

          transaction.onerror = () => {
            database.close()
            reject(transaction.error)
          }

          transaction.onabort = () => {
            database.close()
            reject(
              new Error('Read transaction aborted.'),
            )
          }
        }
      },
    )
  })
}

async function generate(
  page: Page,
  replacement = false,
) {
  const button = page.getByRole('button', {
    name: replacement
      ? 'Regenerate study guide'
      : 'Generate study guide',
    exact: true,
  })

  await expect(button).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await button.click()
}

async function expectSaved(page: Page) {
  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()
}

async function installTransactionAbort(page: Page) {
  await page.evaluate(() => {
    const originalPut = IDBObjectStore.prototype.put

    let successfulWrites = 0
    let abortedTransactions = 0

    IDBObjectStore.prototype.put = function (
      value,
      key?,
    ) {
      const request = originalPut.call(
        this,
        value,
        key,
      )

      if (this.name === 'study-guides') {
        const transaction = this.transaction

        request.addEventListener(
          'success',
          () => {
            successfulWrites++

            transaction.abort()

            abortedTransactions++
          },
          { once: true },
        )
      }

      return request
    }

    Object.defineProperty(
      window,
      '__atomicStorageTest',
      {
        configurable: true,
        value: {
          statistics: () => ({
            successfulWrites,
            abortedTransactions,
          }),

          restore: () => {
            IDBObjectStore.prototype.put =
              originalPut
          },
        },
      },
    )
  })
}

async function abortStatistics(page: Page) {
  return page.evaluate(() => {
    const testWindow = window as Window & {
      __atomicStorageTest: {
        statistics: () => {
          successfulWrites: number
          abortedTransactions: number
        }
      }
    }

    return testWindow.__atomicStorageTest.statistics()
  })
}

async function restoreTransactions(page: Page) {
  await page.evaluate(() => {
    const testWindow = window as Window & {
      __atomicStorageTest: {
        restore: () => void
      }
    }

    testWindow.__atomicStorageTest.restore()
  })
}

async function expectPendingSave(page: Page) {
  await expect(
    page.locator(
      '.generation-panel [role="alert"]',
    ),
  ).toContainText(
    'Generation succeeded, but saving failed.',
  )

  await expect(
    page.getByRole('button', {
      name: 'Retry saving',
      exact: true,
    }),
  ).toBeEnabled()
}

async function retrySave(page: Page) {
  await page.getByRole('button', {
    name: 'Retry saving',
    exact: true,
  }).click()

  await expect(
    page.getByText(
      'Your study guide has been saved.',
      { exact: true },
    ),
  ).toBeVisible()

  await expectSaved(page)
}

test('invalid replacement preserves every stored field', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectSaved(page)

  const before = await readStoredRecords(page)

  expect(before).toHaveLength(1)
  expect(before[0].transcript_id).toBe(LECTURE_ID)

  api.setScenario('invalid-response')

  await generate(page, true)

  await expect(
    page.locator(
      '.generation-panel [role="alert"]',
    ),
  ).toBeVisible()

  await expectSaved(page)

  const after = await readStoredRecords(page)

  expect(after).toEqual(before)

  await page.reload()
  await expectSaved(page)

  expect(
    await readStoredRecords(page),
  ).toEqual(before)

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})

test('aborted replacement transaction rolls back completely', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto(LECTURE_PATH)

  await generate(page)
  await expectSaved(page)

  const before = await readStoredRecords(page)

  expect(before).toHaveLength(1)

  expect(
    before[0].response.study_guide
      .sections[0].concepts[0].explanation,
  ).not.toContain(MARKER)

  api.setScenario('replacement-success')

  await installTransactionAbort(page)

  await generate(page, true)

  await expectPendingSave(page)

  expect(
    await abortStatistics(page),
  ).toEqual({
    successfulWrites: 1,
    abortedTransactions: 1,
  })

  expect(
    await readStoredRecords(page),
  ).toEqual(before)

  expect(api.counters.generation).toBe(2)

  await restoreTransactions(page)

  await retrySave(page)

  const after = await readStoredRecords(page)

  expect(after).toHaveLength(1)

  const expectedResponse = structuredClone(
    before[0].response,
  )

  expectedResponse.study_guide
    .sections[0].concepts[0].explanation +=
      ` ${MARKER}`

  expect(after[0].response).toEqual(
    expectedResponse,
  )

  expect(after[0].transcript_id).toBe(
    before[0].transcript_id,
  )

  expect(
    Number.isFinite(
      Date.parse(after[0].saved_at),
    ),
  ).toBe(true)

  expect(api.counters.generation).toBe(2)

  await page.reload()
  await expectSaved(page)

  expect(
    await readStoredRecords(page),
  ).toEqual(after)

  expect(api.counters.generation).toBe(2)
  expect(api.unexpectedRequests).toEqual([])
})

test('recovered guide renders correctly after refresh', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context, {
    scenario: 'replacement-success',
  })

  await page.goto(LECTURE_PATH)

  await expect(
    page.getByRole('button', {
      name: 'Generate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  await installTransactionAbort(page)

  await generate(page)

  await expectPendingSave(page)

  expect(
    await abortStatistics(page),
  ).toEqual({
    successfulWrites: 1,
    abortedTransactions: 1,
  })

  expect(
    await readStoredRecords(page),
  ).toEqual([])

  await restoreTransactions(page)

  await retrySave(page)

  const records = await readStoredRecords(page)

  expect(records).toHaveLength(1)

  await page.getByRole('link', {
    name: 'View saved study guides',
  }).click()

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

  await expect(
    page.locator('.sg-section'),
  ).toHaveCount(3)

  await expect(
    page.getByText(MARKER, {
      exact: false,
    }),
  ).toBeVisible()

  await page.reload()

  await expect(
    page.getByText(
      'Showing 14 of 14 concepts',
      { exact: true },
    ),
  ).toBeVisible()

  await expect(
    page.getByText(MARKER, {
      exact: false,
    }),
  ).toBeVisible()

  expect(
    await readStoredRecords(page),
  ).toEqual(records)

  expect(api.counters.generation).toBe(1)
  expect(api.unexpectedRequests).toEqual([])
})
