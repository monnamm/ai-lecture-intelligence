import test from 'node:test'
import assert from 'node:assert/strict'

import {
  STUDY_GUIDE_CHANNEL,
  publishStudyGuideChange,
  subscribeToStudyGuideChanges,
} from '../../src/services/studyGuideNotifications.ts'

function installChannel(t) {
  const original = Object.getOwnPropertyDescriptor(
    globalThis,
    'BroadcastChannel',
  )

  const instances = []

  class MockChannel {
    constructor(name) {
      this.name = name
      this.messages = []
      this.closed = false
      this.onmessage = null

      instances.push(this)
    }

    postMessage(message) {
      this.messages.push(message)
    }

    close() {
      this.closed = true
    }
  }

  Object.defineProperty(
    globalThis,
    'BroadcastChannel',
    {
      configurable: true,
      value: MockChannel,
    },
  )

  t.after(() => {
    if (original) {
      Object.defineProperty(
        globalThis,
        'BroadcastChannel',
        original,
      )
    } else {
      delete globalThis.BroadcastChannel
    }
  })

  return instances
}

test('committed save notifies local subscribers', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(unsubscribe)

  const change = {
    transcriptId: 'lecture-a',
    action: 'saved',
  }

  publishStudyGuideChange(change)

  assert.deepEqual(received, [change])
  assert.equal(instances[0].name, STUDY_GUIDE_CHANNEL)
  assert.deepEqual(instances[0].messages, [change])
})

test('deletion notifications are supported', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(unsubscribe)

  const change = {
    transcriptId: 'lecture-a',
    action: 'deleted',
  }

  publishStudyGuideChange(change)

  assert.deepEqual(received, [change])
  assert.deepEqual(instances[0].messages, [change])
})

test('external notifications reach subscribers', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(unsubscribe)

  const change = {
    transcriptId: 'lecture-b',
    action: 'saved',
  }

  instances[0].onmessage({ data: change })

  assert.deepEqual(received, [change])
})

test('malformed external notifications are ignored', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(unsubscribe)

  for (const data of [
    null,
    'invalid',
    {},
    { transcriptId: '', action: 'saved' },
    { transcriptId: 'a', action: 'unknown' },
  ]) {
    instances[0].onmessage({ data })
  }

  assert.deepEqual(received, [])
})

test('unsubscribe removes listener and closes channel', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  unsubscribe()

  assert.equal(instances[0].closed, true)
  assert.deepEqual(received, [])
})

test('multiple subscribers share one channel', (t) => {
  const instances = installChannel(t)

  const first = subscribeToStudyGuideChanges(() => {})
  const second = subscribeToStudyGuideChanges(() => {})

  t.after(second)

  assert.equal(instances.length, 1)

  first()

  assert.equal(instances[0].closed, false)

  second()

  assert.equal(instances[0].closed, true)
})

test('listener failure does not prevent other notifications', (t) => {
  const instances = installChannel(t)
  const received = []

  const first = subscribeToStudyGuideChanges(() => {
    throw new Error('Synthetic listener failure')
  })

  const second = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(first)
  t.after(second)

  const change = {
    transcriptId: 'lecture-a',
    action: 'saved',
  }

  assert.doesNotThrow(() => {
    publishStudyGuideChange(change)
  })

  assert.deepEqual(received, [change])
  assert.deepEqual(instances[0].messages, [change])
})

test('broadcast failure does not invalidate local notification', (t) => {
  const instances = installChannel(t)
  const received = []

  const unsubscribe = subscribeToStudyGuideChanges(
    (change) => received.push(change),
  )

  t.after(unsubscribe)

  instances[0].postMessage = () => {
    throw new Error('Synthetic broadcast failure')
  }

  const change = {
    transcriptId: 'lecture-a',
    action: 'saved',
  }

  assert.doesNotThrow(() => {
    publishStudyGuideChange(change)
  })

  assert.deepEqual(received, [change])
})
