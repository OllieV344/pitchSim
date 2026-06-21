# PitchSim — Development TODO

> **How to use:** Items are ordered by dependency within each milestone. Milestones with "(parallel)" can be worked on concurrently. Each item should produce a testable/verifiable increment. Check off items as you complete them.

---

## Quick Reference: Current State Summary

| Layer | Status |
|-------|--------|
| Server API (FastAPI) | Functional: 11 endpoints, analysis pipeline, SQLite persistence, Docker |
| Shared utils (Python) | Complete: de Leva anthropometrics, event detection, central difference |
| iOS scaffold (Swift) | Buildable scaffold: camera, 2D pose overlay, ball tracking, upload, results display |
| OpenSim pipeline | Placeholder artifacts only (no real OpenSim execution) |
| Client rigid-body model | Not started |
| Velocity ML model | Not started |
| Reference data (OBP) | Not ingested |
| Web app | Not started |

---

## Milestone 0: Foundation Completion (Dependency for everything)

### 0.1 — iOS: 3D Pose Estimation
- [x] Replace `VNDetectHumanBodyPoseRequest` (2D) with `VNDetectHumanBodyPose3DRequest` (3D) in `VisionPoseEstimator.swift`
- [x] Update `PoseJointPoint` struct to accept 3D coordinates (x, y, z in meters)
- [x] Update `PoseRecording.swift` to store 3D joint positions with z-depth
- [x] Update `PoseOverlayView.swift` to render 3D-aware skeleton (perspective-aware segment sizing)
- [x] Verify 3D joint positions are relative to hip root (as specified in DESIGN_DOC.md §5.1)

### 0.2 — iOS: Real-Time Skeleton Overlay (RealityKit)
- [x] Add RealityKit scene to `ContentView.swift` for 3D skeleton rendering
- [x] Build capsule/cylinder segment rendering for each of the 19 joints (per DESIGN_DOC.md §5.2)
- [x] Animate skeleton from live 3D pose data in real-time
- [x] Keep existing 2D Canvas overlay as fallback for devices without 3D Vision API

### 0.3 — iOS: Ball Tracking Through Delivery
- [x] Verify ball bounding box tracks through full delivery (not just near wrist)
- [x] Improve `BallHeuristicTracker` to use 3D wrist position when available
- [x] Validate release frame identification accuracy (ball separates from hand)
- [x] Add visual ball trail overlay showing last N frame positions

### 0.4 — iOS: Profile Creation Flow
- [x] Add user profile creation UI (name, height, handedness, optional weight, optional sex)
- [x] Store user profile locally (UserDefaults or CoreData) for offline use
- [x] Auto-create/restore profile on app launch

### 0.5 — Server: PostgreSQL Migration
- [x] Add PostgreSQL dependency to `pyproject.toml` (asyncpg or psycopg2)
- [x] Implement `PostgreSQLStore` class matching `SQLiteStore` interface
- [x] Add `PITCHSIM_DATABASE_URL` env var support
- [x] Run automatic migrations on startup (Alembic or simple SQL scripts)
- [x] Add Docker Compose `db` service with PostgreSQL
- [x] Keep SQLite as dev/test fallback (store_backend=sqlite|postgres)

---

## Milestone 1: Client-Side Analysis (parallel with 2)

> **DoD:** Joint angles, hand velocity, and basic metrics displayed on-device

### 1.1 — Shared: 3D Kinematics Module (Swift)
- [x] Implement `JointAngleComputer.swift` in a new shared Swift module:
  - Euler angle extraction from 3D joint positions (quaternion → Euler per joint)
  - Per-joint angle computation: shoulder (3DoF), elbow (2DoF), hip (3DoF), knee (1DoF), trunk (6DoF split lumbar/thoracic)
- [x] Implement `AngularVelocityComputer.swift` using central difference on angle timeseries
- [x] Implement `SegmentVelocityComputer.swift` — linear velocity of segment endpoints

### 1.2 — Shared: Anthropometric Scaling (Swift port)
- [x] Port `shared/anthropometrics/de_leva.py` to Swift as `de_Leva.swift`
- [x] Segment length fractions and mass fractions for male/female
- [x] `estimateSegmentLengths(heightCm:, sex:) -> [String: Double]`
- [x] `estimateSegmentMasses(bodyMassKg:, sex:) -> [String: Double]`

