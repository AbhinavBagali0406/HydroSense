"""Contamination Driver Identification Engine (Core Module B).

Examines parameter-level standards validation results, ranks findings using
a documented severity policy, links each finding to its supporting standard,
and distinguishes measured deviations from inferred potential concerns.
"""

from __future__ import annotations

from stage3.schemas.output_contract import (
    ContaminationDriver,
    ParameterValidationResult,
    StandardsValidationOutput,
)

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "LOW": 3}


def _diagnose_parameter(res: ParameterValidationResult) -> ContaminationDriver | None:
    p = res.parameter
    val = res.observed_value
    unit = res.unit or res.canonical_unit or ""

    bis_status = res.bis.status
    who_status = res.who.status

    # 1. Standards Violations (BIS or WHO)
    is_bis_violation = bis_status in (
        "EXCEEDS_LIMIT_NO_RELAXATION",
        "ABOVE_PERMISSIBLE_LIMIT",
        "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE",
    )
    is_who_violation = who_status == "ABOVE_GUIDELINE"

    if is_bis_violation or is_who_violation:
        # Determine severity policy
        if bis_status in ("EXCEEDS_LIMIT_NO_RELAXATION", "ABOVE_PERMISSIBLE_LIMIT"):
            severity = "CRITICAL"
        elif who_status == "ABOVE_GUIDELINE" and res.who.reference_type == "health_based_guideline":
            severity = "CRITICAL"
        elif who_status == "ABOVE_GUIDELINE":
            severity = "HIGH"
        else:
            severity = "MODERATE"  # ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE

        benchmark_parts = []
        if res.bis.applicable_limit_text:
            benchmark_parts.append(f"BIS IS 10500:2012 ({res.bis.applicable_limit_text})")
        if res.who.applicable_limit_text:
            benchmark_parts.append(f"WHO GDWQ ({res.who.applicable_limit_text})")
        benchmark_text = " | ".join(benchmark_parts)

        supporting_std = (
            f"{res.bis.standard_edition} ({res.bis.table_reference})"
            if is_bis_violation
            else f"{res.who.standard_edition} ({res.who.table_reference})"
        )

        # Parameter-specific scientific explanation & potential concern (non-speculative)
        if p == "pH":
            direction = "below" if (val is not None and val < 6.5) else "above"
            concern = (
                "Water acidity imbalance; potential corrosivity to plumbing and reduced treatment stability."
                if direction == "below"
                else "Water alkalinity imbalance; potential scaling, bitter taste, and reduced chlorination efficacy."
            )
            explanation = (
                f"Measured pH ({val}) is {direction} the BIS IS 10500:2012 acceptable range (6.5-8.5, no relaxation) "
                f"and WHO operational range (6.5-8.5)."
            )
            intervention = "Controlled pH neutralization, subject to professional assessment and repeat verification."
        elif p == "Turbidity":
            explanation = (
                f"Measured Turbidity ({val} {unit}) exceeds applicable benchmarks ({benchmark_text}). "
                "Suspended particulate matter may contribute to cloudiness and shield microorganisms from disinfection."
            )
            concern = "Suspended solids/particulate load; potential interference with disinfection effectiveness."
            intervention = "Coagulation/flocculation, sedimentation, and filtration, followed by post-treatment verification."
        elif p == "Hardness":
            explanation = (
                f"Measured Total Hardness ({val} {unit}) exceeds BIS IS 10500:2012 {bis_status.lower().replace('_', ' ')}."
            )
            concern = "Elevated dissolved calcium/magnesium salts; potential scale deposition and aesthetic acceptability issues."
            intervention = (
                "Water softening assessment (e.g., ion exchange or membrane filtration) if exceeding permissible limits "
                "or causing operational issues; verify alternative source availability."
            )
        elif p == "Sulfates":
            explanation = (
                f"Measured Sulfates ({val} {unit}) exceeds BIS IS 10500:2012 {bis_status.lower().replace('_', ' ')}."
            )
            concern = "Elevated sulfate ions; potential taste impairment, corrosion, and laxative effects at high concentrations."
            intervention = "Source investigation and specialist demineralization/RO treatment assessment if above permissible limit."
        elif p == "Solids":
            explanation = (
                f"Measured Total Dissolved Solids / Solids ({val} {unit}) exceeds BIS IS 10500:2012 "
                f"{bis_status.lower().replace('_', ' ')}."
            )
            concern = (
                "Elevated dissolved ionic/mineral solids; potential taste unpalatability, scaling, gastrointestinal "
                "irritation at high concentrations, and plumbing corrosion."
            )
            intervention = (
                "Source water investigation and desalination/demineralization assessment (e.g., Reverse Osmosis or "
                "ion exchange) if exceeding permissible limits."
            )
        elif p == "Chloramines":
            explanation = (
                f"Measured Chloramines ({val} {unit}) exceeds {benchmark_text}."
            )
            concern = "Excess residual chloramine disinfectant; potential taste/odor and health-based guideline exceedance."
            intervention = (
                "Review disinfection dosing practices upstream and consider activated carbon filtration / dechloramination "
                "under specialist supervision."
            )
        elif p in ("Chloroform", "Bromoform", "Dibromochloromethane", "Bromodichloromethane"):
            explanation = (
                f"Measured {p} ({val} {unit}) exceeds BIS IS 10500:2012 Table 3 toxic substance limit (no relaxation) "
                "and/or WHO health-based guideline."
            )
            concern = "Elevated trihalomethane disinfection by-product (DBP) posing potential chronic health risks."
            intervention = (
                "Do not add blind chlorination. Conduct DBP source/precursor investigation and specialist treatment "
                "(e.g., activated carbon adsorption or precursor removal)."
            )
        else:
            explanation = f"Measured {p} ({val} {unit}) violates {benchmark_text}."
            concern = f"Parameter {p} is outside verified drinking water limits."
            intervention = "Conduct laboratory verification and specialist treatment assessment."

        return ContaminationDriver(
            rank=0,
            parameter=p,
            observed_value=val,
            unit=unit,
            severity=severity,
            finding_type="STANDARDS_VIOLATION",
            applicable_benchmark=benchmark_text,
            status=f"BIS: {bis_status} | WHO: {who_status}",
            supporting_standard=supporting_std,
            explanation=explanation,
            potential_concern=concern,
            recommended_intervention=intervention,
            is_imputed_observation=res.is_imputed,
        )

    # 2. Operational / DBP Screening Indicators (no aggregate BIS/WHO limit, but scientifically relevant)
    if res.input_status == "VALID" and val is not None:
        if p == "Trihalomethanes" and val > 0.06:
            return ContaminationDriver(
                rank=0,
                parameter=p,
                observed_value=val,
                unit=unit,
                severity="HIGH",
                finding_type="OPERATIONAL_OR_DBP_SCREENING",
                applicable_benchmark=(
                    "No aggregate TTHM limit in BIS IS 10500:2012 / WHO; strictest individual THM limit (BDCM) is 0.06 mg/L"
                ),
                status=f"BIS: {bis_status} | WHO: {who_status} (Screening Alert)",
                supporting_standard="BIS IS 10500:2012 Table 3 & WHO GDWQ Chapter 12 (Speciated THMs)",
                explanation=(
                    f"Aggregate Trihalomethanes ({val} {unit}) exceeds 0.06 {unit} (the strictest individual THM limit). "
                    "Exact compliance cannot be confirmed without species-level analysis."
                ),
                potential_concern="Potential elevated disinfection by-products (DBPs) from chlorination of organic precursors.",
                recommended_intervention=(
                    "Perform THM speciation (Chloroform, BDCM, DBCM, Bromoform). Avoid blind additional chlorination; "
                    "conduct source/precursor investigation."
                ),
                is_imputed_observation=res.is_imputed,
            )

        if p == "Dissolved Oxygen" and val < 4.0:
            return ContaminationDriver(
                rank=0,
                parameter=p,
                observed_value=val,
                unit=unit,
                severity="LOW",
                finding_type="OPERATIONAL_OR_DBP_SCREENING",
                applicable_benchmark="No BIS IS 10500:2012 or WHO health-based drinking water limit",
                status=f"BIS: {bis_status} | WHO: {who_status} (Operational Screening Note)",
                supporting_standard="WHO GDWQ Chapter 10 (Operational indicator)",
                explanation=(
                    f"Measured Dissolved Oxygen ({val} {unit}) is relatively low (< 4.0 mg/L). While not a direct "
                    "BIS/WHO drinking water violation, low DO can reflect organic load or stagnation in source water."
                ),
                potential_concern="Possible oxygen depletion from organic matter or biological activity in source water.",
                recommended_intervention="Inspect source/distribution aeration and test microbiological & organic indicators.",
                is_imputed_observation=res.is_imputed,
            )

    return None


def identify_contamination_drivers(
    validation: StandardsValidationOutput,
) -> list[ContaminationDriver]:
    """Identify and rank all contamination drivers from parameter validation results."""
    drivers: list[ContaminationDriver] = []
    for res in validation.parameter_results:
        finding = _diagnose_parameter(res)
        if finding is not None:
            drivers.append(finding)

    drivers.sort(key=lambda d: (SEVERITY_ORDER.get(d.severity, 99), d.parameter))
    for idx, driver in enumerate(drivers, start=1):
        driver.rank = idx

    return drivers
