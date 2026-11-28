"""Tests for HydroSense Stage 1 dataset loading and audit."""

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from src.stage1_load_audit import REQUIRED_COLS, resolve_dataset_path, run_audit


def _make_sample_raw_csv(path: Path) -> Path:
    rng = np.random.default_rng(42)
    n = 20
    df = pd.DataFrame({
        "ph": rng.uniform(5.5, 9.0, n),
        "Hardness": rng.uniform(120.0, 260.0, n),
        "Solids": rng.uniform(8000.0, 32000.0, n),
        "Chloramines": rng.uniform(3.0, 9.5, n),
        "Sulfate": rng.uniform(220.0, 390.0, n),
        "Conductivity": rng.uniform(280.0, 580.0, n),
        "Organic_carbon": rng.uniform(7.0, 20.0, n),
        "Trihalomethanes": rng.uniform(35.0, 95.0, n),
        "Turbidity": rng.uniform(2.0, 5.8, n),
        "Potability": ([0, 1] * 10),
    })
    # Add 1 exact duplicate, 1 missing reading, 1 invalid pH, and 1 negative value
    df.loc[len(df)] = df.iloc[0]
    df.loc[1, "Sulfate"] = np.nan
    df.loc[2, "ph"] = 14.8
    df.loc[3, "Turbidity"] = -0.5
    df.to_csv(path, index=False)
    return path


def test_run_audit_generates_report_and_summary(tmp_path: Path) -> None:
    csv_path = _make_sample_raw_csv(tmp_path / "raw.csv")
    report_path = tmp_path / "reports" / "audit.md"

    summary = run_audit(dataset_path=csv_path, report_path=report_path)

    assert summary["shape"] == (21, len(REQUIRED_COLS))
    assert summary["duplicates"] == 1
    assert summary["missing"]["Missing Count"]["Sulfate"] == 1
    assert report_path.exists()

    report_text = report_path.read_text(encoding="utf-8")
    assert "HydroSense — Stage 1 Dataset Audit Report" in report_text
    assert "| ph outside [0, 14] | 1 |" in report_text
    assert "| Turbidity < 0 (negative) | 1 |" in report_text


def test_run_audit_rejects_missing_and_invalid_inputs(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        resolve_dataset_path(tmp_path / "does_not_exist.csv")

    empty_csv = tmp_path / "empty.csv"
    pd.DataFrame(columns=REQUIRED_COLS).to_csv(empty_csv, index=False)
    with pytest.raises(ValueError, match="empty"):
        run_audit(dataset_path=empty_csv, report_path=tmp_path / "r1.md")

    bad_schema = tmp_path / "bad_schema.csv"
    pd.DataFrame({"ph": [7.0], "Potability": [1]}).to_csv(bad_schema, index=False)
    with pytest.raises(ValueError, match="missing required columns"):
        run_audit(dataset_path=bad_schema, report_path=tmp_path / "r2.md")
