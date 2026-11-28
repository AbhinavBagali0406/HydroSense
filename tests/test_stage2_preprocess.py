"""Tests for HydroSense Stage 2 preprocessing, imputation, splitting, and WQI flags."""

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from src.stage2_preprocess import (
    FEATURE_COLS,
    TARGET_COL,
    compute_wqi_flags,
    fit_imputer,
    fit_scaler,
    run_preprocessing,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def _make_raw_dataset(path: Path) -> Path:
    rng = np.random.default_rng(42)
    n = 80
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
        "Potability": ([0] * 48) + ([1] * 32),
    })
    # Add 2 exact duplicates, 1 pH > 14, 1 negative reading, and 2 missing values
    df = pd.concat([df, df.iloc[:2]], ignore_index=True)
    df.loc[4, "ph"] = 14.5
    df.loc[5, "Solids"] = -50.0
    df.loc[6, "Sulfate"] = np.nan
    df.loc[7, "Turbidity"] = np.nan
    df.to_csv(path, index=False)
    return path


def test_committed_processed_splits_integrity() -> None:
    splits = {name: pd.read_csv(PROCESSED_DIR / f"{name}.csv") for name in ("train", "val", "test")}
    assert len(splits["train"]) == 6068
    assert len(splits["val"]) == 1300
    assert len(splits["test"]) == 1301

    expected_cols = FEATURE_COLS + [TARGET_COL]
    for name, df in splits.items():
        assert list(df.columns) == expected_cols, f"Unexpected columns in {name}"
        assert df.isna().sum().sum() == 0
        assert df.duplicated().sum() == 0
        assert ((df["ph"] < 0) | (df["ph"] > 14)).sum() == 0
        assert (df[FEATURE_COLS] < 0).sum().sum() == 0
        assert set(df[TARGET_COL].unique()) == {0, 1}

    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        assert len(pd.merge(splits[a], splits[b], how="inner")) == 0
        assert len(pd.merge(splits[a][FEATURE_COLS], splits[b][FEATURE_COLS], how="inner")) == 0


def test_run_preprocessing_deduplicates_cleans_imputes_and_splits(tmp_path: Path) -> None:
    raw_csv = _make_raw_dataset(tmp_path / "raw.csv")
    proc_dir = tmp_path / "processed"
    report_path = tmp_path / "reports" / "preprocess.md"

    res = run_preprocessing(dataset_path=raw_csv, processed_dir=proc_dir, report_path=report_path)
    assert res["rows_raw"] == 82
    assert res["rows_after_dedup"] == 80
    assert res["rows_after_clean"] == 78
    assert res["missing_imputed"] == 2
    assert report_path.exists()

    train_df = pd.read_csv(proc_dir / "train.csv")
    val_df = pd.read_csv(proc_dir / "val.csv")
    test_df = pd.read_csv(proc_dir / "test.csv")
    assert len(train_df) + len(val_df) + len(test_df) == 78
    assert train_df.isna().sum().sum() == 0
    assert val_df.isna().sum().sum() == 0
    assert test_df.isna().sum().sum() == 0

    imputer = fit_imputer(train_df)
    assert len(imputer.statistics_) == len(FEATURE_COLS)
    scaler = fit_scaler(train_df)
    assert scaler.mean_.shape == (len(FEATURE_COLS),)


def test_compute_wqi_flags_boundaries_and_validation() -> None:
    boundary_df = pd.DataFrame([
        {
            "ph": 6.5, "Hardness": 150.0, "Solids": 500.0, "Chloramines": 4.0,
            "Sulfate": 250.0, "Conductivity": 350.0, "Organic_carbon": 10.0,
            "Trihalomethanes": 80.0, "Turbidity": 5.0,
        },
        {
            "ph": 8.5, "Hardness": 150.0, "Solids": 500.0, "Chloramines": 4.0,
            "Sulfate": 250.0, "Conductivity": 350.0, "Organic_carbon": 10.0,
            "Trihalomethanes": 80.0, "Turbidity": 5.0,
        },
    ])
    flags = compute_wqi_flags(boundary_df)
    assert not flags.any().any()

    exceeded_df = pd.DataFrame([{
        "ph": 8.6, "Hardness": 150.0, "Solids": 500.1, "Chloramines": 4.1,
        "Sulfate": 250.1, "Conductivity": 350.0, "Organic_carbon": 10.0,
        "Trihalomethanes": 80.1, "Turbidity": 5.1,
    }])
    assert compute_wqi_flags(exceeded_df).all(axis=None)

    for bad_row in (
        {"ph": np.nan, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        {"ph": np.inf, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        {"ph": 14.5, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        {"ph": 7.0, "Solids": -1.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        {"ph": True, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        {"ph": "bad", "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
    ):
        with pytest.raises(ValueError):
            compute_wqi_flags(pd.DataFrame([bad_row]))

    with pytest.raises(ValueError, match="not boolean"):
        compute_wqi_flags(pd.DataFrame([
            {"ph": 7.0, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
            {"ph": True, "Solids": 400.0, "Chloramines": 3.0, "Sulfate": 200.0, "Trihalomethanes": 50.0, "Turbidity": 2.0},
        ]))

    with pytest.raises(ValueError, match="Missing required feature columns"):
        compute_wqi_flags(pd.DataFrame([{"ph": 7.0}]))
