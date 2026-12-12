import { test, expect } from '@playwright/test'

test.beforeEach(async ({ context }) => {
  await context.route('**/api/**', async (route) => {
    const url = new URL(route.request().url())

    if (
      url.pathname === '/api/health' &&
      route.request().method() === 'GET'
    ) {
      await route.fulfill({
        status: 200,
        json: {
          status: 'ok',
          service: 'AI Lecture Intelligence',
          version: '0.1.0',
        },
      })

      return
    }

    // Never forward unrecognised API requests.
    await route.abort('blockedbyclient')
  })
})

test('application launches successfully', async ({
  page,
}) => {
  await page.goto('/')

  await expect(
    page.getByText('Learn with clarity.', {
      exact: true,
    }),
  ).toBeVisible()
})

test('health endpoint is intercepted', async ({
  page,
}) => {
  await page.goto('/')

  const health = await page.evaluate(async () => {
    const response = await fetch('/api/health')
    return response.json()
  })

  expect(health.status).toBe('ok')
  expect(health.service).toBe(
    'AI Lecture Intelligence',
  )
})

test('unrecognised AI requests are blocked', async ({
  page,
}) => {
  await page.goto('/')

  const blocked = await page.evaluate(async () => {
    try {
      await fetch(
        '/api/transcripts/mock-id/study-guide',
        { method: 'POST' },
      )

      return false
    } catch {
      return true
    }
  })

  expect(blocked).toBe(true)
})

test('browser storage can be written', async ({
  page,
}) => {
  await page.goto('/')

  await page.evaluate(() => {
    localStorage.setItem(
      'playwright-isolation-test',
      'temporary',
    )
  })

  const value = await page.evaluate(() =>
    localStorage.getItem(
      'playwright-isolation-test',
    ),
  )

  expect(value).toBe('temporary')
})

test('browser contexts have isolated storage', async ({
  page,
}) => {
  await page.goto('/')

  const value = await page.evaluate(() =>
    localStorage.getItem(
      'playwright-isolation-test',
    ),
  )

  expect(value).toBeNull()
})

test('preview server independently blocks real API access', async ({
  request,
}) => {
  const response = await request.post(
    '/api/transcripts/mock-id/study-guide',
  )

  expect(response.status()).toBe(403)

  const data = await response.json()

  expect(data.detail).toBe(
    'Real API access is disabled during testing.',
  )
})
