"""Tests for Stage 4 unified inference, WQI scoring, and Stage 3 integration contract."""

import json
from pathlib import Path
import subprocess
import sys
import numpy as np
import pandas as pd
import pytest

from src.stage4_inference_wqi import (
    FEATURE_COLS,
    MODELS_DIR,
    clear_model_cache,
    compute_wqi_score,
    predict_batch,
    predict_sample,
    run_smoke_test,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_JSON_PATH = PROJECT_ROOT / "reports" / "stage4_sample_inference.json"

CLEAN_SAMPLE = {
    "ph": 7.1,
    "Hardness": 150.0,
    "Solids": 480.0,
    "Chloramines": 3.5,
    "Sulfate": 210.0,
    "Conductivity": 350.0,
    "Organic_carbon": 10.0,
    "Trihalomethanes": 55.0,
    "Turbidity": 2.1,
}


def test_smoke_test_matches_saved_reference_json() -> None:
    expected = json.loads(SAMPLE_JSON_PATH.read_text(encoding="utf-8"))
    got = run_smoke_test(save_output=False)
    assert got == expected


def test_stage3_payload_contract_types_and_json_serializable() -> None:
    res = predict_sample(CLEAN_SAMPLE, include_xgb=True)
    expected_keys = {
        "potability_pred",
        "potability_label",
        "potability_proba",
        "xgb_potability_proba",
        "wqi_score",
        "wqi_status",
        "wqi_flags",
        "flagged_parameters",
        "treatment_recommendations",
    }
    assert set(res.keys()) == expected_keys
    assert isinstance(res["potability_pred"], int)
    assert res["potability_label"] in {"Potable", "Non-Potable"}
    assert isinstance(res["potability_proba"], float)
    assert 0.0 <= res["potability_proba"] <= 1.0
    assert isinstance(res["xgb_potability_proba"], float)
    assert isinstance(res["wqi_score"], float)
    assert 0.0 <= res["wqi_score"] <= 100.0
    assert isinstance(res["wqi_flags"], dict)
    assert all(isinstance(v, bool) for v in res["wqi_flags"].values())
    json.dumps(res)

    no_xgb = predict_sample(CLEAN_SAMPLE, include_xgb=False)
    assert "xgb_potability_proba" not in no_xgb


def test_stage3_accepts_integers_extra_fields_and_empty_batch() -> None:
    int_sample = {k: int(round(v)) for k, v in CLEAN_SAMPLE.items()}
    int_sample["sample_id"] = "S-101"
    int_sample["Potability"] = 1
    res = predict_sample(int_sample)
    assert res["wqi_status"] == "Excellent"

    empty_df = pd.DataFrame(columns=FEATURE_COLS)
    assert predict_batch(empty_df) == []
    assert compute_wqi_score(empty_df) == ([], [])


def test_predict_batch_matches_single_predictions() -> None:
    polluted_sample = {
        "ph": 3.2,
        "Hardness": 180.0,
        "Solids": 18500.0,
        "Chloramines": 6.5,
        "Sulfate": 310.0,
        "Conductivity": 410.0,
        "Organic_carbon": 12.0,
        "Trihalomethanes": 65.0,
        "Turbidity": 3.5,
    }
    batch_df = pd.DataFrame([CLEAN_SAMPLE, polluted_sample])
    batch_out = predict_batch(batch_df)
    assert batch_out[0] == predict_sample(CLEAN_SAMPLE)
    assert batch_out[1] == predict_sample(polluted_sample)


def test_wqi_score_all_status_tiers() -> None:
    samples = pd.DataFrame([
        {"ph": 7.0, "Solids": 100.0, "Chloramines": 1.0, "Sulfate": 50.0, "Trihalomethanes": 10.0, "Turbidity": 0.5},
        {"ph": 8.5, "Solids": 500.0, "Chloramines": 4.0, "Sulfate": 250.0, "Trihalomethanes": 80.0, "Turbidity": 5.0},
        {"ph": 4.0, "Solids": 750.0, "Chloramines": 6.0, "Sulfate": 350.0, "Trihalomethanes": 100.0, "Turbidity": 6.0},
        {"ph": 4.5, "Solids": 800.0, "Chloramines": 6.5, "Sulfate": 400.0, "Trihalomethanes": 125.0, "Turbidity": 7.5},
        {"ph": 2.0, "Solids": 1500.0, "Chloramines": 10.0, "Sulfate": 600.0, "Trihalomethanes": 200.0, "Turbidity": 12.0},
    ])
    scores, statuses = compute_wqi_score(samples)
    assert statuses == ["Excellent", "Good", "Poor", "Very Poor", "Unsuitable"]
    assert all(0.0 <= s <= 100.0 for s in scores)


def test_validation_rejects_bad_stage3_inputs() -> None:
    with pytest.raises(TypeError):
        predict_sample(["not", "a", "dict"])  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="empty"):
        predict_sample({})

    missing_key = dict(CLEAN_SAMPLE)
    missing_key.pop("Solids")
    with pytest.raises(ValueError, match="Missing required feature columns"):
        predict_sample(missing_key)

    for field, bad_val in (
        ("ph", np.nan),
        ("ph", None),
        ("Solids", np.inf),
        ("ph", -0.1),
        ("ph", 14.1),
        ("Turbidity", -1.0),
        ("Hardness", "invalid"),
    ):
        bad_sample = dict(CLEAN_SAMPLE)
        bad_sample[field] = bad_val  # type: ignore[assignment]
        with pytest.raises(ValueError):
            predict_sample(bad_sample)

    with pytest.raises(ValueError):
        compute_wqi_score(pd.DataFrame([{"ph": np.nan, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0}]))


def test_model_cache_and_missing_models_dir(tmp_path: Path) -> None:
    clear_model_cache()
    res1 = predict_sample(CLEAN_SAMPLE, models_dir=MODELS_DIR)
    res2 = predict_sample(CLEAN_SAMPLE, models_dir=MODELS_DIR)
    assert res1 == res2

    with pytest.raises(FileNotFoundError):
        predict_sample(CLEAN_SAMPLE, models_dir=tmp_path)


def test_stage4_cli_execution_no_save(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "src" / "stage4_inference_wqi.py"), "--no-save"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "test_csv_potable" in proc.stdout
    assert "synthetic_borderline_clean" in proc.stdout
