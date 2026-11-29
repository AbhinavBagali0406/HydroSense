"""UN SDG 6 Alignment and Impact Report Generator."""

from __future__ import annotations

from stage3.schemas.input_contract import WQIInput
from stage3.schemas.output_contract import (
    ContaminationDriver,
    SDG6ReportOutput,
    StandardsValidationOutput,
    TreatmentAdvisoryCard,
)


def generate_sdg6_report(
    assessment_status: str,
    ml_final_prediction: str | None,
    wqi: WQIInput | None,
    validation: StandardsValidationOutput,
    drivers: list[ContaminationDriver],
    treatments: list[TreatmentAdvisoryCard],
    additional_tests: list[str],
) -> SDG6ReportOutput:
    """Build a structured UN SDG 6 (Clean Water and Sanitation) alignment report."""
    assessed_count = sum(1 for r in validation.parameter_results if r.input_status == "VALID")
    bis_viol_count = validation.bis.violation_count
    who_viol_count = validation.who.violation_count

    wqi_summary = (
        f"Score: {wqi.score}, Category: {wqi.category}"
        if (wqi and (wqi.score is not None or wqi.category is not None))
        else "Not provided by upstream Stage 2"
    )
    ml_summary = (
        f"Final prediction: {ml_final_prediction}"
        if ml_final_prediction
        else "Not provided by upstream Stage 2"
    )

    driver_summaries = [
        f"{d.parameter} ({d.severity}): {d.status}" for d in drivers
    ] or ["No standards violations or screening alerts identified among assessed parameters."]

    intervention_summaries = [
        f"{t.treatment_category} (Priority: {t.priority}) - {t.reason}" for t in treatments
    ] or ["No immediate physicochemical treatment triggered; maintain routine monitoring."]

    monitoring_actions = [
        "Schedule periodic re-sampling of physicochemical parameters against BIS IS 10500:2012",
        "Maintain post-treatment verification logs before distribution or consumption",
        "Perform microbiological surveillance (E. coli and total coliforms) to verify pathogen-free supply",
    ]
    if validation.missing_expected_parameters:
        monitoring_actions.append(
            f"Close data gaps by measuring missing parameters: {', '.join(validation.missing_expected_parameters)}"
        )

    impact_narrative = (
        "This assessment supports UN Sustainable Development Goal 6 (Clean Water and Sanitation), specifically "
        "Target 6.1 (universal and equitable access to safe and affordable drinking water), Target 6.3 (improving "
        "water quality by reducing pollution and minimizing release of hazardous chemicals), and Target 6.b "
        "(supporting local water quality management). Identifying parameter-level standards deviations and "
        "linking them to targeted remediation barriers enables proactive risk reduction and informed water safety planning."
    )

    return SDG6ReportOutput(
        disclaimer=(
            "SDG 6 alignment and reporting summary based on available screening parameters; "
            "this is NOT an official United Nations certification or a claim of complete SDG compliance."
        ),
        sdg_alignment_targets=[
            "SDG 6.1: Safe and affordable drinking water",
            "SDG 6.3: Improve water quality and reduce contamination",
            "SDG 6.b: Support local water and sanitation management",
        ],
        sample_assessment_status=assessment_status,
        ml_prediction_summary=ml_summary,
        wqi_summary=wqi_summary,
        parameters_assessed_count=assessed_count,
        parameters_with_bis_violations_count=bis_viol_count,
        parameters_with_who_violations_count=who_viol_count,
        potential_contamination_drivers=driver_summaries,
        recommended_interventions=intervention_summaries,
        additional_laboratory_tests_required=additional_tests,
        expected_monitoring_actions=monitoring_actions,
        sdg6_impact_narrative=impact_narrative,
    )
