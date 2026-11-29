"""Integration adapter connecting Stage 1/2 ML + WQI inference with Stage 3 Advisory."""

from __future__ import annotations

import math
from typing import Any

from stage3.schemas.input_contract import (
    AdvisoryEvaluateRequest,
    MLPredictionInput,
    ModelPredictionInput,
    ParameterMeasurementInput,
    PredictAndAdviseRequest,
    SampleMetadataInput,
    WQIInput,
)
from stage3.schemas.output_contract import AdvisoryEvaluateResponse
from stage3.services.advisory_agent import evaluate_water_sample

DATASET_FEATURE_ORDER: tuple[str, ...] = (
    "ph",
    "Hardness",
    "Solids",
    "Chloramines",
    "Sulfate",
    "Conductivity",
    "Organic_carbon",
    "Trihalomethanes",
    "Turbidity",
)

DEFAULT_DATASET_UNITS: dict[str, str] = {
    "ph": "pH",
    "Hardness": "mg/L",
    "Solids": "mg/L",
    "Chloramines": "mg/L",
    "Sulfate": "mg/L",
    "Conductivity": "µS/cm",
    "Organic_carbon": "mg/L",
    "Trihalomethanes": "ug/L",
    "Turbidity": "NTU",
}


def validate_raw_dataset_sample(parameters: dict[str, Any]) -> dict[str, float]:
    """Validate that all 9 dataset features are present and finite numeric values."""
    if not isinstance(parameters, dict):
        raise ValueError("Request 'parameters' must be a JSON object mapping feature names to numeric values.")

    missing = [feat for feat in DATASET_FEATURE_ORDER if feat not in parameters or parameters[feat] is None]
    if missing:
        raise ValueError(f"Missing required dataset feature(s): {', '.join(missing)}.")

    validated: dict[str, float] = {}
    for feat in DATASET_FEATURE_ORDER:
        raw_val = parameters[feat]
        if isinstance(raw_val, bool):
            raise ValueError(f"Invalid boolean value for feature '{feat}'; expected numeric float.")
        try:
            num_val = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Non-numeric value '{raw_val}' for feature '{feat}'.") from exc
        if math.isnan(num_val) or math.isinf(num_val):
            raise ValueError(f"Non-finite numeric value '{raw_val}' for feature '{feat}'.")
        if num_val < 0.0:
            raise ValueError(f"Negative physicochemical value {num_val} is invalid for feature '{feat}'.")
        if feat == "ph" and (num_val < 0.0 or num_val > 14.0):
            raise ValueError(f"Invalid pH value {num_val}; pH must be within physical range [0, 14].")
        validated[feat] = num_val

    return validated


def run_integrated_prediction_and_advisory(
    request: PredictAndAdviseRequest,
) -> AdvisoryEvaluateResponse:
    """Run existing Stage 1/2 ML + WQI inference and feed results into Stage 3 advisory."""
    clean_sample = validate_raw_dataset_sample(request.parameters)

    try:
        import pandas as pd
        from src.stage4_inference_wqi import FEATURE_COLS, _load_model, predict_sample
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to import existing inference module 'src.stage4_inference_wqi': {exc}") from exc

    try:
        ml_wqi_output = predict_sample(clean_sample, include_xgb=True)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Required ML model artifact not found: {exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Stage 1/2 ML inference failed: {exc}") from exc

    xgb_label: str | None = None
    if "xgb_potability_proba" in ml_wqi_output:
        try:
            xgb_model = _load_model("xgb_tuned.joblib")
            xgb_df = pd.DataFrame([clean_sample])[FEATURE_COLS]
            xgb_pred_val = int(xgb_model.predict(xgb_df)[0])
            xgb_label = "Potable" if xgb_pred_val == 1 else "Non-Potable"
        except FileNotFoundError as exc:
            raise RuntimeError(f"Required XGBoost model artifact not found: {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"XGBoost class prediction failed: {exc}") from exc

    provided_units = request.units or {}
    stage3_params: dict[str, ParameterMeasurementInput] = {}
    for feat in DATASET_FEATURE_ORDER:
        unit = provided_units.get(feat, DEFAULT_DATASET_UNITS[feat])
        stage3_params[feat] = ParameterMeasurementInput(
            value=clean_sample[feat],
            unit=unit,
            is_imputed=False,
        )

    wqi_input = WQIInput(
        score=ml_wqi_output.get("wqi_score"),
        category=ml_wqi_output.get("wqi_status"),
        scale="0-100 (higher is better)",
    )

    rf_input = ModelPredictionInput(
        label=ml_wqi_output.get("potability_label"),
        probability=ml_wqi_output.get("potability_proba"),
    )
    xgb_input: ModelPredictionInput | None = None
    if "xgb_potability_proba" in ml_wqi_output or xgb_label is not None:
        xgb_input = ModelPredictionInput(
            label=xgb_label,
            probability=ml_wqi_output.get("xgb_potability_proba"),
        )

    ml_input = MLPredictionInput(
        random_forest=rf_input,
        xgboost=xgb_input,
        final_prediction=ml_wqi_output.get("potability_label"),
        final_probability=ml_wqi_output.get("potability_proba"),
    )

    metadata = request.metadata.model_copy() if request.metadata else SampleMetadataInput()
    if metadata.source == "upstream_pipeline":
        metadata.source = "hydrosense_integrated_pipeline"

    advisory_request = AdvisoryEvaluateRequest(
        sample_id=request.sample_id,
        parameters=stage3_params,
        wqi=wqi_input,
        ml_prediction=ml_input,
        metadata=metadata,
        narrative_mode=request.narrative_mode,
    )

    return evaluate_water_sample(advisory_request)
