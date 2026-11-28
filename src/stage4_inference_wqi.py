"""Stage 4: Unified Inference, WQI Integration & AI Advisory Payload Builder."""

import argparse
from collections.abc import Mapping
from functools import lru_cache
import json
from pathlib import Path
import sys
import joblib
import pandas as pd

if __package__:
    from .stage2_preprocess import (
        FEATURE_COLS,
        WQI_FLAG_COLS,
        compute_wqi_flags,
        validate_physicochemical_df,
    )
else:
    _SRC_DIR = Path(__file__).resolve().parent
    if str(_SRC_DIR) not in sys.path:
        sys.path.insert(0, str(_SRC_DIR))
    from stage2_preprocess import (
        FEATURE_COLS,
        WQI_FLAG_COLS,
        compute_wqi_flags,
        validate_physicochemical_df,
    )

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
TEST_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "test.csv"
SAMPLE_OUTPUT_PATH = PROJECT_ROOT / "reports" / "stage4_sample_inference.json"

WHO_BIS_RULES = [
    ("ph", "ph_out_of_who_range", "6.5 - 8.5", "pH Neutralization"),
    ("Solids", "solids_above_500", "<= 500 mg/L", "Reverse Osmosis / TDS Reduction"),
    ("Chloramines", "chloramines_above_4", "<= 4.0 mg/L", "Dechlorination / Activated Carbon"),
    ("Sulfate", "sulfate_above_250", "<= 250 mg/L", "Sulfate Removal (RO / Ion Exchange)"),
    ("Trihalomethanes", "trihalomethanes_above_80", "<= 80 ug/L", "Activated Carbon / Disinfection Byproduct Control"),
    ("Turbidity", "turbidity_above_5", "<= 5.0 NTU", "Coagulation, Flocculation & Filtration"),
]


@lru_cache(maxsize=8)
def _load_model_cached(models_dir_str: str, model_name: str):
    model_path = Path(models_dir_str) / model_name
    if not model_path.exists():
        raise FileNotFoundError(f"Serialized model artifact not found: '{model_path}'")
    return joblib.load(model_path)


def _load_model(model_name: str, models_dir: Path | str = MODELS_DIR):
    """Load a serialized model artifact with per-directory caching."""
    return _load_model_cached(str(Path(models_dir).resolve()), model_name)


def clear_model_cache() -> None:
    """Clear the cached joblib model objects."""
    _load_model_cached.cache_clear()


def compute_wqi_score(df: pd.DataFrame) -> tuple[list[float], list[str]]:
    """Compute 0-100 WQI score and status from WHO/BIS parameter ratios."""
    validated = validate_physicochemical_df(
        df,
        required_cols=WQI_FLAG_COLS,
        check_ph_bounds=True,
        check_non_negative=True,
    )
    if validated.empty:
        return [], []

    scores: list[float] = []
    statuses: list[str] = []
    for _, row in validated.iterrows():
        penalties = [
            min(abs(float(row["ph"]) - 7.0) / 1.5, 2.0),
            min(float(row["Solids"]) / 500.0, 2.0),
            min(float(row["Chloramines"]) / 4.0, 2.0),
            min(float(row["Sulfate"]) / 250.0, 2.0),
            min(float(row["Trihalomethanes"]) / 80.0, 2.0),
            min(float(row["Turbidity"]) / 5.0, 2.0),
        ]
        avg_ratio = sum(penalties) / len(penalties)
        wqi = round(max(0.0, min(100.0, 100.0 - (avg_ratio - 0.5) * 50.0)), 2)
        if wqi >= 80:
            status = "Excellent"
        elif wqi >= 65:
            status = "Good"
        elif wqi >= 50:
            status = "Poor"
        elif wqi >= 35:
            status = "Very Poor"
        else:
            status = "Unsuitable"
        scores.append(wqi)
        statuses.append(status)
    return scores, statuses


def predict_batch(
    df: pd.DataFrame,
    include_xgb: bool = True,
    models_dir: Path | str = MODELS_DIR,
) -> list[dict]:
    """Run potability inference, WQI scoring, and WHO/BIS advisory checks on a DataFrame."""
    validated = validate_physicochemical_df(
        df,
        required_cols=FEATURE_COLS,
        check_ph_bounds=True,
        check_non_negative=True,
    )
    if validated.empty:
        return []

    rf_model = _load_model("rf_tuned.joblib", models_dir=models_dir)
    xgb_model = _load_model("xgb_tuned.joblib", models_dir=models_dir) if include_xgb else None

    X = validated[FEATURE_COLS]
    rf_preds = rf_model.predict(X)
    rf_probs = rf_model.predict_proba(X)[:, 1]
    xgb_probs = xgb_model.predict_proba(X)[:, 1] if xgb_model is not None else None

    flags_df = compute_wqi_flags(validated)
    wqi_scores, wqi_statuses = compute_wqi_score(validated)

    results: list[dict] = []
    for idx in range(len(validated)):
        row = validated.iloc[idx]
        row_flags = flags_df.iloc[idx]
        flagged_params = []
        treatments = []
        for param, flag_col, limit_str, treatment in WHO_BIS_RULES:
            if bool(row_flags[flag_col]):
                flagged_params.append({
                    "parameter": param,
                    "value": round(float(row[param]), 4),
                    "who_bis_limit": limit_str,
                })
                if treatment not in treatments:
                    treatments.append(treatment)

        pred_val = int(rf_preds[idx])
        payload = {
            "potability_pred": pred_val,
            "potability_label": "Potable" if pred_val == 1 else "Non-Potable",
            "potability_proba": round(float(rf_probs[idx]), 4),
            "wqi_score": wqi_scores[idx],
            "wqi_status": wqi_statuses[idx],
            "wqi_flags": {col: bool(row_flags[col]) for col in flags_df.columns},
            "flagged_parameters": flagged_params,
            "treatment_recommendations": treatments,
        }
        if xgb_probs is not None:
            payload["xgb_potability_proba"] = round(float(xgb_probs[idx]), 4)
        results.append(payload)
    return results


