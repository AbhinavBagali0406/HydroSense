"""Integration tests for HydroSense Stage 1/2 ML + WQI and Stage 3 Advisory.

NOTE: All sample payloads in this test suite are synthetic demonstration/testing
data and do NOT represent accredited laboratory-verified water readings.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from stage3.api.routes import advisory_health, advisory_standards, predict_and_advise
from stage3.main import app
from stage3.schemas.input_contract import PredictAndAdviseRequest
from stage3.services.pipeline_adapter import run_integrated_prediction_and_advisory


def _demo_raw_sample() -> dict[str, float]:
    """Synthetic 9-feature demonstration water sample."""
    return {
        "ph": 7.2,
        "Hardness": 180.0,
        "Solids": 12000.0,
        "Chloramines": 7.0,
        "Sulfate": 250.0,
        "Conductivity": 400.0,
        "Organic_carbon": 10.0,
        "Trihalomethanes": 65.0,
        "Turbidity": 3.0,
    }


def _demo_units() -> dict[str, str]:
    return {
        "ph": "pH",
        "Hardness": "mg/L",
        "Solids": "mg/L",
        "Chloramines": "mg/L",
        "Sulfate": "mg/L",
        "Conductivity": "uS/cm",
        "Organic_carbon": "mg/L",
        "Trihalomethanes": "ug/L",
        "Turbidity": "NTU",
    }


class TestHydroSenseIntegration(unittest.TestCase):
    """Integration tests covering real RF/XGBoost models, WQI, Stage 3, and HTTP API."""

    def test_01_openapi_registers_all_four_endpoints(self) -> None:
        paths = set(app.openapi()["paths"].keys())
        self.assertIn("/api/v1/advisory/health", paths)
        self.assertIn("/api/v1/advisory/standards", paths)
        self.assertIn("/api/v1/advisory/evaluate", paths)
        self.assertIn("/api/v1/predict-and-advise", paths)
        self.assertEqual(advisory_health()["status"], "healthy")
        self.assertIn("Solids", advisory_standards()["parameters"])

    def test_02_real_unmocked_rf_xgboost_wqi_and_stage3_execution(self) -> None:
        """Execute real saved rf_tuned.joblib and xgb_tuned.joblib with zero mocks."""
        raw = _demo_raw_sample()
        req = PredictAndAdviseRequest(
            sample_id="SYNTH_REAL_MODELS_01",
            parameters=raw,
            units=_demo_units(),
            narrative_mode="deterministic",
        )
        res = run_integrated_prediction_and_advisory(req)

        self.assertEqual(res.sample_id, "SYNTH_REAL_MODELS_01")
        self.assertIn(res.ml_assessment.prediction, ("potable", "not_potable"))
        self.assertIn("random_forest", res.ml_assessment.model_details)
        self.assertIn("xgboost", res.ml_assessment.model_details)
        self.assertIn(res.ml_assessment.model_details["random_forest"]["label"], ("potable", "not_potable"))
        self.assertIn(res.ml_assessment.model_details["xgboost"]["label"], ("potable", "not_potable"))
        self.assertIsNotNone(res.ml_assessment.model_details["random_forest"]["probability"])
        self.assertIsNotNone(res.ml_assessment.model_details["xgboost"]["probability"])

        self.assertIsNotNone(res.wqi_assessment.score)
        self.assertGreaterEqual(res.wqi_assessment.score, 0.0)
        self.assertLessEqual(res.wqi_assessment.score, 100.0)
        self.assertIn(res.wqi_assessment.category, ("Excellent", "Good", "Poor", "Very Poor", "Unsuitable"))

        solids_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "Solids")
        self.assertEqual(solids_res.bis.status, "ABOVE_PERMISSIBLE_LIMIT")
        self.assertEqual(solids_res.who.status, "NO_HEALTH_BASED_GUIDELINE")

        thm_res = next(r for r in res.standards_validation.parameter_results if r.parameter == "Trihalomethanes")
        self.assertAlmostEqual(thm_res.observed_value, 0.065, places=6)
        self.assertEqual(thm_res.unit, "mg/L")
        self.assertEqual(thm_res.original_value, 65.0)
        self.assertEqual(thm_res.original_unit, "ug/L")
        self.assertIsNotNone(thm_res.conversion_applied)
        self.assertEqual(thm_res.bis.status, "NO_VERIFIED_REFERENCE_AVAILABLE")
        self.assertEqual(thm_res.who.status, "NOT_ASSESSABLE")

        categories = [t.treatment_category for t in res.treatment_advisories]
        self.assertIn("TDS REDUCTION / REVERSE OSMOSIS ASSESSMENT", categories)
        self.assertIn("FILTRATION & COAGULATION", categories)
        self.assertIn("DISINFECTION BY-PRODUCT INVESTIGATION & SPECIALIST ASSESSMENT", categories)
        self.assertIsNotNone(res.sdg6_report)

    def test_03_pydantic_route_200_and_422_end_to_end(self) -> None:
        """Verify FastAPI route handler, Pydantic schema validation, and JSON serialization."""
        req = PredictAndAdviseRequest.model_validate(
            {
                "sample_id": "SYNTH_HTTP_200",
                "parameters": _demo_raw_sample(),
                "units": _demo_units(),
                "narrative_mode": "deterministic",
            }
        )
        res = predict_and_advise(req)
        body = res.model_dump()
        self.assertEqual(body["sample_id"], "SYNTH_HTTP_200")
        self.assertIn("random_forest", body["ml_assessment"]["model_details"])
        self.assertIn("xgboost", body["ml_assessment"]["model_details"])

        with self.assertRaises(ValidationError):
            PredictAndAdviseRequest.model_validate({"sample_id": "", "parameters": _demo_raw_sample()})

    def test_04_synthetic_edge_case_samples_end_to_end(self) -> None:
        """Evaluate synthetic edge-case samples for software testing and demonstration."""
        base_clean = {
            "ph": 7.1,
            "Hardness": 150.0,
            "Solids": 450.0,
            "Chloramines": 2.0,
            "Sulfate": 150.0,
            "Conductivity": 350.0,
            "Organic_carbon": 4.0,
            "Trihalomethanes": 40.0,
            "Turbidity": 0.8,
        }
        cases = [
            ("SYNTH_NORMAL", base_clean, "POTABLE_SCREENING_PASSED"),
            ("SYNTH_HIGH_TURB", {**base_clean, "Turbidity": 8.0}, None),
            ("SYNTH_HIGH_SOLIDS", {**base_clean, "Solids": 3500.0}, None),
            ("SYNTH_LOW_PH", {**base_clean, "ph": 5.2}, None),
            ("SYNTH_HIGH_PH", {**base_clean, "ph": 9.4}, None),
            ("SYNTH_HIGH_THM", {**base_clean, "Trihalomethanes": 95.0}, None),
            ("SYNTH_MULTI_VIOL", {**base_clean, "ph": 5.0, "Turbidity": 7.5, "Solids": 4000.0}, None),
        ]
        for sample_id, params, expected_status in cases:
            res = run_integrated_prediction_and_advisory(
                PredictAndAdviseRequest(
                    sample_id=sample_id,
                    parameters=params,
                    units=_demo_units(),
                    narrative_mode="deterministic",
                )
            )
            self.assertIsNotNone(res.sdg6_report)
            if expected_status is not None and res.ml_assessment.prediction == "potable":
                self.assertEqual(res.assessment.status, expected_status)

    def test_05_ml_potable_vs_standards_disagreement(self) -> None:
        raw = _demo_raw_sample()
        mocked = {
            "potability_pred": 1,
            "potability_label": "Potable",
            "potability_proba": 0.89,
            "xgb_potability_proba": 0.85,
            "wqi_score": 55.0,
            "wqi_status": "Poor",
        }

        class _FakeXGBModel:
            def predict(self, _df):
                return [1]

        with (
            patch("src.stage4_inference_wqi.predict_sample", return_value=mocked),
            patch("src.stage4_inference_wqi._load_model", return_value=_FakeXGBModel()),
        ):
            res = predict_and_advise(
                PredictAndAdviseRequest(
                    sample_id="SYNTH_CONFLICT_INT",
                    parameters=raw,
                    units=_demo_units(),
                    narrative_mode="deterministic",
                )
            )
        self.assertEqual(res.assessment.status, "CONFLICTING_EVIDENCE")
        self.assertEqual(
            res.reconciliation.reconciliation_status,
            "CONFLICTING_EVIDENCE_ML_POTABLE_VS_STANDARDS",
        )
        self.assertEqual(res.assessment.narrative_source, "deterministic_fallback")

    def test_06_all_invalid_inputs_raise_422(self) -> None:
        incomplete = _demo_raw_sample()
        del incomplete["Solids"]

        invalid_str = _demo_raw_sample()
        invalid_str["ph"] = "not_a_number"

        bool_invalid = _demo_raw_sample()
        bool_invalid["Hardness"] = True

        neg_invalid = _demo_raw_sample()
        neg_invalid["Turbidity"] = -0.5

        ph_low = _demo_raw_sample()
        ph_low["ph"] = -0.1

        ph_high = _demo_raw_sample()
        ph_high["ph"] = 14.2

        nan_invalid = _demo_raw_sample()
        nan_invalid["Sulfate"] = float("nan")

        inf_invalid = _demo_raw_sample()
        inf_invalid["Solids"] = float("inf")

        for sid, bad_params in (
            ("SYNTH_MISSING", incomplete),
            ("SYNTH_STR", invalid_str),
            ("SYNTH_BOOL", bool_invalid),
            ("SYNTH_NEG", neg_invalid),
            ("SYNTH_PH_LOW", ph_low),
            ("SYNTH_PH_HIGH", ph_high),
            ("SYNTH_NAN", nan_invalid),
            ("SYNTH_INF", inf_invalid),
        ):
            with self.subTest(sample_id=sid):
                with self.assertRaises(HTTPException) as ctx:
                    predict_and_advise(PredictAndAdviseRequest(sample_id=sid, parameters=bad_params))
                self.assertEqual(ctx.exception.status_code, 422)

    def test_07_model_loading_error_surfaces_cleanly_as_500(self) -> None:
        with patch("src.stage4_inference_wqi.predict_sample", side_effect=FileNotFoundError("rf_tuned.joblib missing")):
            with self.assertRaises(HTTPException) as ctx:
                predict_and_advise(
                    PredictAndAdviseRequest(
                        sample_id="SYNTH_MODEL_ERR",
                        parameters=_demo_raw_sample(),
                        units=_demo_units(),
                    )
                )
            self.assertEqual(ctx.exception.status_code, 500)
            self.assertIn("rf_tuned.joblib", ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()
