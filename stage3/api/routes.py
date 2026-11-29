"""FastAPI routes for HydroSense Stage 3 (AI Advisory & Remediation Output)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, status

logger = logging.getLogger(__name__)
HTTP_422_STATUS = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)

from stage3.config.settings import settings
from stage3.schemas.input_contract import (
    AdvisoryEvaluateRequest,
    PredictAndAdviseRequest,
)
from stage3.schemas.output_contract import AdvisoryEvaluateResponse
from stage3.services.advisory_agent import evaluate_water_sample
from stage3.services.pipeline_adapter import run_integrated_prediction_and_advisory
from stage3.services.standards_service import load_standards_catalog

router = APIRouter(prefix="/api/v1/advisory", tags=["Stage 3 - AI Advisory & Remediation"])
pipeline_router = APIRouter(prefix="/api/v1", tags=["Unified HydroSense Pipeline"])


@router.get("/health", summary="Verify Stage 3 service availability")
def advisory_health() -> dict[str, object]:
    """Health check endpoint for Stage 3."""
    catalog = load_standards_catalog()
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "standards_loaded": len(catalog.get("parameters", {})),
        "advisory_mode": "deterministic",
    }


@router.get("/standards", summary="Return verified WHO and BIS IS 10500:2012 standards")
def advisory_standards() -> dict[str, object]:
    """Return the verified standards catalog and reference metadata."""
    try:
        return load_standards_catalog()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load standards catalog: {exc}",
        ) from exc


@router.post(
    "/evaluate",
    response_model=AdvisoryEvaluateResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate a water sample and generate Stage 3 advisory output",
)
def advisory_evaluate(request: AdvisoryEvaluateRequest) -> AdvisoryEvaluateResponse:
    """Evaluate physicochemical parameters, WQI, and ML predictions for a water sample."""
    try:
        return evaluate_water_sample(request)
    except ValueError as exc:
        raise HTTPException(
            status_code=HTTP_422_STATUS,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Stage 3 evaluation error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Stage 3 evaluation error: {exc}",
        ) from exc


@pipeline_router.post(
    "/predict-and-advise",
    response_model=AdvisoryEvaluateResponse,
    status_code=status.HTTP_200_OK,
    summary="Run full HydroSense ML/WQI prediction and Stage 3 AI Advisory",
)
def predict_and_advise(request: PredictAndAdviseRequest) -> AdvisoryEvaluateResponse:
    """Accept raw 9-feature water parameters, run Stage 1/2 ML + WQI, and execute Stage 3 advisory."""
    try:
        return run_integrated_prediction_and_advisory(request)
    except ValueError as exc:
        raise HTTPException(
            status_code=HTTP_422_STATUS,
            detail=str(exc),
        ) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Integrated pipeline error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Integrated pipeline error: {exc}",
        ) from exc
