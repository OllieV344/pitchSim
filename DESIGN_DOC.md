# PitchSim — Design Document

## 1. Product Overview

PitchSim is a mobile-first application that captures a baseball pitcher's delivery from a single smartphone camera, estimates joint kinematics and kinetics, predicts pitch velocity, and allows the user to interactively tweak mechanical parameters to explore "what-if" scenarios. It compares captured mechanics against a reference library of elite-level motion capture data filtered by playing level, age, handedness, and height.

### Core Capabilities

1. **Capture** — Record a pitching delivery from a single iPhone camera.
2. **Analyze** — Estimate 3D joint angles, angular velocities, segment accelerations, joint forces/moments, and ball velocity.
3. **Simulate** — Tweak timing, range-of-motion, and sequencing parameters via high-level sliders or a curve editor, then see estimated effects.
4. **Compare** — Benchmark against anonymized elite pitchers from the OpenBiomechanics Project, filtered by cohort.

---

## 2. Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| **iOS App** | Swift + SwiftUI + RealityKit/SceneKit | Native performance, ARKit/Vision integration |
| **Web (future)** | TypeScript + React + Three.js | Cross-platform fallback; shares API client |
| **Mobile ML (iOS)** | Vision (`VNDetectHumanBodyPose3DRequest`), CoreML | On-device 3D pose from single camera (WWDC23) |
| **Web ML** | MediaPipe BlazePose (TensorFlow.js) | Web fallback pose estimation |
| **Ball Tracking** | YOLOv8 (fine-tuned on baseball) + Kalman filter | Detect release point and track ball trajectory |
| **Client Physics** | Custom rigid-body engine in SceneKit/RealityKit | Approx 20 segments, torque-driven, configurable joints |
| **Server Backend** | Python 3.12 + FastAPI | Async endpoint for full musculoskeletal pipeline |
| **Server Sim** | OpenSim 4.5 Python bindings (`opensim` package) | Full musculoskeletal simulation: IK → ID → SO → CMC |
| **Server ML** | PyTorch / scikit-learn | Velocity prediction model(s) |
| **Model Format** | ONNX for portable ML | Deploy velocity model to iOS CoreML via onnx2coreml |
| **Database** | PostgreSQL + S3 (or R2) | User data, session files, reference mocap library |
| **Reference Data** | OpenBiomechanics Project (Driveline) | 100+ pitchers, C3D + processed CSVs |
| **Anthropometrics** | de Leva (1996) tables | Height → segment lengths, masses, CoM, inertia |
| **Container** | Docker + Docker Compose | Server deployment; future API-as-container for coaching app |
| **File Exchange** | BVH / C3D / TRC / MOT / STO | Standard biomechanics formats for export/import |

---

## 3. Architecture

### 3.1. System Context

```
┌───────────────────────────────────────────────────────────┐
│                        PitchSim                           │
│                                                           │
│  ┌──────────┐    ┌──────────────┐    ┌────────────────┐  │
│  │ iOS App  │◄──►│  API Gateway │◄──►│  OpenSim Worker│  │
│  │ (Swift)  │    │  (FastAPI)   │    │  (Celery/PQ)   │  │
│  └────┬─────┘    └──────┬───────┘    └────────────────┘  │
│       │                 │                                  │
│  ┌────▼─────┐    ┌──────▼───────┐                         │
│  │Vision/   │    │  PostgreSQL  │                         │
│  │CoreML    │    │  + S3/R2     │                         │
│  └──────────┘    └──────────────┘                         │
│                                                           │
│  ┌──────────────────────────────────────────────┐         │
│  │  Web App (future React SPA)                  │         │
│  └──────────────────────────────────────────────┘         │
└───────────────────────────────────────────────────────────┘

Future: ┌──────────────────┐
        │ Coaching App API │ (containerised, same endpoints)
        └──────────────────┘
```

### 3.2. Client-Side Pipeline (iOS)

