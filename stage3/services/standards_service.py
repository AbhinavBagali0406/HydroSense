"""Deterministic Standards Validation Engine (Core Module A).

Loads verified BIS IS 10500:2012 and WHO Guidelines for Drinking-water Quality
(4th ed. incorporating 1st, 2nd and 3rd addenda) from standards_data.json and
evaluates individual water quality parameters without hardcoded thresholds.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from stage3.config.settings import STANDARDS_DATA_PATH
from stage3.schemas.output_contract import (
    ParameterValidationResult,
    StandardComparisonDetail,
    StandardsSummaryBlock,
    StandardsValidationOutput,
)

CORE_EXPECTED_PARAMETERS: tuple[str, ...] = (
    "pH",
    "Hardness",
    "Solids",
    "Chloramines",
    "Sulfates",
    "Electrical Conductivity",
    "Organic Carbon",
    "Trihalomethanes",
    "Turbidity",
)


@lru_cache(maxsize=1)
def load_standards_catalog(path: Path = STANDARDS_DATA_PATH) -> dict[str, Any]:
    """Load and cache the verified WHO & BIS standards JSON catalog."""
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _build_alias_map(catalog: dict[str, Any]) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    for canonical_name, spec in catalog.get("parameters", {}).items():
        alias_map[canonical_name.strip().lower()] = canonical_name
        for alias in spec.get("aliases", []):
            alias_map[str(alias).strip().lower()] = canonical_name
    return alias_map


def resolve_parameter_name(raw_name: str, catalog: dict[str, Any] | None = None) -> str | None:
    """Resolve a raw parameter name or alias to its canonical parameter name."""
    cat = catalog or load_standards_catalog()
    alias_map = _build_alias_map(cat)
    normalized = raw_name.strip().lower()
    return alias_map.get(normalized)


def is_unit_compatible(provided_unit: str | None, spec: dict[str, Any]) -> bool:
    """Check whether a provided unit matches the canonical unit or exact syntactic aliases.

    Incompatible units (e.g., mg/L for Turbidity or µg/L when standard is mg/L)
    are NOT silently converted; they return False.
    """
    if not provided_unit or not str(provided_unit).strip():
        return False
    norm = str(provided_unit).strip().lower()
    canonical = str(spec.get("canonical_unit", "")).strip().lower()
    if norm == canonical:
        return True
    aliases = [str(a).strip().lower() for a in spec.get("compatible_unit_aliases", [])]
    return norm in aliases


def _format_limit_text(
    min_val: float | None,
    max_val: float | None,
    unit: str,
    perm_min: float | None = None,
    perm_max: float | None = None,
) -> str | None:
    parts: list[str] = []
    if min_val is not None and max_val is not None:
        parts.append(f"Acceptable: {min_val}-{max_val} {unit}")
    elif max_val is not None:
        parts.append(f"Acceptable: <= {max_val} {unit}")
    elif min_val is not None:
        parts.append(f"Acceptable: >= {min_val} {unit}")

    if perm_min is not None and perm_max is not None:
        parts.append(f"Permissible: {perm_min}-{perm_max} {unit}")
    elif perm_max is not None:
        parts.append(f"Permissible: <= {perm_max} {unit}")
    elif perm_min is not None:
        parts.append(f"Permissible: >= {perm_min} {unit}")

    return "; ".join(parts) if parts else None


def _outside_bounds(value: float, min_bound: float | None, max_bound: float | None) -> bool:
    if min_bound is not None and value < min_bound:
        return True
    if max_bound is not None and value > max_bound:
        return True
    return False


def evaluate_bis(
    value: float | None,
    input_status: str,
    spec: dict[str, Any],
) -> StandardComparisonDetail:
    """Evaluate a parameter deterministically against BIS IS 10500:2012."""
    bis_spec = spec["bis"]
    unit = spec["canonical_unit"]

    if not bis_spec.get("has_verified_limit", False):
        return StandardComparisonDetail(
            status="NO_VERIFIED_REFERENCE_AVAILABLE",
            applicable_limit_text=None,
            reference_type=bis_spec.get("limit_type"),
            relaxation_permitted=bis_spec.get("relaxation_permitted"),
            source_organization=bis_spec.get("source_organization"),
            standard_edition=bis_spec.get("standard_edition"),
            table_reference=bis_spec.get("table_reference"),
            official_source_url=bis_spec.get("official_source_url"),
            remarks=bis_spec.get("remarks"),
            verification_date=bis_spec.get("verification_date"),
        )

    limit_text = _format_limit_text(
        bis_spec.get("acceptable_min"),
        bis_spec.get("acceptable_max"),
        unit,
        bis_spec.get("permissible_min"),
        bis_spec.get("permissible_max"),
    )

    if input_status != "VALID" or value is None:
        return StandardComparisonDetail(
            status="NOT_ASSESSABLE",
            applicable_limit_text=limit_text,
            reference_type=bis_spec.get("limit_type"),
            relaxation_permitted=bis_spec.get("relaxation_permitted"),
            source_organization=bis_spec.get("source_organization"),
            standard_edition=bis_spec.get("standard_edition"),
            table_reference=bis_spec.get("table_reference"),
            official_source_url=bis_spec.get("official_source_url"),
            remarks=bis_spec.get("remarks"),
            verification_date=bis_spec.get("verification_date"),
        )

    acc_violated = _outside_bounds(
        value, bis_spec.get("acceptable_min"), bis_spec.get("acceptable_max")
    )
    if not acc_violated:
        status = "WITHIN_ACCEPTABLE_LIMIT"
    elif not bis_spec.get("relaxation_permitted", False):
        status = "EXCEEDS_LIMIT_NO_RELAXATION"
    else:
        perm_violated = _outside_bounds(
            value, bis_spec.get("permissible_min"), bis_spec.get("permissible_max")
        )
        status = "ABOVE_PERMISSIBLE_LIMIT" if perm_violated else "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"

    return StandardComparisonDetail(
        status=status,
        applicable_limit_text=limit_text,
        reference_type=bis_spec.get("limit_type"),
        relaxation_permitted=bis_spec.get("relaxation_permitted"),
        source_organization=bis_spec.get("source_organization"),
        standard_edition=bis_spec.get("standard_edition"),
        table_reference=bis_spec.get("table_reference"),
        official_source_url=bis_spec.get("official_source_url"),
        remarks=bis_spec.get("remarks"),
        verification_date=bis_spec.get("verification_date"),
    )


def evaluate_who(
    value: float | None,
    input_status: str,
    spec: dict[str, Any],
) -> StandardComparisonDetail:
    """Evaluate a parameter deterministically against WHO GDWQ (4th ed. + addenda)."""
    who_spec = spec["who"]
    unit = spec["canonical_unit"]
    ref_type = who_spec.get("reference_type")

    if not who_spec.get("has_guideline", False):
        status = "NOT_ASSESSABLE" if ref_type == "speciated_sum_of_ratios" else "NO_HEALTH_BASED_GUIDELINE"
        return StandardComparisonDetail(
            status=status,
            applicable_limit_text=None,
            reference_type=ref_type,
            relaxation_permitted=None,
            source_organization=who_spec.get("source_organization"),
            standard_edition=who_spec.get("standard_edition"),
            table_reference=who_spec.get("table_reference"),
            official_source_url=who_spec.get("official_source_url"),
            remarks=who_spec.get("remarks"),
            verification_date=who_spec.get("verification_date"),
        )

    limit_text = _format_limit_text(
        who_spec.get("guideline_min"),
        who_spec.get("guideline_max"),
        unit,
    )

    if input_status != "VALID" or value is None:
        return StandardComparisonDetail(
            status="NOT_ASSESSABLE",
            applicable_limit_text=limit_text,
            reference_type=ref_type,
            relaxation_permitted=None,
            source_organization=who_spec.get("source_organization"),
            standard_edition=who_spec.get("standard_edition"),
            table_reference=who_spec.get("table_reference"),
            official_source_url=who_spec.get("official_source_url"),
            remarks=who_spec.get("remarks"),
            verification_date=who_spec.get("verification_date"),
        )

    exceeded = _outside_bounds(
        value, who_spec.get("guideline_min"), who_spec.get("guideline_max")
    )
    status = "ABOVE_GUIDELINE" if exceeded else "WITHIN_GUIDELINE"

    return StandardComparisonDetail(
        status=status,
        applicable_limit_text=limit_text,
        reference_type=ref_type,
        relaxation_permitted=None,
        source_organization=who_spec.get("source_organization"),
        standard_edition=who_spec.get("standard_edition"),
        table_reference=who_spec.get("table_reference"),
        official_source_url=who_spec.get("official_source_url"),
        remarks=who_spec.get("remarks"),
        verification_date=who_spec.get("verification_date"),
    )


def validate_parameters_against_standards(
    normalized_records: list[dict[str, Any]],
    unrecognized_parameters: list[str],
) -> StandardsValidationOutput:
    """Run BIS and WHO deterministic validation across all normalized parameter records."""
    catalog = load_standards_catalog()
    refs = catalog["metadata"]["references"]
    param_specs = catalog["parameters"]

    results: list[ParameterValidationResult] = []
    present_canonical: set[str] = set()

    for rec in normalized_records:
        canonical = rec["parameter"]
        present_canonical.add(canonical)
        spec = param_specs[canonical]
        bis_res = evaluate_bis(rec["observed_value"], rec["input_status"], spec)
        who_res = evaluate_who(rec["observed_value"], rec["input_status"], spec)

        results.append(
            ParameterValidationResult(
                parameter=canonical,
                input_key=rec["input_key"],
                observed_value=rec["observed_value"],
                unit=rec["unit"],
                canonical_unit=spec["canonical_unit"],
                original_value=rec.get("original_value"),
                original_unit=rec.get("original_unit"),
                conversion_applied=rec.get("conversion_applied"),
                is_imputed=rec["is_imputed"],
                imputation_method=rec["imputation_method"],
                input_status=rec["input_status"],
                validation_message=rec["validation_message"],
                bis=bis_res,
                who=who_res,
            )
        )

    missing_expected = [p for p in CORE_EXPECTED_PARAMETERS if p not in present_canonical]
    for missing_param in missing_expected:
        spec = param_specs[missing_param]
        results.append(
            ParameterValidationResult(
                parameter=missing_param,
                input_key=None,
                observed_value=None,
                unit=None,
                canonical_unit=spec["canonical_unit"],
                is_imputed=False,
                imputation_method=None,
                input_status="MISSING",
                validation_message=f"Expected parameter '{missing_param}' was not provided in input.",
                bis=evaluate_bis(None, "MISSING", spec),
                who=evaluate_who(None, "MISSING", spec),
            )
        )

    # Summarize BIS
    bis_violating = [
        r.parameter
        for r in results
        if r.bis.status in ("ABOVE_PERMISSIBLE_LIMIT", "EXCEEDS_LIMIT_NO_RELAXATION")
    ]
    bis_perm_only = [
        r.parameter
        for r in results
        if r.bis.status == "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"
    ]
    bis_compliant = [
        r.parameter for r in results if r.bis.status == "WITHIN_ACCEPTABLE_LIMIT"
    ]
    bis_no_ref = [
        r.parameter for r in results if r.bis.status == "NO_VERIFIED_REFERENCE_AVAILABLE"
    ]
    bis_not_assessable = [
        r.parameter for r in results if r.bis.status == "NOT_ASSESSABLE"
    ]
    bis_assessed_count = len(bis_compliant) + len(bis_perm_only) + len(bis_violating)

    if bis_violating:
        bis_overall = "NON_COMPLIANT"
    elif bis_assessed_count == 0 or missing_expected or any(
        r.input_status in ("INVALID_TYPE", "INVALID_UNIT", "IMPLAUSIBLE_VALUE")
        for r in results
    ):
        bis_overall = "INCOMPLETE_OR_UNASSESSABLE"
    elif bis_perm_only:
        bis_overall = "COMPLIANT_WITHIN_PERMISSIBLE_ONLY"
    else:
        bis_overall = "COMPLIANT_WITHIN_ACCEPTABLE"

    bis_summary = StandardsSummaryBlock(
        standard_name="BIS IS 10500:2012",
        edition=refs["bis"]["standard"],
        official_url=refs["bis"]["official_url"],
        assessed_count=bis_assessed_count,
        compliant_count=len(bis_compliant),
        within_permissible_only_count=len(bis_perm_only),
        violation_count=len(bis_violating),
        no_reference_or_guideline_count=len(bis_no_ref),
        not_assessable_count=len(bis_not_assessable),
        violating_parameters=bis_violating,
        overall_compliance=bis_overall,
    )

    # Summarize WHO
    who_violating = [r.parameter for r in results if r.who.status == "ABOVE_GUIDELINE"]
    who_compliant = [r.parameter for r in results if r.who.status == "WITHIN_GUIDELINE"]
    who_no_guideline = [
        r.parameter for r in results if r.who.status == "NO_HEALTH_BASED_GUIDELINE"
    ]
    who_not_assessable = [r.parameter for r in results if r.who.status == "NOT_ASSESSABLE"]
    who_assessed_count = len(who_compliant) + len(who_violating)

    if who_violating:
        who_overall = "NON_COMPLIANT"
    elif who_assessed_count == 0 or missing_expected or any(
        r.input_status in ("INVALID_TYPE", "INVALID_UNIT", "IMPLAUSIBLE_VALUE")
        for r in results
    ):
        who_overall = "INCOMPLETE_OR_UNASSESSABLE"
    else:
        who_overall = "COMPLIANT_WITHIN_ACCEPTABLE"

    who_summary = StandardsSummaryBlock(
        standard_name="WHO Guidelines for Drinking-water Quality",
        edition=refs["who"]["standard"],
        official_url=refs["who"]["official_url"],
        assessed_count=who_assessed_count,
        compliant_count=len(who_compliant),
        within_permissible_only_count=0,
        violation_count=len(who_violating),
        no_reference_or_guideline_count=len(who_no_guideline),
        not_assessable_count=len(who_not_assessable),
        violating_parameters=who_violating,
        overall_compliance=who_overall,
    )

    return StandardsValidationOutput(
        bis=bis_summary,
        who=who_summary,
        parameter_results=results,
        missing_expected_parameters=missing_expected,
        unrecognized_parameters=unrecognized_parameters,
    )
