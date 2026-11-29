"""Standalone FastAPI application for HydroSense Stage 3.

Other team members can run this standalone or mount `stage3.api.routes.router`
into a unified HydroSense FastAPI application.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from stage3.api.routes import pipeline_router, router as advisory_router
from stage3.config.settings import settings

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "HydroSense Stage 3: Independent, integration-ready AI Advisory, "
        "WHO/BIS Standards Validation, Reconciliation, Treatment Advisory, and SDG 6 Reporting API."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(advisory_router)
app.include_router(pipeline_router)


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    """Root info endpoint."""
    return {
        "module": "HydroSense Stage 3 - AI Advisory & Remediation Output",
        "docs_url": "/docs",
        "health_url": "/api/v1/advisory/health",
    }
