import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

import {
  installMockLectureApi,
  LECTURE_PATH,
} from '../helpers/mockLectureApi'

import {
  legacyStudyGuide,
  seedStoredRecord,
  readStoredRecords,
} from '../helpers/studyGuideStorage'

type RawRecord = Record<string, unknown>

function corruptedRecord(
  changes: RawRecord,
): RawRecord {
  return {
    ...legacyStudyGuide(),
    ...changes,
  }
}

async function seedCorrupted(
  page: Page,
  changes: RawRecord,
) {
  await page.goto('/')

  const record = corruptedRecord(changes)

  await seedStoredRecord(page, record)

  return record
}

async function seedMixedLibrary(page: Page) {
  await page.goto('/')

  const valid = legacyStudyGuide()

  const invalid = {
    ...legacyStudyGuide(true),
    saved_at: 'invalid-save-date',
  }

  await seedStoredRecord(page, valid)
  await seedStoredRecord(page, invalid)

  return { valid, invalid }
}

const invalidScenarios = [
  {
    id: 'CR-01',
    name: 'malformed stored response',
    changes: {
      response: {},
    },
  },
  {
    id: 'CR-02',
    name: 'mismatched transcript identity',
    changes: {
      response: legacyStudyGuide(true).response,
    },
  },
  {
    id: 'CR-03',
    name: 'invalid save date',
    changes: {
      saved_at: 'not-a-valid-date',
    },
  },
  {
    id: 'CR-04',
    name: 'empty revision',
    changes: {
      revision: '',
    },
  },
  {
    id: 'CR-05',
    name: 'non-string revision',
    changes: {
      revision: 12345,
    },
  },
]

for (const scenario of invalidScenarios) {
  test(
    `${scenario.id}: rejects ${scenario.name}`,
    async ({ page, context }) => {
      const api = await installMockLectureApi(context)

      const record = await seedCorrupted(
        page,
        scenario.changes,
      )

      await page.goto('/study-guides')

      await expect(
        page.getByRole('alert').first(),
      ).toBeVisible()

      await expect(
        page.getByRole('heading', {
          name: 'My study guides (0)',
          exact: true,
        }),
      ).toBeVisible()

      await expect(
        page.getByRole('button', {
          name: 'Remove',
          exact: true,
        }),
      ).toHaveCount(0)

      expect(
        await readStoredRecords(page),
      ).toEqual([record])

      expect(api.counters.generation).toBe(0)
      expect(api.unexpectedRequests).toEqual([])
    },
  )
}

