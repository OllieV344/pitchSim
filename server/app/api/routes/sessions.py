"""Session and analysis routes."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse

from ...schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ArtifactUploadResponse,
    ExportFormat,
    SessionArtifact,
    SessionDetailResponse,
    SessionResponse,
    SessionStatus,
    SimulateRequest,
    SimulateResponse,
)
from ...store import store

router = APIRouter(prefix="/sessions", tags=["sessions"])

_OPENSIM_ARTIFACT_KEYS = {"ik_mot", "id_sto", "so_sto", "log", "metadata"}


def _session_artifacts_payload(session) -> list[SessionArtifact]:
    return [SessionArtifact(**artifact) for artifact in session.uploaded_artifacts]


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    user_id: str = Form(...),
    video: UploadFile = File(...),  # noqa: B008
    session_metadata: str | None = Form(default=None),
) -> SessionResponse:
    video_bytes = await video.read()
    if len(video_bytes) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="video file is empty")

    metadata_payload = None
    if session_metadata:
        try:
            parsed = json.loads(session_metadata)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="invalid session_metadata JSON",
            ) from None
        if not isinstance(parsed, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="session_metadata must be a JSON object",
            )
        metadata_payload = parsed

    try:
        session = store.create_session(
            user_id=user_id,
            video_filename=video.filename,
            video_bytes=video_bytes,
            upload_metadata=metadata_payload,
        )
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found") from None

    return SessionResponse(
        id=session.id,
        user_id=session.user_id,
        status=session.status,
        fidelity_tier=session.fidelity_tier,
        created_at=session.created_at,
        updated_at=session.updated_at,
        upload_metadata=session.upload_metadata,
        uploaded_artifacts=_session_artifacts_payload(session),
    )


@router.get("/{session_id}", response_model=SessionDetailResponse)
def get_session(session_id: str) -> SessionDetailResponse:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")

    return SessionDetailResponse(
        id=session.id,
        user_id=session.user_id,
        status=session.status,
        fidelity_tier=session.fidelity_tier,
        created_at=session.created_at,
        updated_at=session.updated_at,
        video_filename=session.video_filename,
        analysis_result=session.analysis_result,
        upload_metadata=session.upload_metadata,
        uploaded_artifacts=_session_artifacts_payload(session),
    )


@router.post("/{session_id}/artifacts", response_model=ArtifactUploadResponse)
async def upload_session_artifacts(session_id: str, artifacts: list[UploadFile] = File(...)) -> ArtifactUploadResponse:  # noqa: B008
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")

    uploaded: list[SessionArtifact] = []
    for artifact in artifacts:
        content = await artifact.read()
        if not content:
            continue
        filename = artifact.filename or "artifact.bin"
        content_type = artifact.content_type or "application/octet-stream"
        record = store.add_session_artifact(
            session_id=session_id,
            artifact_filename=filename,
            artifact_bytes=content,
            content_type=content_type,
        )
        uploaded.append(SessionArtifact(**record))

    return ArtifactUploadResponse(
        session_id=session_id,
        uploaded_count=len(uploaded),
        uploaded_artifacts=uploaded,
    )


@router.post("/{session_id}/analyze", response_model=AnalyzeResponse)
def analyze_session(
    session_id: str,
    payload: AnalyzeRequest,
    request: Request,
) -> AnalyzeResponse:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")

    store.update_session_status(session_id, SessionStatus.queued, fidelity_tier=payload.fidelity_tier)
    request.app.state.analysis_queue.submit(session_id, payload.fidelity_tier)

    current = store.get_session(session_id)
    assert current is not None
    return AnalyzeResponse(
        session_id=session_id,
        status=current.status,
        fidelity_tier=payload.fidelity_tier,
    )


@router.post("/{session_id}/simulate", response_model=SimulateResponse)
def simulate_session(session_id: str, payload: SimulateRequest) -> SimulateResponse:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")
    if session.analysis_result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="analysis has not completed yet",
        )

    baseline = float(session.analysis_result["metrics"]["velocity_estimate_mph"])
    timing_effect = -0.005 * abs(payload.timing_offset_ms)
    speed_effect = (payload.speed_multiplier - 1.0) * 6.0
    rom_effect = 0.02 * payload.rom_delta_deg
    predicted = max(0.0, baseline + timing_effect + speed_effect + rom_effect)

    return SimulateResponse(
        session_id=session_id,
        baseline_velocity_mph=round(baseline, 2),
        predicted_velocity_mph=round(predicted, 2),
        assumptions={
            "timing_effect": round(timing_effect, 3),
            "speed_effect": round(speed_effect, 3),
            "rom_effect": round(rom_effect, 3),
        },
    )


def _csv_from_metrics(metrics: dict[str, Any]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["metric", "value"])
    for key, value in metrics.items():
        writer.writerow([key, value])
    return output.getvalue()


@router.get("/{session_id}/export/{fmt}")
def export_session(session_id: str, fmt: ExportFormat) -> StreamingResponse:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")
    if session.analysis_result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="analysis has not completed yet",
        )

    if fmt != "csv":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="unsupported export format")

    csv_data = _csv_from_metrics(session.analysis_result.get("metrics", {}))
    filename = f"session_{session_id}_metrics.csv"
    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _opensim_media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".mot" or suffix == ".sto":
        return "text/plain"
    if suffix == ".json":
        return "application/json"
    if suffix == ".log":
        return "text/plain"
    return "application/octet-stream"


@router.get("/{session_id}/artifacts/opensim/{artifact_key}")
def download_opensim_artifact(session_id: str, artifact_key: str) -> FileResponse:
    if artifact_key not in _OPENSIM_ARTIFACT_KEYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="unsupported opensim artifact key")

    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="session not found")
    if session.analysis_result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="analysis has not completed yet",
        )

    artifacts = session.analysis_result.get("artifacts", {})
    opensim = artifacts.get("opensim", {}) if isinstance(artifacts, dict) else {}
    artifact_path = opensim.get(artifact_key) if isinstance(opensim, dict) else None

    if not artifact_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="requested opensim artifact not available")

    path = Path(str(artifact_path))
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="requested opensim artifact missing on disk")

    return FileResponse(path, media_type=_opensim_media_type(path), filename=path.name)
