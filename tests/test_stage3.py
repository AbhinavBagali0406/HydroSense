"""Comprehensive synthetic test suite for HydroSense Stage 3.

NOTE: All sample payloads in this test suite are synthetic demo/test data
created solely to verify Stage 3 deterministic logic, reconciliation,
treatment advisories, LLM fallback/validation, and FastAPI endpoints.
"""

from __future__ import annotations

import unittest

from stage3.main import app
from stage3.schemas.input_contract import AdvisoryEvaluateRequest
from stage3.services.advisory_agent import evaluate_water_sample


def _base_normal_parameters() -> dict:
    """Synthetic normal baseline parameters (demo/test data)."""
    return {
        "pH": {"value": 7.2, "unit": "pH"},
        "Turbidity": {"value": 0.8, "unit": "NTU"},
        "Solids": {"value": 450.0, "unit": "mg/L"},
        "Electrical Conductivity": {"value": 420.0, "unit": "µS/cm"},
        "Hardness": {"value": 150.0, "unit": "mg/L"},
        "Chloramines": {"value": 2.0, "unit": "mg/L"},
        "Sulfates": {"value": 120.0, "unit": "mg/L"},
        "Organic Carbon": {"value": 3.5, "unit": "mg/L"},
        "Trihalomethanes": {"value": 0.04, "unit": "mg/L"},
    }


