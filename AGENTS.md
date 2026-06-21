# PitchSim Development Instructions

## Project structure

```
pitchSim/
├── server/       # FastAPI backend (Python)
├── app/ios/      # iOS app (Swift/SwiftUI)
├── shared/       # Shared Python utilities
├── web/          # Future React SPA
├── DESIGN_DOC.md # Product design document
├── TODO.md       # Master task list
└── opencode.json # opencode configuration
```

## Agent pipeline (execution order)

```
impl ──> architect (plan) ──> dev (implement) ──> tester (test) ──> reviewer (gate) ──> docs (document)
```

1. **impl** (primary orchestrator) — Reads TODO.md, picks next item. For complex tasks, delegates to **architect** first. Then delegates implementation to **server-dev** or **ios-dev**. After implementation, delegates to **tester** for unit tests, then **reviewer** to build/test/commit. At milestone boundaries, delegates to **docs**.

2. **architect** — Reads DESIGN_DOC.md and source files, produces a detailed implementation plan (file paths, APIs, data flow). Does not write code.

3. **server-dev** — Python/FastAPI backend implementation.
4. **ios-dev** — iOS/Swift/SwiftUI implementation.

5. **tester** — Writes unit tests for new/modified implementation code. Does not modify implementation.

6. **reviewer** — Builds, lints, runs all tests. If everything passes, commits and pushes. If anything fails, reports errors to impl.

7. **docs** — Updates README.md, docs/IMPLEMENTATION_PROGRESS.md, and other docs at phase/milestone boundaries.

8. **data** — Data science / ML agent (OBP ingestion, model training, calibration). Used in Milestones 4-5.

## Workflow

1. Always start by reading `TODO.md` to find the next task.
2. Reference `DESIGN_DOC.md` for specs and architecture decisions.
3. Follow the pipeline: plan -> implement -> test -> review -> document.
4. After every change: run tests, run linter, update progress docs.

## Key commands

```bash
python -m pytest server/tests -v  # Run server tests (from project root)
ruff check server/ shared/        # Python lint
cd app/ios && xtool dev build     # iOS compilation check
```

## Verification

- Each TODO item must leave code in a working state.
- No stubs, no TODOs, no NotImplementedError in committed code.
- Update TODO.md checkboxes and docs/IMPLEMENTATION_PROGRESS.md after each item.
