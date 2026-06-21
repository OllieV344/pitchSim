# PitchSim

PitchSim is a biomechanics application for baseball pitchers. The goal is to capture a delivery from a single phone camera, estimate movement and performance metrics, and support what-if simulation changes.

This repository currently contains:

- `DESIGN_DOC.md`: full design and phased implementation plan
- `server/`: initial FastAPI backend implementation
- `app/`: iOS client scaffolding and backend contract bindings
- `shared/`: shared Python biomechanics and anthropometrics utilities
- `docs/IMPLEMENTATION_PROGRESS.md`: ongoing implementation log

## Current Status

Implementation has started with a backend-first slice so the app has stable service contracts early:

- User profile creation endpoint
- Health check endpoint (`/health`, `/api/v1/health`)
- Session video upload endpoint
- Session analysis trigger with fidelity tiers (`quick`, `full`, `research`)
- Queue-driven asynchronous worker lifecycle (startup/shutdown managed)
- Session export endpoint (`csv` currently)
- SQLite persistence for users/sessions (default backend)
- Staged analysis pipeline (MediaPipe pose when available -> TRC -> OpenSim artifacts)
- Ball trajectory stage (YOLO + smoothing when available, pose fallback) feeding release event detection
- Ball trajectory confidence/quality scoring in analysis output
- Shared de Leva anthropometric helpers
- Shared event/kinematics helper functions
- iOS scaffold with Swift API models/client/view model stubs
- XcodeGen iOS target spec plus AVFoundation capture/upload loop scaffolding
- xtool-compatible SwiftPM iOS package configuration added (`Package.swift`, `xtool.yml`)
- iOS Vision pose overlay scaffold rendered on live camera preview
- iOS local pose recording export with timestamped joints per frame (`*.pose.json`)
- iOS heuristic ball overlay and release-frame candidate indicator
- iOS ball tracking now fuses wrist-ROI image observation with heuristic fallback
- iOS detector abstraction now supports CoreML hook + ROI fallback chain
- iOS upload manifest artifacts now sent to backend as `session_metadata`
- iOS now uploads local pose/manifest artifacts to session artifact endpoint
- server analysis now includes associated client artifact/manifest summaries
- server analysis can prefer uploaded client pose recordings as primary pose source
- server now emits extra client-pose-driven kinematic proxy metrics
- server now provides per-metric quality/confidence metadata and warnings
- OpenSim stage now emits artifact status/metadata and fallback warnings in analysis payload
- OpenSim artifacts now have a direct download endpoint per session
- server analysis now includes parsed OpenSim summary stats (rows/columns/ranges/means)
- iOS scaffold now displays per-metric confidence badges, coverage, and warning text
- iOS scaffold now prioritizes warning display and collapses informational warnings
- iOS scaffold now shows heuristic expected ranges with per-metric interpretation labels
- iOS scaffold now surfaces a top reliability-issues summary and per-metric meaning blurbs
- iOS scaffold now supports tap-to-expand raw context fields for top reliability issues

## Quick Start (Backend)

1. Create and activate a virtual environment.
2. Install backend dependencies:

```bash
pip install -e ./server
```

3. Run the API:

```bash
uvicorn server.app.main:app --reload
```

4. Open docs:

`http://127.0.0.1:8000/docs`

## Test

```bash
pytest server/tests
```

## Run in Docker

```bash
docker compose up --build
```

Then open `http://127.0.0.1:8000/docs`.

## Backend Configuration

Important environment variables:

- `PITCHSIM_STORE_BACKEND`: `sqlite` (default) or `memory`
- `PITCHSIM_OBJECT_STORE`: `local` (default) or `s3` (stub placeholder)
- `PITCHSIM_DATA_DIR`: path for DB + generated artifacts (default `server/data`)
- `PITCHSIM_DB_PATH`: SQLite DB path (default `server/data/pitchsim.db`)
- `PITCHSIM_OPENSIM_CMD`: optional external OpenSim command template
- `PITCHSIM_MAX_FRAMES`: optional max frames for pose extraction (default `600`)
- `PITCHSIM_BALL_TRACK_BACKEND`: `auto` (default), `yolo`, or `heuristic`

## Notes

- This is intentionally an incremental implementation.
- iOS camera, Vision 3D skeleton rendering, and OpenSim integration are not complete yet.
- iOS files are scaffold source only and still need Xcode project wiring.
- Progress is tracked in both `DESIGN_DOC.md` checkboxes and `docs/IMPLEMENTATION_PROGRESS.md`.
