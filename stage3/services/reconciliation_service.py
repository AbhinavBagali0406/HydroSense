"""ML + WQI + Standards Reconciliation Engine (Core Module D).

Reconciles independent lines of evidence (Stage 2 ML predictions, Stage 2 WQI,
and Stage 3 deterministic BIS/WHO standards validation) without overriding
upstream ML outputs or inventing missing probabilities/scores.
"""

from __future__ import annotations

from stage3.schemas.input_contract import WQIInput
from stage3.schemas.output_contract import (
    ReconciliationOutput,
    StandardsValidationOutput,
)

POOR_WQI_KEYWORDS = ("poor", "very poor", "unsuitable", "bad", "critical", "unsafe", "polluted")


def _is_wqi_poor(wqi: WQIInput | None) -> bool:
    if wqi is None or wqi.category is None:
        return False
    cat = wqi.category.strip().lower()
    return any(kw in cat for kw in POOR_WQI_KEYWORDS)


def reconcile_evidence(
    ml_final_prediction: str | None,
    wqi: WQIInput | None,
    validation: StandardsValidationOutput,
) -> ReconciliationOutput:
    """Reconcile ML prediction, WQI result, and deterministic standards validation."""
    bis_violations = validation.bis.violating_parameters
    who_violations = validation.who.violating_parameters
    bis_viol_count = len(bis_violations)
    who_viol_count = len(who_violations)

    has_invalid_inputs = any(
        r.input_status in ("INVALID_TYPE", "INVALID_UNIT", "IMPLAUSIBLE_VALUE")
        for r in validation.parameter_results
    )
    is_incomplete = bool(validation.missing_expected_parameters) or has_invalid_inputs
    completeness = "PARTIAL_OR_INCOMPLETE" if is_incomplete else "COMPLETE_CORE_SET"

    wqi_score = wqi.score if wqi else None
    wqi_category = wqi.category if wqi else None
    wqi_is_poor = _is_wqi_poor(wqi)

    conflicts: list[str] = []

    # Case 1: ML predicts potable, but BIS standards are violated
    if ml_final_prediction == "potable" and bis_viol_count > 0:
        conflicts.append(
            f"ML predicted 'potable', but BIS IS 10500:2012 violations were detected in: {', '.join(bis_violations)}."
        )
        if wqi_is_poor:
            conflicts.append(
                f"WQI category '{wqi_category}' also indicates poor water quality, conflicting with ML 'potable' prediction."
            )
        return ReconciliationOutput(
            reconciliation_status="CONFLICTING_EVIDENCE_ML_POTABLE_VS_STANDARDS",
            ml_final_prediction=ml_final_prediction,
            wqi_score=wqi_score,
            wqi_category=wqi_category,
            bis_violation_count=bis_viol_count,
            who_violation_count=who_viol_count,
            conflicts_detected=conflicts,
            explanation=(
                "CONFLICTING EVIDENCE: The Stage 2 ML model predicted 'potable', but deterministic standards validation "
                f"identified {bis_viol_count} BIS IS 10500:2012 violation(s) ({', '.join(bis_violations)}). "
                "The sample MUST NOT be declared safe merely on the basis of the ML prediction."
            ),
            completeness=completeness,
        )

    # Case 3: WQI indicates poor quality, ML predicts potable (even if no BIS violation in assessed set)
    if ml_final_prediction == "potable" and wqi_is_poor:
        conflicts.append(
            f"WQI category '{wqi_category}' (score={wqi_score}) indicates poor quality, conflicting with ML 'potable' prediction."
        )
        return ReconciliationOutput(
            reconciliation_status="CONFLICTING_EVIDENCE_WQI_POOR_VS_ML_POTABLE",
            ml_final_prediction=ml_final_prediction,
            wqi_score=wqi_score,
            wqi_category=wqi_category,
            bis_violation_count=bis_viol_count,
            who_violation_count=who_viol_count,
            conflicts_detected=conflicts,
            explanation=(
                f"CONFLICTING EVIDENCE: Stage 2 WQI indicates '{wqi_category}' (score={wqi_score}), whereas the ML "
                "model predicted 'potable'. Review parameter-level results and operational screening indicators "
                "before making any consumption decision."
            ),
            completeness=completeness,
        )

    # Case 2: ML predicts not_potable, but 0 BIS violations among assessed parameters
    if ml_final_prediction == "not_potable" and bis_viol_count == 0:
        conflicts.append(
            "ML predicted 'not_potable', while 0 BIS IS 10500:2012 violations were detected among the assessed parameters."
        )
        return ReconciliationOutput(
            reconciliation_status="ML_NOT_POTABLE_NO_ASSESSED_STANDARDS_VIOLATION",
            ml_final_prediction=ml_final_prediction,
            wqi_score=wqi_score,
            wqi_category=wqi_category,
            bis_violation_count=bis_viol_count,
            who_violation_count=who_viol_count,
            conflicts_detected=conflicts,
            explanation=(
                "The Stage 2 ML model predicted 'not_potable', yet no BIS IS 10500:2012 violations were detected among "
                "the assessed parameters. Unmeasured contaminants (including microbiological parameters), multi-feature "
                "interactions learned by the model, dataset limitations, or missing/unassessable parameters may explain "
                "this difference. Stage 3 does not automatically override the ML prediction."
            ),
            completeness=completeness,
        )

    # Case 4: Incomplete parameters / units when no violation already flagged
    if is_incomplete and bis_viol_count == 0:
        return ReconciliationOutput(
            reconciliation_status="INCOMPLETE_EVIDENCE",
            ml_final_prediction=ml_final_prediction,
            wqi_score=wqi_score,
            wqi_category=wqi_category,
            bis_violation_count=bis_viol_count,
            who_violation_count=who_viol_count,
            conflicts_detected=conflicts,
            explanation=(
                "Assessment is incomplete due to missing expected parameters or invalid/incompatible units. "
                "No compliance certification can be made until complete, unit-validated measurements are provided."
            ),
            completeness=completeness,
        )

    # Aligned non-potable
    if bis_viol_count > 0 or ml_final_prediction == "not_potable":
        return ReconciliationOutput(
            reconciliation_status="ALIGNED_NON_POTABLE",
            ml_final_prediction=ml_final_prediction,
            wqi_score=wqi_score,
            wqi_category=wqi_category,
            bis_violation_count=bis_viol_count,
            who_violation_count=who_viol_count,
            conflicts_detected=conflicts,
            explanation=(
                "Evidence indicates the water sample is NOT POTABLE based on deterministic standards violations "
                "and/or upstream ML/WQI outputs."
            ),
            completeness=completeness,
        )

    # Aligned potable screening (still subject to microbiological disclaimer)
    return ReconciliationOutput(
        reconciliation_status="ALIGNED_POTABLE_SCREENING",
        ml_final_prediction=ml_final_prediction,
        wqi_score=wqi_score,
        wqi_category=wqi_category,
        bis_violation_count=bis_viol_count,
        who_violation_count=who_viol_count,
        conflicts_detected=conflicts,
        explanation=(
            "Screening assessment based on available measured parameters: assessed parameters are within applicable "
            "BIS/WHO limits and no conflict with ML/WQI was detected. Microbiological testing is still required before "
            "certifying drinking safety."
        ),
        completeness=completeness,
    )
