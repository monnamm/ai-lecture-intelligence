/**
 * Browser-wide coordination for AI generation.
 *
 * The backend remains the authoritative concurrency guard.
 */

export const GENERATION_LOCK_NAME =
  'lecture-intelligence:ai-generation'

let localGenerationActive = false

export class GenerationBusyError extends Error {
  constructor() {
    super(
      'Another AI generation is already running. ' +
      'Please try again after it finishes.',
    )

    this.name = 'GenerationBusyError'
  }
}

export function isLocalGenerationActive(): boolean {
  return localGenerationActive
}

export function supportsBrowserLocks(): boolean {
  return (
    typeof navigator !== 'undefined' &&
    typeof navigator.locks?.request === 'function'
  )
}

export async function isBrowserGenerationActive():
  Promise<boolean> {

  if (localGenerationActive) {
    return true
  }

  if (!supportsBrowserLocks()) {
    return false
  }

  try {
    const snapshot = await navigator.locks.query()

    return (
      localGenerationActive ||
      (snapshot.held ?? []).some(
        (lock) => lock.name === GENERATION_LOCK_NAME,
      )
    )
  } catch {
    return localGenerationActive
  }
}

export async function withExclusiveGeneration<T>(
  operation: () => Promise<T>,
): Promise<T> {

  if (localGenerationActive) {
    throw new GenerationBusyError()
  }

  localGenerationActive = true

  try {
    if (!supportsBrowserLocks()) {
      return await operation()
    }

    return await navigator.locks.request(
      GENERATION_LOCK_NAME,
      {
        mode: 'exclusive',
        ifAvailable: true,
      },
      async (lock) => {
        if (!lock) {
          throw new GenerationBusyError()
        }

        return await operation()
      },
    )
  } finally {
    localGenerationActive = false
  }
}