### 1.3 — iOS: 20-Segment Rigid-Body Model
- [x] Build `RigidBodySegment` struct: mass, CoM offset, inertia tensor, joint constraints
- [x] Build `SkeletonModel` class that manages the segment tree from DESIGN_DOC.md §5.2:
  - Pelvis → Lumbar → Thoracic → Neck → Head
  - Pelvis → L/R Thigh → L/R Shank → L/R Foot
  - Thoracic → L/R Upper arm → L/R Forearm → L/R Hand
- [x] Apply de Leva scaling to segment lengths/masses based on user height
- [x] Wire into RealityKit/SceneKit for visual representation

### 1.4 — iOS: Joint Angle Computation
- [x] Compute joint angles from 3D joint positions for all 19 joints
- [x] Compute angular velocities (central difference, 60fps timestamps)
- [x] Compute angular accelerations
- [x] Compute hand velocity at release (segment tip velocity vector)

### 1.5 — iOS: Physics-Based Velocity Estimate
- [x] Implement Newton-Euler velocity chain: shoulder linear + upper arm angular + forearm angular + hand angular contribution
- [x] Hand endpoint speed → ball speed estimate (currently a stub placeholder)
- [ ] Calibration: linear regression against known velocity (OBP data phase)

### 1.6 — iOS: Joint Angle Charts UI
- [x] Add Swift Charts line graphs for each major joint angle timeseries
- [x] Show angular velocity overlay on angle charts
- [x] Highlight key event frames (MKH, FFC, MER, Release) on timeline
- [x] Add angle visualization overlay on skeleton (color-coded segments by angle magnitude)

### 1.7 — iOS: On-Device CSV Export
- [x] Export joint angle timeseries as CSV from the device
- [x] Export metrics summary as CSV
- [x] Share sheet integration for CSV export

---

## Milestone 2: Server-Side OpenSim Pipeline (parallel with 1)

> **DoD:** Real IK/ID/SO running, results downloadable, RMS marker error < 3cm

### 2.1 — Server: OpenSim Environment Setup
- [x] Build `opensim-env` Docker image with OpenSim 4.5 Python bindings installed
- [x] Create `server/opensim_pipeline/` directory with self-contained OpenSim scripts
- [x] Script `scale_model.py`: loads Rajagopal2016.osim, scales to user anthropometrics
- [x] Script `run_ik.py`: runs Inverse Kinematics from TRC → `.mot`
- [x] Script `run_id.py`: runs Inverse Dynamics with estimated GRF placeholder
- [x] Script `run_so.py`: runs Static Optimization for muscle forces
- [x] Wire `PITCHSIM_OPENSIM_CMD` to call the multi-stage docker pipeline

### 2.2 — Server: Rajagopal2016 Model Packaging
- [ ] Download/add Rajagopal2016.osim to repository (or document download step)
- [ ] Create virtual marker set mapping from 3D pose landmarks to model markers
- [ ] Validate marker coverage: at least 30 virtual markers for stable IK
- [ ] Generate `.osim` model file with proper scale factors

### 2.3 — Server: IK Quality Improvements
- [ ] Improve TRC generation to include all required virtual markers
- [ ] Weight markers by pose confidence (high confidence = higher weight)
- [ ] Add IK residual reporting to analysis output
- [ ] Validate RMS marker error < 3cm target

### 2.4 — Server: GRF Estimation
- [ ] Implement Option A: Residual Reduction Algorithm (RRA) in OpenSim pipeline scripts
- [ ] Implement Option C: Spring-damper ground contact model at foot during stance
- [ ] Include GRF estimate as metadata in analysis results

### 2.5 — Server: Full Fidelity Tier Execution
- [ ] "Quick": Scale + IK only (currently stub — make real)
- [ ] "Full": Scale + IK + ID + SO (currently generates placeholders)
- [ ] "Research": Full + CMC + Forward dynamics
- [ ] Add wall-time tracking per tier
- [ ] Parse OpenSim output files into structured JSON summaries

### 2.6 — Server: Artifact & Result Enhancement
- [ ] Parse IK `.mot` files: extract joint angle timeseries into analysis JSON
- [ ] Parse ID `.sto` files: extract joint moment timeseries
- [ ] Parse SO `.sto` files: extract muscle activation timeseries
- [ ] Add key OpenSim-derived metrics to analysis output:
  - Peak shoulder IR/ER moments
  - Peak elbow varus torque (valgus moment proxy)
  - Peak hip extension moment at release
  - Trunk rotation velocity profile
