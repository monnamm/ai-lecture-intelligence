import { readFileSync } from 'node:fs'
import type { Page } from '@playwright/test'

import type {
  SavedStudyGuide,
} from '../../src/services/studyGuideLibrary'

import type {
  StudyGuideResponse,
} from '../../src/types/studyGuide'

export function syntheticStudyGuide(
  second = false,
): StudyGuideResponse {
  const name = second
    ? 'concurrency_study_guide_b.json'
    : 'automata_study_guide.json'

  return JSON.parse(
    readFileSync(
      new URL(`../fixtures/${name}`, import.meta.url),
      'utf8',
    ),
  ) as StudyGuideResponse
}

export function legacyStudyGuide(
  second = false,
): SavedStudyGuide {
  const response = syntheticStudyGuide(second)

  return {
    transcript_id: response.transcript_id,
    saved_at: '2026-01-01T12:00:00.000Z',
    response,
  }
}

export async function seedStoredRecord(
  page: Page,
  record: Record<string, unknown> | SavedStudyGuide,
): Promise<void> {
  await page.evaluate((value) => {
    return new Promise<void>((resolve, reject) => {
      const request = indexedDB.open(
        'lecture-intelligence',
        1,
      )

      request.onupgradeneeded = () => {
        const database = request.result

        if (
          !database.objectStoreNames.contains(
            'study-guides',
          )
        ) {
          database.createObjectStore(
            'study-guides',
            { keyPath: 'transcript_id' },
          )
        }
      }

      request.onerror = () => {
        reject(request.error)
      }

      request.onsuccess = () => {
        const database = request.result

        try {
          const transaction = database.transaction(
            'study-guides',
            'readwrite',
          )

          transaction.oncomplete = () => {
            database.close()
            resolve()
          }

          transaction.onabort = () => {
            database.close()
            reject(
              transaction.error ??
                new Error('Seed transaction aborted.'),
            )
          }

          transaction.objectStore(
            'study-guides',
          ).put(value)
        } catch (error) {
          database.close()
          reject(error)
        }
      }
    })
  }, record)
}

export async function readStoredRecords(
  page: Page,
): Promise<unknown[]> {
  return page.evaluate(() => {
    return new Promise<unknown[]>((resolve, reject) => {
      const request = indexedDB.open(
        'lecture-intelligence',
        1,
      )

      request.onerror = () => {
        reject(request.error)
      }

      request.onsuccess = () => {
        const database = request.result

        try {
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

          transaction.onabort = () => {
            database.close()
            reject(
              transaction.error ??
                new Error('Read transaction aborted.'),
            )
          }
        } catch (error) {
          database.close()
          reject(error)
        }
      }
    })
  })
}