```
Camera Feed (60fps)
    │
    ▼
┌─────────────────────┐
│ Pose Estimation     │  VNDetectHumanBodyPose3DRequest (iOS)
│ Ball Detection      │  YOLOv8 → baseball bounding box
└─────────┬───────────┘
          │ raw 3D joint positions (meters, relative to hip root)
          │ ball 2D trajectory
          ▼
┌─────────────────────┐
│ Temporal Smoothing  │  Kalman filter / Savitzky-Golay
│ Scale Recovery      │  Use known user height → segment length constraints
└─────────┬───────────┘
          │ cleaned 3D skeleton timeseries
          ▼
┌─────────────────────┐
│ Rigid-Body Sim      │  Client-side physics engine (SceneKit)
│   - Segment chain   │  Configurable joint limits, damping, torque
│   - Joint angles    │  Computed from pose
│   - Angular vel/acc │  Numerical differentiation
│   - Hand velocity   │  At release frame → physics velocity estimate
└─────────┬───────────┘
          │ metrics, tweakable params
          ▼
┌─────────────────────┐
│ UI Presentation     │  SwiftUI charts, 3D skeleton overlay
│ Tweak Interface     │  Sliders (timing, ROM, sequencing)
│                     │  Curve editor (joint angle timelines)
└─────────────────────┘
```

### 3.3. Server-Side Pipeline (Optional / Async)

```
App → Upload video + user metadata
         │
         ▼
┌─────────────────────────────┐
│ Pose Estimation (server)    │  MediaPipe BlazePose Heavy or RTMPose
│ Joint-to-Marker Mapping     │  Map pose landmarks → OpenSim virtual markers
└──────────┬──────────────────┘
           │ TRC file (marker trajectories)
           ▼
┌─────────────────────────────┐
│ OpenSim Pipeline            │
│  1. Scale generic model     │  Rajagopal2016.osim → subject-specific
│  2. Inverse Kinematics      │  TRC → joint angles (.mot)
│  3. Inverse Dynamics        │  + estimated GRF → joint moments
│  4. Static Optimization     │  Muscle forces
│  5. CMC (optional)          │  Muscle-driven forward simulation
└──────────┬──────────────────┘
           │ .mot / .sto / .osim results
           ▼
┌─────────────────────────────┐
│ Post-Processing             │
│  - Compute aggregate metrics│  Peak shoulder IR, elbow varus torque, etc.
│  - ML velocity prediction   │  Feature vector → predicted velocity
│  - Store to DB              │  Linked to user session
└──────────┬──────────────────┘
           │ Results JSON
           ▼
App → Poll/notify → Display results
```

---

## 4. Development Phases

### Phase Status Summary (authoritative)

- Phase 0: In progress (partially complete)
- Phase 1: Not complete
- Phase 2: Not complete
- Phase 3: In progress (backend track started; DoD not complete)

Note: work may start in later phases for dependency reasons, but a phase is only
considered complete when its own Definition of Done checklist is satisfied.

### Implementation Progress Snapshot (2026-06-20)