def predict_sample(
    sample: Mapping[str, float | int],
    include_xgb: bool = True,
    models_dir: Path | str = MODELS_DIR,
) -> dict:
    """Run potability inference and advisory payload generation for a single sample dict."""
    if not isinstance(sample, Mapping):
        raise TypeError(f"Expected sample mapping/dict, got {type(sample).__name__}.")
    if not sample:
        raise ValueError("Sample dictionary cannot be empty.")

    df = pd.DataFrame([dict(sample)])
    return predict_batch(df, include_xgb=include_xgb, models_dir=models_dir)[0]


def run_smoke_test(
    test_csv_path: Path | str = TEST_CSV_PATH,
    sample_output_path: Path | str = SAMPLE_OUTPUT_PATH,
    models_dir: Path | str = MODELS_DIR,
    *,
    save_output: bool = True,
) -> list[dict]:
    """Run inference on test.csv samples and synthetic edge-case samples."""
    resolved_test = Path(test_csv_path)
    if not resolved_test.exists():
        raise FileNotFoundError(f"Processed test CSV not found: '{resolved_test}'")

    test_df = pd.read_csv(resolved_test)
    potable_row = test_df[test_df["Potability"] == 1].iloc[0][FEATURE_COLS].to_dict()
    non_potable_row = test_df[test_df["Potability"] == 0].iloc[0][FEATURE_COLS].to_dict()

    edge_cases = [
        ("test_csv_potable", potable_row),
        ("test_csv_non_potable", non_potable_row),
        ("synthetic_extreme_acidic_ph", {
            "ph": 3.2, "Hardness": 180.0, "Solids": 18500.0, "Chloramines": 6.5,
            "Sulfate": 310.0, "Conductivity": 410.0, "Organic_carbon": 12.0,
            "Trihalomethanes": 65.0, "Turbidity": 3.5,
        }),
        ("synthetic_high_turbidity_tds", {
            "ph": 7.2, "Hardness": 240.0, "Solids": 45000.0, "Chloramines": 8.5,
            "Sulfate": 410.0, "Conductivity": 620.0, "Organic_carbon": 18.0,
            "Trihalomethanes": 95.0, "Turbidity": 6.4,
        }),
        ("synthetic_borderline_clean", {
            "ph": 7.1, "Hardness": 150.0, "Solids": 480.0, "Chloramines": 3.5,
            "Sulfate": 210.0, "Conductivity": 350.0, "Organic_carbon": 10.0,
            "Trihalomethanes": 55.0, "Turbidity": 2.1,
        }),
    ]

    outputs = []
    for label, sample in edge_cases:
        res = predict_sample(sample, include_xgb=True, models_dir=models_dir)
        outputs.append({"sample_name": label, "input": sample, "output": res})

    if save_output:
        resolved_out = Path(sample_output_path)
        resolved_out.parent.mkdir(parents=True, exist_ok=True)
        resolved_out.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    return outputs


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HydroSense Stage 4 WQI & ML inference")
    parser.add_argument("--test-csv", type=Path, default=TEST_CSV_PATH)
    parser.add_argument("--output", type=Path, default=SAMPLE_OUTPUT_PATH)
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--no-save", action="store_true", help="Do not overwrite sample JSON report")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    smoke_results = run_smoke_test(
        test_csv_path=args.test_csv,
        sample_output_path=args.output,
        models_dir=args.models_dir,
        save_output=not args.no_save,
    )
    for item in smoke_results:
        out = item["output"]
        print(
            f"{item['sample_name']:28s} | pred={out['potability_label']:11s} "
            f"(p={out['potability_proba']:.4f}, xgb_p={out['xgb_potability_proba']:.4f}) "
            f"| WQI={out['wqi_score']} ({out['wqi_status']}) | flags={len(out['flagged_parameters'])}"
        )
    if not args.no_save:
        print(f"Sample inference saved to: {args.output}")
