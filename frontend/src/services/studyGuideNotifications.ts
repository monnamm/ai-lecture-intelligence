/**
 * Best-effort notifications for committed study-guide
 * storage changes.
 *
 * IndexedDB remains the authoritative data source.
 */

export const STUDY_GUIDE_CHANNEL =
  'lecture-intelligence:study-guide-storage'

export type StudyGuideChange = {
  transcriptId: string
  action: 'saved' | 'deleted'
}

type Listener = (change: StudyGuideChange) => void

const listeners = new Set<Listener>()

let channel: BroadcastChannel | null = null

function isStudyGuideChange(
  value: unknown,
): value is StudyGuideChange {
  if (
    typeof value !== 'object' ||
    value === null
  ) {
    return false
  }

  const change = value as Partial<StudyGuideChange>

  return (
    typeof change.transcriptId === 'string' &&
    change.transcriptId.trim().length > 0 &&
    (
      change.action === 'saved' ||
      change.action === 'deleted'
    )
  )
}

function notifyListeners(change: StudyGuideChange) {
  for (const listener of [...listeners]) {
    try {
      listener(change)
    } catch {
      // Notification failures must not invalidate
      // a committed database transaction.
    }
  }
}

function getChannel(): BroadcastChannel | null {
  if (channel) {
    return channel
  }

  if (typeof BroadcastChannel === 'undefined') {
    return null
  }

  try {
    channel = new BroadcastChannel(
      STUDY_GUIDE_CHANNEL,
    )

    channel.onmessage = (event: MessageEvent<unknown>) => {
      if (isStudyGuideChange(event.data)) {
        notifyListeners(event.data)
      }
    }

    return channel
  } catch {
    return null
  }
}

export function publishStudyGuideChange(
  change: StudyGuideChange,
): void {
  notifyListeners(change)

  try {
    getChannel()?.postMessage(change)
  } catch {
    // Cross-tab notifications are best-effort.
  }
}

export function subscribeToStudyGuideChanges(
  listener: Listener,
): () => void {
  listeners.add(listener)
  getChannel()

  return () => {
    listeners.delete(listener)

    if (listeners.size === 0 && channel) {
      channel.close()
      channel = null
    }
  }
}