- [x] Repository scaffold created (`server/`, `shared/`, `docs/`)
- [x] Initial FastAPI backend endpoints implemented for users/sessions
- [x] Session analysis trigger implemented with fidelity tiers (`quick`, `full`, `research`) using a stub worker
- [x] Shared anthropometrics and biomechanics utility modules implemented
- [x] Backend API test coverage added for upload -> analyze -> simulate -> export flow
- [x] Queue-based async analysis worker lifecycle implemented (startup/shutdown)
- [x] SQLite-backed persistence implemented for users/sessions
- [x] Staged server pipeline skeleton implemented (pose -> TRC -> OpenSim placeholder artifacts)
- [x] MediaPipe-based server pose extraction path implemented (with synthetic fallback)
- [x] Server-side ball trajectory stage implemented (pose-driven heuristic)
- [x] Optional YOLO-backed server ball tracking path implemented (with temporal smoothing + fallback)
- [x] Trajectory confidence and quality flags added to server analysis output
- [x] API warning codes added for low-confidence/sparse ball tracking cases
- [x] TRC generation now consumes extracted pose landmarks
- [x] OpenSim stage supports optional external command hook (`PITCHSIM_OPENSIM_CMD`)
- [x] Backend containerization added (`server/Dockerfile`, `docker-compose.yml`)
- [x] iOS app implementation started (contract/client/viewmodel scaffolding)
- [x] iOS AVFoundation capture/upload scaffolding added with XcodeGen target spec
- [x] iOS scaffold now includes xtool-compatible SwiftPM package configuration
- [x] API and iOS scaffold now include explicit backend health-check flow (`/api/v1/health`)
- [x] iOS Vision 2D pose overlay scaffold added for live camera preview
- [x] iOS scaffold now exports timestamped joint recordings to local pose JSON during capture
- [x] iOS scaffold now renders heuristic ball overlay and release-frame candidate hints
- [x] iOS ball tracking now supports simple image-observation fusion near throwing wrist
- [x] iOS ball detector abstraction added (CoreML hook + fallback detector chain)
- [x] iOS session artifacts now include upload manifest metadata persisted server-side
- [x] iOS now uploads local pose/manifest artifacts through a dedicated session artifact endpoint
- [x] Server analysis output now associates uploaded client artifacts/manifest summaries
- [x] Server analysis can now use uploaded client pose recordings as primary pose source
- [x] Server now computes additional kinematic proxy metrics from client pose recordings
- [x] Server now emits per-metric quality/confidence metadata and low-confidence warnings
- [x] OpenSim stage now records artifact status/metadata and external fallback warnings
- [x] OpenSim artifacts now downloadable per session via API endpoint
- [x] Server now emits parsed OpenSim summary stats from generated artifacts
- [x] iOS scaffold now parses/displays per-metric confidence badges and analysis warning text
- [x] iOS scaffold now prioritizes warnings and displays heuristic metric interpretation labels
- [x] iOS scaffold now surfaces top reliability issues and per-metric meaning blurbs
- [x] iOS scaffold now supports expanding top reliability issues into raw warning context fields
- [ ] Future QoL: iOS reliability cards support copy-to-clipboard for raw context rows
- [x] OpenSim pipeline integration started

### Phase 0: Foundation (DoD: Can record a video and see raw 3D skeleton)

**Tasks**

- Set up Xcode project with SwiftUI + Vision integration
- Implement `VNDetectHumanBodyPose3DRequest` on live camera feed
- Render detected skeleton (RealityKit/SceneKit overlay on camera)
- Save raw 3D joint position data per frame
- User profile creation (name, height, handedness)
- Basic ball tracking (YOLOv8 baseball detection)

**Definition of Done**

- [ ] App launches, camera feed visible
- [x] 3D skeleton overlay renders on the pitcher in real-time
- [x] Tapping "Record" saves a session with timestamped joint positions
- [x] User can create a profile with height
- [x] Ball bounding box tracked through delivery frames
- [x] Release frame identified (ball separates from hand)

### Phase 1: Client-Side Analysis (DoD: Can see joint angles, hand velocity, and basic metrics)

**Tasks**

- Implement de Leva (1996) anthropometric scaling from user height
- Build 20-segment rigid-body model in SceneKit:
  - Pelvis, torso (3 segments), head, upper arms, forearms, hands, thighs, shanks, feet
- Compute joint angles from 3D joint positions (Euler angles per joint)
- Compute angular velocities and accelerations (central differences)
- Compute hand velocity at release
- Physics-based velocity estimate (segment tip velocity at release)
- UI: joint angle charts (per frame), angle overlay on skeleton

**Definition of Done**

- [ ] Joint angle timeseries computed and displayed for all major joints (shoulder, elbow, hip, knee, trunk)
- [ ] Angular velocities and accelerations available
- [ ] Hand velocity at release shown
- [ ] Physics-based velocity estimate within ±5 mph of actual (validated against OBP data)
- [ ] Results exportable as CSV

### Phase 2: Tweak & Simulate (DoD: Can modify parameters and see estimated effects)

**Tasks**

- **High-level sliders**:
  - Timing offsets (e.g., "knee extension relative to front foot contact: ±50ms")
  - Speed multipliers (e.g., "hip rotation speed: 0.5–2x")
  - ROM scaling (e.g., "shoulder external rotation range: -20° to +20°")
