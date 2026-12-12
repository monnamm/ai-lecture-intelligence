import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
} from '../helpers/mockLectureApi'

import {
  legacyStudyGuide,
  seedStoredRecord,
  readStoredRecords,
} from '../helpers/studyGuideStorage'

async function expectLibraryFailure(page: Page) {
  await expect(
    page.getByRole('alert').first(),
  ).toBeVisible()

  await expect(
    page.locator('input[type="file"]'),
  ).toBeDisabled()

  await expect(
    page.getByRole('button', {
      name: 'Reload page',
      exact: true,
    }),
  ).toBeVisible()
}

async function expectLibraryRecovered(page: Page) {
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

test(
  'DL-01: synchronous database opening failure is handled',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.addInitScript(() => {
      IDBFactory.prototype.open = function () {
        throw new DOMException(
          'Synthetic database opening failure',
          'SecurityError',
        )
      }
    })

    await page.goto('/study-guides')

    await expectLibraryFailure(page)

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'DL-02: asynchronous database opening failure is handled',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.addInitScript(() => {
      IDBFactory.prototype.open = function () {
        const request = {
          error: new DOMException(
            'Synthetic asynchronous opening failure',
            'UnknownError',
          ),
          onerror: null as
            | (() => void)
            | null,
        }

        queueMicrotask(() => {
          request.onerror?.()
        })

        return request as unknown as IDBOpenDBRequest
      }
    })

    await page.goto('/study-guides')

    await expectLibraryFailure(page)

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'DL-03: temporary database failure recovers after reload',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.goto('/')

    const record = legacyStudyGuide()

    await seedStoredRecord(page, record)

    await page.evaluate(() => {
      const originalOpen = IDBFactory.prototype.open

      IDBFactory.prototype.open = function (
        name,
        version?,
      ) {
        if (name === 'lecture-intelligence') {
          throw new DOMException(
            'Temporary storage failure',
            'UnknownError',
          )
        }

        return originalOpen.call(
          this,
          name,
          version,
        )
      }
    })

    await page.getByRole('link', {
      name: 'Study guides',
      exact: true,
    }).click()

    await expectLibraryFailure(page)

    await page.getByRole('button', {
      name: 'Reload page',
      exact: true,
    }).click()

    await expectLibraryRecovered(page)

    expect(
      await readStoredRecords(page),
    ).toEqual([record])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'DL-04: newer database version is preserved',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.goto('/')

    const record = legacyStudyGuide()

    await seedStoredRecord(page, record)

    await page.evaluate(() => {
      return new Promise<void>((resolve, reject) => {
        const request = indexedDB.open(
          'lecture-intelligence',
          2,
        )

        request.onerror = () => reject(request.error)

        request.onsuccess = () => {
          request.result.close()
          resolve()
        }
      })
    })

    await page.goto('/study-guides')

    await expectLibraryFailure(page)

    const result = await page.evaluate(() => {
      return new Promise<{
        version: number
        records: unknown[]
      }>((resolve, reject) => {
        const request = indexedDB.open(
          'lecture-intelligence',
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
            const version = database.version

            database.close()

            resolve({
              version,
              records: records.result,
            })
          }

          transaction.onabort = () => {
            database.close()
            reject(transaction.error)
          }
        }
      })
    })

    expect(result.version).toBe(2)
    expect(result.records).toEqual([record])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

async function installBlockedOpening(
  page: Page,
) {
  await page.addInitScript(() => {
    let blockedEvents = 0
    let lateSuccessEvents = 0
    let closedConnections = 0

    IDBFactory.prototype.open = function () {
      const database = {
        onversionchange: null,
        close: () => {
          closedConnections++
        },
      }

      const request = {
        result: database,
        onblocked: null as
          | (() => void)
          | null,
        onsuccess: null as
          | (() => void)
          | null,
      }

      queueMicrotask(() => {
        blockedEvents++
        request.onblocked?.()

        window.setTimeout(() => {
          lateSuccessEvents++
          request.onsuccess?.()
        }, 100)
      })

      return request as unknown as IDBOpenDBRequest
    }

    Object.defineProperty(
      window,
      '__storageLifecycleTest',
      {
        configurable: true,
        value: {
          statistics: () => ({
            blockedEvents,
            lateSuccessEvents,
            closedConnections,
          }),
        },
      },
    )
  })
}

async function lifecycleStatistics(page: Page) {
  return page.evaluate(() => {
    const testWindow = window as Window & {
      __storageLifecycleTest: {
        statistics: () => {
          blockedEvents: number
          lateSuccessEvents: number
          closedConnections: number
        }
      }
    }

    return testWindow
      .__storageLifecycleTest.statistics()
  })
}

test(
  'DL-05: blocked database opening reports failure',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await installBlockedOpening(page)

    await page.goto('/study-guides')

    await expectLibraryFailure(page)

    await expect(
      page.getByRole('alert').first(),
    ).toContainText(
      /blocked by another browser tab/i,
    )

    const statistics =
      await lifecycleStatistics(page)

    expect(statistics.blockedEvents)
      .toBeGreaterThan(0)

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'DL-06: late connection after blocked opening is closed',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await installBlockedOpening(page)

    await page.goto('/study-guides')

    await expectLibraryFailure(page)

    await expect.poll(
      async () => {
        const statistics =
          await lifecycleStatistics(page)

        return statistics.lateSuccessEvents
      },
    ).toBeGreaterThan(0)

    await expect.poll(
      async () => {
        const statistics =
          await lifecycleStatistics(page)

        return statistics.closedConnections
      },
    ).toBeGreaterThan(0)

    const statistics =
      await lifecycleStatistics(page)

    expect(statistics.closedConnections)
      .toBe(statistics.lateSuccessEvents)

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)
