# HydroSense — Stage 2 Preprocessing & Splitting Report

**Source Dataset:** `D:\RNSIT\5th SEM\MP\hydrosense\water_potability-updated.csv`
**Random State:** `42`

## 1. Deduplication & Invalid Value Cleaning

| Step | Row Count | Delta |
|---|---:|---:|
| Raw dataset | 9154 | — |
| After exact deduplication | 8671 | -483 |
| After dropping `ph` outside `[0, 14]` | 8669 | -2 |

### Dropped Invalid `ph` Rows

|   ph |   Hardness |   Solids |   Chloramines |   Sulfate |   Conductivity |   Organic_carbon |   Trihalomethanes |   Turbidity |   Potability |
|-----:|-----------:|---------:|--------------:|----------:|---------------:|-----------------:|------------------:|------------:|-------------:|
|   14 |    235.677 |    24009 |       5.63503 |   381.098 |        460.745 |          13.4525 |           72.8595 |     3.17099 |            0 |
|   14 |    235.677 |    24009 |       5.63503 |   381.098 |        460.745 |          13.4525 |           72.8595 |     3.17099 |            0 |

> **Rationale:** Aqueous pH is physically bounded to `[0, 14]`. Dropping these 2 physically impossible rows prevents threshold distortion while preserving 99.98% of deduplicated records.

## 2. Extreme Outliers (`3 × IQR` Rule — Retained)

| Feature | Lower Bound | Upper Bound | Outlier Count |
|---|---:|---:|---:|
| `ph` | 1.303 | 12.837 | 19 |
| `Hardness` | 58.105 | 335.193 | 3 |
| `Solids` | -18945.502 | 62014.05 | 0 |
| `Chloramines` | 0.242 | 13.985 | 0 |
| `Sulfate` | 202.537 | 464.651 | 27 |
| `Conductivity` | 15.152 | 832.101 | 0 |
| `Organic_carbon` | -1.428 | 30.019 | 0 |
| `Trihalomethanes` | -5.533 | 139.064 | 0 |
| `Turbidity` | 0.231 | 7.72 | 0 |

> **Rationale:** `3 × IQR` outliers are retained because natural water chemistry exhibits valid extremes and tree-based models (Random Forest, XGBoost) are robust to monotonic feature outliers.

## 3. Stratified Split Verification (70% / 15% / 15%)

| Split | Total Rows | Class 0 (Non-Potable) | Class 0 % | Class 1 (Potable) | Class 1 % |
|---|---:|---:|---:|---:|---:|
| `train` | 6068 | 3695 | 60.89% | 2373 | 39.11% |
| `val` | 1300 | 792 | 60.92% | 508 | 39.08% |
| `test` | 1301 | 792 | 60.88% | 509 | 39.12% |

## 4. Saved Processed Artifacts

- `D:\RNSIT\5th SEM\MP\hydrosense\data\processed\train.csv`
- `D:\RNSIT\5th SEM\MP\hydrosense\data\processed\val.csv`
- `D:\RNSIT\5th SEM\MP\hydrosense\data\processed\test.csv`
