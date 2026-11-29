# HydroSense Project Architecture

## End-to-End System Diagram

```mermaid
flowchart TD
    UI["React + Vite Dashboard (frontend/)"] -->|"POST /api/v1/predict-and-advise (9 raw features)"| API["FastAPI Router (stage3/api/routes.py)"]
    API --> Adapter["Pipeline Adapter (stage3/services/pipeline_adapter.py)"]

    subgraph Stage1["Stage 1: Data Validation & Preprocessing (src/)"]
        Val["validate_raw_dataset_sample() & validate_physicochemical_df()"]
    end

    subgraph Stage2["Stage 2: Dual-Track WQI & ML Engine (src/stage4_inference_wqi.py)"]
        WQI["Track A: compute_wqi_score() (0-100, higher = better)"]
        RF["Track B1: rf_tuned.joblib (Primary Prediction + Prob)"]
        XGB["Track B2: xgb_tuned.joblib (Separate Comparison + Prob)"]
    end

    subgraph Stage3["Stage 3: AI Advisory & Remediation Output (stage3/services/)"]
        InAdapt["input_adapter.py (Canonical units & explicit THM ug/L -> mg/L)"]
        Std["standards_service.py (BIS IS 10500:2012 & WHO GDWQ)"]
        Contam["contamination_service.py (Severity-ranked Drivers)"]
        Recon["reconciliation_service.py (ML + WQI + Standards)"]
        Treat["treatment_service.py (Targeted Advisories & Lab Tests)"]
        Adv["advisory_agent.py (Deterministic Advisory Narrative)"]
        SDG["sdg6_service.py (UN SDG 6 Alignment Report)"]
    end

    Adapter --> Val
    Val --> WQI
    Val --> RF
    Val --> XGB
    WQI --> InAdapt
    RF --> InAdapt
    XGB --> InAdapt
    InAdapt --> Std --> Contam --> Recon --> Treat --> Adv --> SDG
    SDG -->|"AdvisoryEvaluateResponse JSON"| UI
```

## Notes on Implemented Architecture
1. **9-Feature Dataset Contract:** `ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity` (`Solids` is used as TDS rather than `Dissolved Oxygen`).
2. **Independent Models:** Random Forest and XGBoost are trained and evaluated independently; no voting or stacking meta-ensemble is implemented.
