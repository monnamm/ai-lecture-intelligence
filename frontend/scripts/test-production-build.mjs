import assert from 'node:assert/strict'
import {
  cpSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'
import { test } from 'node:test'

const frontend = fileURLToPath(
  new URL('../', import.meta.url),
)

const source = join(frontend, 'dist')

const checker = join(
  frontend,
  'scripts',
  'check-production-build.mjs',
)

function withBuild(run) {
  const temporary = mkdtempSync(
    join(tmpdir(), 'lecture-build-test-'),
  )

  const build = join(temporary, 'dist')

  try {
    cpSync(source, build, {
      recursive: true,
    })

    run(build)
  } finally {
    rmSync(temporary, {
      recursive: true,
      force: true,
    })
  }
}

function execute(build) {
  const result = spawnSync(
    process.execPath,
    [checker, build],
    { encoding: 'utf8' },
  )

  assert.ifError(result.error)

  return result
}

function expectRejected(build, message) {
  const result = execute(build)

  assert.equal(result.signal, null)
  assert.notEqual(result.status, 0)

  assert.ok(
    result.stderr.includes(message),
    result.stderr,
  )
}

test('BV-01: healthy production build is accepted', () => {
  const result = execute(source)

  assert.equal(
    result.status,
    0,
    result.stderr,
  )
})

test('BV-02: oversized JavaScript is rejected', () => {
  withBuild((build) => {
    writeFileSync(
      join(build, 'assets', 'oversized-test.js'),
      Buffer.alloc(500_001),
    )

    expectRejected(
      build,
      'oversized-test.js within performance budget',
    )
  })
})

test('BV-03: development-only assets are rejected', () => {
  withBuild((build) => {
    writeFileSync(
      join(build, 'assets', 'MathLab-test.js'),
      'export default null;',
    )

    expectRejected(
      build,
      'Development-only Math Lab is excluded',
    )
  })
})

test('BV-04: exposed source maps are rejected', () => {
  withBuild((build) => {
    writeFileSync(
      join(build, 'assets', 'test.js.map'),
      '{}',
    )

    expectRejected(
      build,
      'Production source maps are excluded',
    )
  })
})

test('BV-05: missing math renderer is rejected', () => {
  withBuild((build) => {
    const assets = join(build, 'assets')

    const math = readdirSync(assets).filter(
      (name) =>
        /^MathExpression-.*\.js$/.test(name),
    )

    assert.equal(math.length, 1)

    unlinkSync(join(assets, math[0]))

    expectRejected(
      build,
      'Independent mathematical renderer exists',
    )
  })
})

test('BV-06: entry JavaScript budget is enforced', () => {
  withBuild((build) => {
    const html = readFileSync(
      join(build, 'index.html'),
      'utf8',
    )

    const match = html.match(
      /<script\b[^>]*\bsrc="([^"]+\.m?js)"/,
    )

    assert.ok(match)

    const entry = join(
      build,
      match[1].replace(/^\//, ''),
    )

    writeFileSync(
      entry,
      Buffer.alloc(450_001),
    )

    expectRejected(
      build,
      'Entry JavaScript within performance budget',
    )
  })
})

test('BV-07: entry CSS budget is enforced', () => {
  withBuild((build) => {
    const html = readFileSync(
      join(build, 'index.html'),
      'utf8',
    )

    const match = html.match(
      /<link\b[^>]*\bhref="([^"]+\.css)"/,
    )

    assert.ok(match)

    const entry = join(
      build,
      match[1].replace(/^\//, ''),
    )

    writeFileSync(
      entry,
      Buffer.alloc(20_001),
    )

    expectRejected(
      build,
      'Entry CSS within performance budget',
    )
  })
})
