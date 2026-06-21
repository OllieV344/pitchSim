# App Scaffold

This directory contains early client scaffolding for PitchSim app work.

Current focus:

- iOS-first contract bindings to the backend API
- lightweight networking layer and session flow view model
- AVFoundation recording + preview scaffolding for upload/analyze loop
- Vision-based live pose overlay scaffold in camera preview
- local timestamped pose frame recording export (`*.pose.json`)
- client-side heuristic ball overlay + release-frame candidate
- wrist-ROI image observation fused into client ball tracking source
- detector abstraction ready for CoreML baseball model plug-in
- local session artifact manifest generation and upload metadata wiring
- secondary session artifact uploads (`/sessions/{id}/artifacts`) wired from iOS
- XcodeGen project spec for creating a runnable iOS app target

See `app/ios/README.md` for iOS details.
