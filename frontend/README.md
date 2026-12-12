# AI Lecture Intelligence — Frontend

A React and TypeScript application that transforms
lecture transcripts into structured, validated,
interactive AI-generated study guides.

Part of the AI Lecture Intelligence platform.

## Features

### Lecture Intelligence

- Lecture transcript visualisation
- Processing eligibility validation
- AI-powered study-guide generation
- Structured academic sections and concepts
- Mathematical notation rendering
- Timestamp-based transcript evidence
- Concept classification
- Saved study-guide library
- JSON study-guide import and export

### Reliability and Safety

- Cross-tab generation concurrency protection
- Web Locks API integration
- Local concurrency protection fallback
- HTTP 409 conflict handling
- HTTP 429 rate-limit handling
- Cross-tab cooldown synchronisation
- Navigation protection during generation
- Recoverable responses after storage failures
- Atomic IndexedDB transactions
- UUID-based storage revisions
- Conditional record replacement and deletion
- Explicit user consent for conflicting changes
- Cross-tab storage notifications

## Technology Stack

| Technology | Purpose |
|------------|---------|
| React | User interface |
| TypeScript | Static type safety |
| Vite | Development and production builds |
| Zod | Runtime schema validation |
| IndexedDB | Persistent browser storage |
| Web Locks API | Browser concurrency control |
| BroadcastChannel | Cross-tab communication |
| KaTeX | Mathematical notation |
| Playwright | Browser acceptance testing |
| Node.js Test Runner | Unit testing |
| ESLint | Static code analysis |
| FastAPI | Backend integration |

## Architecture

```text
React User Interface
        |
        v
Application Services
        |
        +-- Runtime Validation
        +-- Generation Concurrency
        +-- Rate-Limit Protection
        +-- Storage Notifications
        |
        +-- FastAPI Backend
        |
        +-- IndexedDB Study-Guide Library
```

## Getting Started

Install the frontend dependencies:

```bash
npm ci
```

Start the development server:

```bash
npm run dev
```

The development application requires the
corresponding backend for real lecture processing.

See the repository's backend documentation for
backend configuration and AI provider requirements.

## Production Build

```bash
npm run build
```

Preview the production build:

```bash
npm run preview
```

## Automated Testing

Install the Chromium browser required by Playwright:

```bash
npx playwright install chromium
```

Run static analysis:

```bash
npm run lint
```

Run unit tests:

```bash
npm run test:unit
```

Run browser acceptance tests:

```bash
npm run test:e2e
```

Run the complete frontend validation:

```bash
npm run lint &&
npm run build &&
npm run test:unit &&
npm run test:e2e
```

Browser tests use deterministic synthetic fixtures
and an isolated mock API.

No Gemini API key, private lecture transcript,
or running production backend is required for
the automated frontend tests.

## Test Coverage

Verified baseline: 12 December 2026.

| Test Category | Tests |
|---------------|------:|
| Unit tests | 37 |
| Generation concurrency | 9 |
| Rate-limit and cooldown protection | 10 |
| Environment isolation | 6 |
| Generation failure handling | 8 |
| Study-guide generation | 4 |
| Navigation safety | 12 |
| Storage concurrency | 7 |
| Storage integrity | 3 |
| Storage recovery | 4 |
| Storage synchronisation | 2 |
| Total | 102 |

All 102 automated frontend tests passed.

The seven concurrent storage acceptance tests
also passed 70 repeated executions without retries
before the synthetic fixture migration.

The complete frontend regression was subsequently
verified using synthetic fixtures while the private
fixture directory was unavailable.

## Synthetic Test Fixtures

Public test fixtures are located in:

```text
tests/fixtures/
```

Regenerate them using:

```bash
python3 tests/fixtures/generate_fixtures.py
```

The generator produces six deterministic JSON files
covering two synthetic lecture identities.

Each lecture contains:

- 229 transcript segments
- 6 lecture chunks
- 3 academic sections
- 14 study-guide concepts

The synthetic academic material contains no
copied private university lecture content.

Fixture regeneration has been verified using
SHA-256 checksums.

## Storage Consistency

Study-guide records are protected using conditional
IndexedDB mutations.

Each replacement receives a unique revision.
A mutation compares the expected record with the
current stored record inside a read-write
transaction before applying changes.

Stale operations are rejected.

Generated responses remain recoverable after
storage conflicts, allowing users to review the
current record and provide fresh replacement
consent without requesting another AI generation.

## Privacy

Private development fixtures are excluded from
version control.

Environment files, API credentials, private
transcripts, dependency directories, and generated
test artefacts must not be committed.

## Known Limitations

- Automated browser coverage currently uses Chromium.
- Production JavaScript bundle optimisation remains
  outstanding.
- Unsaved generated responses are retained in memory.
  Recovery after unexpected browser termination
  has not been established.
- Mocked browser tests do not establish live AI
  output quality or provider availability.
- Synthetic processing-limit values are test data,
  not a specification of production backend limits.

## Technical Documentation

See:

../docs/testing/phase-6.9.9.3.7.9.md

for concurrent storage acceptance requirements
and verification results.

## Persistent Storage Reliability

Study guides are persisted in IndexedDB with backward
compatibility and non-destructive corruption handling.

Reliability guarantees within the tested scope include:

- Backward compatibility with legacy revision-free records.
- UUID revision assignment on successful writes.
- Atomic conditional replacement and deletion.
- Stale record conflict detection.
- Independent validation of stored records.
- Partial library availability when records are corrupted.
- Explicit corruption warnings and accurate partial statistics.
- Prevention of unsafe corrupted-record replacement or deletion.
- Recovery from temporary database opening failures.
- Cleanup of abandoned database connections.
- Preservation of incompatible newer database versions.

### Verified Automated Testing Baseline

| Test category | Tests |
|---|---:|
| Frontend unit tests | 37 |
| Browser acceptance tests | 93 |
| Backend acceptance tests | 30 |
| Total | 160 |

The persistent storage acceptance suites contain 28 tests
and completed 280 successful repeatability executions
with zero failures and zero retries.

Browser acceptance coverage uses Chromium with synthetic
fixtures and mocked API responses.

See the [phase engineering report](../docs/testing/phase-6.9.9.3.7.10.md)
for implementation details, regression evidence and known
limitations.
