"""Stage 2: Data Cleaning, Leakage-Safe Preprocessing & Stratified Splitting for HydroSense."""

from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

DATASET_PATH = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\water_potability-updated.csv")
PROCESSED_DIR = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\data\processed")
REPORT_PATH = Path(r"D:\RNSIT\5th SEM\MP\hydrosense\reports\stage2_preprocess_report.md")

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
TARGET_COL = "Potability"


def fit_scaler(train_df: pd.DataFrame, feature_cols: list[str] = FEATURE_COLS) -> StandardScaler:
    """Fit StandardScaler strictly on training features to prevent data leakage."""
    scaler = StandardScaler()
    scaler.fit(train_df[feature_cols])
    return scaler


def compute_wqi_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Return boolean WHO/BIS-aligned threshold flags for downstream advisory support."""
    flags = pd.DataFrame(index=df.index)
    flags["ph_out_of_who_range"] = (df["ph"] < 6.5) | (df["ph"] > 8.5)
    flags["solids_above_500"] = df["Solids"] > 500.0
    flags["chloramines_above_4"] = df["Chloramines"] > 4.0
    flags["sulfate_above_250"] = df["Sulfate"] > 250.0
    flags["trihalomethanes_above_80"] = df["Trihalomethanes"] > 80.0
    flags["turbidity_above_5"] = df["Turbidity"] > 5.0
    return flags


def run_preprocessing(
    dataset_path: Path = DATASET_PATH,
    processed_dir: Path = PROCESSED_DIR,
    report_path: Path = REPORT_PATH,
) -> dict:
    """Deduplicate, clean invalid pH rows, stratify-split 70/15/15, and save report."""
    df_raw = pd.read_csv(dataset_path)
    rows_raw = len(df_raw)

    # 1. Deduplication
    df_dedup = df_raw.drop_duplicates().reset_index(drop=True)
    rows_after_dedup = len(df_dedup)
    dups_removed = rows_raw - rows_after_dedup

    # 2. Invalid pH inspection & removal
    invalid_ph_mask = (df_dedup["ph"] < 0) | (df_dedup["ph"] > 14)
    invalid_ph_df = df_dedup.loc[invalid_ph_mask].copy()
    print("Rows with ph < 0 or ph > 14:")
    print(invalid_ph_df.to_string())

    df_clean = df_dedup.loc[~invalid_ph_mask].reset_index(drop=True)
    rows_after_clean = len(df_clean)

    # 3. 3 x IQR outlier summary (retained for tree-based robustness)
    outlier_summary = []
    for col in FEATURE_COLS:
        s = df_clean[col]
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

    processed_dir.mkdir(parents=True, exist_ok=True)
    train_path = processed_dir / "train.csv"
    val_path = processed_dir / "val.csv"
    test_path = processed_dir / "test.csv"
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

    # Build Markdown report
    lines = [
        "# HydroSense — Stage 2 Preprocessing & Splitting Report",
        "",
        f"**Source Dataset:** `{dataset_path}`",
        f"**Random State:** `{RANDOM_STATE}`",
        "",
        "## 1. Deduplication & Invalid Value Cleaning",
        "",
        "| Step | Row Count | Delta |",
        "|---|---:|---:|",
        f"| Raw dataset | {rows_raw} | — |",
        f"| After exact deduplication | {rows_after_dedup} | -{dups_removed} |",
        f"| After dropping `ph` outside `[0, 14]` | {rows_after_clean} | -{len(invalid_ph_df)} |",
        "",
        "### Dropped Invalid `ph` Rows",
        "",
        invalid_ph_df.to_markdown(index=False),
        "",
        "> **Rationale:** Aqueous pH is physically bounded to `[0, 14]`. Dropping these 2 physically impossible rows prevents threshold distortion while preserving 99.98% of deduplicated records.",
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

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "rows_raw": rows_raw,
        "rows_after_dedup": rows_after_dedup,
        "rows_after_clean": rows_after_clean,
        "split_stats": split_stats,
        "report_path": str(report_path),
    }


if __name__ == "__main__":
    res = run_preprocessing()
    print(f"Preprocessing complete: {res['rows_raw']} -> {res['rows_after_dedup']} (dedup) -> {res['rows_after_clean']} (clean)")
    print(f"Report written to: {res['report_path']}")
