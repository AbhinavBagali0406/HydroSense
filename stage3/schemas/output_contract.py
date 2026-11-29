"""Output contract schemas for HydroSense Stage 3."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


BISStatus = Literal[
    "WITHIN_ACCEPTABLE_LIMIT",
    "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE",
    "ABOVE_PERMISSIBLE_LIMIT",
    "EXCEEDS_LIMIT_NO_RELAXATION",
    "NO_VERIFIED_REFERENCE_AVAILABLE",
    "NOT_ASSESSABLE",
]

WHOStatus = Literal[
    "WITHIN_GUIDELINE",
    "ABOVE_GUIDELINE",
    "NO_HEALTH_BASED_GUIDELINE",
    "NOT_ASSESSABLE",
]


class StandardComparisonDetail(BaseModel):
    """Detailed compliance result against a single standard (BIS or WHO)."""

    status: str
    applicable_limit_text: str | None = None
    reference_type: str | None = None
    relaxation_permitted: bool | None = None
    source_organization: str | None = None
    standard_edition: str | None = None
    table_reference: str | None = None
    official_source_url: str | None = None
    remarks: str | None = None
    verification_date: str | None = None


class ParameterValidationResult(BaseModel):
    """Parameter-level deterministic standards validation result."""

    parameter: str
    input_key: str | None = None
    observed_value: float | None = None
    unit: str | None = None
    canonical_unit: str | None = None
    original_value: float | None = None
    original_unit: str | None = None
    conversion_applied: str | None = None
    is_imputed: bool = False
    imputation_method: str | None = None
    input_status: Literal[
        "VALID",
        "MISSING",
        "INVALID_TYPE",
        "INVALID_UNIT",
        "IMPLAUSIBLE_VALUE",
        "UNRECOGNIZED_PARAMETER",
    ]
    validation_message: str | None = None
    bis: StandardComparisonDetail
    who: StandardComparisonDetail


class StandardsSummaryBlock(BaseModel):
    """Summary of compliance across BIS or WHO."""

    standard_name: str
    edition: str
    official_url: str
    assessed_count: int = 0
    compliant_count: int = 0
    within_permissible_only_count: int = 0
    violation_count: int = 0
    no_reference_or_guideline_count: int = 0
    not_assessable_count: int = 0
    violating_parameters: list[str] = Field(default_factory=list)
    overall_compliance: Literal[
        "COMPLIANT_WITHIN_ACCEPTABLE",
        "COMPLIANT_WITHIN_PERMISSIBLE_ONLY",
        "NON_COMPLIANT",
        "INCOMPLETE_OR_UNASSESSABLE",
    ]


class StandardsValidationOutput(BaseModel):
    """Combined BIS + WHO validation output."""

    bis: StandardsSummaryBlock
    who: StandardsSummaryBlock
    parameter_results: list[ParameterValidationResult] = Field(default_factory=list)
    missing_expected_parameters: list[str] = Field(default_factory=list)
    unrecognized_parameters: list[str] = Field(default_factory=list)


class ContaminationDriver(BaseModel):
    """Structured contamination diagnosis finding."""

    rank: int
    parameter: str
    observed_value: float | None = None
    unit: str | None = None
    severity: Literal["CRITICAL", "HIGH", "MODERATE", "LOW"]
    finding_type: Literal["STANDARDS_VIOLATION", "OPERATIONAL_OR_DBP_SCREENING", "DATA_QUALITY_GAP"]
    applicable_benchmark: str
    status: str
    supporting_standard: str
    explanation: str
    potential_concern: str
    recommended_intervention: str
    is_imputed_observation: bool = False


class TreatmentAdvisoryCard(BaseModel):
    """Targeted treatment recommendation card."""

    treatment_category: str
    triggering_parameters: list[str]
    priority: Literal["HIGH", "MEDIUM", "LOW", "INVESTIGATION_REQUIRED"]
    reason: str
    explanation: str
    suggested_treatment_process: list[str]
    prerequisites: list[str]
    post_treatment_verification: list[str]
    limitations: list[str]


class ReconciliationOutput(BaseModel):
    """Explicit reconciliation between ML, WQI, and Standards Validation."""

    reconciliation_status: Literal[
        "ALIGNED_POTABLE_SCREENING",
        "ALIGNED_NON_POTABLE",
        "CONFLICTING_EVIDENCE_ML_POTABLE_VS_STANDARDS",
        "ML_NOT_POTABLE_NO_ASSESSED_STANDARDS_VIOLATION",
        "CONFLICTING_EVIDENCE_WQI_POOR_VS_ML_POTABLE",
        "INCOMPLETE_EVIDENCE",
    ]
    ml_final_prediction: str | None = None
    wqi_score: float | None = None
    wqi_category: str | None = None
    bis_violation_count: int = 0
    who_violation_count: int = 0
    conflicts_detected: list[str] = Field(default_factory=list)
    explanation: str
    completeness: Literal["COMPLETE_CORE_SET", "PARTIAL_OR_INCOMPLETE"]


class AssessmentOverview(BaseModel):
    """Overall Stage 3 screening assessment."""

    status: Literal[
        "POTABLE_SCREENING_PASSED",
        "CONDITIONAL_PERMISSIBLE_ONLY",
        "NOT_POTABLE_STANDARDS_VIOLATED",
        "CONFLICTING_EVIDENCE",
        "INDETERMINATE_INCOMPLETE",
    ]
    summary: str
    assessment_scope: str = "screening_assessment_available_parameters_only"
    microbiological_certification_status: str = (
        "NOT_CERTIFIED: Microbiological parameters (e.g., E. coli, total coliforms) "
        "are not included in the physicochemical feature set."
    )
    narrative_source: Literal["deterministic_fallback", "llm_validated"] = "deterministic_fallback"
    narrative_sections: dict[str, Any] = Field(default_factory=dict)


class MLAssessmentOutput(BaseModel):
    """Normalized ML assessment block."""

    prediction: str | None = None
    model_details: dict[str, Any] = Field(default_factory=dict)


class WQIAssessmentOutput(BaseModel):
    """Normalized WQI assessment block."""

    score: float | None = None
    category: str | None = None
    interpretation: str


class SDG6ReportOutput(BaseModel):
    """UN SDG 6 alignment and impact summary."""

    disclaimer: str
    sdg_alignment_targets: list[str]
    sample_assessment_status: str
    ml_prediction_summary: str
    wqi_summary: str
    parameters_assessed_count: int
    parameters_with_bis_violations_count: int
    parameters_with_who_violations_count: int
    potential_contamination_drivers: list[str]
    recommended_interventions: list[str]
    additional_laboratory_tests_required: list[str]
    expected_monitoring_actions: list[str]
    sdg6_impact_narrative: str


class AdvisoryEvaluateResponse(BaseModel):
    """Complete Stage 3 API response contract."""

    sample_id: str
    assessment: AssessmentOverview
    ml_assessment: MLAssessmentOutput
    wqi_assessment: WQIAssessmentOutput
    reconciliation: ReconciliationOutput
    standards_validation: StandardsValidationOutput
    contamination_drivers: list[ContaminationDriver]
    treatment_advisories: list[TreatmentAdvisoryCard]
    additional_tests_required: list[str]
    sdg6_report: SDG6ReportOutput
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    generated_at: str
