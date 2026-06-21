"""FastAPI entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api.routes.health import health as health_payload
from .api.routes.health import router as health_router
from .api.routes.sessions import router as sessions_router
from .api.routes.users import router as users_router
from .schemas import HealthResponse
from .workers.analysis_queue import AnalysisQueue


@asynccontextmanager
async def lifespan(app: FastAPI):
    analysis_queue = AnalysisQueue()
    analysis_queue.start()
    app.state.analysis_queue = analysis_queue
    try:
        yield
    finally:
        analysis_queue.stop()


app = FastAPI(title="PitchSim API", version="0.2.0", lifespan=lifespan)


@app.get("/health", tags=["health"])
def health() -> HealthResponse:
    return health_payload()


app.include_router(users_router, prefix="/api/v1")
app.include_router(sessions_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")
