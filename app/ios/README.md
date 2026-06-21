# iOS Scaffold

This module now supports both:

- `xtool` + SwiftPM workflow (primary)
- XcodeGen/Xcode project workflow (legacy scaffold path)

This scaffold starts Phase 0 iOS implementation by binding backend contracts
to Swift models and an API client.

It now includes camera capture and recording flow hooks so recorded clips can be
uploaded directly to backend session endpoints.

It also includes a live Vision body-pose overlay scaffold on top of camera preview
for iterative Phase 0 experimentation.

During recording, timestamped joint frames are buffered and written to a local
`*.pose.json` file when recording stops.

An upload manifest artifact is also generated (`*.manifest.json`) and sent as
`session_metadata` with session uploads.

Pose/manifest artifacts are uploaded to a secondary endpoint after video upload:
`POST /api/v1/sessions/{session_id}/artifacts`.

A basic ball overlay and release-frame candidate are also computed client-side
using a wrist-motion heuristic.

The tracker now fuses simple image observations (bright-spot detection near
throwing wrist) when available and falls back to wrist-only projection.

A detector abstraction is now in place so future CoreML baseball detectors can
be plugged in without changing pose or UI flow.

When analysis completes, the scaffold now parses `metrics_quality` and warning
payloads so confidence badges/coverage/flags are visible in-app for each metric.

Warnings are now grouped by priority in-app, with informational warnings
collapsed behind an explicit expand toggle.

Metric cards now include scaffold heuristic expected ranges and quick
interpretation labels (within/below/above range).

Each metric card now also includes a short biomechanical meaning blurb, and the
analysis screen surfaces a "Top Reliability Issues" summary (up to three items)
to quickly focus on the biggest confidence constraints.

Top reliability issues are now tappable to expand raw warning context fields
for faster debugging of confidence and event fallback behavior.

The scaffold now includes a backend health check action/status panel powered by
`GET /api/v1/health` to quickly confirm API reachability from device.

## Project Layout for xtool

- `Package.swift`
  - SwiftPM package used by `xtool dev`
- `xtool.yml`
  - xtool app bundle configuration (bundle ID + plist override)
- `.sourcekit-lsp/config.json`
  - points SourceKit-LSP at the iOS Swift SDK (`arm64-apple-ios`)
- `PitchSimScaffold/Support/Info.xtool.plist`
  - Info.plist overrides used for xtool builds, including API base URL key

## Included

- `PitchSimScaffold/Contracts/APIContracts.swift`
  - Codable request/response models aligned to server endpoints
- `PitchSimScaffold/Networking/PitchSimAPIClient.swift`
  - URLSession client for user/session/analyze/simulate/export calls
- `PitchSimScaffold/ViewModels/SessionFlowViewModel.swift`
  - ObservableObject flow for camera prep, recording, upload, and analysis polling
- `PitchSimScaffold/UI/ContentView.swift`
  - SwiftUI camera preview + record/analyze controls + metric confidence panels
- `PitchSimScaffold/Capture/VideoCaptureService.swift`
  - AVFoundation recording service
- `PitchSimScaffold/Capture/CameraPreviewView.swift`
  - SwiftUI preview wrapper for `AVCaptureVideoPreviewLayer`
- `PitchSimScaffold/Pose/VisionPoseEstimator.swift`
  - Vision 2D body pose extraction from live camera frames
- `PitchSimScaffold/Pose/PoseOverlayView.swift`
  - SwiftUI overlay for detected joints and segment lines
- `PitchSimScaffold/Pose/PoseRecording.swift`
  - Codable schema + writer for timestamped per-frame joint recordings
- `PitchSimScaffold/Artifacts/SessionArtifactManifest.swift`
  - Codable session artifact manifest + local writer
- `PitchSimScaffold/Pose/BallHeuristicTracker.swift`
  - Ball trajectory/release candidate with image-observation + wrist heuristic fusion
- `PitchSimScaffold/Pose/BallOverlayView.swift`
  - SwiftUI overlay for ball marker and release candidate hint
- `PitchSimScaffold/Pose/BallDetector.swift`
  - Detector protocol + composite detector chain
- `PitchSimScaffold/Pose/RoiBrightSpotBallDetector.swift`
  - ROI bright-spot detector backend around throwing wrist
- `PitchSimScaffold/Pose/CoreMLBallDetector.swift`
  - Vision/CoreML detector hook (uses bundled `BaseballDetector.mlmodelc` when present)
- `project.yml`
  - XcodeGen project spec for generating a runnable iOS app target
- `Package.swift`
  - SwiftPM package definition for xtool
- `xtool.yml`
  - xtool app metadata (bundle ID + plist override)
- `.sourcekit-lsp/config.json`
  - editor Swift SDK target for iOS (`arm64-apple-ios`)
- `PitchSimScaffold/Support/Info.xtool.plist`
  - xtool Info.plist override including `PitchSimAPIBaseURL`

## Backend Endpoints Mapped

- `POST /api/v1/users`
- `GET /api/v1/users/{user_id}`
- `POST /api/v1/sessions`
- `GET /api/v1/sessions/{session_id}`
- `POST /api/v1/sessions/{session_id}/analyze`
- `POST /api/v1/sessions/{session_id}/simulate`
- `GET /api/v1/sessions/{session_id}/export/csv`

## Notes

- Primary run path (xtool):

```bash
xtool setup
xtool devices
xtool dev
```

- `PitchSimAPIBaseURL` is read from `Info.xtool.plist`.
  - Default is `http://127.0.0.1:8000`.
  - For a physical iPhone, this must be changed to a host/IP reachable from the
    phone (for example `http://192.168.1.42:8000`).
- Bundle ID in `xtool.yml` must be unique for your Apple account/device context.
  - If needed, change `bundleID` before first install.
- Legacy XcodeGen path is still available:

- Generate Xcode project with XcodeGen:

```bash
xcodegen generate --spec project.yml
```

- Open `PitchSimScaffold.xcodeproj`, select a signing team, and run on device.
- Camera/microphone usage strings are provided in `PitchSimScaffold/Support/Info.plist`.
