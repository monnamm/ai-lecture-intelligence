import test from 'node:test'
import assert from 'node:assert/strict'

import {
  GENERATION_LOCK_NAME,
  GenerationBusyError,
  isLocalGenerationActive,
  supportsBrowserLocks,
  isBrowserGenerationActive,
  withExclusiveGeneration,
} from '../../src/services/generationConcurrency.ts'

function installNavigator(t, value) {
  const original = Object.getOwnPropertyDescriptor(
    globalThis,
    'navigator',
  )

  Object.defineProperty(globalThis, 'navigator', {
    configurable: true,
    value,
  })

  t.after(() => {
    if (original) {
      Object.defineProperty(
        globalThis,
        'navigator',
        original,
      )
    } else {
      delete globalThis.navigator
    }
  })
}

test('initial generation state is idle', () => {
  assert.equal(isLocalGenerationActive(), false)
})

test('unsupported browser uses local protection', async (t) => {
  installNavigator(t, {})

  assert.equal(supportsBrowserLocks(), false)

  const result = await withExclusiveGeneration(
    async () => {
      assert.equal(isLocalGenerationActive(), true)
      return 'success'
    },
  )

  assert.equal(result, 'success')
  assert.equal(isLocalGenerationActive(), false)
})

test('successful operation releases local protection', async (t) => {
  installNavigator(t, {})

  await withExclusiveGeneration(async () => {})

  assert.equal(isLocalGenerationActive(), false)
})

test('failed operation releases local protection', async (t) => {
  installNavigator(t, {})

  await assert.rejects(
    withExclusiveGeneration(async () => {
      throw new Error('Synthetic failure')
    }),
    /Synthetic failure/,
  )

  assert.equal(isLocalGenerationActive(), false)
})

test('overlapping local operation is rejected', async (t) => {
  installNavigator(t, {})

  let release
  let executions = 0

  const first = withExclusiveGeneration(async () => {
    executions += 1

    await new Promise((resolve) => {
      release = resolve
    })
  })

  try {
    await assert.rejects(
      withExclusiveGeneration(async () => {
        executions += 1
      }),
      GenerationBusyError,
    )

    assert.equal(executions, 1)
    assert.equal(isLocalGenerationActive(), true)
  } finally {
    release()
    await first
  }

  assert.equal(isLocalGenerationActive(), false)
})

test('Web Locks uses exclusive non-blocking acquisition', async (t) => {
  let requestedName
  let requestedOptions

  installNavigator(t, {
    locks: {
      request: async (name, options, callback) => {
        requestedName = name
        requestedOptions = options

        return await callback({ name })
      },
    },
  })

  const result = await withExclusiveGeneration(
    async () => 'success',
  )

  assert.equal(requestedName, GENERATION_LOCK_NAME)

  assert.deepEqual(requestedOptions, {
    mode: 'exclusive',
    ifAvailable: true,
  })

  assert.equal(result, 'success')
  assert.equal(isLocalGenerationActive(), false)
})

test('unavailable browser lock prevents execution', async (t) => {
  let executions = 0

  installNavigator(t, {
    locks: {
      request: async (name, options, callback) => {
        return await callback(null)
      },
    },
  })

  await assert.rejects(
    withExclusiveGeneration(async () => {
      executions += 1
    }),
    GenerationBusyError,
  )

  assert.equal(executions, 0)
  assert.equal(isLocalGenerationActive(), false)
})

test('browser lock failure releases local protection', async (t) => {
  installNavigator(t, {
    locks: {
      request: async () => {
        throw new Error('Lock service unavailable')
      },
    },
  })

  await assert.rejects(
    withExclusiveGeneration(async () => {}),
    /Lock service unavailable/,
  )

  assert.equal(isLocalGenerationActive(), false)
})

test('detects generation in another browser context', async (t) => {
  installNavigator(t, {
    locks: {
      request: async () => {},
      query: async () => ({
        held: [
          {
            name: GENERATION_LOCK_NAME,
            mode: 'exclusive',
          },
        ],
        pending: [],
      }),
    },
  })

  assert.equal(await isBrowserGenerationActive(), true)
})

test('unrelated browser locks do not block generation', async (t) => {
  installNavigator(t, {
    locks: {
      request: async () => {},
      query: async () => ({
        held: [
          {
            name: 'unrelated-operation',
          },
        ],
        pending: [],
      }),
    },
  })

  assert.equal(await isBrowserGenerationActive(), false)
})

test('failed lock observation is handled safely', async (t) => {
  installNavigator(t, {
    locks: {
      request: async () => {},
      query: async () => {
        throw new Error('Query unavailable')
      },
    },
  })

  assert.equal(await isBrowserGenerationActive(), false)
})

test('manual retry succeeds after previous operation', async (t) => {
  installNavigator(t, {})

  await withExclusiveGeneration(async () => 'first')

  const result = await withExclusiveGeneration(
    async () => 'second',
  )

  assert.equal(result, 'second')
  assert.equal(isLocalGenerationActive(), false)
})
