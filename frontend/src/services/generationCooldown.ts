export const COOLDOWN_STORAGE_KEY =
  'lecture-intelligence.generation-cooldown.v1'

export const DEFAULT_COOLDOWN_SECONDS = 60

let memoryDeadline = 0

export function parseRetryAfter(
  header: string | null | undefined,
  now = Date.now(),
): number {
  const fallback =
    now + DEFAULT_COOLDOWN_SECONDS * 1000

  const value = header?.trim()

  if (!value) return fallback

  if (/^\d+$/.test(value)) {
    const seconds = Number(value)
    const deadline = now + seconds * 1000

    return Number.isSafeInteger(deadline)
      ? deadline
      : fallback
  }

  const httpDatePattern =
    /^(Mon|Tue|Wed|Thu|Fri|Sat|Sun), \d{2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4} \d{2}:\d{2}:\d{2} GMT$/

  if (!httpDatePattern.test(value)) {
    return fallback
  }

  const parsed = Date.parse(value)

  if (!Number.isFinite(parsed)) {
    return fallback
  }

  if (new Date(parsed).toUTCString() !== value) {
    return fallback
  }

  return Math.max(now, parsed)
}

function readStoredDeadline(): number {
  try {
    const raw = localStorage.getItem(
      COOLDOWN_STORAGE_KEY,
    )

    if (!raw || !/^\d+$/.test(raw)) {
      return 0
    }

    const deadline = Number(raw)

    return Number.isSafeInteger(deadline) &&
      deadline > 0
      ? deadline
      : 0
  } catch {
    return 0
  }
}

export function getCooldownDeadline(): number {
  const deadline = Math.max(
    memoryDeadline,
    readStoredDeadline(),
  )

  return deadline > Date.now()
    ? deadline
    : 0
}

export function getCooldownRemainingSeconds(): number {
  return Math.max(
    0,
    Math.ceil(
      (getCooldownDeadline() - Date.now()) / 1000,
    ),
  )
}

export function isCooldownActive(): boolean {
  return getCooldownRemainingSeconds() > 0
}

export function activateCooldown(
  retryAfter: string | null | undefined,
): number {
  const now = Date.now()

  const deadline = Math.max(
    getCooldownDeadline(),
    parseRetryAfter(retryAfter, now),
  )

  memoryDeadline = deadline

  try {
    localStorage.setItem(
      COOLDOWN_STORAGE_KEY,
      String(deadline),
    )
  } catch {
    // In-memory protection remains available.
  }

  return deadline
}

export class GenerationCooldownError extends Error {
  readonly remainingSeconds: number

  constructor(remainingSeconds: number) {
    super(
      `AI generation is temporarily unavailable. Please wait ${remainingSeconds} seconds before retrying.`,
    )

    this.name = 'GenerationCooldownError'
    this.remainingSeconds = remainingSeconds
  }
}

export function assertGenerationAllowed(): void {
  const remaining = getCooldownRemainingSeconds()

  if (remaining > 0) {
    throw new GenerationCooldownError(remaining)
  }
}
