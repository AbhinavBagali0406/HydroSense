"""Input contract schemas for HydroSense Stage 3.

Designed to be flexible enough to adapt to Stage 1 (preprocessing/imputation)
and Stage 2 (WQI + Random Forest + XGBoost) payloads without breaking if
upstream schemas evolve.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ParameterMeasurementInput(BaseModel):
    """Single physicochemical parameter observation."""

    value: Any = Field(..., description="Measured or imputed numeric value.")
    unit: str | None = Field(default=None, description="Measurement unit (e.g., 'pH', 'NTU', 'mg/L', 'µS/cm').")
    is_imputed: bool = Field(
        default=False,
        description="True if Stage 1 imputed this value rather than directly measuring it.",
    )
    imputation_method: str | None = Field(
        default=None,
        description="Optional Stage 1 imputation method name (e.g., 'median', 'knn').",
    )


class WQIInput(BaseModel):
    """Stage 2 Water Quality Index (WQI) output."""

    score: float | None = Field(default=None, description="Computed WQI score.")
    category: str | None = Field(
        default=None,
        description="Stage 2 WQI category (e.g., 'Excellent', 'Good', 'Poor', 'Very Poor', 'Unsuitable').",
    )
    scale: str | None = Field(default=None, description="Optional WQI scale description.")


class ModelPredictionInput(BaseModel):
    """Single ML classifier output from Stage 2."""

    label: str | int | bool | None = Field(
        default=None,
        description="Predicted class label ('potable'/'not_potable', 1/0, or True/False).",
    )
    probability: float | None = Field(
        default=None,
        description="Optional model probability for the positive/potable class (never invented by Stage 3).",
    )


class MLPredictionInput(BaseModel):
    """Ensemble ML prediction outputs from Stage 2."""

    random_forest: ModelPredictionInput | None = None
    xgboost: ModelPredictionInput | None = None
    final_prediction: str | int | bool | None = Field(
        default=None,
        description="Combined/ensemble prediction label from Stage 2.",
    )
    final_probability: float | None = Field(
        default=None,
        description="Optional ensemble probability from Stage 2.",
    )


class SampleMetadataInput(BaseModel):
    """Metadata from upstream Stage 1 / Stage 2 pipeline."""

    source: str = Field(default="upstream_pipeline", description="Originating pipeline or dataset identifier.")
    sampled_at: str | None = Field(default=None, description="ISO-8601 timestamp when water was sampled.")
    location: str | None = Field(default=None, description="Optional sampling location.")
    water_source_type: str | None = Field(
        default=None,
        description="Optional source type (e.g., 'groundwater', 'surface_water', 'municipal').",
    )
    microbiological_risk_reported: bool | None = Field(
        default=None,
        description="Explicit microbiological risk flag if upstream lab/field data confirmed pathogen/coliform risk.",
    )
    disinfection_required: bool | None = Field(
        default=None,
        description="Explicit upstream operational flag indicating disinfection assessment is requested.",
    )
    imputed_parameters: list[str] = Field(
        default_factory=list,
        description="Optional list of parameter names that were imputed by Stage 1.",
    )


class AdvisoryEvaluateRequest(BaseModel):
    """Top-level Stage 3 evaluation request contract."""

    sample_id: str = Field(..., min_length=1, description="Unique identifier for the water sample.")
    parameters: dict[str, ParameterMeasurementInput | float | int | str | None] = Field(
        default_factory=dict,
        description="Map of water quality parameter names (or aliases) to observations.",
    )
    wqi: WQIInput | None = Field(default=None, description="Optional Stage 2 WQI output.")
    ml_prediction: MLPredictionInput | None = Field(
        default=None,
        description="Optional Stage 2 Random Forest / XGBoost predictions.",
    )
    metadata: SampleMetadataInput = Field(
        default_factory=SampleMetadataInput,
        description="Optional upstream metadata.",
    )
    narrative_mode: Literal["auto", "deterministic"] = Field(
        default="auto",
        description="'auto' uses configured LLM with deterministic fallback; 'deterministic' skips external LLM.",
    )


class PredictAndAdviseRequest(BaseModel):
    """Unified pipeline request accepting raw 9-feature physicochemical readings."""

    sample_id: str = Field(..., min_length=1, description="Unique identifier for the water sample.")
    parameters: dict[str, Any] = Field(
        ...,
        description="Raw 9-feature physicochemical readings (ph, Hardness, Solids, Chloramines, Sulfate, Conductivity, Organic_carbon, Trihalomethanes, Turbidity).",
    )
    units: dict[str, str] | None = Field(
        default=None,
        description="Optional explicit measurement units per parameter (defaults to dataset canonical units, including ug/L for Trihalomethanes).",
    )
    metadata: SampleMetadataInput = Field(
        default_factory=SampleMetadataInput,
        description="Optional upstream metadata.",
    )
    narrative_mode: Literal["auto", "deterministic"] = Field(
        default="auto",
        description="'auto' uses configured LLM with deterministic fallback; 'deterministic' skips external LLM.",
    )
