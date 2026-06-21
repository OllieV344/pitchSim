"""Pydantic API schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class SessionStatus(StrEnum):
    uploaded = "uploaded"
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Handedness(StrEnum):
    right = "R"
    left = "L"


class FidelityTier(StrEnum):
    quick = "quick"
    full = "full"
    research = "research"


class UserCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    height_cm: float = Field(gt=0, lt=260)
    handedness: Handedness
    weight_kg: float | None = Field(default=None, gt=0, lt=300)


class UserResponse(BaseModel):
    id: str
    name: str
    height_cm: float
    handedness: Handedness
    weight_kg: float | None
    created_at: datetime


class SessionArtifact(BaseModel):
    artifact_id: str
    filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime


class SessionResponse(BaseModel):
    id: str
    user_id: str
    status: SessionStatus
    fidelity_tier: FidelityTier | None
    created_at: datetime
    updated_at: datetime
    upload_metadata: dict[str, Any] | None = None
    uploaded_artifacts: list[SessionArtifact] | None = None


class SessionDetailResponse(SessionResponse):
    video_filename: str
    analysis_result: dict[str, Any] | None


class ArtifactUploadResponse(BaseModel):
    session_id: str
    uploaded_count: int
    uploaded_artifacts: list[SessionArtifact]


class AnalyzeRequest(BaseModel):
    fidelity_tier: FidelityTier = FidelityTier.quick


class AnalyzeResponse(BaseModel):
    session_id: str
    status: SessionStatus
    fidelity_tier: FidelityTier


class SimulateRequest(BaseModel):
    timing_offset_ms: float = 0.0
    speed_multiplier: float = Field(default=1.0, gt=0.1, lt=3.0)
    rom_delta_deg: float = Field(default=0.0, gt=-90, lt=90)


class SimulateResponse(BaseModel):
    session_id: str
    baseline_velocity_mph: float
    predicted_velocity_mph: float
    assumptions: dict[str, float]


class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


ExportFormat = Literal["csv"]
