"""Targeted Treatment Recommendation Engine (Core Module E).

Generates scientifically grounded treatment advisories across the core
HydroSense categories (Filtration & Coagulation, Chlorination & Disinfection,
pH Neutralization) plus Specialist / Investigation advisories where needed.
Never invents chemical dosages and never recommends chlorination from
physicochemical readings alone.
"""

from __future__ import annotations

from stage3.schemas.input_contract import SampleMetadataInput
from stage3.schemas.output_contract import (
    ContaminationDriver,
    StandardsValidationOutput,
    TreatmentAdvisoryCard,
)


def generate_treatment_advisories(
    validation: StandardsValidationOutput,
    drivers: list[ContaminationDriver],
    metadata: SampleMetadataInput,
    ml_final_prediction: str | None,
) -> tuple[list[TreatmentAdvisoryCard], list[str]]:
    """Generate targeted treatment recommendation cards and additional required tests."""
    cards: list[TreatmentAdvisoryCard] = []
    additional_tests: list[str] = [
        "Microbiological testing (E. coli and total coliforms per IS 10500:2012 Table 6 / WHO GDWQ)"
    ]

    param_map = {r.parameter: r for r in validation.parameter_results}

    # Check elevated THMs (either individual species violation or aggregate THM > 0.06 mg/L)
    thm_species_violated = [
        p
        for p in ("Chloroform", "Bromoform", "Dibromochloromethane", "Bromodichloromethane")
        if p in param_map
        and (
            param_map[p].bis.status in ("EXCEEDS_LIMIT_NO_RELAXATION", "ABOVE_PERMISSIBLE_LIMIT")
            or param_map[p].who.status == "ABOVE_GUIDELINE"
        )
    ]
    agg_thm = param_map.get("Trihalomethanes")
    agg_thm_elevated = (
        agg_thm is not None
        and agg_thm.input_status == "VALID"
        and agg_thm.observed_value is not None
        and agg_thm.observed_value > 0.06
    )
    has_elevated_thms = bool(thm_species_violated) or agg_thm_elevated

    # 1. FILTRATION & COAGULATION (triggered by Turbidity > 1 NTU)
    turb = param_map.get("Turbidity")
    if turb and turb.input_status == "VALID" and turb.observed_value is not None and turb.observed_value > 1.0:
        priority = "HIGH" if turb.observed_value > 5.0 else "MEDIUM"
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="FILTRATION & COAGULATION",
                triggering_parameters=["Turbidity"],
                priority=priority,
                reason=(
                    f"Turbidity ({turb.observed_value} NTU) exceeds BIS acceptable limit (1 NTU) "
                    "and WHO operational target (1 NTU)."
                ),
                explanation=(
                    "Elevated turbidity indicates suspended particles that cause cloudiness, harbor microorganisms, "
                    "and reduce downstream disinfection efficiency."
                ),
                suggested_treatment_process=[
                    "Coagulation and flocculation to destabilize and aggregate fine suspended colloids",
                    "Sedimentation / clarification to settle aggregated flocs",
                    "Rapid sand or multimedia filtration (and membrane filtration if required)",
                ],
                prerequisites=[
                    "Jar testing by a qualified operator to select coagulant type and dose",
                    "pH verification prior to coagulation",
                ],
                post_treatment_verification=[
                    "Re-test turbidity to verify <= 1 NTU (target <= 0.5-1.0 NTU before disinfection)",
                    "Verify downstream microbiological quality",
                ],
                limitations=[
                    "Does not remove dissolved ionic salts, hardness, or dissolved chemical contaminants on its own",
                    "Specific coagulant dosing cannot be prescribed without jar-test data",
                ],
            )
        )

    # 2. pH NEUTRALIZATION (triggered by pH outside 6.5 - 8.5)
    ph = param_map.get("pH")
    if ph and ph.input_status == "VALID" and ph.observed_value is not None and (ph.observed_value < 6.5 or ph.observed_value > 8.5):
        condition = "acidic (pH < 6.5)" if ph.observed_value < 6.5 else "alkaline (pH > 8.5)"
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="pH NEUTRALIZATION",
                triggering_parameters=["pH"],
                priority="HIGH",
                reason=(
                    f"Measured pH ({ph.observed_value}) is {condition}, outside BIS IS 10500:2012 (6.5-8.5, no relaxation) "
                    "and WHO operational range (6.5-8.5)."
                ),
                explanation=(
                    "Water outside the 6.5-8.5 range can corrode distribution piping (if acidic), cause scaling "
                    "(if alkaline), and impair coagulation and disinfection efficiency."
                ),
                suggested_treatment_process=[
                    "Controlled neutralization using food-grade alkaline media/reagents (for acidic water) or "
                    "controlled acidification/CO2 dosing (for alkaline water) under professional supervision",
                ],
                prerequisites=[
                    "Measure total alkalinity and buffering capacity before selecting neutralization method",
                    "Ensure professional engineering oversight; do not apply unverified chemical dosing",
                ],
                post_treatment_verification=[
                    "Repeated pH testing after mixing/stabilization to confirm 6.5-8.5",
                    "Verify Langelier Saturation Index / corrosion stability",
                ],
                limitations=[
                    "Exact chemical dosage is not provided and requires site-specific alkalinity titration",
                    "pH adjustment alone does not remove dissolved toxicants or pathogens",
                ],
            )
        )

    # 3. ELEVATED TRIHALOMETHANES -> Specialist DBP / Precursor Assessment (NO blind chlorination!)
    if has_elevated_thms:
        trig = thm_species_violated if thm_species_violated else ["Trihalomethanes"]
        additional_tests.append(
            "THM speciation (GC-ECD / GC-MS for Chloroform, BDCM, DBCM, Bromoform) to verify BIS Table 3 & WHO sum-of-ratios"
        )
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="DISINFECTION BY-PRODUCT INVESTIGATION & SPECIALIST ASSESSMENT",
                triggering_parameters=trig,
                priority="HIGH",
                reason=(
                    "Elevated Trihalomethanes detected. Additional chlorination must NOT be blindly recommended "
                    "because chlorine reacts with natural organic matter to form more THMs."
                ),
                explanation=(
                    "Trihalomethanes are regulated disinfection by-products (DBPs). Increasing chlorine dosing without "
                    "removing organic precursors can worsen DBP exceedance."
                ),
                suggested_treatment_process=[
                    "Source water and treatment-train investigation to identify DBP precursor sources",
                    "Precursor removal (e.g., enhanced coagulation for organic carbon, granular activated carbon [GAC], "
                    "or membrane filtration) assessed by a water treatment specialist",
                ],
                prerequisites=[
                    "Complete THM speciation and Total Organic Carbon (TOC) / UV254 profiling",
                    "Audit existing chlorination contact time and residual levels",
                ],
                post_treatment_verification=[
                    "Re-test all four THM species against BIS IS 10500:2012 Table 3 and WHO sum-of-ratios <= 1",
                ],
                limitations=[
                    "Requires specialized laboratory analysis and process engineering review",
                ],
            )
        )

    # 4. CHLORINATION & DISINFECTION (ONLY when microbiological risk / disinfection need is explicitly reported)
    if metadata.microbiological_risk_reported or metadata.disinfection_required:
        if has_elevated_thms:
            cards.append(
                TreatmentAdvisoryCard(
                    treatment_category="CHLORINATION & DISINFECTION (RESTRICTED - DBP WARNING)",
                    triggering_parameters=["Microbiological risk flag", "Trihalomethanes"],
                    priority="HIGH",
                    reason=(
                        "Microbiological risk/disinfection need was reported, BUT elevated Trihalomethanes are present."
                    ),
                    explanation=(
                        "Do not apply blind additional chlorination. Optimize precursor removal and turbidity reduction "
                        "first, or evaluate alternative disinfection (e.g., UV) with specialist oversight."
                    ),
                    suggested_treatment_process=[
                        "Reduce turbidity (< 1 NTU) and organic DBP precursors prior to any chemical disinfection",
                        "Consult treatment specialist for controlled disinfection / alternative barriers (e.g., UV)",
                    ],
                    prerequisites=[
                        "Turbidity <= 1 NTU",
                        "THM speciation and organic precursor assessment",
                    ],
                    post_treatment_verification=[
                        "Microbiological verification (E. coli / total coliforms = 0 CFU/100 mL)",
                        "Residual disinfectant and THM species compliance check",
                    ],
                    limitations=[
                        "No chemical dosing rate is prescribed; DBP formation risk limits free-chlorine options",
                    ],
                )
            )
        else:
            cards.append(
                TreatmentAdvisoryCard(
                    treatment_category="CHLORINATION & DISINFECTION",
                    triggering_parameters=["Upstream microbiological risk / disinfection requirement"],
                    priority="HIGH",
                    reason="Upstream metadata indicates microbiological risk or an established disinfection requirement.",
                    explanation=(
                        "Controlled disinfection is required to inactivate pathogens, subject to turbidity control, "
                        "adequate contact time, and residual monitoring."
                    ),
                    suggested_treatment_process=[
                        "Pre-filter water to ensure turbidity <= 1 NTU before disinfection",
                        "Controlled disinfection with adequate CT (concentration x contact time) under operator control",
                    ],
                    prerequisites=[
                        "Turbidity <= 1 NTU (high turbidity shields pathogens and increases chlorine demand)",
                        "pH within operational range (6.5-8.5, ideally < 8.0 for free chlorine effectiveness)",
                    ],
                    post_treatment_verification=[
                        "Monitor residual disinfectant concentration",
                        "Verify microbiological safety (E. coli / total coliforms)",
                        "Monitor disinfection by-products (THMs) periodically",
                    ],
                    limitations=[
                        "Specific chlorine dosage is not prescribed without chlorine-demand testing",
                        "Physicochemical features alone do not confirm or rule out pathogens",
                    ],
                )
            )

    # 5. Hardness / Sulfates / Chloramines specialist advisories if violated
    hard = param_map.get("Hardness")
    if hard and hard.bis.status in ("ABOVE_PERMISSIBLE_LIMIT", "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"):
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="SOFTENING / DEMINERALIZATION ASSESSMENT",
                triggering_parameters=["Hardness"],
                priority="HIGH" if hard.bis.status == "ABOVE_PERMISSIBLE_LIMIT" else "LOW",
                reason=f"Total Hardness ({hard.observed_value} mg/L) is {hard.bis.status.lower().replace('_', ' ')}.",
                explanation="Excessive calcium/magnesium hardness causes scale buildup and reduces soap lathering.",
                suggested_treatment_process=[
                    "Ion-exchange softening, lime-soda softening, or reverse osmosis (RO) if above permissible limit",
                ],
                prerequisites=["Assess calcium vs magnesium hardness and TDS profile"],
                post_treatment_verification=["Re-test Total Hardness (target <= 200 mg/L) and pH/corrosivity"],
                limitations=["Ion-exchange softening increases sodium content; evaluate health/dietary constraints"],
            )
        )

    sulf = param_map.get("Sulfates")
    if sulf and sulf.bis.status in ("ABOVE_PERMISSIBLE_LIMIT", "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"):
        additional_tests.append("Magnesium (Mg) measurement (BIS IS 10500:2012 sulfate relaxation depends on Mg <= 30 mg/L)")
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="SULFATE REDUCTION / SOURCE INVESTIGATION",
                triggering_parameters=["Sulfates"],
                priority="HIGH" if sulf.bis.status == "ABOVE_PERMISSIBLE_LIMIT" else "LOW",
                reason=f"Sulfates ({sulf.observed_value} mg/L) is {sulf.bis.status.lower().replace('_', ' ')}.",
                explanation="High sulfate levels can cause bitter taste, pipe corrosion, and gastrointestinal discomfort.",
                suggested_treatment_process=[
                    "Evaluate alternative water sources or membrane desalination (RO / nanofiltration) / ion exchange",
                ],
                prerequisites=["Test Magnesium and Total Dissolved Solids (TDS)"],
                post_treatment_verification=["Re-test Sulfates (target <= 200 mg/L) and TDS"],
                limitations=["Conventional coagulation/filtration does not remove dissolved sulfates"],
            )
        )

    solids = param_map.get("Solids")
    if solids and solids.bis.status in ("ABOVE_PERMISSIBLE_LIMIT", "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE"):
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="TDS REDUCTION / REVERSE OSMOSIS ASSESSMENT",
                triggering_parameters=["Solids"],
                priority="HIGH" if solids.bis.status == "ABOVE_PERMISSIBLE_LIMIT" else "LOW",
                reason=f"Solids / TDS ({solids.observed_value} mg/L) is {solids.bis.status.lower().replace('_', ' ')}.",
                explanation="High total dissolved solids impair palatability and can indicate excessive dissolved salts.",
                suggested_treatment_process=[
                    "Evaluate alternative water sources or membrane desalination (Reverse Osmosis / nanofiltration)",
                ],
                prerequisites=["Perform gravimetric TDS and major ion profile (Na, Cl, SO4, Ca, Mg)"],
                post_treatment_verification=["Re-test TDS (target <= 500 mg/L acceptable, <= 2000 mg/L permissible) and pH"],
                limitations=["Conventional filtration/coagulation does not remove dissolved solids; RO requires reject-stream management"],
            )
        )

    # Additional tests for missing/unassessable parameters or TDS proxy
    if "Electrical Conductivity" in param_map and param_map["Electrical Conductivity"].input_status == "VALID":
        additional_tests.append("Total Dissolved Solids (TDS) gravimetric/laboratory test for direct BIS IS 10500:2012 compliance")
    if validation.missing_expected_parameters:
        additional_tests.append(
            f"Complete physicochemical testing for missing parameters: {', '.join(validation.missing_expected_parameters)}"
        )

    # Fallback investigation card if no treatment was triggered but ML flagged not_potable
    if not cards and (ml_final_prediction == "not_potable" or drivers):
        cards.append(
            TreatmentAdvisoryCard(
                treatment_category="ADDITIONAL INVESTIGATION REQUIRED",
                triggering_parameters=[d.parameter for d in drivers] or ["ML prediction / screening flags"],
                priority="INVESTIGATION_REQUIRED",
                reason=(
                    "A specific treatment category could not be conclusively established from the available "
                    "physicochemical parameters alone."
                ),
                explanation=(
                    "Upstream ML or screening indicators flagged potential concern without a classic turbidity/pH "
                    "treatment trigger. Comprehensive laboratory testing is required before selecting treatment."
                ),
                suggested_treatment_process=[
                    "Conduct expanded laboratory water quality panel (microbiology, TDS, heavy metals, THM speciation)",
                    "Consult a water quality engineer before installing treatment units",
                ],
                prerequisites=["Chain-of-custody laboratory sampling"],
                post_treatment_verification=["Re-evaluate against BIS IS 10500:2012 and WHO GDWQ"],
                limitations=["Treatment cannot be reliably prescribed from incomplete or unviolated screening data"],
            )
        )

    return cards, additional_tests
