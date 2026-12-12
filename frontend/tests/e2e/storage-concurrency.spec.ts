import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
  LECTURE_ID,
} from '../helpers/mockLectureApi'

import type {
  SavedStudyGuide,
} from '../../src/services/studyGuideLibrary'

const MARKER = '[CONCURRENT STORAGE TEST]'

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

async function generateInitialGuide(page: Page) {
  await page.goto(LECTURE_PATH)

  const button = page.getByRole('button', {
    name: 'Generate study guide',
    exact: true,
  })

  await expect(button).toBeEnabled()

  page.once('dialog', (dialog) => dialog.accept())

  await button.click()

  await expect(
    page.getByRole('button', {
      name: 'Regenerate study guide',
      exact: true,
    }),
  ).toBeEnabled()

  const records = await readStoredRecords(page)

  expect(records).toHaveLength(1)
  expect(records[0].transcript_id).toBe(LECTURE_ID)
  expect(records[0].revision).toBeTruthy()

  return records[0]
}

async function openLibrary(
  page: Page,
  libraryUrl?: string,
) {
  if (libraryUrl) {
    await page.goto(libraryUrl)
  } else {
    await page.getByRole('link', {
      name: 'View saved study guides',
    }).click()
  }

  await expect(
    page.getByRole('heading', {
      name: 'My study guides (1)',
      exact: true,
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Remove',
      exact: true,
    }),
  ).toBeEnabled()
}

function replacementResponse(
  record: SavedStudyGuide,
  marker: string,
) {
  const response = structuredClone(record.response)

  response.study_guide
    .sections[0].concepts[0].explanation +=
      ` ${marker}`

  return response
}

async function importReplacement(
  page: Page,
  record: SavedStudyGuide,
  marker: string,
) {
  const response = replacementResponse(
    record,
    marker,
  )

  page.once('dialog', (dialog) => dialog.accept())

  await page.locator('input[type="file"]')
    .setInputFiles({
      name: 'replacement.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(response)),
    })

  await expect(
    page.getByText(marker, { exact: false }),
  ).toBeVisible()

  const records = await readStoredRecords(page)

  expect(records).toHaveLength(1)
  expect(records[0].response).toEqual(response)
  expect(records[0].revision).not.toBe(record.revision)

  return records[0]
}

async function removeGuide(page: Page) {
  page.once('dialog', (dialog) => dialog.accept())

  await page.getByRole('button', {
    name: 'Remove',
    exact: true,
  }).click()
}

