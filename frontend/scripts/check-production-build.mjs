import assert from 'node:assert/strict'
import {
  existsSync,
  readFileSync,
  readdirSync,
  statSync,
} from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = fileURLToPath(
  new URL('../', import.meta.url),
)

const dist = resolve(
  process.argv[2] ?? join(frontend, 'dist'),
)

const budgets = {
  entryJavaScript: 450_000,
  entryCss: 20_000,
  mathematicalRenderer: 280_000,
  individualJavaScript: 500_000,
}

function walk(directory) {
  return readdirSync(directory, {
    withFileTypes: true,
  }).flatMap((entry) => {
    const path = join(directory, entry.name)

    return entry.isDirectory()
      ? walk(path)
      : [path]
  })
}

function check(condition, message) {
  assert.ok(condition, message)
  console.log(`[PASS] ${message}`)
}

function checkSize(label, bytes, budget) {
  console.log(
    `${label}: ${(bytes / 1000).toFixed(2)} kB` +
    ` / ${(budget / 1000).toFixed(2)} kB`,
  )

  check(
    bytes <= budget,
    `${label} within performance budget`,
  )
}

function sumSizes(paths) {
  return paths.reduce(
    (total, path) =>
      total + statSync(path).size,
    0,
  )
}

check(
  existsSync(dist),
  'Production build directory exists',
)

const files = walk(dist)

const scripts = files.filter(
  (path) => /\.m?js$/.test(path),
)

check(
  scripts.length > 1,
  'Production code splitting is active',
)

check(
  !scripts.some(
    (path) => /mathlab/i.test(path),
  ),
  'Development-only Math Lab is excluded',
)

check(
  !files.some(
    (path) => path.endsWith('.map'),
  ),
  'Production source maps are excluded',
)

const entryHtml = readFileSync(
  join(dist, 'index.html'),
  'utf8',
)

const entryScripts = [
  ...entryHtml.matchAll(
    /<script\b[^>]*\bsrc="([^"]+\.m?js)"/g,
  ),
].map(
  (match) => join(
    dist,
    match[1].replace(/^\//, ''),
  ),
)

const entryStyles = [
  ...entryHtml.matchAll(
    /<link\b[^>]*\bhref="([^"]+\.css)"/g,
  ),
].map(
  (match) => join(
    dist,
    match[1].replace(/^\//, ''),
  ),
)

check(
  entryScripts.length > 0,
  'Production entry JavaScript identified',
)

check(
  entryStyles.length > 0,
  'Production entry CSS identified',
)

checkSize(
  'Entry JavaScript',
  sumSizes(entryScripts),
  budgets.entryJavaScript,
)

checkSize(
  'Entry CSS',
  sumSizes(entryStyles),
  budgets.entryCss,
)

const mathChunks = scripts.filter(
  (path) => /\/MathExpression-[^/]+\.js$/.test(path),
)

check(
  mathChunks.length === 1,
  'Independent mathematical renderer exists',
)

check(
  !entryScripts.includes(mathChunks[0]),
  'Mathematical renderer is not an HTML entry script',
)

checkSize(
  'Mathematical renderer',
  sumSizes(mathChunks),
  budgets.mathematicalRenderer,
)

for (const path of scripts) {
  checkSize(
    path.split('/').at(-1),
    statSync(path).size,
    budgets.individualJavaScript,
  )
}

console.log('\n===== PRODUCTION BUILD SUMMARY =====')

console.log(
  `JavaScript chunks: ${scripts.length}`,
)

console.log(
  `Total JavaScript: ${
    (sumSizes(scripts) / 1000).toFixed(2)
  } kB`,
)

console.log(
  '\n[PASS] All production build safeguards passed',
)
