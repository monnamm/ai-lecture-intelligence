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

import type {
  SavedStudyGuide,
} from '../../src/services/studyGuideLibrary'

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

async function openLibrary(page: Page) {
  await page.goto('/study-guides')

  await expect(
    page.getByRole('heading', {
      name: 'My study guides (1)',
      exact: true,
    }),
  ).toBeVisible()
}

async function seedLegacy(page: Page) {
  await page.goto('/')

  const record = legacyStudyGuide()

  await seedStoredRecord(page, record)

  return record
}

async function expectGuideRendered(page: Page) {
  await expect(
    page.getByText(
      'Showing 14 of 14 concepts',
      { exact: true },
    ),
  ).toBeVisible()
}

async function removeGuide(page: Page) {
  page.once('dialog', (dialog) => dialog.accept())

  await page.getByRole('button', {
    name: 'Remove',
    exact: true,
  }).click()
}

test('LC-01: legacy record without revision loads normally', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const record = await seedLegacy(page)

  await openLibrary(page)
  await expectGuideRendered(page)

  expect(await readStoredRecords(page)).toEqual([
    record,
  ])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-02: legacy record remains readable after refresh', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const record = await seedLegacy(page)

  await openLibrary(page)
  await expectGuideRendered(page)

  await page.reload()

  await expectGuideRendered(page)

  expect(await readStoredRecords(page)).toEqual([
    record,
  ])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-03: replacing a legacy record assigns a UUID revision', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const record = await seedLegacy(page)

  await openLibrary(page)

  const replacement = structuredClone(record.response)

  replacement.study_guide
    .sections[0].concepts[0].explanation +=
      ' [LEGACY REPLACEMENT TEST]'

  page.once('dialog', (dialog) => dialog.accept())

  await page.locator('input[type="file"]')
    .setInputFiles({
      name: 'legacy-replacement.json',
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify(replacement),
      ),
    })

  await expect(
    page.getByText(
      '[LEGACY REPLACEMENT TEST]',
      { exact: false },
    ),
  ).toBeVisible()

  const records = (
    await readStoredRecords(page)
  ) as SavedStudyGuide[]

  expect(records).toHaveLength(1)

  expect(records[0].revision).toMatch(UUID_PATTERN)

  expect(records[0].transcript_id)
    .toBe(record.transcript_id)

  expect(records[0].response).toEqual(replacement)

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-04: a legacy record can be safely deleted', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await seedLegacy(page)
  await openLibrary(page)

  await removeGuide(page)

  await expect(
    page.getByRole('heading', {
      name: 'My study guides (0)',
      exact: true,
    }),
  ).toBeVisible()

  expect(await readStoredRecords(page)).toEqual([])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-05: stale legacy deletion preserves changed content', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const original = await seedLegacy(page)

  await openLibrary(page)

  const changed = structuredClone(original)

  changed.response.study_guide
    .sections[0].concepts[0].explanation +=
      ' [CHANGED LEGACY RECORD]'

  // Keep the original save date and omit revision.
  // Content comparison must detect the change.

  await seedStoredRecord(page, changed)

  await removeGuide(page)

  await expect(
    page.getByRole('alert'),
  ).toContainText('Nothing was deleted.')

  expect(await readStoredRecords(page)).toEqual([
    changed,
  ])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-06: stale legacy deletion preserves modern replacement', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  const original = await seedLegacy(page)

  await openLibrary(page)

  const replacement: SavedStudyGuide = {
    ...structuredClone(original),
    revision: '00000000-0000-4000-8000-000000000201',
  }

  // Identical content and date, but a new revision.

  await seedStoredRecord(page, replacement)

  await removeGuide(page)

  await expect(
    page.getByRole('alert'),
  ).toContainText('Nothing was deleted.')

  expect(await readStoredRecords(page)).toEqual([
    replacement,
  ])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})

test('LC-07: opaque non-UUID revisions remain supported', async ({
  page,
  context,
}) => {
  const api = await installMockLectureApi(context)

  await page.goto('/')

  const record: SavedStudyGuide = {
    ...legacyStudyGuide(),
    revision: 'legacy-revision-001',
  }

  await seedStoredRecord(page, record)

  await openLibrary(page)
  await expectGuideRendered(page)

  expect(await readStoredRecords(page)).toEqual([
    record,
  ])

  await removeGuide(page)

  await expect(
    page.getByRole('heading', {
      name: 'My study guides (0)',
      exact: true,
    }),
  ).toBeVisible()

  expect(await readStoredRecords(page)).toEqual([])

  expect(api.counters.generation).toBe(0)
  expect(api.unexpectedRequests).toEqual([])
})