test(
  'stale deletion preserves a newer replacement',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const secondPage = await context.newPage()

    await openLibrary(secondPage, page.url())

    // Both tabs initially hold the same record.
    expect(
      await readStoredRecords(secondPage),
    ).toEqual([original])

    // Tab A commits a newer revision.
    const replacement = await importReplacement(
      page,
      original,
      MARKER,
    )

    // Tab B still holds the old record snapshot.
    await removeGuide(secondPage)

    await expect(
      secondPage.getByRole('alert'),
    ).toContainText('Nothing was deleted.')

    await expect(
      secondPage.getByText(MARKER, {
        exact: false,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(secondPage),
    ).toEqual([replacement])

    // Persistence must survive a reload.
    await secondPage.reload()

    await expect(
      secondPage.getByText(MARKER, {
        exact: false,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(secondPage),
    ).toEqual([replacement])

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'second stale deletion is rejected after first deletion',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await generateInitialGuide(page)
    await openLibrary(page)

    const secondPage = await context.newPage()

    await openLibrary(secondPage, page.url())

    // Tab A removes the original record.
    await removeGuide(page)

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (0)',
        exact: true,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(page),
    ).toEqual([])

    // Tab B attempts to delete its stale snapshot.
    await removeGuide(secondPage)

    await expect(
      secondPage.getByRole('alert'),
    ).toContainText('Nothing was deleted.')

    await expect(
      secondPage.getByRole('heading', {
        name: 'My study guides (0)',
        exact: true,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(secondPage),
    ).toEqual([])

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'concurrent JSON import preserves the newer revision',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const secondPage = await context.newPage()

    await openLibrary(secondPage, page.url())

    const winnerResponse = replacementResponse(
      original,
      '[WINNING IMPORT]',
    )

    const staleResponse = replacementResponse(
      original,
      '[STALE IMPORT]',
    )

    // Queue a competing IndexedDB transaction at
    // the exact confirmation boundary. IndexedDB
    // must commit it before the conditional import.
    const winner = await secondPage.evaluate(
      ({ response, original }) => {
        const winner: SavedStudyGuide = {
          transcript_id: original.transcript_id,
          saved_at: new Date().toISOString(),
          revision: crypto.randomUUID(),
          response,
        }

        const originalConfirm = window.confirm

        window.confirm = (message) => {
          window.confirm = originalConfirm

          if (
            !message.includes(
              'Replace the saved guide',
            )
          ) {
            throw new Error(
              'Unexpected confirmation message.',
            )
          }

          const request = indexedDB.open(
            'lecture-intelligence',
            1,
          )

          request.onsuccess = () => {
            const database = request.result

            const transaction = database.transaction(
              'study-guides',
              'readwrite',
            )

            transaction
              .objectStore('study-guides')
              .put(winner)

            transaction.oncomplete = () =>
              database.close()

            transaction.onabort = () =>
              database.close()
          }

          return true
        }

        return winner
      },
      {
        response: winnerResponse,
        original,
      },
    )

    await secondPage.locator('input[type="file"]')
      .setInputFiles({
        name: 'stale-import.json',
        mimeType: 'application/json',
        buffer: Buffer.from(
          JSON.stringify(staleResponse),
        ),
      })

    await expect(
      secondPage.getByRole('alert'),
    ).toContainText('Nothing was overwritten.')

    await expect(
      secondPage.getByText('[WINNING IMPORT]', {
        exact: false,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(secondPage),
    ).toEqual([winner])

    expect(
      await readStoredRecords(page),
    ).toEqual([winner])

    // Explicitly importing again is permitted.
    const retried = await importReplacement(
      secondPage,
      winner,
      '[MANUAL RETRY]',
    )

    expect(
      await readStoredRecords(page),
    ).toEqual([retried])

    expect(api.counters.generation).toBe(1)
    expect(api.unexpectedRequests).toEqual([])
  },
)

function retrySavingButton(page: Page) {
  return page.getByRole('button', {
    name: 'Retry saving',
    exact: true,
  })
}

function generationAlert(page: Page) {
  return page.locator(
    '.generation-panel [role="alert"]',
  )
}

async function expectGenerationConflict(
  page: Page,
) {
  await expect(
    generationAlert(page),
  ).toContainText(
    'The saved study guide changed during generation.',
  )

  await expect(
    generationAlert(page),
  ).toContainText(
    'Your generated response has been retained.',
  )

  await expect(
    retrySavingButton(page),
  ).toBeEnabled()
}

async function startControlledGeneration(
  page: Page,
  replacement: boolean,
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

async function retryWithConsent(
  page: Page,
  accept: boolean,
) {
  let confirmation = ''

  page.once('dialog', async (dialog) => {
    confirmation = dialog.message()

    if (accept) {
      await dialog.accept()
    } else {
      await dialog.dismiss()
    }
  })

  await retrySavingButton(page).click()

  await expect.poll(
    () => confirmation,
  ).not.toBe('')

  return confirmation
}

test(
  'concurrent insertion during generation preserves the imported guide',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    // Obtain a valid guide using the existing mock.
    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const library = await context.newPage()

    await openLibrary(library, page.url())

    // Establish an empty database before generation.
    await removeGuide(library)

    await expect(
      library.getByRole('heading', {
        name: 'My study guides (0)',
        exact: true,
      }),
    ).toBeVisible()

    expect(
      await readStoredRecords(library),
    ).toEqual([])

    await page.goto(LECTURE_PATH)

    api.setScenario('controlled')

    await startControlledGeneration(page, false)

    await expect.poll(
      () => api.isGenerationHeld(),
    ).toBe(true)

    try {
      const imported = replacementResponse(
        original,
        '[CONCURRENT INSERTION]',
      )

      await library.locator('input[type="file"]')
        .setInputFiles({
          name: 'concurrent-insertion.json',
          mimeType: 'application/json',
          buffer: Buffer.from(
            JSON.stringify(imported),
          ),
        })

      await expect(
        library.getByText(
          '[CONCURRENT INSERTION]',
          { exact: false },
        ),
      ).toBeVisible()

      const winner = await readStoredRecords(library)

      expect(winner).toHaveLength(1)
      expect(winner[0].response).toEqual(imported)

      api.releaseGeneration()

      await expectGenerationConflict(page)

      expect(
        await readStoredRecords(page),
      ).toEqual(winner)

      // Cancelling replacement must retain the
      // generated response and imported record.
      const cancelled = await retryWithConsent(
        page,
        false,
      )

      expect(cancelled).toContain(
        'Replace the current guide',
      )

      await expect(
        generationAlert(page),
      ).toContainText('Saving cancelled.')

      await expect(
        retrySavingButton(page),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual(winner)

      expect(api.counters.generation).toBe(2)

      // Explicit fresh consent permits replacement.
      const confirmed = await retryWithConsent(
        page,
        true,
      )

      expect(confirmed).toContain(
        'Replace the current guide',
      )

      await expect(
        page.getByText(
          'Your study guide has been saved.',
          { exact: true },
        ),
      ).toBeVisible()

      const recovered =
        await readStoredRecords(page)

      expect(recovered).toHaveLength(1)

      expect(recovered[0].response).toEqual(
        original.response,
      )

      expect(recovered[0].revision).not.toBe(
        winner[0].revision,
      )

      expect(api.counters.generation).toBe(2)
      expect(api.unexpectedRequests).toEqual([])
    } finally {
      if (api.isGenerationHeld()) {
        api.releaseGeneration()
      }
    }
  },
)

test(
  'concurrent replacement during generation preserves the latest revision',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const library = await context.newPage()

    await openLibrary(library, page.url())

    await page.goto(LECTURE_PATH)

    api.setScenario('controlled')

    await startControlledGeneration(page, true)

    await expect.poll(
      () => api.isGenerationHeld(),
    ).toBe(true)

    try {
      const winner = await importReplacement(
        library,
        original,
        '[CONCURRENT REPLACEMENT]',
      )

      api.releaseGeneration()

      await expectGenerationConflict(page)

      expect(
        await readStoredRecords(page),
      ).toEqual([winner])

      const confirmation = await retryWithConsent(
        page,
        false,
      )

      expect(confirmation).toContain(
        'Replace the current guide',
      )

      await expect(
        generationAlert(page),
      ).toContainText('Saving cancelled.')

      await expect(
        retrySavingButton(page),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual([winner])

      await retryWithConsent(page, true)

      await expect(
        page.getByText(
          'Your study guide has been saved.',
          { exact: true },
        ),
      ).toBeVisible()

      const recovered =
        await readStoredRecords(page)

      expect(recovered).toHaveLength(1)

      expect(recovered[0].response).toEqual(
        original.response,
      )

      expect(recovered[0].revision).not.toBe(
        winner.revision,
      )

      expect(api.counters.generation).toBe(2)

      await page.reload()

      await expect(
        page.getByRole('button', {
          name: 'Regenerate study guide',
          exact: true,
        }),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual(recovered)

      expect(api.counters.generation).toBe(2)
      expect(api.unexpectedRequests).toEqual([])
    } finally {
      if (api.isGenerationHeld()) {
        api.releaseGeneration()
      }
    }
  },
)

test(
  'concurrent deletion during generation requires consent before recreation',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const library = await context.newPage()

    await openLibrary(library, page.url())

    await page.goto(LECTURE_PATH)

    api.setScenario('controlled')

    await startControlledGeneration(page, true)

    await expect.poll(
      () => api.isGenerationHeld(),
    ).toBe(true)

    try {
      await removeGuide(library)

      await expect(
        library.getByRole('heading', {
          name: 'My study guides (0)',
          exact: true,
        }),
      ).toBeVisible()

      expect(
        await readStoredRecords(library),
      ).toEqual([])

      api.releaseGeneration()

      await expectGenerationConflict(page)

      // A deleted record cannot silently reappear.
      expect(
        await readStoredRecords(page),
      ).toEqual([])

      const cancelled = await retryWithConsent(
        page,
        false,
      )

      expect(cancelled).toContain(
        'The previously saved study guide was deleted.',
      )

      await expect(
        generationAlert(page),
      ).toContainText('Saving cancelled.')

      await expect(
        retrySavingButton(page),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual([])

      expect(api.counters.generation).toBe(2)

      const confirmed = await retryWithConsent(
        page,
        true,
      )

      expect(confirmed).toContain(
        'Save the retained generated response',
      )

      await expect(
        page.getByText(
          'Your study guide has been saved.',
          { exact: true },
        ),
      ).toBeVisible()

      const recovered =
        await readStoredRecords(page)

      expect(recovered).toHaveLength(1)

      expect(recovered[0].response).toEqual(
        original.response,
      )

      expect(recovered[0].revision).not.toBe(
        original.revision,
      )

      expect(api.counters.generation).toBe(2)
      expect(api.unexpectedRequests).toEqual([])
    } finally {
      if (api.isGenerationHeld()) {
        api.releaseGeneration()
      }
    }
  },
)

test(
  'repeated conflict during recovery preserves the newest revision',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const original = await generateInitialGuide(page)

    await openLibrary(page)

    const library = await context.newPage()

    await openLibrary(library, page.url())

    await page.goto(LECTURE_PATH)

    api.setScenario('controlled')

    await startControlledGeneration(page, true)

    await expect.poll(
      () => api.isGenerationHeld(),
    ).toBe(true)

    try {
      // R2 replaces the original record while
      // generation is still running.
      const firstWinner = await importReplacement(
        library,
        original,
        '[FIRST RECOVERY CONFLICT]',
      )

      api.releaseGeneration()

      await expectGenerationConflict(page)

      expect(
        await readStoredRecords(page),
      ).toEqual([firstWinner])

      const secondResponse = replacementResponse(
        firstWinner,
        '[SECOND RECOVERY CONFLICT]',
      )

      // Inject R3 immediately before the conditional
      // retry transaction, after replacement consent.
      const secondWinner = await page.evaluate(
        ({ response, firstWinner }) => {
          const winner: SavedStudyGuide = {
            transcript_id:
              firstWinner.transcript_id,
            saved_at: new Date().toISOString(),
            revision: crypto.randomUUID(),
            response,
          }

          const originalConfirm = window.confirm

          window.confirm = (message) => {
            window.confirm = originalConfirm

            if (
              !message.includes(
                'Replace the current guide',
              )
            ) {
              throw new Error(
                'Unexpected recovery confirmation.',
              )
            }

            const originalTransaction =
              IDBDatabase.prototype.transaction

            IDBDatabase.prototype.transaction =
              function (
                storeNames,
                mode,
                options,
              ) {
                const names =
                  typeof storeNames === 'string'
                    ? [storeNames]
                    : storeNames

                if (
                  this.name ===
                    'lecture-intelligence' &&
                  mode === 'readwrite' &&
                  names.includes('study-guides')
                ) {
                  IDBDatabase.prototype.transaction =
                    originalTransaction

                  // Queue the competing write first.
                  // Both transactions use the same
                  // database connection and store.
                  const competing =
                    originalTransaction.call(
                      this,
                      'study-guides',
                      'readwrite',
                    )

                  competing
                    .objectStore('study-guides')
                    .put(winner)
                }

                return originalTransaction.call(
                  this,
                  storeNames,
                  mode,
                  options,
                )
              }

            return true
          }

          return winner
        },
        {
          response: secondResponse,
          firstWinner,
        },
      )

      // Consent is for R2, not for the injected R3.
      await retrySavingButton(page).click()

      await expect(
        generationAlert(page),
      ).toContainText(
        'The saved study guide changed again.',
      )

      await expect(
        generationAlert(page),
      ).toContainText(
        'Your generated response has been retained.',
      )

      await expect(
        retrySavingButton(page),
      ).toBeEnabled()

      // R3 must remain completely unchanged.
      expect(
        await readStoredRecords(page),
      ).toEqual([secondWinner])

      expect(
        await readStoredRecords(library),
      ).toEqual([secondWinner])

      expect(api.counters.generation).toBe(2)

      // A new confirmation is required for R3.
      const cancelled = await retryWithConsent(
        page,
        false,
      )

      expect(cancelled).toContain(
        'Replace the current guide',
      )

      await expect(
        generationAlert(page),
      ).toContainText('Saving cancelled.')

      await expect(
        retrySavingButton(page),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual([secondWinner])

      // Explicit consent now permits replacement.
      const confirmed = await retryWithConsent(
        page,
        true,
      )

      expect(confirmed).toContain(
        'Replace the current guide',
      )

      await expect(
        page.getByText(
          'Your study guide has been saved.',
          { exact: true },
        ),
      ).toBeVisible()

      const recovered =
        await readStoredRecords(page)

      expect(recovered).toHaveLength(1)

      expect(recovered[0].response).toEqual(
        original.response,
      )

      expect(recovered[0].revision).not.toBe(
        secondWinner.revision,
      )

      await expect(
        retrySavingButton(page),
      ).toHaveCount(0)

      await page.reload()

      await expect(
        page.getByRole('button', {
          name: 'Regenerate study guide',
          exact: true,
        }),
      ).toBeEnabled()

      expect(
        await readStoredRecords(page),
      ).toEqual(recovered)

      // No additional AI generation during recovery.
      expect(api.counters.generation).toBe(2)
      expect(api.unexpectedRequests).toEqual([])
    } finally {
      if (api.isGenerationHeld()) {
        api.releaseGeneration()
      }
    }
  },
)