- [ ] Add warning when OpenSim results fall outside physiological ranges

### 2.7 — Server: Pipeline Quality & Test Coverage
- [ ] Add unit tests for `pipeline/pose.py` (MediaPipe extraction)
- [ ] Add unit tests for `pipeline/ball.py` (YOLO + heuristic)
- [ ] Add unit tests for `pipeline/trc.py` (TRC format correctness)
- [ ] Add unit tests for `pipeline/opensim.py` (external command + fallback paths)
- [ ] Add integration test for `full` and `research` fidelity tiers
- [ ] Add integration test for PostgreSQL store backend
- [ ] Add unit tests for `services/analysis.py` metric computation functions
- [ ] Add error-case tests (missing user, invalid video, failed analysis)

---

## Milestone 3: Tweak & Simulate (depends on 1)

> **DoD:** Modify parameters, see estimated effects, save variants, compare

### 3.1 — iOS: High-Level Sliders
- [ ] Implement timing offset slider (−100ms to +100ms) for key event intervals
- [ ] Implement speed multiplier slider (0.5×–2.0×) for joint rotation speeds
- [ ] Implement ROM scaling slider (−20° to +20°) for joint range of motion
- [ ] Wire sliders to flag captured frames for re-processing with modified parameters

### 3.2 — iOS: Curve Editor
- [ ] Build joint angle curve view: angle (y) vs time (x) with selectable joint
- [ ] Add draggable control points on the curve
- [ ] Implement cubic spline interpolation for smooth curve editing
- [ ] Show derived dependent joint curves updating in real-time

### 3.3 — iOS: Forward Kinematics Propagation
- [ ] When proximal joint (e.g., knee) is edited, recompute distal chain positions
- [ ] Update hand path, hand velocity, and estimated velocity immediately
- [ ] Display updated metrics alongside baseline metrics for comparison
- [ ] Animate modified skeleton in the RealityKit scene

### 3.4 — iOS: Side-by-Side Comparison
- [ ] Split-screen or overlay mode: original vs. tweaked skeleton animation
- [ ] Side-by-side metric cards with delta indicators (+2 mph, −15° ROM, etc.)
- [ ] Save tweaked variant as a new session (local, optionally upload to server)

---

## Milestone 4: Velocity Prediction ML (parallel with 3, 5)

> **DoD:** ML model predicts velocity from pose features with RMSE < 2.5 mph

### 4.1 — Server: Feature Engineering Pipeline
- [ ] Create `server/models/features.py`: extract feature vector from analysis result
- [ ] Features: joint angles at MKH, FFC, MER, Release
- [ ] Features: angular velocities at key events
- [ ] Features: timing intervals (FFC→MER, MER→Release, MKH→FFC)
- [ ] Features: segment velocities at release
- [ ] Output: fixed-length feature vector (50+ features)

### 4.2 — Server: OBP Data Processing
- [ ] Download/link OpenBiomechanics Project processed CSV data
- [ ] Write `server/reference/ingest_obp.py` to load OBP processed CSVs
- [ ] Extract same feature vector from OBP data for training
- [ ] Store processed OBP features in SQLite/PostgreSQL for training pipeline
- [ ] Verify feature alignment between PitchSim pipeline and OBP data

### 4.3 — Server: XGBoost Model Training
- [ ] Train XGBoost regressor on OBP feature→velocity dataset
- [ ] Hyperparameter tuning (max_depth, learning_rate, n_estimators, subsample)
- [ ] Evaluate: RMSE < 2.5 mph target on held-out test set
- [ ] Save model as `.pkl` and export to ONNX
- [ ] Document train/test split and feature importance

### 4.4 — Server: Neural Network Model
- [ ] Build small NN in PyTorch: 2 hidden layers, 64 units each, ReLU, dropout 0.2
- [ ] Train on same OBP feature set
- [ ] Compare against XGBoost: if better, use NN; otherwise ensemble both
- [ ] Export to ONNX

### 4.5 — On-Device ML: CoreML Deployment
- [ ] Convert ONNX model to CoreML via `coremltools` or `onnx2coreml`
- [ ] Add CoreML model to iOS app bundle
- [ ] Implement `VelocityPredictor.swift`: load model, run inference on feature vector
- [ ] Ensure inference time < 50ms per call
- [ ] Fallback: if device can't run CoreML, use server-side prediction endpoint

