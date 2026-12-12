import test from 'node:test'
import assert from 'node:assert/strict'

test('CI-NEG-01: deliberate quality gate failure', () => {
  assert.fail('CI_NEGATIVE_FRONTEND_SENTINEL')
})
