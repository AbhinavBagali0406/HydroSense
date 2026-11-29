# HydroSense — An Integrated Water Quality Evaluation and Remediation Decision Framework

**Course:** BCS586 Mini Project | **Department:** Computer Science and Engineering | **Institution:** RNS Institute of Technology  
**Domain:** Machine Learning & Artificial Intelligence | **UN Alignment:** Sustainable Development Goal 6 (Clean Water and Sanitation)

---

## 1. Abstract & Problem Statement

Traditional machine learning water-potability classifiers output an unexplained binary label (`Potable` vs. `Not Potable`) without identifying which physicochemical parameters violated drinking-water standards or what remediation barriers should be considered.

**HydroSense** pairs quantitative Water Quality Index (WQI) scoring and tree-based ML classification (**Random Forest** and **XGBoost**) with a deterministic **BIS IS 10500:2012** and **WHO Drinking-Water Quality** validation engine, contamination driver diagnosis, targeted treatment advisories, UN SDG 6 reporting, and a React + Vite web dashboard.

---

## 2. Project Objectives & 4-Phase Workflow

1. **Phase 1 — Data & WQI Foundation:** Dataset ingestion, auditing, deduplication, `ph` range cleaning, leakage-safe splitting, and BIS/WHO standards compilation.
2. **Phase 2 — ML Modeling & Evaluation:** WQI sub-index/ratio scoring, Random Forest and XGBoost training/hyperparameter tuning, and rule-based standards/diagnosis logic.
3. **Phase 3 — AI Advisory & Integration:** Unified FastAPI backend (`POST /api/v1/predict-and-advise`), ML + WQI + standards reconciliation, treatment recommendations, and SDG 6 reporting.
4. **Phase 4 — Testing, UI & Documentation:** React + Vite dashboard, end-to-end integration tests, visualizations, and project documentation.

---

## 3. Architecture

```text
Water Sample (9 features)
   │
   ▼
Stage 1: Validation & Preprocessing (src/stage1_load_audit.py, src/stage2_preprocess.py)
   │
   ├──► Stage 2 Track A: WQI Scoring (0–100, higher = better) (src/stage4_inference_wqi.py)
   │
   └──► Stage 2 Track B: ML Classification (rf_tuned.joblib primary + xgb_tuned.joblib separate)
   │
   ▼
Stage 3: BIS/WHO Standards Validation → Contamination Drivers → Reconciliation →
         Treatment Advisories → AI/Deterministic Narrative → SDG 6 Report (stage3/)
   │
   ▼
React + Vite Web Dashboard (frontend/)
```

See [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) for the full Mermaid diagram.

---

## 4. Dataset, 9 ML Features & Feature Discrepancy Note

- **Processed Splits (`data/processed/`):** `train.csv` (6,068 rows), `val.csv` (1,300 rows), `test.csv` (1,301 rows) — total 8,669 clean rows from 9,154 raw rows after removing 483 exact duplicates and 2 rows with `ph` outside `[0, 14]`.
- **9 Trained Model Features (`FEATURE_COLS`):**
  1. `ph` (pH)
  2. `Hardness` (mg/L as CaCO3)
  3. `Solids` (Total Dissolved Solids / TDS, mg/L)
  4. `Chloramines` (mg/L as Cl2)
  5. `Sulfate` (mg/L as SO4)
  6. `Conductivity` (µS/cm)
  7. `Organic_carbon` (mg/L)
  8. `Trihalomethanes` (µg/L in dataset; explicitly converted to mg/L via `/ 1000` inside Stage 3)
  9. `Turbidity` (NTU)

> **Important Feature Note:** Earlier conceptual architecture diagrams listed *Dissolved Oxygen*, whereas the actual dataset and trained 9-feature models use **`Solids` (TDS)** instead. `Dissolved Oxygen` is not part of the trained ML feature contract (though Stage 3 supports it as an optional parameter on `/api/v1/advisory/evaluate`).

---

## 5. WQI Methodology (As Implemented)

Implemented in `compute_wqi_score()` ([src/stage4_inference_wqi.py](src/stage4_inference_wqi.py)):
- Computes clipped ratios (`min(..., 2.0)`) across 6 parameters: `|ph - 7.0| / 1.5`, `Solids / 500.0`, `Chloramines / 4.0`, `Sulfate / 250.0`, `Trihalomethanes / 80.0`, `Turbidity / 5.0`.
- `wqi = round(max(0.0, min(100.0, 100.0 - (avg_ratio - 0.5) * 50.0)), 2)`
- **Scale:** `0–100` (**higher = better**): `>=80` Excellent, `>=65` Good, `>=50` Poor, `>=35` Very Poor, `<35` Unsuitable.
- WQI is passed unchanged into Stage 3 (`WQIInput`) and kept distinct from individual BIS/WHO compliance.

