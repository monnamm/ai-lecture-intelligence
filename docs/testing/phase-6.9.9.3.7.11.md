# Phase 6.9.9.3.7.11
## Frontend Performance Optimisation and Production Readiness

Date: 12 December 2026

Status: Implementation and local acceptance verification completed.

Baseline: c082b4bf7c5a2c3525d92d489af51c51a461279f

## 1. Objectives

- Reduce unnecessary initial JavaScript and CSS downloads.
- Introduce route-level lazy loading.
- Load mathematical rendering resources only when required.
- Preserve existing validation and storage safeguards.
- Isolate failed dynamic imports.
- Preserve application navigation and healthy component state.
- Establish enforceable production and browser performance budgets.
- Verify the complete application regression.

## 2. Architecture

The application retains its React data router, eagerly
loaded dashboard and persistent application shell.

Secondary pages use React.lazy and a localised Suspense
boundary.

Mathematical parsing remains lightweight. MathExpression
loads KaTeX and its stylesheet only when an expression
requires rendering.

The mathematical renderer preserves the original
renderToString settings, including:

- trust: false
- strict: error
- throwOnError: true
- output: htmlAndMathml
- maxExpand: 100
- maxSize: 20

Route and mathematical error boundaries isolate rendering
failures. Failed mathematical downloads preserve original
expressions rather than removing the entire study guide.

Recovery does not automatically reload the application.

## 3. Performance Results

All sizes use decimal kilobytes.

| Metric | Baseline | Final | Reduction |
|---|---:|---:|---:|
| Dashboard JavaScript | 723.94 kB | 426.54 kB | 41.08% |
| Dashboard JS transfer | 217.82 kB | 131.07 kB | 39.83% |
| Dashboard CSS | 56.25 kB | 14.61 kB | 74.03% |
| Empty library JavaScript | 723.94 kB | 443.56 kB | 38.73% |
| Empty library JS transfer | 217.82 kB | 137.91 kB | 36.69% |
| Oversized JavaScript chunks | 1 | 0 | 100% |

Plain-text study guides require the same measured
JavaScript bytes as an empty study-guide library.

Mathematical study guides download an independent
mathematical renderer of approximately 259.60 kB.

Total JavaScript output is not significantly reduced;
the principal improvement is selective resource loading.

## 4. Production Performance Budgets

| Resource | Maximum bytes |
|---|---:|
| Entry JavaScript | 450000 |
| Entry CSS | 20000 |
| Mathematical renderer | 280000 |
| Individual JavaScript chunk | 500000 |

Browser budgets additionally enforce route-specific
decoded JavaScript, transfer and CSS limits.

The development-only Math Lab is excluded from production.

Production source maps are not emitted.

## 5. Defects Discovered and Corrected

### Development-only asset emission

The initial route lazy-loading implementation emitted
a Math Lab chunk despite excluding its production route.

The lazy import was moved behind the development
environment condition.

Production exclusion was verified through asset inspection,
build-verifier tests and browser acceptance testing.

### Mathematical renderer lint violation

The extracted MathExpression component initially
constructed JSX inside a try/catch block.

KaTeX HTML generation was separated from JSX construction.

The original rendering behaviour and security options
were retained. ESLint passed without disabling any rule.

### PERF-DEF-001: Same-route component remounting

The initial route error boundary used location.key.

Navigating to the same pathname generated a new history
entry and unnecessarily remounted the page, closing
expanded evidence panels.

LR-13 reproduced the defect before correction.

The boundary key was changed to location.pathname.

LR-13 subsequently passed, as did the complete browser
regression and final repeated recovery verification.

## 6. Automated Verification

| Category | Passed |
|---|---:|
| Frontend unit tests | 37 |
| Original browser functional tests | 93 |
| Lazy-loading recovery tests | 13 |
| Browser performance acceptance tests | 7 |
| Backend acceptance tests | 30 |
| Production build-verifier tests | 7 |
| Total acceptance tests | 187 |
| Observational benchmark scenarios | 5 |
| Total including benchmarks | 192 |

All listed final executions passed.

The backend acceptance scope consists of the concurrency
and processing eligibility test modules.

## 7. Stability Verification

The initial twelve recovery scenarios passed 120
repeated executions before the pathname correction.

The final thirteen recovery scenarios passed 130
repeated executions after the correction.

Each scenario was executed ten times using one worker
with retries disabled.

The final observed recovery failure rate was zero.

Repeated executions are not counted as additional
unique acceptance scenarios.

## 8. Safety and Isolation

Browser tests use synthetic academic fixtures and mocked
API responses.

Recovery and performance acceptance suites assert
zero AI generation requests and no unexpected API requests.

Backend acceptance tests use synthetic operations.

No additional third-party dependencies were introduced.

## 9. Reproduction Commands

From frontend:

    npm run lint
    npm run build
    npm run check:production
    npm run test:production
    npm run test:unit
    npm run test:e2e -- --workers=1 --retries=0

Recovery stability:

    npx playwright test tests/e2e/lazy-loading-recovery.spec.ts \
      --repeat-each=10 --workers=1 --retries=0

From backend:

    .venv/bin/python -m pip check

    env -u GEMINI_API_KEY -u GOOGLE_API_KEY \
      .venv/bin/python -m unittest -v \
      test_api_concurrency \
      test_lecture_concurrency \
      test_processing_eligibility

## 10. Limitations

- Browser verification is Chromium-specific.
- Performance measurements use local Vite preview.
- Transfer measurements depend on local compression.
- Document load timing is not complete route readiness.
- Populated benchmarks include a preparatory storage visit.
- Network interruption is simulated.
- Manual visual acceptance remains outstanding.
- Cross-platform deployment performance remains unverified.
- The complete historical backend suite was not executed.
- Live AI output quality was not reevaluated.
- Build verification relies partly on current asset naming.
- Independent clean-clone verification of this checkpoint
  remains outstanding.
- Performance budgets are local verification commands,
  not yet an enforced remote CI quality gate.

## 11. Conclusion

The frontend now uses selective resource loading,
on-demand mathematical rendering and localised failure
recovery while retaining existing functional safeguards.

All 187 acceptance tests and five observational
benchmarks passed.

The final recovery suite passed 130 repeated executions.

The implementation is verified within the stated local
test scope and ready for a repository checkpoint.
