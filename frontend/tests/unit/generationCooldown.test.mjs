import {
  test,
  beforeEach,
  afterEach,
} from 'node:test'

import assert from 'node:assert/strict'

const NOW = Date.UTC(2026, 11, 8, 12, 0, 0)

const originalNow = Date.now

let storage
let engine
let moduleVersion = 0
let currentTime

beforeEach(async () => {
  currentTime = NOW

  Date.now = () => currentTime

  storage = new Map()

  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem(key) {
        return storage.get(key) ?? null
      },

      setItem(key, value) {
        storage.set(key, String(value))
      },

      removeItem(key) {
        storage.delete(key)
      },
    },
  })

  engine = await import(
    `../../src/services/generationCooldown.ts?test=${moduleVersion++}`
  )
})

afterEach(() => {
  Date.now = originalNow
  delete globalThis.localStorage
})

test('parses numeric Retry-After seconds', () => {
  assert.equal(
    engine.parseRetryAfter('60', NOW),
    NOW + 60000,
  )

  assert.equal(
    engine.parseRetryAfter('120', NOW),
    NOW + 120000,
  )
})

test('accepts a zero-second cooldown', () => {
  assert.equal(
    engine.parseRetryAfter('0', NOW),
    NOW,
  )
})

test('parses a valid future HTTP date', () => {
  const future = NOW + 90000

  assert.equal(
    engine.parseRetryAfter(
      new Date(future).toUTCString(),
      NOW,
    ),
    future,
  )
})

test('past HTTP dates require no additional wait', () => {
  assert.equal(
    engine.parseRetryAfter(
      new Date(NOW - 60000).toUTCString(),
      NOW,
    ),
    NOW,
  )
})

test('missing headers use the default cooldown', () => {
  for (const value of [null, undefined, '', ' ']) {
    assert.equal(
      engine.parseRetryAfter(value, NOW),
      NOW + 60000,
    )
  }
})

test('malformed headers use the default cooldown', () => {
  const invalid = [
    '-1',
    '1.5',
    'Infinity',
    'NaN',
    '1e3',
    'invalid',
    '2026-12-09',
    '999999999999999999999999999999999',
  ]

  for (const value of invalid) {
    assert.equal(
      engine.parseRetryAfter(value, NOW),
      NOW + 60000,
      `Unexpected result for ${value}`,
    )
  }
})

test('initial state permits generation', () => {
  assert.equal(engine.isCooldownActive(), false)

  assert.equal(
    engine.getCooldownRemainingSeconds(),
    0,
  )

  assert.doesNotThrow(
    engine.assertGenerationAllowed,
  )
})

test('activation stores the cooldown deadline', () => {
  const deadline = engine.activateCooldown('60')

  assert.equal(deadline, NOW + 60000)

  assert.equal(
    storage.get(engine.COOLDOWN_STORAGE_KEY),
    String(deadline),
  )

  assert.equal(engine.isCooldownActive(), true)
})

test('remaining seconds decrease with elapsed time', () => {
  engine.activateCooldown('60')

  currentTime += 15500

  assert.equal(
    engine.getCooldownRemainingSeconds(),
    45,
  )
})

test('shorter cooldown cannot overwrite a longer one', () => {
  engine.activateCooldown('120')

  currentTime += 10000

  engine.activateCooldown('30')

  assert.equal(
    engine.getCooldownDeadline(),
    NOW + 120000,
  )
})

test('longer cooldown extends the existing deadline', () => {
  engine.activateCooldown('30')
  engine.activateCooldown('120')

  assert.equal(
    engine.getCooldownDeadline(),
    NOW + 120000,
  )
})

test('expired cooldown permits manual generation', () => {
  engine.activateCooldown('60')

  currentTime += 60000

  assert.equal(engine.isCooldownActive(), false)

  assert.equal(
    engine.getCooldownRemainingSeconds(),
    0,
  )

  assert.doesNotThrow(
    engine.assertGenerationAllowed,
  )
})

test('active cooldown rejects generation attempts', () => {
  engine.activateCooldown('60')

  assert.throws(
    engine.assertGenerationAllowed,
    (error) => {
      assert.equal(
        error.name,
        'GenerationCooldownError',
      )

      assert.equal(
        error.remainingSeconds,
        60,
      )

      return true
    },
  )
})

test('stored cooldown survives module reinitialisation', async () => {
  engine.activateCooldown('60')

  currentTime += 20000

  const restored = await import(
    `../../src/services/generationCooldown.ts?test=${moduleVersion++}`
  )

  assert.equal(
    restored.getCooldownRemainingSeconds(),
    40,
  )
})

test('invalid stored deadlines are ignored', () => {
  for (const value of [
    'invalid',
    '-100',
    'Infinity',
    '1.5',
    '999999999999999999999999',
  ]) {
    storage.set(
      engine.COOLDOWN_STORAGE_KEY,
      value,
    )

    assert.equal(
      engine.isCooldownActive(),
      false,
    )
  }
})

test('storage failures preserve in-memory protection', () => {
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem() {
        throw new Error('Storage unavailable')
      },

      setItem() {
        throw new Error('Storage unavailable')
      },
    },
  })

  engine.activateCooldown('60')

  assert.equal(engine.isCooldownActive(), true)

  assert.equal(
    engine.getCooldownRemainingSeconds(),
    60,
  )

  currentTime += 60000

  assert.equal(engine.isCooldownActive(), false)
})

test('recognises a deadline written by another context', () => {
  storage.set(
    engine.COOLDOWN_STORAGE_KEY,
    String(NOW + 90000),
  )

  assert.equal(
    engine.getCooldownRemainingSeconds(),
    90,
  )
})
