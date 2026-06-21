# Shared Utilities

The `shared/` package contains reusable biomechanics logic that can be used by server workers and future tooling.

## Modules

- `anthropometrics/de_leva.py`
  - Segment length estimation from height
  - Segment mass estimation from body mass
- `biomechanics/kinematics.py`
  - Derivative helpers for velocity/acceleration approximations
- `biomechanics/events.py`
  - Basic event detection heuristics for pitching timelines

## Scope

This package is intentionally lightweight and deterministic so it can be used in tests and as a baseline implementation before heavier model integrations.
