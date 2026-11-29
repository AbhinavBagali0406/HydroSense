"""AI Advisory Agent Orchestrator (Core Module C).

Combines deterministic Standards Validation, Contamination Driver Identification,
ML/WQI Reconciliation, Treatment Advisory, SDG 6 Reporting, and optional LLM
narrative generation into a unified, validated Stage 3 response.
"""

from __future__ import annotations

from datetime import datetime, timezone

from stage3.schemas.input_contract import AdvisoryEvaluateRequest
from stage3.schemas.output_contract import (
    AdvisoryEvaluateResponse,
    AssessmentOverview,
    MLAssessmentOutput,
    WQIAssessmentOutput,
)
from stage3.services.contamination_service import identify_contamination_drivers
from stage3.services.input_adapter import adapt_parameters, extract_ml_summary
from stage3.services.reconciliation_service import reconcile_evidence
from stage3.services.sdg6_service import generate_sdg6_report
from stage3.services.standards_service import validate_parameters_against_standards
from stage3.services.treatment_service import generate_treatment_advisories


def _build_deterministic_narrative(context: dict[str, object]) -> dict[str, str]:
    """Generate a structured, deterministic natural language narrative."""
    sample_id = context["sample_id"]
    status = context["assessment_status"]
    bis_viols = context["bis_violating_parameters"]
    who_viols = context["who_violating_parameters"]
    perm_only = context["bis_permissible_only_parameters"]
    missing = context["missing_parameters"]
    drivers = context["driver_summaries"]
    treatments = context["treatment_categories"]
    reconciliation_note = context["reconciliation_explanation"]

    if bis_viols:
        current_assessment = (
            f"Sample '{sample_id}' is assessed as {status}. Deterministic validation detected BIS IS 10500:2012 "
            f"violations for: {', '.join(bis_viols)}."
        )
    elif perm_only:
        current_assessment = (
            f"Sample '{sample_id}' is assessed as {status}. Parameters are within BIS permissible limits "
            f"(only applicable in the absence of an alternative source), with {', '.join(perm_only)} exceeding "
            "acceptable limits."
        )
    elif status == "INDETERMINATE_INCOMPLETE":
        current_assessment = (
            f"Sample '{sample_id}' is assessed as {status} because required parameters or valid units are missing."
        )
    else:
        current_assessment = (
            f"Sample '{sample_id}' passed deterministic physicochemical screening ({status}) for the available "
            "assessed parameters, subject to mandatory microbiological verification."
        )

    problematic = (
        "; ".join(drivers)
        if drivers
        else "No parameter violations were identified among the assessed physicochemical parameters."
    )
    standards_exceeded = (
        f"BIS IS 10500:2012 violations: {', '.join(bis_viols) if bis_viols else 'None'}. "
        f"WHO GDWQ exceedances: {', '.join(who_viols) if who_viols else 'None'}."
    )
    treatment_text = (
        f"Recommended treatment/investigation categories: {', '.join(treatments)}."
        if treatments
        else "No immediate physicochemical treatment category is triggered from the available readings."
    )
    additional_tests_text = f"Additional tests required: {'; '.join(context['additional_tests'])}."
    post_verification = (
        "After any treatment, re-test all violated parameters against BIS IS 10500:2012, verify turbidity <= 1 NTU "
        "and pH 6.5-8.5, and perform microbiological verification (E. coli / total coliforms)."
    )
    if missing:
        post_verification += f" Missing parameters to measure: {', '.join(missing)}."

    return {
        "current_assessment": current_assessment,
        "problematic_parameters": problematic,
        "standards_exceeded": standards_exceeded,
        "reconciliation_summary": str(reconciliation_note),
        "recommended_treatment": treatment_text,
        "additional_tests_required": additional_tests_text,
        "post_treatment_verification": post_verification,
    }


