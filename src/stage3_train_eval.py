"""Stage 3: Random Forest & XGBoost Baseline, Tuning, Evaluation & Artifact Export."""

import argparse
import json
from pathlib import Path
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from xgboost import XGBClassifier

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
REPORT_PATH = REPORTS_DIR / "stage3_model_eval_report.md"
METRICS_JSON_PATH = REPORTS_DIR / "stage3_metrics.json"

RANDOM_STATE = 42
FEATURE_COLS = [
    "ph",
    "Hardness",
    "Solids",
    "Chloramines",
    "Sulfate",
    "Conductivity",
    "Organic_carbon",
    "Trihalomethanes",
    "Turbidity",
]
TARGET_COL = "Potability"


def evaluate_model(model, X: pd.DataFrame, y: pd.Series) -> dict:
    """Compute classification metrics for a fitted model."""
    y_pred = model.predict(X)
    y_prob = model.predict_proba(X)[:, 1]
    return {
        "accuracy": round(float(accuracy_score(y, y_pred)), 4),
        "precision": round(float(precision_score(y, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y, y_prob)), 4),
    }


def save_confusion_matrix(model, X: pd.DataFrame, y: pd.Series, title: str, out_path: Path) -> None:
    """Plot and save confusion matrix PNG."""
    cm = confusion_matrix(y, model.predict(X))
    fig, ax = plt.subplots(figsize=(5, 4))
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["Non-Potable (0)", "Potable (1)"])
    disp.plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def save_feature_importance(importances: np.ndarray, feature_names: list[str], title: str, out_path: Path) -> None:
    """Plot and save horizontal feature importance bar chart."""
    order = np.argsort(importances)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh([feature_names[i] for i in order], importances[order], color="#2b7bba")
    ax.set_xlabel("Importance")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def run_training_and_eval(
    processed_dir: Path | str = PROCESSED_DIR,
    models_dir: Path | str = MODELS_DIR,
    reports_dir: Path | str = REPORTS_DIR,
    *,
    n_iter: int = 15,
    cv_splits: int = 5,
    n_jobs: int = 1,
) -> dict:
    """Train baseline & tuned RF and XGBoost models, evaluate, and export artifacts."""
    resolved_processed = Path(processed_dir)
    resolved_models = Path(models_dir)
    resolved_reports = Path(reports_dir)
    figures_dir = resolved_reports / "figures"
    report_path = resolved_reports / "stage3_model_eval_report.md"
    metrics_json_path = resolved_reports / "stage3_metrics.json"

    train_df = pd.read_csv(resolved_processed / "train.csv")
    val_df = pd.read_csv(resolved_processed / "val.csv")
    test_df = pd.read_csv(resolved_processed / "test.csv")

    X_train, y_train = train_df[FEATURE_COLS], train_df[TARGET_COL]
    X_val, y_val = val_df[FEATURE_COLS], val_df[TARGET_COL]
    X_test, y_test = test_df[FEATURE_COLS], test_df[TARGET_COL]

    neg_count = int((y_train == 0).sum())
    pos_count = int((y_train == 1).sum())
    if pos_count == 0 or neg_count == 0:
        raise ValueError("Training split must contain both classes (0 and 1).")
    scale_pos = round(neg_count / pos_count, 4)

    cv = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=RANDOM_STATE)

    # 1. Baseline models
    rf_base = RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=n_jobs)
    rf_base.fit(X_train, y_train)

    xgb_base = XGBClassifier(random_state=RANDOM_STATE, eval_metric="logloss", n_jobs=n_jobs)
    xgb_base.fit(X_train, y_train)

    # 2. Hyperparameter tuning (strictly on train_df via StratifiedKFold)
    rf_param_dist = {
        "n_estimators": [150, 250, 400],
        "max_depth": [None, 10, 15, 20],
        "min_samples_split": [2, 5, 10],
        "min_samples_leaf": [1, 2, 4],
        "class_weight": [None, "balanced"],
    }
    rf_search = RandomizedSearchCV(
        RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=n_jobs),
        param_distributions=rf_param_dist,
        n_iter=n_iter,
        scoring="roc_auc",
        cv=cv,
        random_state=RANDOM_STATE,
        n_jobs=1,
    )
    rf_search.fit(X_train, y_train)
    rf_tuned = rf_search.best_estimator_

    xgb_param_dist = {
        "n_estimators": [150, 250, 400],
        "max_depth": [3, 5, 7, 9],
        "learning_rate": [0.03, 0.05, 0.1, 0.15],
        "subsample": [0.8, 0.9, 1.0],
        "colsample_bytree": [0.8, 0.9, 1.0],
        "scale_pos_weight": [1.0, scale_pos],
    }
    xgb_search = RandomizedSearchCV(
        XGBClassifier(random_state=RANDOM_STATE, eval_metric="logloss", n_jobs=n_jobs),
        param_distributions=xgb_param_dist,
        n_iter=n_iter,
        scoring="roc_auc",
        cv=cv,
        random_state=RANDOM_STATE,
        n_jobs=1,
    )
    xgb_search.fit(X_train, y_train)
    xgb_tuned = xgb_search.best_estimator_

    models = {
        "RF_Baseline": rf_base,
        "RF_Tuned": rf_tuned,
        "XGB_Baseline": xgb_base,
        "XGB_Tuned": xgb_tuned,
    }

    # 3. Evaluate on val & test
    results = {}
    for name, mdl in models.items():
        results[name] = {
            "val": evaluate_model(mdl, X_val, y_val),
            "test": evaluate_model(mdl, X_test, y_test),
        }

    # Select best model prioritizing validation F1, then accuracy, then ROC-AUC
    best_name = max(
        models.keys(),
        key=lambda k: (
            results[k]["val"]["f1"],
            results[k]["val"]["accuracy"],
            results[k]["val"]["roc_auc"],
        ),
    )
    best_model = models[best_name]

    # 4. Save models
    resolved_models.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf_base, resolved_models / "rf_baseline.joblib")
    joblib.dump(rf_tuned, resolved_models / "rf_tuned.joblib")
    joblib.dump(xgb_base, resolved_models / "xgb_baseline.joblib")
    joblib.dump(xgb_tuned, resolved_models / "xgb_tuned.joblib")
    joblib.dump(best_model, resolved_models / "best_model.joblib")

    # 5. Save plots
    figures_dir.mkdir(parents=True, exist_ok=True)
    save_confusion_matrix(
        rf_tuned, X_test, y_test,
        "Random Forest (Tuned) — Test Confusion Matrix",
        figures_dir / "rf_tuned_confusion_matrix.png",
    )
    save_confusion_matrix(
        xgb_tuned, X_test, y_test,
        "XGBoost (Tuned) — Test Confusion Matrix",
        figures_dir / "xgb_tuned_confusion_matrix.png",
    )
    save_feature_importance(
        rf_tuned.feature_importances_, FEATURE_COLS,
        "Random Forest (Tuned) — Feature Importance",
        figures_dir / "rf_tuned_feature_importance.png",
    )
    save_feature_importance(
        xgb_tuned.feature_importances_, FEATURE_COLS,
        "XGBoost (Tuned) — Feature Importance",
        figures_dir / "xgb_tuned_feature_importance.png",
    )

    # 6. Save metrics JSON
    payload = {
        "best_model": best_name,
        "best_model_selection_metric": "validation (f1, accuracy, roc_auc)",
        "rf_best_params": rf_search.best_params_,
        "xgb_best_params": xgb_search.best_params_,
        "metrics": results,
    }
    resolved_reports.mkdir(parents=True, exist_ok=True)
    metrics_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # 7. Write Markdown report
    lines = [
        "# HydroSense — Stage 3 Model Training & Evaluation Report",
        "",
        f"**Best Model (by Validation F1 / Accuracy / ROC-AUC):** `{best_name}`",
        "",
        f"## 1. Validation Set (`val.csv`, n={len(val_df):,}) Comparison",
        "",
        "| Model | Accuracy | Precision | Recall | F1-score | ROC-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name in models:
        m = results[name]["val"]
        lines.append(f"| `{name}` | {m['accuracy']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['roc_auc']} |")

    lines += [
        "",
        f"## 2. Test Set (`test.csv`, n={len(test_df):,}) Comparison",
        "",
        "| Model | Accuracy | Precision | Recall | F1-score | ROC-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name in models:
        m = results[name]["test"]
        lines.append(f"| `{name}` | {m['accuracy']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['roc_auc']} |")

    lines += [
        "",
        "## 3. Tuned Hyperparameters",
        "",
        "### Random Forest (`RF_Tuned`)",
        f"```json\n{json.dumps(rf_search.best_params_, indent=2)}\n```",
        "",
        "### XGBoost (`XGB_Tuned`)",
        f"```json\n{json.dumps(xgb_search.best_params_, indent=2)}\n```",
        "",
        "## 4. Saved Artifacts",
        "",
        f"- Models: `{resolved_models}` (`rf_baseline.joblib`, `rf_tuned.joblib`, `xgb_baseline.joblib`, `xgb_tuned.joblib`, `best_model.joblib`)",
        f"- Metrics JSON: `{metrics_json_path}`",
        f"- Figures: `{figures_dir}` (`rf_tuned_confusion_matrix.png`, `xgb_tuned_confusion_matrix.png`, `rf_tuned_feature_importance.png`, `xgb_tuned_feature_importance.png`)",
    ]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HydroSense model training & evaluation")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--models-dir", type=Path, default=MODELS_DIR)
    parser.add_argument("--reports-dir", type=Path, default=REPORTS_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    out = run_training_and_eval(
        processed_dir=args.processed_dir,
        models_dir=args.models_dir,
        reports_dir=args.reports_dir,
    )
    print(f"Best model: {out['best_model']}")
    for k, v in out["metrics"].items():
        print(f"{k:12s} | val F1={v['val']['f1']} | val ROC-AUC={v['val']['roc_auc']} | test ROC-AUC={v['test']['roc_auc']} | test F1={v['test']['f1']}")
