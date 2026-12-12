import { validateStudyGuide } from './studyGuideValidation'

import {
  publishStudyGuideChange,
} from './studyGuideNotifications'

import type {
  StudyGuideResponse,
} from '../types/studyGuide'

const DATABASE_NAME = 'lecture-intelligence'
const DATABASE_VERSION = 1
const STORE_NAME = 'study-guides'

export interface SavedStudyGuide {
  transcript_id: string
  saved_at: string
  revision?: string
  response: StudyGuideResponse
}

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    let abandoned = false

    const request = indexedDB.open(
      DATABASE_NAME,
      DATABASE_VERSION,
    )

    request.onupgradeneeded = () => {
      const database = request.result

      if (!database.objectStoreNames.contains(STORE_NAME)) {
        database.createObjectStore(STORE_NAME, {
          keyPath: 'transcript_id',
        })
      }
    }

    request.onsuccess = () => {
      const database = request.result

      // A blocked opening may succeed after its caller
      // has already received a rejection.
      if (abandoned) {
        database.close()
        return
      }

      database.onversionchange = () => database.close()

      resolve(database)
    }

    request.onerror = () => {
      reject(
        request.error ??
          new Error('Unable to open study-guide storage.'),
      )
    }

    request.onblocked = () => {
      abandoned = true

      reject(
        new Error(
          'Study-guide storage is blocked by another browser tab.',
        ),
      )
    }
  })
}

async function runTransaction<T>(
  mode: IDBTransactionMode,
  operation: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const database = await openDatabase()

  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = database.transaction(
        STORE_NAME,
        mode,
      )

      const store = transaction.objectStore(STORE_NAME)
      const request = operation(store)

      transaction.oncomplete = () => {
        resolve(request.result)
      }

      transaction.onerror = () => {
        reject(
          transaction.error ??
            new Error('Study-guide storage operation failed.'),
        )
      }

      transaction.onabort = () => {
        reject(
          transaction.error ??
            new Error('Study-guide storage operation aborted.'),
        )
      }
    })
  } finally {
    database.close()
  }
}

function validateSavedRecord(
  input: unknown,
): SavedStudyGuide {
  if (
    typeof input !== 'object' ||
    input === null
  ) {
    throw new Error('Invalid saved study-guide record.')
  }

  const record = input as Record<string, unknown>

  const response = validateStudyGuide(record.response)

  if (record.transcript_id !== response.transcript_id) {
    throw new Error('Saved transcript identity mismatch.')
  }

  if (
    typeof record.saved_at !== 'string' ||
    !Number.isFinite(Date.parse(record.saved_at))
  ) {
    throw new Error('Invalid study-guide save date.')
  }

  const revision = record.revision

  if (
    revision !== undefined &&
    (
      typeof revision !== 'string' ||
      revision.trim().length === 0
    )
  ) {
    throw new Error('Invalid study-guide revision.')
  }

  return {
    transcript_id: response.transcript_id,
    saved_at: record.saved_at,
    ...(revision === undefined ? {} : { revision }),
    response,
  }
}

export class StudyGuideConflictError extends Error {
  constructor() {
    super(
      'The saved study guide changed after confirmation. ' +
      'Review the current guide before trying again.',
    )

    this.name = 'StudyGuideConflictError'
  }
}

/**
 * Compare validated record snapshots.
 * New records use unique revisions.
 * Legacy records use their contents and save date.
 */
export function sameSavedStudyGuide(
  expected: SavedStudyGuide | null,
  current: SavedStudyGuide | null,
): boolean {
  if (expected === null || current === null) {
    return expected === current
  }

  if (
    expected.transcript_id !== current.transcript_id
  ) {
    return false
  }

  if (
    expected.revision !== undefined ||
    current.revision !== undefined
  ) {
    return (
      expected.revision !== undefined &&
      expected.revision === current.revision
    )
  }

  return (
    expected.saved_at === current.saved_at &&
    JSON.stringify(expected.response) ===
      JSON.stringify(current.response)
  )
}

/**
 * Read, compare and mutate inside one readwrite
 * transaction. No asynchronous work is performed
 * between comparison and mutation.
 */
