# AI Lecture Intelligence

[![Frontend CI](https://github.com/monnamm/ai-lecture-intelligence/actions/workflows/frontend-ci.yml/badge.svg?branch=main)](https://github.com/monnamm/ai-lecture-intelligence/actions/workflows/frontend-ci.yml)
[![Backend CI](https://github.com/monnamm/ai-lecture-intelligence/actions/workflows/backend-ci.yml/badge.svg?branch=main)](https://github.com/monnamm/ai-lecture-intelligence/actions/workflows/backend-ci.yml)


A Chrome extension for extracting and analysing university lecture transcripts, with a focus on making recorded lectures easier to navigate, review and study.

## Project Overview

AI Lecture Intelligence is an ongoing software development project designed to transform lecture transcripts into useful, structured study material.

The initial version focuses on extracting timestamped captions from Panopto lecture recordings, including Hebrew-language lectures.

## Current Features

- Extract timestamped lecture captions from Panopto.
- Support Hebrew-language transcripts.
- Clean and organise extracted caption lines.
- Export transcripts as UTF-8 text files.

## Technology Stack

- JavaScript
- HTML
- Chrome Extensions (Manifest V3)
- Chrome Scripting API
- Git and GitHub

## Installation

1. Clone or download this repository.
2. Open Google Chrome and navigate to `chrome://extensions`.
3. Enable **Developer mode**.
4. Select **Load unpacked**.
5. Choose the `extension` folder.
6. Open a supported Panopto lecture with captions available.
7. Click the extension's extraction button.

## Development Roadmap

- [x] Build the initial Chrome extension.
- [x] Extract timestamped Hebrew transcripts.
- [x] Export transcripts to text files.
- [ ] Complete and validate important-moment detection.
- [ ] Develop a Python/FastAPI backend.
- [ ] Integrate an AI model for lecture analysis.
- [ ] Generate summaries and study notes.
- [ ] Explore retrieval-augmented generation (RAG) for lecture questions.

## Known Limitations

- Important-moment detection is implemented experimentally but is not yet producing reliable results.
- Transcript extraction depends on the Panopto page structure and the availability of captions.
- AI-powered analysis has not yet been implemented.

## Project Status

**In active development — initial transcript extraction prototype.**

The long-term goal is to build a practical AI-assisted learning tool that combines browser automation, backend development and natural-language processing.

## Frontend Performance and Resilience

The frontend uses route-level code splitting and
on-demand mathematical rendering to minimise unnecessary
initial resource downloads.

### Verified performance improvements

| Metric | Original | Optimised |
|---|---:|---:|
| Initial dashboard JavaScript | 723.94 kB | 426.54 kB |
| Dashboard JavaScript transfer | 217.82 kB | 131.07 kB |
| Dashboard CSS | 56.25 kB | 14.61 kB |
| Empty study-guide JavaScript | 723.94 kB | 443.56 kB |

- 41.08% reduction in initial dashboard JavaScript.
- 39.83% reduction in dashboard JavaScript transfer.
- 74.03% reduction in dashboard CSS.
- No mathematical resources downloaded for plain-text guides.
- All production JavaScript chunks below 500 kB.
- Development-only Math Lab excluded from production.

### Resilience safeguards

- Localised loading states and error boundaries.
- Manual recovery from failed route downloads.
- Original mathematical expressions preserved when rendering fails.
- Same-route navigation preserves expanded evidence state.
- Existing navigation and persistent storage protections retained.
- Automated production and browser performance budgets.

### Verification

The performance checkpoint passed 187 automated
acceptance tests and five observational benchmark scenarios.

The final lazy-loading recovery suite passed 130 repeated
executions with retries disabled.

Browser verification was performed using Chromium
and local Vite production preview.

Production verification:

```bash
cd frontend
npm run build
npm run check:production
npm run test:production
```

Detailed engineering report:
[Phase 6.9.9.3.7.11](docs/testing/phase-6.9.9.3.7.11.md).

Performance measurements:
[Final performance results](docs/performance/optimisation-final.json).

## Continuous Integration and Quality Assurance

AI Lecture Intelligence includes independent frontend
and backend GitHub Actions workflows for automated
verification on Ubuntu Linux.

### Automated verification

| Verification suite | Tests |
|---|---:|
| Frontend unit tests | 37 |
| Browser functional tests | 106 |
| Browser performance acceptance | 7 |
| Production build-verifier tests | 7 |
| Offline backend acceptance | 37 |
| Offline isolation safeguards | 8 |
| Total acceptance tests | 202 |
| Observational benchmarks | 5 |
| Total test executions | 207 |

The initial remote Linux verification passed all
207 test executions and validated all 148 tracked
Python source files.

### Frontend quality gates

- Locked npm dependency installation.
- ESLint static analysis.
- TypeScript and Vite production build.
- Production asset size budgets.
- Independent mathematical renderer verification.
- Automated unit testing.
- Chromium browser regression testing.
- Repository integrity verification.

### Backend quality gates

- Pinned Python production dependencies.
- Dependency integrity verification.
- Repository-wide Python syntax validation.
- Explicit offline test module allowlist.
- AI credential isolation.
- Dotenv loading prevention.
- Python audit-hook network safeguards.
- Offline backend acceptance testing.

### CI reliability and reproducibility

GitHub Actions dependencies are pinned to immutable
commit identifiers.

Verification logs and Playwright HTML reports are
retained as downloadable workflow artefacts.

Controlled negative testing confirms that frontend
test failures and Python syntax errors cause CI
rejection while preserving diagnostic logs.

### Run verification locally

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run build
npm run check:production
npm run test:production
npm run test:unit
npm run test:e2e
```

Backend, from the repository root:

```bash
backend/.venv/bin/python scripts/check_python_syntax.py
backend/.venv/bin/python scripts/test_offline_runner.py
backend/.venv/bin/python scripts/run_backend_offline.py
```

The standard CI test scope does not require live
AI API requests. Python-level network safeguards
are not a complete operating-system sandbox.

Detailed verification evidence is available in the
[CI engineering report](docs/testing/phase-6.9.9.3.7.12.md).

### Protected development workflow

The main branch requires pull requests and successful
frontend and backend quality checks before merging.

Protection applies to administrators, prohibits force
pushes and requires branches to be up to date.

The standard development process is:

1. Create a feature branch.
2. Implement and locally verify changes.
3. Open a pull request.
4. Pass both automated quality gates.
5. Merge verified changes into main.