- **Curve editor**:
  - Select a joint → see its angle-vs-time curve
  - Drag control points to reshape the curve
  - Real-time update of derived curves (dependent joint angles)
- **Forward kinematics propagation**:
  - When a proximal joint curve is edited, recompute distal chain effects
  - Display updated hand path, release metrics, estimated velocity
- **Comparison mode**: side-by-side original vs. tweaked skeleton animation

**Definition of Done**

- [ ] Sliders affect skeleton motion and metrics in near-realtime
- [ ] Curve editor allows joint angle curve manipulation with control points
- [ ] FK propagation shows downstream effects of proximal changes
- [ ] User can save a "tweaked" variant as a new session
- [ ] Side-by-side comparison view works

### Phase 3: Server-Side Musculoskeletal Simulation (DoD: Can send video to server and get OpenSim results)

**Tasks**

- Dockerize FastAPI backend with OpenSim Python bindings
- Implement Pose2Sim-style or monomech-style markerless → OpenSim bridge
  - Map 3D pose landmarks → virtual marker set on Rajagopal model
  - Generate TRC file from pose data
- Implement OpenSim pipeline:
  1. Scale generic Rajagopal model to user's anthropometrics
  2. Inverse Kinematics (IK)
  3. Inverse Dynamics (ID) with estimated GRFs
  4. Static Optimization (SO) for muscle forces
- Configurable fidelity tiers:
  - "Quick" (IK-only, reduced marker set, skip SO)
  - "Full" (IK + ID + SO)
  - "Research" (IK + ID + SO + CMC + forward dynamics)
- Store results in PostgreSQL, raw mocap files in S3/R2
- Polling/notification mechanism for async results

**Definition of Done**

- [x] Server accepts a video upload and user ID
- [x] Server runs MediaPipe on the video when vision dependencies are installed (synthetic fallback otherwise)
- [ ] OpenSim IK completes with RMS marker error < 3 cm
- [ ] OpenSim ID completes with plausible joint moments
- [ ] Results returned as structured JSON + downloadable OpenSim files (.mot, .sto)
- [x] Three fidelity tiers operational (stub worker)
- [x] Pipeline runs in Docker (staged stub implementation)

### Phase 4: Velocity Prediction ML (DoD: ML model predicts velocity from pose features)

**Tasks**

- Feature engineering from OBP dataset:
  - Extract joint angles at key events (front foot contact, max external rotation, release)
  - Angular velocities, segment velocities
  - Timing intervals (e.g., FFC-to-release duration)
- Train regression models (XGBoost, then neural network)
  - Target: pitch velocity (mph)
  - Train/test split on OBP data
- Deploy model:
  - Convert to ONNX → CoreML for on-device inference
  - Docker endpoint for server-side inference
- Ensemble: physics-based estimate + ML prediction → final displayed velocity
- Confidence interval on prediction

**Definition of Done**

- [ ] Feature extractor runs on OBP data
- [ ] XGBoost model achieves RMSE < 2.5 mph on held-out OBP test set
- [ ] Neural network achieves comparable or better
- [ ] Model runs on-device (iOS CoreML) in < 50ms per inference
- [ ] Ensemble predictor active with confidence bounds displayed

### Phase 5: Reference Library & Comparison (DoD: Can filter and compare against OBP cohort)

**Tasks**

- Ingest OBP dataset into PostgreSQL
  - All 100 pitchers, metadata (playing level, age, height, weight, handedness)
  - Processed metrics (joint angles at key events, velocities, timing)
- Implement filtering UI: level, age range, height range, handedness, velocity range
- Implement comparison views:
  - Overlay skeleton animations (user vs. reference)
  - Metric percentile rankings (e.g., "your peak shoulder external rotation is in the 75th percentile for your cohort")
  - Timing comparison tables
- Bundle 10–20 curated representative OBP pitches within the app for offline use
- Stream/database-based access for full OBP library

**Definition of Done**

- [ ] OBP data fully ingested and queryable
- [ ] Filter UI functional with all specified dimensions
- [ ] Skeleton overlay comparison works
- [ ] Percentile ranking shown for all major metrics
- [ ] Curated subset bundled for offline use
- [ ] Full library accessible with network