async function runConditionalMutation(
  transcriptId: string,
  expected: SavedStudyGuide | null,
  mutate: (store: IDBObjectStore) => IDBRequest,
): Promise<void> {
  const database = await openDatabase()

  try {
    await new Promise<void>((resolve, reject) => {
      const transaction = database.transaction(
        STORE_NAME,
        'readwrite',
      )

      let failure: unknown

      transaction.oncomplete = () => {
        resolve()
      }

      transaction.onerror = () => {
        failure ??=
          transaction.error ??
          new Error('Study-guide storage operation failed.')
      }

      transaction.onabort = () => {
        reject(
          failure ??
          transaction.error ??
          new Error('Study-guide storage operation aborted.'),
        )
      }

      const store = transaction.objectStore(STORE_NAME)

      function abortWith(error: unknown) {
        failure = error

        try {
          transaction.abort()
        } catch {
          reject(error)
        }
      }

      try {
        const request = store.get(transcriptId)

        request.onsuccess = () => {
          try {
            const current =
              request.result === undefined
                ? null
                : validateSavedRecord(request.result)

            if (!sameSavedStudyGuide(expected, current)) {
              throw new StudyGuideConflictError()
            }

            mutate(store)
          } catch (error) {
            abortWith(error)
          }
        }
      } catch (error) {
        abortWith(error)
      }
    })
  } finally {
    database.close()
  }
}

export async function saveStudyGuide(
  input: unknown,
  expected: SavedStudyGuide | null,
): Promise<SavedStudyGuide> {
  const response = validateStudyGuide(input)

  const record: SavedStudyGuide = {
    transcript_id: response.transcript_id,
    saved_at: new Date().toISOString(),
    revision: crypto.randomUUID(),
    response,
  }

  await runConditionalMutation(
    record.transcript_id,
    expected,
    (store) => store.put(record),
  )

  publishStudyGuideChange({
    transcriptId: record.transcript_id,
    action: 'saved',
  })

  return record
}

export interface StudyGuideLibrarySnapshot {
  records: SavedStudyGuide[]
  invalidRecordCount: number
}

/**
 * Restore valid records independently.
 * Invalid records are counted but never modified.
 * Database and transaction failures still reject.
 */
export async function readStudyGuideLibrary():
  Promise<StudyGuideLibrarySnapshot> {
  const storedRecords = await runTransaction(
    'readonly',
    (store) => store.getAll(),
  )

  const records: SavedStudyGuide[] = []
  let invalidRecordCount = 0

  for (const storedRecord of storedRecords) {
    try {
      records.push(
        validateSavedRecord(storedRecord),
      )
    } catch {
      invalidRecordCount++
    }
  }

  records.sort(
    (a, b) =>
      Date.parse(b.saved_at) -
      Date.parse(a.saved_at),
  )

  return {
    records,
    invalidRecordCount,
  }
}

/**
 * Strict library read for consumers that require
 * every stored record to be valid.
 */
export async function listStudyGuides():
  Promise<SavedStudyGuide[]> {
  const snapshot = await readStudyGuideLibrary()

  if (snapshot.invalidRecordCount > 0) {
    throw new Error(
      'The study-guide library contains invalid records.',
    )
  }

  return snapshot.records
}

export async function getSavedStudyGuide(
  transcriptId: string,
): Promise<SavedStudyGuide | null> {
  const record = await runTransaction(
    'readonly',
    (store) => store.get(transcriptId),
  )

  if (record === undefined) {
    return null
  }

  return validateSavedRecord(record)
}

export async function deleteStudyGuide(
  transcriptId: string,
  expected: SavedStudyGuide | null,
): Promise<void> {
  await runConditionalMutation(
    transcriptId,
    expected,
    (store) => store.delete(transcriptId),
  )

  publishStudyGuideChange({
    transcriptId,
    action: 'deleted',
  })
}

export async function getStudyGuideStatistics() {
  const {
    records: guides,
    invalidRecordCount,
  } = await readStudyGuideLibrary()

  return {
    invalidRecordCount,
    guideCount: guides.length,
    conceptCount: guides.reduce(
      (total, record) =>
        total + record.response.study_guide.total_concepts,
      0,
    ),
    topicCount: guides.reduce(
      (total, record) =>
        total + record.response.study_guide.section_count,
      0,
    ),
  }
}