class TestStage3Advisory(unittest.TestCase):
    """Tests all 20 required Stage 3 scenarios and API endpoints."""

    def test_01_and_06_normal_values_within_bis_acceptable(self) -> None:
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_NORMAL_01",
            parameters=_base_normal_parameters(),
            wqi={"score": 25.0, "category": "Excellent"},
            ml_prediction={
                "random_forest": {"label": "potable", "probability": 0.88},
                "xgboost": {"label": "potable", "probability": 0.91},
                "final_prediction": "potable",
            },
        )
        res = evaluate_water_sample(req)
        self.assertEqual(res.assessment.status, "POTABLE_SCREENING_PASSED")
        self.assertEqual(res.reconciliation.reconciliation_status, "ALIGNED_POTABLE_SCREENING")
        self.assertEqual(res.standards_validation.bis.violation_count, 0)
        self.assertEqual(res.standards_validation.who.violation_count, 0)
        ph_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "pH")
        self.assertEqual(ph_res.bis.status, "WITHIN_ACCEPTABLE_LIMIT")
        self.assertEqual(ph_res.who.status, "WITHIN_GUIDELINE")

    def test_02_ph_below_limit(self) -> None:
        params = _base_normal_parameters()
        params["pH"] = {"value": 5.4, "unit": "pH"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_PH_LOW", parameters=params))
        ph_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "pH")
        self.assertEqual(ph_res.bis.status, "EXCEEDS_LIMIT_NO_RELAXATION")
        self.assertEqual(ph_res.who.status, "ABOVE_GUIDELINE")
        self.assertTrue(any(t.treatment_category == "pH NEUTRALIZATION" for t in res.treatment_advisories))
        self.assertTrue(any("acidic" in t.reason.lower() for t in res.treatment_advisories if t.treatment_category == "pH NEUTRALIZATION"))

    def test_03_ph_above_limit(self) -> None:
        params = _base_normal_parameters()
        params["pH"] = {"value": 9.3, "unit": "pH"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_PH_HIGH", parameters=params))
        ph_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "pH")
        self.assertEqual(ph_res.bis.status, "EXCEEDS_LIMIT_NO_RELAXATION")
        self.assertTrue(any("alkaline" in t.reason.lower() for t in res.treatment_advisories if t.treatment_category == "pH NEUTRALIZATION"))

    def test_04_high_turbidity(self) -> None:
        params = _base_normal_parameters()
        params["Turbidity"] = {"value": 8.5, "unit": "NTU"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_TURB_HIGH", parameters=params))
        turb_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "Turbidity")
        self.assertEqual(turb_res.bis.status, "ABOVE_PERMISSIBLE_LIMIT")
        self.assertEqual(turb_res.who.status, "ABOVE_GUIDELINE")
        self.assertTrue(any(t.treatment_category == "FILTRATION & COAGULATION" for t in res.treatment_advisories))

    def test_05_multiple_simultaneous_violations(self) -> None:
        params = _base_normal_parameters()
        params["pH"] = {"value": 5.8, "unit": "pH"}
        params["Turbidity"] = {"value": 7.2, "unit": "NTU"}
        params["Hardness"] = {"value": 750.0, "unit": "mg/L"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_MULTI", parameters=params))
        self.assertEqual(res.standards_validation.bis.violation_count, 3)
        self.assertGreaterEqual(len(res.contamination_drivers), 3)
        self.assertEqual(res.contamination_drivers[0].rank, 1)

    def test_07_above_acceptable_within_permissible(self) -> None:
        params = _base_normal_parameters()
        params["Turbidity"] = {"value": 3.0, "unit": "NTU"}  # >1 acceptable, <=5 permissible
        params["Hardness"] = {"value": 350.0, "unit": "mg/L"}  # >200 acceptable, <=600 permissible
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_PERM_ONLY", parameters=params))
        turb = next(r for r in res.standards_validation.parameter_results if r.parameter == "Turbidity")
        hard = next(r for r in res.standards_validation.parameter_results if r.parameter == "Hardness")
        self.assertEqual(turb.bis.status, "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE")
        self.assertEqual(hard.bis.status, "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE")
        self.assertEqual(res.assessment.status, "CONDITIONAL_PERMISSIBLE_ONLY")

    def test_08_above_permissible_limits(self) -> None:
        params = _base_normal_parameters()
        params["Sulfates"] = {"value": 520.0, "unit": "mg/L"}  # >400 permissible
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_ABOVE_PERM", parameters=params))
        sulf = next(r for r in res.standards_validation.parameter_results if r.parameter == "Sulfates")
        self.assertEqual(sulf.bis.status, "ABOVE_PERMISSIBLE_LIMIT")
        self.assertEqual(res.assessment.status, "NOT_POTABLE_STANDARDS_VIOLATED")

    def test_09_no_verified_who_guideline_value(self) -> None:
        params = _base_normal_parameters()
        params["Dissolved Oxygen"] = {"value": 6.8, "unit": "mg/L"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_NO_WHO", parameters=params))
        hard = next(r for r in res.standards_validation.parameter_results if r.parameter == "Hardness")
        do = next(r for r in res.standards_validation.parameter_results if r.parameter == "Dissolved Oxygen")
        self.assertEqual(hard.who.status, "NO_HEALTH_BASED_GUIDELINE")
        self.assertEqual(do.who.status, "NO_HEALTH_BASED_GUIDELINE")
        self.assertEqual(do.bis.status, "NO_VERIFIED_REFERENCE_AVAILABLE")

    def test_10_missing_parameters(self) -> None:
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_MISSING",
            parameters={"pH": {"value": 7.0, "unit": "pH"}},
        )
        res = evaluate_water_sample(req)
        self.assertEqual(res.assessment.status, "INDETERMINATE_INCOMPLETE")
        self.assertEqual(res.reconciliation.reconciliation_status, "INCOMPLETE_EVIDENCE")
        self.assertIn("Turbidity", res.standards_validation.missing_expected_parameters)

    def test_11_invalid_measurement_units(self) -> None:
        params = _base_normal_parameters()
        params["Turbidity"] = {"value": 2.0, "unit": "mg/L"}  # Incompatible unit; must not convert silently
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_BAD_UNIT", parameters=params))
        turb = next(r for r in res.standards_validation.parameter_results if r.parameter == "Turbidity")
        self.assertEqual(turb.input_status, "INVALID_UNIT")
        self.assertEqual(turb.bis.status, "NOT_ASSESSABLE")
        self.assertEqual(turb.who.status, "NOT_ASSESSABLE")
        self.assertEqual(res.assessment.status, "INDETERMINATE_INCOMPLETE")

    def test_12_invalid_input_types(self) -> None:
        params = _base_normal_parameters()
        params["pH"] = {"value": "invalid_text", "unit": "pH"}
        params["Hardness"] = {"value": True, "unit": "mg/L"}
        res = evaluate_water_sample(AdvisoryEvaluateRequest(sample_id="SYNTH_BAD_TYPE", parameters=params))
        ph = next(r for r in res.standards_validation.parameter_results if r.parameter == "pH")
        hard = next(r for r in res.standards_validation.parameter_results if r.parameter == "Hardness")
        self.assertEqual(ph.input_status, "INVALID_TYPE")
        self.assertEqual(hard.input_status, "INVALID_TYPE")
        self.assertEqual(res.assessment.status, "INDETERMINATE_INCOMPLETE")

    def test_13_ml_potable_plus_standards_violation(self) -> None:
        params = _base_normal_parameters()
        params["pH"] = {"value": 4.9, "unit": "pH"}
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_CONFLICT_1",
            parameters=params,
            ml_prediction={"final_prediction": "potable"},
        )
        res = evaluate_water_sample(req)
        self.assertEqual(
            res.reconciliation.reconciliation_status,
            "CONFLICTING_EVIDENCE_ML_POTABLE_VS_STANDARDS",
        )
        self.assertEqual(res.assessment.status, "CONFLICTING_EVIDENCE")

    def test_14_ml_not_potable_plus_no_standards_violation(self) -> None:
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_CONFLICT_2",
            parameters=_base_normal_parameters(),
            ml_prediction={"final_prediction": 0},
        )
        res = evaluate_water_sample(req)
        self.assertEqual(
            res.reconciliation.reconciliation_status,
            "ML_NOT_POTABLE_NO_ASSESSED_STANDARDS_VIOLATION",
        )
        self.assertEqual(res.ml_assessment.prediction, "not_potable")
        self.assertEqual(res.standards_validation.bis.violation_count, 0)

    def test_15_poor_wqi_plus_potable_ml(self) -> None:
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_CONFLICT_3",
            parameters=_base_normal_parameters(),
            wqi={"score": 115.0, "category": "Very Poor"},
            ml_prediction={"final_prediction": "potable"},
        )
        res = evaluate_water_sample(req)
        self.assertEqual(
            res.reconciliation.reconciliation_status,
            "CONFLICTING_EVIDENCE_WQI_POOR_VS_ML_POTABLE",
        )
        self.assertEqual(res.assessment.status, "CONFLICTING_EVIDENCE")

    def test_16_high_trihalomethanes_no_blind_chlorination(self) -> None:
        params = _base_normal_parameters()
        params["Trihalomethanes"] = {"value": 0.15, "unit": "mg/L"}
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_HIGH_THM",
            parameters=params,
            metadata={"microbiological_risk_reported": True},
        )
        res = evaluate_water_sample(req)
        categories = [t.treatment_category for t in res.treatment_advisories]
        self.assertIn("DISINFECTION BY-PRODUCT INVESTIGATION & SPECIALIST ASSESSMENT", categories)
        self.assertIn("CHLORINATION & DISINFECTION (RESTRICTED - DBP WARNING)", categories)
        self.assertTrue(any(d.parameter == "Trihalomethanes" for d in res.contamination_drivers))

    def test_17_and_18_missing_ml_and_missing_wqi(self) -> None:
        req = AdvisoryEvaluateRequest(
            sample_id="SYNTH_NO_ML_WQI",
            parameters=_base_normal_parameters(),
            wqi=None,
            ml_prediction=None,
        )
        res = evaluate_water_sample(req)
        self.assertIsNone(res.ml_assessment.prediction)
        self.assertIsNone(res.wqi_assessment.score)
        self.assertEqual(res.assessment.status, "POTABLE_SCREENING_PASSED")

    def test_extra_aliases_imputed_and_api_endpoints(self) -> None:
        from stage3.api.routes import advisory_evaluate, advisory_health, advisory_standards

        openapi_paths = set(app.openapi()["paths"].keys())
        self.assertIn("/api/v1/advisory/health", openapi_paths)
        self.assertIn("/api/v1/advisory/standards", openapi_paths)
        self.assertIn("/api/v1/advisory/evaluate", openapi_paths)

        health_data = advisory_health()
        self.assertEqual(health_data["status"], "healthy")

        std_data = advisory_standards()
        self.assertIn("pH", std_data["parameters"])

        payload = AdvisoryEvaluateRequest(
            sample_id="SYNTH_API_01",
            parameters={
                "ph": {"value": 7.1, "unit": "pH", "is_imputed": True, "imputation_method": "median"},
                "Turbidity": {"value": 0.9, "unit": "NTU"},
                "tds": {"value": 420.0, "unit": "mg/L"},
                "Conductivity": {"value": 400.0, "unit": "µS/cm"},
                "total_hardness": {"value": 180.0, "unit": "mg/L"},
                "Chloramines": {"value": 2.1, "unit": "mg/L"},
                "Sulfate": {"value": 150.0, "unit": "mg/L"},
                "Organic_carbon": {"value": 4.0, "unit": "mg/L"},
                "Trihalomethanes": {"value": 0.03, "unit": "mg/L"},
            },
        )
        data = advisory_evaluate(payload)
        self.assertEqual(data.sample_id, "SYNTH_API_01")
        self.assertTrue(any("imputed" in w.lower() for w in data.warnings))
        self.assertIsNotNone(data.sdg6_report)


if __name__ == "__main__":
    unittest.main()
