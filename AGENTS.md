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

## Workflow

1. Always start by reading `TODO.md` to find the next task.
2. Reference `DESIGN_DOC.md` for specs and architecture decisions.
3. Use `server-dev` subagent for backend work, `ios-dev` for iOS work.
4. After every change: run tests, run linter, update progress docs.

## Key commands

```bash
python -m pytest server/tests -v  # Run server tests (from project root)
ruff check server/ shared/        # Python lint
cd app/ios && swift build         # iOS compilation check
```

## Verification

- Each TODO item must leave code in a working state.
- No stubs, no TODOs, no NotImplementedError in committed code.
- Update `TODO.md` checkboxes and `docs/IMPLEMENTATION_PROGRESS.md` after each item.
