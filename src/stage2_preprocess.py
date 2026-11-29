"""Stage 2: Data Cleaning, Leakage-Safe Preprocessing & Stratified Splitting for HydroSense."""

import argparse
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

if __package__:
    from .stage1_load_audit import resolve_dataset_path
else:
    _SRC_DIR = Path(__file__).resolve().parent
    if str(_SRC_DIR) not in sys.path:
        sys.path.insert(0, str(_SRC_DIR))
    from stage1_load_audit import resolve_dataset_path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = PROJECT_ROOT / "data" / "raw" / "water_potability-updated.csv"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_PATH = PROJECT_ROOT / "reports" / "stage2_preprocess_report.md"

RANDOM_STATE = 42
TRAIN_FRAC = 0.70
VAL_FRAC = 0.15
TEST_FRAC = 0.15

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
WQI_FLAG_COLS = (
    "ph",
    "Solids",
    "Chloramines",
    "Sulfate",
    "Trihalomethanes",
    "Turbidity",
)
TARGET_COL = "Potability"


def validate_physicochemical_df(
    df: pd.DataFrame,
    required_cols: list[str] | tuple[str, ...] = FEATURE_COLS,
    *,
    check_ph_bounds: bool = True,
    check_non_negative: bool = True,
) -> pd.DataFrame:
    """Validate required physicochemical columns, finite numeric values, and physical bounds."""
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"Expected a pandas DataFrame, got {type(df).__name__}.")

    cols = list(required_cols)
    missing = [col for col in cols if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required feature columns: {missing}")

    if df.empty:
        return pd.DataFrame(columns=cols, dtype=float)

    numeric_cols: dict[str, pd.Series] = {}
    for col in cols:
        series = df[col]
        if pd.api.types.is_bool_dtype(series) or (
            series.dtype == object and any(isinstance(v, bool) for v in series)
        ):
            raise ValueError(f"Column '{col}' must be numeric, not boolean.")
        try:
            numeric_cols[col] = pd.to_numeric(series, errors="raise").astype(float)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Column '{col}' contains non-numeric values.") from exc

    validated = pd.DataFrame(numeric_cols, index=df.index)

    arr = validated.to_numpy(dtype=float)
    non_finite_mask = ~np.isfinite(arr)
    if non_finite_mask.any():
        bad_cols = [col for idx, col in enumerate(cols) if non_finite_mask[:, idx].any()]
        raise ValueError(f"Missing (NaN) or non-finite values in columns: {bad_cols}")

    if check_non_negative:
        neg_cols = [col for col in cols if (validated[col] < 0.0).any()]
        if neg_cols:
            raise ValueError(f"Negative physicochemical values are invalid in columns: {neg_cols}")

    if check_ph_bounds and "ph" in validated.columns:
        ph_bad = (validated["ph"] < 0.0) | (validated["ph"] > 14.0)
        if ph_bad.any():
            raise ValueError("Invalid pH value outside physical range [0, 14].")

    return validated


def fit_imputer(train_df: pd.DataFrame, feature_cols: list[str] = FEATURE_COLS) -> SimpleImputer:
    """Fit median imputer strictly on training features to prevent data leakage."""
    imputer = SimpleImputer(strategy="median")
    imputer.fit(train_df[feature_cols])
    return imputer


def fit_scaler(train_df: pd.DataFrame, feature_cols: list[str] = FEATURE_COLS) -> StandardScaler:
    """Fit StandardScaler strictly on training features to prevent data leakage."""
    scaler = StandardScaler()
    scaler.fit(train_df[feature_cols])
    return scaler


def compute_wqi_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Return boolean WHO/BIS-aligned threshold flags for downstream advisory support."""
    validated = validate_physicochemical_df(
        df,
        required_cols=WQI_FLAG_COLS,
        check_ph_bounds=True,
        check_non_negative=True,
    )
    flags = pd.DataFrame(index=validated.index)
    flags["ph_out_of_who_range"] = (validated["ph"] < 6.5) | (validated["ph"] > 8.5)
    flags["solids_above_500"] = validated["Solids"] > 500.0
    flags["chloramines_above_4"] = validated["Chloramines"] > 4.0
    flags["sulfate_above_250"] = validated["Sulfate"] > 250.0
    flags["trihalomethanes_above_80"] = validated["Trihalomethanes"] > 80.0
    flags["turbidity_above_5"] = validated["Turbidity"] > 5.0
    return flags


def run_preprocessing(
    dataset_path: Path | str | None = None,
    processed_dir: Path | str = PROCESSED_DIR,
    report_path: Path | str = REPORT_PATH,
) -> dict:
    """Deduplicate, clean invalid values, stratify-split 70/15/15, impute if needed, and save report."""
    resolved_dataset = resolve_dataset_path(dataset_path)
    resolved_processed = Path(processed_dir)
    resolved_report = Path(report_path)

    df_raw = pd.read_csv(resolved_dataset)
    required = FEATURE_COLS + [TARGET_COL]
    missing_cols = [col for col in required if col not in df_raw.columns]
    if missing_cols:
        raise ValueError(f"Dataset is missing required columns: {missing_cols}")

    rows_raw = len(df_raw)

    # 1. Deduplication
    df_dedup = df_raw.drop_duplicates().reset_index(drop=True)
    rows_after_dedup = len(df_dedup)
    dups_removed = rows_raw - rows_after_dedup

    # 2. Invalid pH & negative reading inspection & removal
    invalid_ph_mask = (df_dedup["ph"] < 0) | (df_dedup["ph"] > 14)
    invalid_neg_mask = (df_dedup[FEATURE_COLS] < 0).any(axis=1)
    invalid_mask = invalid_ph_mask | invalid_neg_mask
    invalid_ph_df = df_dedup.loc[invalid_ph_mask].copy()
    if not invalid_ph_df.empty:
        print("Rows with ph < 0 or ph > 14:")
        print(invalid_ph_df.to_string())

    df_clean = df_dedup.loc[~invalid_mask].dropna(subset=[TARGET_COL]).reset_index(drop=True)
    df_clean[TARGET_COL] = df_clean[TARGET_COL].astype(int)
    rows_after_clean = len(df_clean)

    # 3. 3 x IQR outlier summary (retained for tree-based robustness)
    outlier_summary = []
    for col in FEATURE_COLS:
        s = df_clean[col].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        low, high = q1 - 3.0 * iqr, q3 + 3.0 * iqr
        cnt = int(((s < low) | (s > high)).sum())
        outlier_summary.append((col, round(low, 3), round(high, 3), cnt))

    # 4. Leakage-safe stratified split (70% train / 15% val / 15% test)
    train_df, temp_df = train_test_split(
        df_clean,
        test_size=(VAL_FRAC + TEST_FRAC),
        stratify=df_clean[TARGET_COL],
        random_state=RANDOM_STATE,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size=TEST_FRAC / (VAL_FRAC + TEST_FRAC),
        stratify=temp_df[TARGET_COL],
        random_state=RANDOM_STATE,
    )
    train_df = train_df.reset_index(drop=True)
    val_df = val_df.reset_index(drop=True)
    test_df = test_df.reset_index(drop=True)

    # 5. Leakage-safe train-only median imputation (no-op when zero NaNs are present)
    missing_imputed = int(
        train_df[FEATURE_COLS].isna().sum().sum()
        + val_df[FEATURE_COLS].isna().sum().sum()
        + test_df[FEATURE_COLS].isna().sum().sum()
    )
    if missing_imputed > 0:
        imputer = fit_imputer(train_df, FEATURE_COLS)
        for split_df in (train_df, val_df, test_df):
            split_df[FEATURE_COLS] = imputer.transform(split_df[FEATURE_COLS])

    resolved_processed.mkdir(parents=True, exist_ok=True)
    train_path = resolved_processed / "train.csv"
    val_path = resolved_processed / "val.csv"
    test_path = resolved_processed / "test.csv"
    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    test_df.to_csv(test_path, index=False)

    # Verify class proportions
    split_stats = []
    for name, split_df in [("train", train_df), ("val", val_df), ("test", test_df)]:
        n = len(split_df)
        c0 = int((split_df[TARGET_COL] == 0).sum())
        c1 = int((split_df[TARGET_COL] == 1).sum())
        split_stats.append((name, n, c0, round(c0 / n * 100, 2), c1, round(c1 / n * 100, 2)))

    invalid_table = (
        invalid_ph_df.to_markdown(index=False)
        if not invalid_ph_df.empty
        else "_No rows with `ph` outside `[0, 14]` were found._"
    )

    # Build Markdown report
    lines = [
        "# HydroSense — Stage 2 Preprocessing & Splitting Report",
        "",
        f"**Source Dataset:** `{resolved_dataset}`",
        f"**Random State:** `{RANDOM_STATE}`",
        "",
        "## 1. Deduplication & Invalid Value Cleaning",
        "",
        "| Step | Row Count | Delta |",
        "|---|---:|---:|",
        f"| Raw dataset | {rows_raw} | — |",
        f"| After exact deduplication | {rows_after_dedup} | -{dups_removed} |",
        f"| After dropping invalid `ph`/negative rows | {rows_after_clean} | -{rows_after_dedup - rows_after_clean} |",
        f"| Train-only median values imputed | {missing_imputed} | — |",
        "",
        "### Dropped Invalid `ph` Rows",
        "",
        invalid_table,
        "",
        "> **Rationale:** Aqueous pH is physically bounded to `[0, 14]`. Dropping impossible rows prevents threshold distortion while preserving clean records.",
        "",
        "## 2. Extreme Outliers (`3 × IQR` Rule — Retained)",
        "",
        "| Feature | Lower Bound | Upper Bound | Outlier Count |",
        "|---|---:|---:|---:|",
    ]
    for col, low, high, cnt in outlier_summary:
        lines.append(f"| `{col}` | {low} | {high} | {cnt} |")

    lines += [
        "",
        "> **Rationale:** `3 × IQR` outliers are retained because natural water chemistry exhibits valid extremes and tree-based models (Random Forest, XGBoost) are robust to monotonic feature outliers.",
        "",
        "## 3. Stratified Split Verification (70% / 15% / 15%)",
        "",
        "| Split | Total Rows | Class 0 (Non-Potable) | Class 0 % | Class 1 (Potable) | Class 1 % |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, n, c0, p0, c1, p1 in split_stats:
        lines.append(f"| `{name}` | {n} | {c0} | {p0}% | {c1} | {p1}% |")

    lines += [
        "",
        "## 4. Saved Processed Artifacts",
        "",
        f"- `{train_path}`",
        f"- `{val_path}`",
        f"- `{test_path}`",
    ]

    resolved_report.parent.mkdir(parents=True, exist_ok=True)
    resolved_report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "rows_raw": rows_raw,
        "rows_after_dedup": rows_after_dedup,
        "rows_after_clean": rows_after_clean,
        "missing_imputed": missing_imputed,
        "split_stats": split_stats,
        "report_path": str(resolved_report),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HydroSense Stage 2 preprocessing and stratified splitting")
    parser.add_argument("--dataset", type=Path, default=None, help="Path to raw water_potability CSV")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR, help="Output directory for splits")
    parser.add_argument("--report", type=Path, default=REPORT_PATH, help="Output Markdown report path")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    res = run_preprocessing(
        dataset_path=args.dataset,
        processed_dir=args.processed_dir,
        report_path=args.report,
    )
    print(f"Preprocessing complete: {res['rows_raw']} -> {res['rows_after_dedup']} (dedup) -> {res['rows_after_clean']} (clean)")
    print(f"Report written to: {res['report_path']}")
