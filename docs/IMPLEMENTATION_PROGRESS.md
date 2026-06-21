# Implementation Progress

This log tracks implementation work completed against `DESIGN_DOC.md`.

## 2026-06-20

### Completed

- Bootstrapped repository structure for backend and shared logic.
- Added FastAPI service with initial API routes:
  - `GET /api/v1/health`
  - `POST /api/v1/users`
  - `GET /api/v1/users/{user_id}`
  - `POST /api/v1/sessions`
  - `GET /api/v1/sessions/{session_id}`
  - `POST /api/v1/sessions/{session_id}/analyze`
  - `POST /api/v1/sessions/{session_id}/simulate`
  - `GET /api/v1/sessions/{session_id}/export/{fmt}`
- Implemented in-memory domain store for users and sessions.
- Added SQLite-backed persistence for users and sessions (default backend).
- Added object storage adapter abstraction with local-disk implementation.
- Implemented asynchronous analysis worker stub with fidelity tiers:
  - `quick`
  - `full`
  - `research`
- Replaced request-scoped background task with long-lived queue worker managed at app startup/shutdown.
- Added staged analysis pipeline placeholders:
  - pose extraction artifact stage
  - TRC generation stage
  - OpenSim artifact stage
- Added optional MediaPipe video pose extraction path with synthetic fallback.
- Added dedicated ball trajectory pipeline stage (pose-based heuristic backend).
- Upgraded ball stage with optional YOLO detection + g-h temporal smoothing and env-configured backend selection.
- Added trajectory confidence and quality outputs (confidence score, coverage, flags).
- Added landmark-driven TRC conversion from extracted points.
- Added external OpenSim command hook (`PITCHSIM_OPENSIM_CMD`) with placeholder fallback mode.
- Added iOS app scaffold source with backend contract models and API client/view model stubs.
- Added API warnings for low ball tracking confidence and sparse coverage.
- Added iOS AVFoundation capture/preview flow scaffolding for record -> upload -> analyze.
- Added XcodeGen iOS target spec and Info.plist for quick project generation.
- Added xtool-compatible SwiftPM iOS package configuration (`Package.swift`, `xtool.yml`, SourceKit-LSP config).
- Added Vision-based live 2D body pose extraction and overlay scaffold in iOS preview.
- Added local pose recording export (`*.pose.json`) with timestamped joint frames during recording.
- Added client-side heuristic ball overlay with release-frame candidate hint in iOS preview.
- Added wrist-ROI bright-spot image observation fusion into iOS ball tracking source selection.
- Added iOS ball detector abstraction with CoreML hook and composite fallback chain.
- Added iOS session artifact manifest generation and upload metadata plumbing to backend persistence.
- Added secondary session artifact upload endpoint and wired iOS artifact upload flow.
- Added server-side ingestion/association of uploaded client artifacts into analysis result payloads.
- Added server path to use uploaded client pose recording artifacts as primary pose input.
- Added additional client-pose-derived kinematic proxy metrics in analysis outputs.
- Added per-metric confidence/coverage quality metadata with low-confidence warning emission.
- Added OpenSim artifact status/metadata outputs and warning when external runs miss required artifacts.
- Added OpenSim artifact download endpoint (`GET /api/v1/sessions/{id}/artifacts/opensim/{artifact_key}`).
- Added parsed `opensim_summary` payload (table stats/time ranges) and warnings for missing OpenSim summaries.
- Added iOS parsing/presentation of `metrics_quality` and analysis warnings with confidence badges.
- Added iOS warning prioritization/collapsed info warnings and heuristic metric interpretation labels.
- Added iOS top reliability-issues summary and per-metric biomechanical meaning text.
- Added tap-to-expand raw warning context fields in iOS top reliability issue cards.
- Implemented shared anthropometrics utilities based on de Leva segment ratios.
- Implemented shared kinematics/event helper utilities:
  - central-difference derivative
  - max-knee-height event
  - front-foot-contact event
  - ball-release event (distance-threshold heuristic)
- Added backend API tests.
- Added containerization artifacts:
  - `server/Dockerfile`
  - `docker-compose.yml`

### In Progress

- Replace OpenSim placeholder artifacts with real IK/ID/SO toolchain execution.
- Wire iOS scaffold into an actual Xcode project target.

### Next

1. Add persistent storage (PostgreSQL + object storage adapter).
2. Add real OpenSim execution and artifact parsing.
3. Add iOS capture and upload flow using Vision 3D body pose.
4. Add server-side trajectory confidence thresholds to drive UI warnings.