def evaluate_water_sample(
    request: AdvisoryEvaluateRequest,
) -> AdvisoryEvaluateResponse:
    """Execute the complete Stage 3 advisory pipeline for a water sample."""
    # 1. Adapt and validate incoming Stage 1 / Stage 2 parameters
    normalized_records, unrecognized_params, warnings = adapt_parameters(request)
    ml_final_pred, ml_details = extract_ml_summary(request.ml_prediction)

    # 2. Deterministic Standards Validation Engine (BIS IS 10500:2012 & WHO GDWQ)
    validation = validate_parameters_against_standards(normalized_records, unrecognized_params)

    # 3. Contamination Driver Identification
    drivers = identify_contamination_drivers(validation)

    # 4. ML + WQI + Standards Reconciliation
    reconciliation = reconcile_evidence(ml_final_pred, request.wqi, validation)

    # 5. Targeted Treatment Advisory
    treatments, additional_tests = generate_treatment_advisories(
        validation=validation,
        drivers=drivers,
        metadata=request.metadata,
        ml_final_prediction=ml_final_pred,
    )

    # 6. Determine overall deterministic assessment status
    if reconciliation.reconciliation_status in (
        "CONFLICTING_EVIDENCE_ML_POTABLE_VS_STANDARDS",
        "CONFLICTING_EVIDENCE_WQI_POOR_VS_ML_POTABLE",
    ):
        overall_status = "CONFLICTING_EVIDENCE"
    elif validation.bis.overall_compliance == "NON_COMPLIANT":
        overall_status = "NOT_POTABLE_STANDARDS_VIOLATED"
    elif reconciliation.reconciliation_status == "INCOMPLETE_EVIDENCE":
        overall_status = "INDETERMINATE_INCOMPLETE"
    elif validation.bis.overall_compliance == "COMPLIANT_WITHIN_PERMISSIBLE_ONLY":
        overall_status = "CONDITIONAL_PERMISSIBLE_ONLY"
    else:
        overall_status = "POTABLE_SCREENING_PASSED"

    # 7. SDG 6 Report
    sdg6_report = generate_sdg6_report(
        assessment_status=overall_status,
        ml_final_prediction=ml_final_pred,
        wqi=request.wqi,
        validation=validation,
        drivers=drivers,
        treatments=treatments,
        additional_tests=additional_tests,
    )

    # 8. AI / Deterministic Narrative Generation + Validation Gate
    perm_only_params = [
        r.parameter
        for r in validation.parameter_results
        if r.bis.status == "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"
    ]
    narrative_context = {
        "sample_id": request.sample_id,
        "assessment_status": overall_status,
        "bis_violating_parameters": validation.bis.violating_parameters,
        "who_violating_parameters": validation.who.violating_parameters,
        "bis_permissible_only_parameters": perm_only_params,
        "missing_parameters": validation.missing_expected_parameters,
        "driver_summaries": [f"{d.parameter} ({d.severity}): {d.explanation}" for d in drivers],
        "treatment_categories": [t.treatment_category for t in treatments],
        "reconciliation_explanation": reconciliation.explanation,
        "additional_tests": additional_tests,
    }
    narrative_sections = _build_deterministic_narrative(narrative_context)
    narrative_source = "deterministic_fallback"

    wqi_interp = (
        f"Stage 2 WQI score={request.wqi.score}, category='{request.wqi.category}'."
        if request.wqi and (request.wqi.score is not None or request.wqi.category is not None)
        else "WQI output not provided by upstream Stage 2."
    )

    limitations = [
        "Screening assessment based on available measured physicochemical parameters only.",
        "Microbiological parameters (e.g., E. coli, total coliforms) are not included in the feature set; sample cannot be certified microbiologically safe.",
        "Physicochemical readings alone do not confirm exact pollution sources.",
        "Aggregate Trihalomethanes cannot be mapped to a single BIS/WHO limit without species-level GC analysis.",
    ]
    if any(r.is_imputed for r in validation.parameter_results):
        limitations.append(
            "One or more parameters were imputed by Stage 1 and are not independent laboratory measurements."
        )

    return AdvisoryEvaluateResponse(
        sample_id=request.sample_id,
        assessment=AssessmentOverview(
            status=overall_status,
            summary=narrative_sections["current_assessment"],
            narrative_source=narrative_source,
            narrative_sections=narrative_sections,
        ),
        ml_assessment=MLAssessmentOutput(
            prediction=ml_final_pred,
            model_details=ml_details,
        ),
        wqi_assessment=WQIAssessmentOutput(
            score=request.wqi.score if request.wqi else None,
            category=request.wqi.category if request.wqi else None,
            interpretation=wqi_interp,
        ),
        reconciliation=reconciliation,
        standards_validation=validation,
        contamination_drivers=drivers,
        treatment_advisories=treatments,
        additional_tests_required=additional_tests,
        sdg6_report=sdg6_report,
        warnings=warnings,
        limitations=limitations,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
