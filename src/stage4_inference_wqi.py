"""Stage 4: Unified Inference, WQI Integration & AI Advisory Payload Builder."""

import json
from pathlib import Path
import sys
import joblib
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from stage2_preprocess import FEATURE_COLS, compute_wqi_flags

MODELS_DIR = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\models")
TEST_CSV_PATH = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\data\processed\test.csv")
SAMPLE_OUTPUT_PATH = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\reports\stage4_sample_inference.json")

WHO_BIS_RULES = [
    ("ph", "ph_out_of_who_range", "6.5 - 8.5", "pH Neutralization"),
    ("Solids", "solids_above_500", "<= 500 mg/L", "Reverse Osmosis / TDS Reduction"),
    ("Chloramines", "chloramines_above_4", "<= 4.0 mg/L", "Dechlorination / Activated Carbon"),
    ("Sulfate", "sulfate_above_250", "<= 250 mg/L", "Sulfate Removal (RO / Ion Exchange)"),
    ("Trihalomethanes", "trihalomethanes_above_80", "<= 80 ug/L", "Activated Carbon / Disinfection Byproduct Control"),
    ("Turbidity", "turbidity_above_5", "<= 5.0 NTU", "Coagulation, Flocculation & Filtration"),
]


def _load_model(model_name: str):
    return joblib.load(MODELS_DIR / model_name)


def compute_wqi_score(df: pd.DataFrame) -> tuple[list[float], list[str]]:
    """Compute 0-100 WQI score and status from WHO/BIS parameter ratios."""
    scores, statuses = [], []
    for _, row in df.iterrows():
        penalties = [
            min(abs(row["ph"] - 7.0) / 1.5, 2.0),
            min(row["Solids"] / 500.0, 2.0),
            min(row["Chloramines"] / 4.0, 2.0),
            min(row["Sulfate"] / 250.0, 2.0),
            min(row["Trihalomethanes"] / 80.0, 2.0),
            min(row["Turbidity"] / 5.0, 2.0),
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


def predict_batch(df: pd.DataFrame, include_xgb: bool = True) -> list[dict]:
    """Run potability inference, WQI scoring, and WHO/BIS advisory checks on a DataFrame."""
    rf_model = _load_model("rf_tuned.joblib")
    xgb_model = _load_model("xgb_tuned.joblib") if include_xgb else None

    X = df[FEATURE_COLS]
    rf_preds = rf_model.predict(X)
    rf_probs = rf_model.predict_proba(X)[:, 1]
    xgb_probs = xgb_model.predict_proba(X)[:, 1] if xgb_model is not None else None

    flags_df = compute_wqi_flags(df)
    wqi_scores, wqi_statuses = compute_wqi_score(df)

    results = []
    for idx in range(len(df)):
        row = df.iloc[idx]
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

        payload = {
            "potability_pred": int(rf_preds[idx]),
            "potability_label": "Potable" if int(rf_preds[idx]) == 1 else "Non-Potable",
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


def predict_sample(sample: dict, include_xgb: bool = True) -> dict:
    """Run potability inference and advisory payload generation for a single sample dict."""
    df = pd.DataFrame([sample])[FEATURE_COLS]
    return predict_batch(df, include_xgb=include_xgb)[0]


def run_smoke_test() -> list[dict]:
    """Run inference on test.csv samples and synthetic edge-case samples."""
    test_df = pd.read_csv(TEST_CSV_PATH)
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
        res = predict_sample(sample, include_xgb=True)
        outputs.append({"sample_name": label, "input": sample, "output": res})

    SAMPLE_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SAMPLE_OUTPUT_PATH.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    return outputs


if __name__ == "__main__":
    smoke_results = run_smoke_test()
    for item in smoke_results:
        out = item["output"]
        print(
            f"{item['sample_name']:28s} | pred={out['potability_label']:11s} "
            f"(p={out['potability_proba']:.4f}, xgb_p={out['xgb_potability_proba']:.4f}) "
            f"| WQI={out['wqi_score']} ({out['wqi_status']}) | flags={len(out['flagged_parameters'])}"
        )
    print(f"Sample inference saved to: {SAMPLE_OUTPUT_PATH}")
