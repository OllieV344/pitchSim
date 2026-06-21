# PitchSim Server

Initial FastAPI backend for PitchSim.

## What is implemented now

- User profile endpoints
- Session upload and retrieval endpoints
- Queue-backed asynchronous analysis worker with fidelity tiers (`quick`, `full`, `research`)
- Simulation endpoint stub for high-level tweak parameters
- CSV export endpoint for session metrics
- SQLite persistence for users and sessions
- Staged placeholder pipeline outputs:
  - pose landmarks artifact (MediaPipe when installed, synthetic fallback otherwise)
  - ball trajectory artifact (YOLO + smoothing when installed, pose-driven heuristic fallback)
  - ball tracking quality metrics (confidence score, detection coverage, quality flags)
  - TRC artifact
  - OpenSim artifact generation with execution metadata/status (`ik.mot`, `id.sto`, `so.sto`)

## API Surface

- `POST /api/v1/users`
- `GET /api/v1/users/{user_id}`
- `GET /api/v1/health`
- `POST /api/v1/sessions`
- `GET /api/v1/sessions/{session_id}`
- `POST /api/v1/sessions/{session_id}/analyze`
- `POST /api/v1/sessions/{session_id}/simulate`
- `POST /api/v1/sessions/{session_id}/artifacts`
- `GET /api/v1/sessions/{session_id}/export/{fmt}`
- `GET /api/v1/sessions/{session_id}/artifacts/opensim/{artifact_key}`

`POST /api/v1/sessions` accepts optional multipart field `session_metadata`
containing a JSON object, which is persisted and returned via
`upload_metadata` in session responses.

`POST /api/v1/sessions/{session_id}/artifacts` accepts multipart files under
field name `artifacts`, stores them, and returns persisted artifact metadata.

Uploaded client artifacts are associated into analysis outputs under
`analysis_result.artifacts.client_uploaded`.

OpenSim artifacts can be downloaded via:
`GET /api/v1/sessions/{session_id}/artifacts/opensim/{artifact_key}` where
`artifact_key` is one of `ik_mot`, `id_sto`, `so_sto`, `log`, `metadata`.

If a valid uploaded `*.pose.json` artifact exists, server analysis can use it as
the primary pose source (`pipeline.pose_backend = client_pose_recording`).

When client pose recording is used, analysis metrics now include additional
kinematic proxies (e.g. hip-shoulder separation, trunk tilt, stride-length
normalization, elbow extension velocity proxy, release height normalization).

Per-metric confidence/coverage metadata is provided under `metrics_quality`,
and low-confidence metrics emit `low_metric_confidence` warnings.

Analysis payloads now also include `opensim_summary` with parsed row/column
counts, time range, and per-column min/max/mean stats for available OpenSim
timeseries artifacts.

## Local Run

```bash
pip install -e ./server
uvicorn server.app.main:app --reload
```

To enable real pose extraction with MediaPipe:

```bash
pip install -e "./server[vision]"
```

To enable YOLO-backed ball detection:

```bash
pip install -e "./server[ballcv]"
```

## Docker Run

```bash
docker compose up --build
```

## Tests

```bash
pytest server/tests
```

## Notes

- Default persistence is SQLite under `server/data/pitchsim.db`.
- Uploaded files and generated pipeline artifacts live under `server/data/`.
- OpenSim integration is still placeholder output generation; real toolchain wiring is next.
- You can configure an external OpenSim command with `PITCHSIM_OPENSIM_CMD`.
  - Template variables: `{session_id}`, `{trc_path}`, `{output_dir}`, `{fidelity_tier}`,
    `{ik_mot_path}`, `{id_sto_path}`, `{so_sto_path}`, `{log_path}`
  - If external command succeeds but misses required outputs, server records fallback
    placeholder generation and emits warning `opensim_external_missing_artifacts`.
- You can configure ball tracking mode with `PITCHSIM_BALL_TRACK_BACKEND` (`auto`, `yolo`, `heuristic`).
- Analysis payload includes warning codes when tracking quality is low.
  - `low_ball_tracking_confidence`
  - `sparse_ball_tracking_coverage`