### 4.6 — Ensemble Predictor
- [ ] Weighted average: physics estimate × 0.3 + ML × 0.7 (per DESIGN_DOC.md §5.7)
- [ ] Compute 95% prediction interval using OBP test-set residuals
- [ ] Display final velocity with confidence interval in UI
- [ ] Show contributing estimate breakdown (physics / ML / ensemble)

### 4.7 — Server: ML Prediction Endpoint
- [ ] Add `POST /api/v1/sessions/{id}/predict-velocity` endpoint
- [ ] Accept optional feature vector override (for what-if scenarios)
- [ ] Return predicted velocity, confidence interval, feature importance breakdown
- [ ] Wire into analysis pipeline automatically for `full` and `research` tiers

---

## Milestone 5: Reference Library & Comparison (depends on 1, 4)

> **DoD:** Filter OBP cohort, compare metrics, percentile rankings, skeleton overlay

### 5.1 — Database: OBP Data Ingestion
- [ ] Implement `reference/ingestion.py`: parse OBP processed CSV files
- [ ] Ingest pitcher metadata → `reference_pitchers` table
- [ ] Ingest pitch data → `reference_pitches` table (metrics JSONB)
- [ ] Handle 100 pitchers, 2–5 pitches each
- [ ] Add CLI script or API endpoint to trigger ingestion

### 5.2 — Server: Reference API Endpoints
- [ ] `GET /api/v1/reference/pitchers` — list with filter params
- [ ] `GET /api/v1/reference/pitches` — query with filter params
- [ ] `POST /api/v1/compare` — compare user pitch vs filtered reference set
- [ ] Return percentile rankings, matched cohort size, similar pitcher profiles

### 5.3 — Server: Comparison Engine
- [ ] Implement metric comparison: user value vs reference distribution
- [ ] Compute percentile rank per metric
- [ ] Identify closest-matching reference pitchers (cosine similarity on feature vector)
- [ ] Return summary: "Your peak shoulder ER is in the 75th percentile for college RHP"

### 5.4 — iOS: Filtering UI
- [ ] Filter controls: playing level, age range, height range, handedness, velocity range
- [ ] Multi-select for levels (high school, college, independent, minor league)
- [ ] Sliders for age range, height range
- [ ] Show matching pitcher count as filters change

### 5.5 — iOS: Comparison Views
- [ ] Skeleton overlay: user skeleton + reference skeleton side-by-side (RealityKit)
- [ ] Metric comparison table: user value, reference mean, percentile rank, cohort range
- [ ] Radar chart for multi-metric comparison across categories
- [ ] Highlight metrics where user differs significantly from cohort (>1 SD)

### 5.6 — iOS: Offline Reference Bundle
- [ ] Bundle 15–20 representative OBP pitchers as SQLite file in app bundle
- [ ] Build offline comparison mode using bundled data
- [ ] Sync with server for full library when network available

---

## Milestone 6: Production Hardening (ongoing)

### 6.1 — Infrastructure
- [ ] Switch worker from single-threaded queue to proper Celery/Redis or similar
- [ ] Add `PITCHSIM_MAX_CONCURRENT_JOBS` config for worker pool
- [ ] Add job timeout handling (kill stuck analysis jobs)
- [ ] Add health check for worker status
- [ ] Add Prometheus metrics endpoint for monitoring
- [ ] Add structured logging (JSON format for log aggregators)

### 6.2 — Storage & Persistence
- [ ] Implement real S3/R2 object store (replace `NotImplementedError` stubs)
- [ ] Add automatic cleanup of old pipeline artifacts after configurable TTL
- [ ] Add database migration system (Alembic)
- [ ] Add backup/restore procedures for PostgreSQL

### 6.3 — Security & Auth
- [ ] Add API key authentication for endpoints
- [ ] Add rate limiting
- [ ] Add input validation hardening (file type, size limits, sanitize filenames)
- [ ] Add user-scoped data isolation (multi-tenant)

### 6.4 — Performance
- [ ] Profile server pipeline wall time per stage
- [ ] Add caching for frequent reference queries
- [ ] Optimize iOS pose processing (reduce frame interval when recording)
- [ ] Reduce app binary size (optimize model bundles, asset catalog)

---

## Milestone 7: Web App & API Extensibility (depends on 1, 2, 4)

> **DoD:** Web app functional; API containerised for coaching app integration