### Phase 6: Web & API Extensibility (DoD: Web app functional; API containerised)

**Tasks**

- React/Three.js web app with MediaPipe Pose
- Shared GraphQL/REST API between mobile and web
- Containerised API image (Docker) for coaching app integration
- Export/import functionality (BVH, C3D, CSV)
- Multi-tenant considerations for coaching app API

**Definition of Done**

- [ ] Web app can record or upload video and run analysis
- [ ] Same API serves both iOS and web clients
- [ ] `docker pull pitchsim/api` gives a self-contained analysis API
- [ ] Export/import cycle works (capture in app → export → import into other tool)
- [ ] API documented with OpenAPI spec

---

## 5. Technical Specifics

### 5.1. Pose Estimation Models

**iOS (primary):** `VNDetectHumanBodyPose3DRequest` (Vision, iOS 17+)

- Returns 3D joint positions in meters relative to root (hip center)
- 19 joints: root, neck, head, shoulders, elbows, wrists, hips, knees, ankles
- Local position (relative to parent) and model position (relative to root) both available
- A12 chip or later required; runs on Neural Engine
- Used directly for rigid-body simulation on client

**Web fallback:** MediaPipe BlazePose (TensorFlow.js)

- 33 3D landmarks (COCO + additional face/hand/foot)
- Z-axis is estimated (monocular depth), less accurate than ARKit/Vision 3D
- Model variant: BlazePose Full (balance of speed/accuracy)
- Runs at ~20-25fps on modern devices
- Map BlazePose landmarks to the same 19-joint skeleton as Vision

**Server-side (optional):** RTMPose (from MMPose) via monomech

- State-of-the-art 2D pose estimation
- Used when running the OpenSim pipeline server-side for highest accuracy
- 133 keypoints → filtered to relevant body markers

### 5.2. Skeleton & Joint Model

**Client-side rigid-body model (20 segments, 19 joints):**

| Segment | Proximal Joint | Distal Joint | Parent |
|---|---|---|---|
| Pelvis | root | hip | — (root) |
| Lumbar spine | hip | spine_mid | Pelvis |
| Thoracic spine | spine_mid | neck | Lumbar |
| Neck | neck | head | Thoracic |
| Head | neck | — | Neck |
| L Upper arm | L shoulder | L elbow | Thoracic |
| L Forearm | L elbow | L wrist | L Upper arm |
| L Hand | L wrist | — | L Forearm |
| R Upper arm | R shoulder | R elbow | Thoracic |
| R Forearm | R elbow | R wrist | R Upper arm |
| R Hand | R wrist | — | R Forearm |
| L Thigh | L hip | L knee | Pelvis |
| L Shank | L knee | L ankle | L Thigh |
| L Foot | L ankle | — | L Shank |
| R Thigh | R hip | R knee | Pelvis |
| R Shank | R knee | R ankle | R Thigh |
| R Foot | R ankle | — | R Shank |

**Joint degrees of freedom (per joint):**

| Joint | DoF | Axes |
|---|---|---|
| Hip (L/R) | 3 | Flex/Ext, Abd/Add, Rot |
| Knee (L/R) | 1 | Flex/Ext |
| Ankle (L/R) | 2 | Plantar/Dorsiflex, Inv/Ev |
| Shoulder (L/R) | 3 | Flex/Ext, Abd/Add, Rot |
| Elbow (L/R) | 2 | Flex/Ext, Pro/Sup (via forearm) |
| Wrist (L/R) | 2 | Flex/Ext, Rad/Uln Dev |
| Spine (lumbar) | 3 | Flex/Ext, Lat Bend, Rot |
| Spine (thoracic) | 3 | Flex/Ext, Lat Bend, Rot |
| Neck | 2 | Flex/Ext, Rot |

### 5.3. Anthropometric Scaling (de Leva 1996)

When only height is known, segment lengths are computed as fractions of total height:

| Segment | Male (% height) | Female (% height) | Key Reference Points |
|---|---|---|---|
| Head | 13.0% | 12.7% | Vertex-C7 |
| Trunk | 28.6% | 28.5% | C7-perineum (split into 3 subsegments) |
| Upper arm | 17.2% | 17.5% | Acromion-radiale |
| Forearm | 15.7% | 15.1% | Radiale-stylion |
| Hand | 10.6% | 10.2% | Stylion-metacarpal III |
| Thigh | 24.5% | 24.0% | Trochanterion-tibiale |
| Shank | 24.7% | 24.5% | Tibiale-sphyrion |
| Foot | 14.5% | 13.5% | Sphyrion-acropodion |

Segment masses as fraction of total body mass (we estimate body mass from height using a default or user-input value):

| Segment | Male (% mass) | Female (% mass) |
|---|---|---|
| Head | 6.94 | 6.68 |
| Trunk | 43.46 | 42.57 |
| Upper arm | 2.71 | 2.55 |
| Forearm | 1.62 | 1.38 |
| Hand | 0.61 | 0.56 |
| Thigh | 14.17 | 14.78 |
| Shank | 4.33 | 4.81 |
| Foot | 1.37 | 1.29 |

**Optional refinement:** Allow user to input actual segment length measurements (e.g., measured forearm length) to override table defaults. Store per-user.

### 5.4. Event Detection

Key pitching events to detect from pose and ball trajectory:

| Event | Detection Method |
|---|---|
| **Max Knee Height (MKH)** | Peak of lead knee Y-position before delivery |
| **Hand Break** | Moment hands separate (increase in inter-hand distance) |
| **Front Foot Contact (FFC)** | Lead ankle/foot reaches minimum vertical velocity approaching ground |
| **Max External Rotation (MER)** | Peak of throwing shoulder external rotation angle |
| **Ball Release** | Sudden increase in ball-to-wrist distance |
| **Max Internal Rotation (MIR)** | Peak of shoulder IR velocity after release |
| **Follow-Through** | Deceleration phase metrics |

### 5.5. Simulation: Rigid-Body (Client)

**Physics approach:**

- Each segment has: mass, CoM offset, inertia tensor, joint constraints
- Joint torques estimated from inverse dynamics (client-side simplified)
- Newton-Euler recursive algorithm for forward dynamics
- Integration: Semi-implicit Euler at 120 Hz (camera frame rate × 2)

**Tweak operations are implemented as modifications to the joint trajectory before simulation:**

- *Timing shift:* Warp the time axis of a specific joint's angle curve (stretch/compress along time)
- *Speed multiplier:* Scale angular velocity for a joint over a specified phase window
- *ROM scaling:* Add/subtract offset to the angle curve over a specified phase window
- *Phase sequencing:* Shift the onset/offset of a joint's motion relative to global events (e.g., FFC)

**Forward propagation:** When a proximal joint (e.g., knee) is tweaked, the solver re-runs FK to determine new positions of distal segments. The hand path and release conditions are recalculated.

### 5.6. Simulation: Musculoskeletal (Server)

Based on OpenSim pipeline using the Rajagopal2016 full-body model:

- 22 rigid bodies, 37 DoF, 80 Hill-type muscle-tendon units
- **Scaling:** Use user height/weight to scale generic model
- **IK:** Weighted least-squares fit of virtual markers to pose-derived marker positions
- **ID:** Compute net joint moments from kinematics and estimated GRFs
- **Static Optimization:** Distribute net moments to individual muscle forces

**GRF estimation (for ID):** Since no force plates are available:

- **Option A:** Use residual reduction algorithm (RRA) to compensate for missing external forces
- **Option B:** Train an ML model to estimate GRFs from kinematics only (using OBP force plate data as ground truth)
- **Option C:** Simplified ground contact model (spring-damper) at foot segments during stance phase

Default: Option A for "Quick" and "Full" tiers, Option A+B combined for "Research" tier.

**Fidelity tiers:**

| Tier | Pipeline Steps | Est. Wall Time | Use Case |
|---|---|---|---|
| Quick | Scale + IK only | ~2 min | Rapid iteration on tweaks |
| Full | Scale + IK + ID + SO | ~10 min | Standard analysis |
| Research | Scale + IK + ID + SO + CMC + Forward | ~30 min | Publication-grade results |

