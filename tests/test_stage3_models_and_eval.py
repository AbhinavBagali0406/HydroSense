"""Tests for HydroSense trained ML artifacts and Stage 3 training/eval script."""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from src.stage3_train_eval import FEATURE_COLS, TARGET_COL, evaluate_model, run_training_and_eval

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
METRICS_JSON_PATH = PROJECT_ROOT / "reports" / "stage3_metrics.json"


def test_saved_models_match_reported_metrics() -> None:
    val_df = pd.read_csv(PROCESSED_DIR / "val.csv")
    test_df = pd.read_csv(PROCESSED_DIR / "test.csv")
    metrics = json.loads(METRICS_JSON_PATH.read_text(encoding="utf-8"))["metrics"]

    model_files = {
        "RF_Baseline": "rf_baseline.joblib",
        "RF_Tuned": "rf_tuned.joblib",
        "XGB_Baseline": "xgb_baseline.joblib",
        "XGB_Tuned": "xgb_tuned.joblib",
    }
    for name, fname in model_files.items():
        mdl = joblib.load(MODELS_DIR / fname)
        assert evaluate_model(mdl, val_df[FEATURE_COLS], val_df[TARGET_COL]) == metrics[name]["val"]
        assert evaluate_model(mdl, test_df[FEATURE_COLS], test_df[TARGET_COL]) == metrics[name]["test"]

    rf_tuned = joblib.load(MODELS_DIR / "rf_tuned.joblib")
    best_model = joblib.load(MODELS_DIR / "best_model.joblib")
    X_test = test_df[FEATURE_COLS]
    assert np.array_equal(rf_tuned.predict(X_test), best_model.predict(X_test))
    assert np.allclose(rf_tuned.predict_proba(X_test), best_model.predict_proba(X_test))


def test_run_training_and_eval_smoke_in_temp_dir(tmp_path: Path) -> None:
    proc_dir = tmp_path / "processed"
    proc_dir.mkdir(parents=True)
    for split, n_rows in (("train", 120), ("val", 40), ("test", 40)):
        df = pd.read_csv(PROCESSED_DIR / f"{split}.csv").iloc[:n_rows].copy()
        df.to_csv(proc_dir / f"{split}.csv", index=False)

    models_dir = tmp_path / "models"
    reports_dir = tmp_path / "reports"
    payload = run_training_and_eval(
        processed_dir=proc_dir,
        models_dir=models_dir,
        reports_dir=reports_dir,
        n_iter=2,
        cv_splits=2,
    )

    assert payload["best_model"] in {"RF_Baseline", "RF_Tuned", "XGB_Baseline", "XGB_Tuned"}
    for fname in ("rf_baseline.joblib", "rf_tuned.joblib", "xgb_baseline.joblib", "xgb_tuned.joblib", "best_model.joblib"):
        assert (models_dir / fname).exists()
    for fig in (
        "rf_tuned_confusion_matrix.png",
        "xgb_tuned_confusion_matrix.png",
        "rf_tuned_feature_importance.png",
        "xgb_tuned_feature_importance.png",
    ):
        assert (reports_dir / "figures" / fig).exists()
    assert (reports_dir / "stage3_metrics.json").exists()
    assert (reports_dir / "stage3_model_eval_report.md").exists()
