"""Stage 1: Dataset Loading & Initial Audit for HydroSense."""

import argparse
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATASET_CANDIDATES = (
    PROJECT_ROOT / "data" / "raw" / "water_potability-updated.csv",
    PROJECT_ROOT / "water_potability-updated.csv",
)
DATASET_PATH = RAW_DATASET_CANDIDATES[0]
REPORT_PATH = PROJECT_ROOT / "reports" / "stage1_audit_report.md"

NON_NEGATIVE_COLS = [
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
REQUIRED_COLS = NON_NEGATIVE_COLS + ["Potability"]


def resolve_dataset_path(dataset_path: Path | str | None = None) -> Path:
    """Resolve raw dataset path cleanly across repo layouts or explicit overrides."""
    if dataset_path is not None:
        resolved = Path(dataset_path)
        if not resolved.exists():
            raise FileNotFoundError(
                f"Dataset CSV not found at '{resolved}'. Provide a valid path via --dataset or dataset_path."
            )
        return resolved

    for candidate in RAW_DATASET_CANDIDATES:
        if candidate.exists():
            return candidate

    searched = ", ".join(str(p) for p in RAW_DATASET_CANDIDATES)
    raise FileNotFoundError(
        f"Raw dataset 'water_potability-updated.csv' not found (searched: {searched}). "
        "Place the raw CSV in one of those paths or pass --dataset <path>. "
        "Note: pre-split train/val/test CSVs are already available under data/processed/."
    )


def run_audit(
    dataset_path: Path | str | None = None,
    report_path: Path | str = REPORT_PATH,
) -> dict:
    """Load dataset, run structural & domain sanity checks, and write markdown report."""
    resolved_dataset = resolve_dataset_path(dataset_path)
    resolved_report = Path(report_path)

    df = pd.read_csv(resolved_dataset)
    if df.empty:
        raise ValueError(f"Dataset CSV at '{resolved_dataset}' is empty.")
    missing_schema = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing_schema:
        raise ValueError(f"Dataset is missing required columns: {missing_schema}")

    n_rows, n_cols = df.shape

    # Missing values
    missing_counts = df.isna().sum()
    missing_pct = (missing_counts / n_rows * 100).round(2)
    missing_df = pd.DataFrame({
        "Missing Count": missing_counts,
        "Missing %": missing_pct,
    })

    # Duplicates
    dup_count = int(df.duplicated().sum())

    # Summary statistics
    desc_df = df.describe().T[["count", "mean", "std", "min", "25%", "50%", "75%", "max"]]

    # Target variable balance
    target_counts = df["Potability"].value_counts(dropna=False).sort_index()
    target_pct = (df["Potability"].value_counts(normalize=True, dropna=False).sort_index() * 100).round(2)
    target_df = pd.DataFrame({"Count": target_counts, "Percentage %": target_pct})

    # Domain / range sanity checks
    sanity_rows = []
    if "ph" in df.columns:
        ph_invalid = int(((df["ph"] < 0) | (df["ph"] > 14)).sum())
        sanity_rows.append(("ph outside [0, 14]", ph_invalid))

    for col in NON_NEGATIVE_COLS:
        if col in df.columns:
            neg_count = int((df[col] < 0).sum())
            sanity_rows.append((f"{col} < 0 (negative)", neg_count))

    # Extreme outliers via 3 * IQR rule
    outlier_rows = []
    for col in NON_NEGATIVE_COLS:
        if col in df.columns:
            s = df[col].dropna()
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            low, high = q1 - 3.0 * iqr, q3 + 3.0 * iqr
            n_out = int(((s < low) | (s > high)).sum())
            outlier_rows.append((col, round(low, 3), round(high, 3), n_out))

    # Build Markdown report
    lines = [
        "# HydroSense — Stage 1 Dataset Audit Report",
        "",
        f"**Dataset:** `{resolved_dataset}`",
        f"**Shape:** {n_rows} rows × {n_cols} columns",
        f"**Duplicate Rows:** {dup_count}",
        "",
        "## 1. Columns & Data Types",
        "",
        "| Column | Dtype |",
        "|---|---|",
    ]
    for col, dtype in df.dtypes.items():
        lines.append(f"| `{col}` | `{dtype}` |")

    lines += [
        "",
        "## 2. First 5 Rows",
        "",
        df.head(5).to_markdown(index=False),
        "",
        "## 3. Missing Values",
        "",
        missing_df.to_markdown(),
        "",
        "## 4. Summary Statistics",
        "",
        desc_df.round(4).to_markdown(),
        "",
        "## 5. Target Variable (`Potability`) Class Balance",
        "",
        target_df.to_markdown(),
        "",
        "## 6. Domain & Range Sanity Checks",
        "",
        "| Check | Count |",
        "|---|---|",
    ]
    for label, cnt in sanity_rows:
        lines.append(f"| {label} | {cnt} |")

    lines += [
        "",
        "### Extreme Outliers (3 × IQR Rule)",
        "",
        "| Feature | Lower Bound | Upper Bound | Extreme Outlier Count |",
        "|---|---:|---:|---:|",
    ]
    for col, low, high, n_out in outlier_rows:
        lines.append(f"| `{col}` | {low} | {high} | {n_out} |")

    resolved_report.parent.mkdir(parents=True, exist_ok=True)
    resolved_report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "shape": (n_rows, n_cols),
        "duplicates": dup_count,
        "missing": missing_df.to_dict(),
        "target": target_df.to_dict(),
        "report_path": str(resolved_report),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HydroSense Stage 1 dataset audit")
    parser.add_argument("--dataset", type=Path, default=None, help="Path to raw water_potability CSV")
    parser.add_argument("--report", type=Path, default=REPORT_PATH, help="Output Markdown report path")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    summary = run_audit(dataset_path=args.dataset, report_path=args.report)
    print(f"Audit complete: shape={summary['shape']}, duplicates={summary['duplicates']}")
    print(f"Report written to: {summary['report_path']}")
