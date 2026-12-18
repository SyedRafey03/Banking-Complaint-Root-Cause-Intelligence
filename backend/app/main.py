"""FastAPI application entrypoint for Banking Complaint Root-Cause Intelligence."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .auth import get_current_user
from .config import PROJECT_ROOT, settings
from .db import init_db
from .routers import actions, auth, clusters, complaints, pipeline


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Banking Complaint Root-Cause Intelligence API",
    version="1.0.0",
    description="Enterprise ML clustering, multi-agent root-cause investigation, and corrective action governance platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(pipeline.router, dependencies=[Depends(get_current_user)])
app.include_router(complaints.router, dependencies=[Depends(get_current_user)])
app.include_router(clusters.router, dependencies=[Depends(get_current_user)])
app.include_router(actions.router, dependencies=[Depends(get_current_user)])


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "banking-complaint-intelligence"}


@app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def api_not_found(full_path: str) -> None:
    raise HTTPException(status_code=404, detail=f"API endpoint '/api/{full_path}' not found")


# Serve built frontend in production when frontend/dist exists
frontend_dist = Path(PROJECT_ROOT) / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
