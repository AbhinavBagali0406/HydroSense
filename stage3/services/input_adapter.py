"""Flexible input adapter for Stage 1 and Stage 2 payloads.

Handles parameter aliases, missing/null values, invalid numerical types,
invalid or missing units, physically implausible values, imputed vs directly
measured observations, and Stage 2 ML label normalization.
"""

from __future__ import annotations

import math
from typing import Any

from stage3.schemas.input_contract import (
    AdvisoryEvaluateRequest,
    MLPredictionInput,
    ParameterMeasurementInput,
)
from stage3.services.standards_service import (
    is_unit_compatible,
    load_standards_catalog,
    resolve_parameter_name,
)


def normalize_ml_label(raw_label: str | int | bool | None) -> str | None:
    """Normalize diverse Stage 2 ML prediction labels into 'potable' | 'not_potable' | None."""
    if raw_label is None:
        return None
    if isinstance(raw_label, bool):
        return "potable" if raw_label else "not_potable"
    if isinstance(raw_label, int) and not isinstance(raw_label, bool):
        if raw_label == 1:
            return "potable"
        if raw_label == 0:
            return "not_potable"
    text = str(raw_label).strip().lower().replace("-", "_").replace(" ", "_")
    if text in ("1", "true", "potable", "safe", "drinkable"):
        return "potable"
    if text in ("0", "false", "not_potable", "non_potable", "unsafe", "unfit"):
        return "not_potable"
    return text


def extract_ml_summary(ml: MLPredictionInput | None) -> tuple[str | None, dict[str, Any]]:
    """Extract normalized final ML prediction and model details without inventing probabilities."""
    if ml is None:
        return None, {}

    details: dict[str, Any] = {}
    if ml.random_forest is not None:
        details["random_forest"] = {
            "label": normalize_ml_label(ml.random_forest.label),
            "raw_label": ml.random_forest.label,
            "probability": ml.random_forest.probability,
        }
    if ml.xgboost is not None:
        details["xgboost"] = {
            "label": normalize_ml_label(ml.xgboost.label),
            "raw_label": ml.xgboost.label,
            "probability": ml.xgboost.probability,
        }

    final_norm = normalize_ml_label(ml.final_prediction)
    if ml.final_probability is not None:
        details["final_probability"] = ml.final_probability

    return final_norm, details