test(
  'CR-06: corrupted record blocks unsafe generation',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const record = await seedCorrupted(page, {
      saved_at: 'invalid-save-date',
    })

    await page.goto(LECTURE_PATH)

    await expect(
      page.getByText(
        'Ready for AI processing',
        { exact: true },
      ),
    ).toBeVisible()

    await expect(
      page.getByRole('button', {
        name: 'Generate study guide',
        exact: true,
      }),
    ).toBeDisabled()

    expect(
      await readStoredRecords(page),
    ).toEqual([record])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-07: valid guide remains accessible alongside corrupted record',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await seedMixedLibrary(page)

    await page.goto('/study-guides')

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
      page.getByRole('alert').first(),
    ).toBeVisible()

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-08: corrupted records survive library access unchanged',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const { valid, invalid } =
      await seedMixedLibrary(page)

    await page.goto('/study-guides')

    await expect(
      page.getByRole('alert').first(),
    ).toBeVisible()

    const records = await readStoredRecords(page)

    expect(records).toHaveLength(2)

    expect(records).toEqual(
      expect.arrayContaining([valid, invalid]),
    )

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-09: dashboard statistics exclude corrupted records',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await seedMixedLibrary(page)

    await page.reload()

    const studyGuideCard = page
      .locator('.stat-card')
      .filter({
        has: page.getByText(
          'Study guides',
          { exact: true },
        ),
      })

    await expect(
      studyGuideCard.locator('strong'),
    ).toHaveText('1')

    await expect(
      studyGuideCard,
    ).toContainText('14 key concepts')

    await expect(
      studyGuideCard,
    ).toContainText(/1.*(invalid|corrupt)/i)

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-10: imports a valid guide alongside corrupted storage',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const invalid = await seedCorrupted(page, {
      saved_at: 'invalid-save-date',
    })

    const valid = legacyStudyGuide(true)

    await page.goto('/study-guides')

    await expect(
      page.locator('.sg-storage-warning'),
    ).toContainText('1 invalid study-guide record')

    const input = page.locator('input[type="file"]')

    await expect(input).toBeEnabled()

    await input.setInputFiles({
      name: 'valid-guide.json',
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify(valid.response),
      ),
    })

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (1)',
        exact: true,
      }),
    ).toBeVisible()

    await expect(
      page.locator('.sg-storage-warning'),
    ).toBeVisible()

    const records = await readStoredRecords(page)

    expect(records).toHaveLength(2)

    expect(records).toContainEqual(invalid)

    expect(records).toContainEqual(
      expect.objectContaining({
        transcript_id: valid.transcript_id,
        response: valid.response,
        revision: expect.any(String),
      }),
    )

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-11: valid deletion preserves corrupted records',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const { invalid } = await seedMixedLibrary(page)

    await page.goto('/study-guides')

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (1)',
        exact: true,
      }),
    ).toBeVisible()

    page.once('dialog', (dialog) => dialog.accept())

    await page.getByRole('button', {
      name: 'Remove',
      exact: true,
    }).click()

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (0)',
        exact: true,
      }),
    ).toBeVisible()

    await expect(
      page.locator('.sg-storage-warning'),
    ).toContainText('1 invalid study-guide record')

    expect(await readStoredRecords(page))
      .toEqual([invalid])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-12: import cannot overwrite a corrupted record',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const invalid = await seedCorrupted(page, {
      saved_at: 'invalid-save-date',
    })

    const replacement = legacyStudyGuide().response

    await page.goto('/study-guides')

    await expect(
      page.locator('.sg-storage-warning'),
    ).toBeVisible()

    const input = page.locator('input[type="file"]')

    await expect(input).toBeEnabled()

    let confirmations = 0

    page.on('dialog', async (dialog) => {
      confirmations++
      await dialog.accept()
    })

    await input.setInputFiles({
      name: 'unsafe-replacement.json',
      mimeType: 'application/json',
      buffer: Buffer.from(
        JSON.stringify(replacement),
      ),
    })

    await expect(
      page.locator('.sg-import').locator('..')
        .locator('.sg-error'),
    ).toContainText('Invalid study-guide save date.')

    expect(confirmations).toBe(0)

    expect(await readStoredRecords(page))
      .toEqual([invalid])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-13: deletion rejects a newly corrupted record',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.goto('/')

    const original = legacyStudyGuide()

    await seedStoredRecord(page, original)

    await page.goto('/study-guides')

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (1)',
        exact: true,
      }),
    ).toBeVisible()

    const corrupted = {
      ...original,
      saved_at: 'invalid-save-date',
    }

    await seedStoredRecord(page, corrupted)

    page.once('dialog', (dialog) => dialog.accept())

    await page.getByRole('button', {
      name: 'Remove',
      exact: true,
    }).click()

    await expect(
      page.locator('.sg-error'),
    ).toContainText('Invalid study-guide save date.')

    expect(await readStoredRecords(page))
      .toEqual([corrupted])

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-14: multiple corrupted records produce an accurate warning',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    await page.goto('/')

    const first = {
      ...legacyStudyGuide(),
      saved_at: 'invalid-date',
    }

    const second = {
      ...legacyStudyGuide(true),
      revision: '',
    }

    await seedStoredRecord(page, first)
    await seedStoredRecord(page, second)

    await page.goto('/study-guides')

    await expect(
      page.locator('.sg-storage-warning'),
    ).toContainText(
      '2 invalid study-guide records detected.',
    )

    await expect(
      page.getByRole('heading', {
        name: 'My study guides (0)',
        exact: true,
      }),
    ).toBeVisible()

    await expect(
      page.getByText(
        'Import a study guide to start your library.',
        { exact: true },
      ),
    ).toHaveCount(0)

    const records = await readStoredRecords(page)

    expect(records).toHaveLength(2)

    expect(records).toEqual(
      expect.arrayContaining([first, second]),
    )

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)

test(
  'CR-15: partial library remains available after refresh',
  async ({ page, context }) => {
    const api = await installMockLectureApi(context)

    const { valid, invalid } =
      await seedMixedLibrary(page)

    await page.goto('/study-guides')

    await expect(
      page.locator('.sg-storage-warning'),
    ).toBeVisible()

    await page.reload()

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
      page.locator('.sg-storage-warning'),
    ).toContainText('1 invalid study-guide record')

    const records = await readStoredRecords(page)

    expect(records).toHaveLength(2)

    expect(records).toEqual(
      expect.arrayContaining([valid, invalid]),
    )

    expect(api.counters.generation).toBe(0)
    expect(api.unexpectedRequests).toEqual([])
  },
)