### 7.1 — Web App Scaffold
- [ ] Initialize React + TypeScript project in `web/`
- [ ] Set up Three.js with MediaPipe Pose (TensorFlow.js) for web pose estimation
- [ ] Implement camera capture flow for web
- [ ] Reuse API client patterns from iOS (mirror in TypeScript)

### 7.2 — Export/Import
- [ ] BVH export from skeleton data
- [ ] C3D export option (simplified marker data)
- [ ] Import external motion data (BVH/C3D) for comparison
- [ ] PitchSim Model Format (PSF) proposal and implementation

### 7.3 — API Extensibility
- [ ] Complete OpenAPI spec auto-generated from FastAPI routes
- [ ] Add API versioning strategy (`/api/v2/` planning)
- [ ] Containerised API image: `docker pull pitchsim/api` with documented env vars
- [ ] Docker Compose with: API + PostgreSQL + Redis + Worker

---

## Dependency Graph

```
0. Foundation (must finish first)
 ├── 0.1 iOS 3D Pose
 ├── 0.2 iOS RealityKit overlay
 ├── 0.3 iOS Ball tracking
 ├── 0.4 iOS Profile UI
 └── 0.5 Server PostgreSQL

1. Client Analysis ──────────────┐
 ├── 1.1-1.2 Swift shared modules│
 ├── 1.3 20-segment model        │
 ├── 1.4 Joint angle computation  │
 ├── 1.5 Velocity estimate        │
 ├── 1.6 Chart UI                 │
 └── 1.7 CSV export               │
                                  │
2. Server OpenSim ───────────────┤
 ├── 2.1 OpenSim environment      │
 ├── 2.2 Rajagopal model          │── parallel
 ├── 2.3 IK quality               │
 ├── 2.4 GRF estimation           │
 ├── 2.5 Fidelity tiers           │
 ├── 2.6 Result parsing           │
 └── 2.7 Test coverage            │
                                  │
3. Tweak & Simulate ←───── depends on 1
4. Velocity ML ←────────── depends on 1, can overlap 3, 5
5. Reference Library ←──── depends on 1, 4
6. Production Hardening ←─ ongoing
7. Web & API Extensibility ← depends on 1, 2, 4
```

---

## How to Verify Completion

Each checked item must satisfy:
1. **Code written** — no stubs, no `NotImplementedError`, no `TODO` in committed code
2. **Test exists** — unit test for isolated logic, integration test for flows
3. **Manual verification** — describe how to visually confirm (e.g., "launch app, point at person, see 3D skeleton")
4. **Error handling** — graceful failure with user-visible message where applicable

For items in the **Definition of Done** sections in `DESIGN_DOC.md`, additionally verify:
- Phase 0: App launches, 3D skeleton renders, record saves, ball tracked, release identified
- Phase 1: Joint angles displayed, angular velocities, hand velocity at release, velocity ±5 mph
- Phase 2: Sliders work, curve editor works, FK propagates, side-by-side works
- Phase 3: OpenSim IK < 3cm, ID plausible, results structured JSON, 3 tiers
- Phase 4: RMSE < 2.5 mph, on-device < 50ms, ensemble active with confidence bounds
- Phase 5: OBP ingested, filter UI works, skeleton comparison, percentile rankings, offline bundle

---

## Quick Commands Reference

```bash
# Backend
pytest server/tests                                  # Run API tests
uvicorn server.app.main:app --reload                 # Dev server
docker compose up --build                            # Docker deployment

# iOS
cd app/ios && xcodegen generate                      # Xcode project from spec
cd app/ios && xtool build                            # xtool/SwiftPM build
cd app/ios && swift build                            # SwiftPM build

# Shared (Python)
pytest shared/tests/ -v                              # (when tests exist)

# Lint / Type check
ruff check server/ shared/                           # Python linting
mypy server/ shared/                                 # Python type checking
```

---

## Ongoing Maintenance

- [ ] Run `pytest server/tests` before each server-side commit
- [ ] Run linting before each Python commit (`ruff check server/ shared/`)
- [ ] Update `IMPLEMENTATION_PROGRESS.md` at the end of each session
- [ ] Keep `DESIGN_DOC.md` checkbox status in sync with actual code
- [ ] When adding new API endpoints, add corresponding Swift Codable models in `APIContracts.swift`
- [ ] When adding new server metrics, add iOS display guidance in `SessionFlowViewModel.swift`