### 5.7. Ball Tracking & Velocity Estimation

**Detection:**

- Fine-tune YOLOv8-nano on baseball images (~1000 labelled frames from baseball video)
- Run detection on each frame after FFC
- Apply Kalman filter for smooth trajectory

**Release detection:**

- Frame where ball centroid y-distance from wrist centroid exceeds threshold (empirically calibrated)
- Confirm with peak hand velocity frame proximity

**Velocity estimation — Physics-based:**

- At release frame, compute hand segment endpoint velocity vector
- Sum of: shoulder linear velocity + upper arm angular contribution + forearm angular contribution + hand angular contribution
- Hand endpoint speed → ball speed estimate (calibrated with linear regression against actual velocity using OBP data)

**Velocity estimation — ML (Phase 4):**

- Feature vector: 50+ kinematic features at MKH, FFC, MER, and release
- Model: XGBoost or small NN (2 hidden layers, 64 units each)
- Training: OBP data (processed joint angles + actual velocity)

**Ensemble:**

- Final displayed velocity = weighted average (physical estimate × 0.3 + ML × 0.7)
- Calibrated on held-out OBP test set
- Display 95% prediction interval

### 5.8. Reference Data: OpenBiomechanics Project

**Source:** [github.com/drivelineresearch/openbiomechanics](https://github.com/drivelineresearch/openbiomechanics)

**Data available:**

- 100 pitchers, 2-5 game-effort fastballs each
- C3D files (marker data at 360 Hz, force plate at 1080 Hz)
- Processed CSV tables: joint angles, joint velocities, forces/moments, energy flow, force plate, landmarks
- Metadata: playing level, height, weight, handedness, pitch type, pitch speed

**To use in PitchSim:**

1. Ingest processed CSV data into PostgreSQL (joint angles, POI metrics, metadata)
2. Compute derived metrics from OBP to match PitchSim metric definitions
3. For skeleton overlay comparison: reconstruct skeleton from OBP landmark data
4. Filtering schema:

```sql
CREATE TABLE reference_pitchers (
    id SERIAL PRIMARY KEY,
    obp_id TEXT,
    height_cm REAL,
    weight_kg REAL,
    handedness TEXT,        -- 'R' or 'L'
    playing_level TEXT,     -- 'high_school', 'college', 'independent', 'minor_league'
    age INT,
    num_pitches INT
);

CREATE TABLE reference_pitches (
    id SERIAL PRIMARY KEY,
    pitcher_id INT REFERENCES reference_pitchers(id),
    pitch_type TEXT,        -- 'FB', 'CH', 'SL', 'CB', etc.
    velocity_mph REAL,
    metrics JSONB           -- all joint angles, velocities, timing at key events
);
```

**Curated offline bundle:** 15-20 pitchers spanning all playing levels, righty and lefty, ~4 pitches each. Bundled as a SQLite file in the app bundle.

### 5.9. API Design (Future-Proofing)

The codebase shall be structured so that all analysis functionality is callable through a service layer that does not depend on UI code.

```
pitchsim/
├── app/                    # iOS app (Swift)
│   ├── Services/           # API client, local analysis service
│   ├── Models/             # Core Data models
│   ├── Views/              # SwiftUI views
│   └── Utilities/          # de Leva tables, Event detection
├── shared/                 # Shared logic (cross-platform)
│   ├── biomechanics/       # Joint angle calc, FK, event detection
│   ├── anthropometrics/    # Segment scaling
│   └── physics/            # Rigid-body engine
├── server/                 # FastAPI backend
│   ├── api/
│   │   ├── routes/
│   │   ├── schemas/        # Pydantic models
│   │   └── dependencies/
│   ├── pipeline/           # OpenSim pipeline orchestrator
│   ├── models/             # ML velocity prediction
│   ├── reference/          # OBP data ingestion + query
│   └── workers/            # Celery tasks
└── web/                    # Future React app
```

**Future API endpoints (to be implemented in Phase 6):**

```
POST   /api/v1/sessions                    # Create session (upload video)
GET    /api/v1/sessions/{id}               # Get session results
POST   /api/v1/sessions/{id}/analyze       # Trigger analysis
POST   /api/v1/sessions/{id}/simulate      # Run tweak simulation
GET    /api/v1/sessions/{id}/export/{fmt}  # Export (c3d, bvh, csv)
GET    /api/v1/reference/pitchers          # List reference pitchers
GET    /api/v1/reference/pitches           # Query filtered reference pitches
POST   /api/v1/compare                     # Compare user pitch vs reference set
```

### 5.10. Data Flow for a Typical Session

```
1. User creates profile (name, height, optional: weight, custom segment lengths)
2. User positions phone 8-12 ft away, pitcher visible full-body
3. App detects skeleton, shows "Ready" when confidence > 0.8
4. User taps Record
5. App captures:
   - 3D joint positions @ ~30-60fps (Vision)
   - Ball position @ camera frame rate
   - Timestamps per frame
6. App detects pitching events (MKH, Hand Break, FFC, MER, Release)
7. App computes client-side metrics instantly:
   - Joint angle timeseries
   - Angular velocities/accelerations
   - Hand velocity at release
   - Physics-based velocity estimate
8. Results displayed: charts, skeleton playback, metrics dashboard
9. User may:
   a) Tweak parameters → see predicted changes
   b) Compare against reference cohort
   c) Upload for full musculoskeletal analysis (async)
10. Session saved to local storage (+ server if uploaded)
```

### 5.11. Key Metrics (output)

For each captured pitch, compute and display:

| Category | Metrics |
|---|---|
| **Pelvis/Hip** | Peak pelvis rotation velocity, hip-shoulder separation (X-factor), lead hip extension at release, stride length (% height) |
| **Trunk** | Trunk tilt at release, lateral bend, peak trunk rotation velocity |
| **Shoulder** | Peak external rotation (MER), shoulder abduction at release, horizontal adduction at release, peak IR velocity |
| **Elbow** | Elbow flexion at FFC, elbow extension velocity, elbow valgus moment (server only) |
| **Timing** | MKH-to-FFC duration, FFC-to-MER duration, MER-to-release duration |
| **Ball** | Release height, release side offset, release distance from rubber, velocity (estimated) |

---

## 6. Key Design Decisions (Summary)

| Decision | Choice | Rationale |
|---|---|---|
| Single-camera 3D | Vision framework (iOS) + scale from known height | Pragmatic: phone only. Height as reference resolves scale ambiguity |
| Client vs server analysis | Both: client for speed, server for fidelity | Immediate feedback + deep analysis available async |
| Rigid-body model | 20 segments, 19 joints, 6 DoF spine | Good balance of expressiveness vs real-time performance |
| OpenSim model | Rajagopal 2016 (37 DoF, 80 muscles) | De facto standard for full-body human simulation |
| Anthropometrics | de Leva 1996 tables + optional custom measurements | Well-validated, height-only input sufficient |
| Reference data | OpenBiomechanics Project (Driveline) | Largest open-source baseball mocap dataset |
| ML framework | XGBoost + PyTorch (export via ONNX → CoreML) | On-device inference, fast iteration |
| Ball tracking | YOLOv8-nano fine-tuned + Kalman filter | Lightweight enough for on-device, accurate |
| API readiness | Service layer pattern from day one; API endpoints in Phase 6 | Code structure supports future API without building it now |

---

## 7. Open Questions / Future Work

- **GRF estimation:** How accurately can we estimate ground reaction forces from monocular video? OBP has force plate data for training a kinematics→GRF model. This is the single largest source of uncertainty for server-side ID.
- **Validation protocol:** How to validate against marker-based motion capture? A small validation study (5-10 pitchers, simultaneous marker-based + markerless recording) would be ideal but is out of scope for initial development.
- **Pitch type classification:** Advanced feature, but could be added using trajectory analysis post-release.
- **Injury risk metrics:** Elbow varus torque, shoulder distraction force are key outputs from OpenSim ID. These are clinically relevant but require careful validation. Mark as "experimental" in UI.
- **PitchSim Model Format (PSF):** A custom file format proposal for exchanging full simulation state (captured + tweaks + results) between instances of the app, enabling coach-athlete sharing.