---

## 6. Random Forest & XGBoost Methodology & Evaluation Metrics

Random Forest (`rf_tuned.joblib`) and XGBoost (`xgb_tuned.joblib`) are **two independently trained tree-based classifiers** (`src/stage3_train_eval.py`). **No voting or stacking meta-ensemble is used** — `rf_tuned.joblib` is the primary predictor and `xgb_tuned.joblib` is reported separately for comparison.

From [reports/stage3_metrics.json](reports/stage3_metrics.json) (`test.csv`, `n = 1,301`):

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| `RF_Baseline` | 0.9677 | 0.9814 | 0.9352 | 0.9577 | 0.9960 |
| `RF_Tuned` | **0.9716** | 0.9777 | **0.9489** | **0.9631** | **0.9960** |
| `XGB_Baseline` | 0.9600 | 0.9692 | 0.9273 | 0.9478 | 0.9843 |
| `XGB_Tuned` | 0.9662 | 0.9735 | 0.9391 | 0.9560 | 0.9922 |

Visualizations in `reports/figures/`:
- `rf_tuned_confusion_matrix.png`, `xgb_tuned_confusion_matrix.png`
- `rf_tuned_feature_importance.png`, `xgb_tuned_feature_importance.png`
- `wqi_distribution_test.png`, `model_comparison_test.png`

---

## 7. Stage 3 AI Advisory, Standards Validation & SDG 6

- **Standards Validation:** Deterministic checks against **BIS IS 10500:2012** and **WHO GDWQ (4th ed. + addenda)** in [stage3/config/standards_data.json](stage3/config/standards_data.json). Distinguishes absence of WHO health-based guidelines from operational/acceptability guidance, and never applies individual THM species limits to aggregate Trihalomethanes.
- **Reconciliation & Treatment:** Reconciles ML, WQI, and BIS/WHO results; ranks contamination drivers (`CRITICAL` → `LOW`); recommends targeted treatments without inventing chemical dosages or recommending blind chlorination; mandates `E. coli` / total coliform verification; generates deterministic natural-language advisories.

---

## 8. Folder Structure

```text
HydroSense-integrated/
├── .gitignore                   # Ignores .env, .venv, node_modules, dist, caches
├── requirements.txt             # Unified Python dependencies
├── src/                         # Stage 1-4 ML & WQI pipeline
├── stage3/                      # Stage 3 AI Advisory & FastAPI app
├── frontend/                    # React + Vite web dashboard
├── data/processed/              # train.csv, val.csv, test.csv
├── models/                      # Serialized .joblib models
├── reports/                     # Evaluation reports, metrics, figures
├── docs/                        # API usage, Architecture, SDG 6 & Conclusion
├── proj_desc/                   # Team documentation
├── amogh_proj_desc/             # Stage 3 & integration documentation
└── tests/                       # pytest + unittest suites
```

---

## 9. Installation, Startup & Testing

### Backend Setup & Startup
```powershell
pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn stage3.main:app --reload --port 8003
```
- Swagger UI: `http://127.0.0.1:8003/docs`
- Main Endpoint: `POST http://127.0.0.1:8003/api/v1/predict-and-advise` (see [docs/API_USAGE.md](docs/API_USAGE.md))

### Frontend Setup & Startup
```powershell
cd frontend
copy .env.example .env   # Optional: defaults to http://127.0.0.1:8003
npm install
npm run dev
```
- Frontend URL: `http://localhost:5173`

### Testing Commands
```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m unittest tests.test_stage3 tests.test_integration -v
cd frontend; npm run build
```

---

## 10. Limitations & Future Scope
- **Screening Prototype Only:** Does not include microbiological parameters (`E. coli`, total coliforms) in the physicochemical feature set; cannot certify drinking-water potability.
- **Aggregate THM Limitation:** BIS/WHO regulate individual THM species; aggregate THMs require GC speciation.
- **Future Scope:** Multi-parameter lab persistence, batch CSV upload in the UI, and species-level THM / microbiological lab integration.

See [docs/SDG6_IMPACT_AND_CONCLUSION.md](docs/SDG6_IMPACT_AND_CONCLUSION.md) and [HYDROSENSE_PROJECT_AUDIT.md](HYDROSENSE_PROJECT_AUDIT.md) for full details.
