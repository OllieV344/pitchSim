# Server Pipeline Stages

This package contains the server-side analysis stage implementations.

Current status:

- `pose.py`: MediaPipe pose extraction when available, synthetic fallback otherwise
- `ball.py`: optional YOLO detection + g-h smoothing, with pose-driven heuristic fallback
- `trc.py`: converts extracted landmarks into TRC marker trajectories
- `opensim.py`: placeholder OpenSim outputs, or optional external command execution

These modules define the stage boundaries that will be replaced with real integrations:

1. MediaPipe / RTMPose inference
2. YOLO-based baseball detection with Kalman-style smoothing
3. Landmark-to-marker mapping and TRC serialization
4. OpenSim IK/ID/SO/CMC execution

Optional external runner:

- set `PITCHSIM_OPENSIM_CMD` to a shell command template
- available placeholders: `{session_id}`, `{trc_path}`, `{output_dir}`, `{fidelity_tier}`