def adapt_parameters(
    request: AdvisoryEvaluateRequest,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Normalize and validate incoming parameter observations.

    Returns:
        (normalized_records, unrecognized_parameters, adapter_warnings)
    """
    catalog = load_standards_catalog()
    param_specs = catalog["parameters"]
    imputed_meta_set = {
        p.strip().lower() for p in request.metadata.imputed_parameters
    }

    normalized: list[dict[str, Any]] = []
    unrecognized: list[str] = []
    warnings: list[str] = []
    seen_canonical: set[str] = set()

    for raw_key, raw_entry in request.parameters.items():
        canonical = resolve_parameter_name(raw_key, catalog)
        if canonical is None:
            unrecognized.append(raw_key)
            warnings.append(
                f"Unrecognized parameter '{raw_key}' was ignored by standards validation."
            )
            continue

        if canonical in seen_canonical:
            warnings.append(
                f"Duplicate parameter alias '{raw_key}' for '{canonical}' was skipped."
            )
            continue
        seen_canonical.add(canonical)

        spec = param_specs[canonical]

        if isinstance(raw_entry, ParameterMeasurementInput):
            raw_val = raw_entry.value
            unit = raw_entry.unit
            is_imputed = raw_entry.is_imputed or (
                raw_key.strip().lower() in imputed_meta_set
                or canonical.lower() in imputed_meta_set
            )
            imputation_method = raw_entry.imputation_method
        else:
            raw_val = raw_entry
            unit = None
            is_imputed = (
                raw_key.strip().lower() in imputed_meta_set
                or canonical.lower() in imputed_meta_set
            )
            imputation_method = None

        if is_imputed:
            warnings.append(
                f"Parameter '{canonical}' is marked as imputed by Stage 1 "
                "(not an independently measured laboratory observation)."
            )

        # Missing / null value
        if raw_val is None or (isinstance(raw_val, str) and raw_val.strip() == ""):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": None,
                    "unit": unit,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "MISSING",
                    "validation_message": f"Value for '{canonical}' is null/missing.",
                }
            )
            continue

        # Invalid type check (reject booleans explicitly since bool is subclass of int)
        if isinstance(raw_val, bool):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": None,
                    "unit": unit,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "INVALID_TYPE",
                    "validation_message": f"Invalid boolean value '{raw_val}' for '{canonical}'.",
                }
            )
            continue

        try:
            numeric_val = float(raw_val)
        except (TypeError, ValueError):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": None,
                    "unit": unit,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "INVALID_TYPE",
                    "validation_message": f"Non-numeric value '{raw_val}' supplied for '{canonical}'.",
                }
            )
            continue

        if math.isnan(numeric_val) or math.isinf(numeric_val):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": None,
                    "unit": unit,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "INVALID_TYPE",
                    "validation_message": f"Non-finite numeric value '{raw_val}' supplied for '{canonical}'.",
                }
            )
            continue

        # Explicit Trihalomethanes ug/L -> mg/L conversion (only when unit is explicitly ug/L)
        original_value: float | None = None
        original_unit: str | None = None
        conversion_applied: str | None = None
        validation_msg: str | None = None

        if canonical == "Trihalomethanes" and unit is not None:
            norm_unit = str(unit).strip().lower()
            if norm_unit in ("µg/l", "ug/l", "µg/litre", "ug/litre", "mcg/l", "ppb"):
                original_value = numeric_val
                original_unit = str(unit).strip()
                numeric_val = numeric_val / 1000.0
                unit = "mg/L"
                conversion_applied = (
                    f"Explicit conversion applied: {original_value} {original_unit} / 1000 = {numeric_val} mg/L"
                )
                validation_msg = conversion_applied

        # Physical plausibility check
        bounds = spec.get("plausibility_bounds", {})
        min_b = bounds.get("min")
        max_b = bounds.get("max")
        if (min_b is not None and numeric_val < min_b) or (
            max_b is not None and numeric_val > max_b
        ):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": numeric_val,
                    "unit": unit,
                    "original_value": original_value,
                    "original_unit": original_unit,
                    "conversion_applied": conversion_applied,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "IMPLAUSIBLE_VALUE",
                    "validation_message": (
                        f"Value {numeric_val} for '{canonical}' is outside physically "
                        f"plausible bounds [{min_b}, {max_b}]."
                    ),
                }
            )
            warnings.append(
                f"Physically implausible value {numeric_val} for '{canonical}' excluded from compliance pass."
            )
            continue

        # Unit validation (do NOT silently convert incompatible units)
        if not is_unit_compatible(unit, spec):
            normalized.append(
                {
                    "parameter": canonical,
                    "input_key": raw_key,
                    "observed_value": numeric_val,
                    "unit": unit,
                    "original_value": original_value,
                    "original_unit": original_unit,
                    "conversion_applied": conversion_applied,
                    "is_imputed": is_imputed,
                    "imputation_method": imputation_method,
                    "input_status": "INVALID_UNIT",
                    "validation_message": (
                        f"Unit '{unit}' is missing or incompatible with canonical unit "
                        f"'{spec['canonical_unit']}' for '{canonical}'. No silent conversion performed."
                    ),
                }
            )
            warnings.append(
                f"Unit mismatch/missing unit for '{canonical}': received '{unit}', expected '{spec['canonical_unit']}'."
            )
            continue

        normalized.append(
            {
                "parameter": canonical,
                "input_key": raw_key,
                "observed_value": numeric_val,
                "unit": spec["canonical_unit"],
                "original_value": original_value,
                "original_unit": original_unit,
                "conversion_applied": conversion_applied,
                "is_imputed": is_imputed,
                "imputation_method": imputation_method,
                "input_status": "VALID",
                "validation_message": validation_msg,
            }
        )

    return normalized, unrecognized, warnings
