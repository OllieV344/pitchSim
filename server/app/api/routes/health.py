"""Health route."""

from __future__ import annotations

from fastapi import APIRouter

from ...schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="pitchsim-api", version="0.2.0")
