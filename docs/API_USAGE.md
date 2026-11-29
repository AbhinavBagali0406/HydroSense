# HydroSense API Usage Guide

## 1. Starting the Backend
```powershell
.\.venv\Scripts\python.exe -m uvicorn stage3.main:app --reload --port 8003
```
- **Swagger UI:** `http://127.0.0.1:8003/docs`
- **OpenAPI JSON:** `http://127.0.0.1:8003/openapi.json`

## 2. Available Endpoints
- `GET /api/v1/advisory/health` — Service & standards health check.
- `GET /api/v1/advisory/standards` — Verified BIS IS 10500:2012 and WHO GDWQ catalog.
- `POST /api/v1/advisory/evaluate` — Standalone Stage 3 advisory (accepts pre-computed ML/WQI + optional parameters).
- `POST /api/v1/predict-and-advise` — **Unified end-to-end endpoint** (accepts raw 9-feature readings, runs RF + XGBoost + WQI + Stage 3).

## 3. Main Endpoint: `POST /api/v1/predict-and-advise`

### Request Schema (`PredictAndAdviseRequest`)
- `sample_id` (`string`, required, non-empty)
- `parameters` (`object`, required): **flat numeric values** for all 9 exact dataset keys (`ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`).
- `units` (`object`, optional): unit strings per parameter (defaults to dataset canonical units, including `"ug/L"` for `Trihalomethanes`).
- `metadata` (`object`, optional): `source`, `sampled_at`, `location`, `water_source_type`, `microbiological_risk_reported`, `disinfection_required`.
- `narrative_mode` (`"auto"` | `"deterministic"`, default `"auto"`).

### Valid Example Request (Synthetic Demo Data)
```json
{
  "sample_id": "demo_001",
  "parameters": {
    "ph": 7.2,
    "Hardness": 180.0,
    "Solids": 12000.0,
    "Chloramines": 7.0,
    "Sulfate": 250.0,
    "Conductivity": 400.0,
    "Organic_carbon": 10.0,
    "Trihalomethanes": 65.0,
    "Turbidity": 3.0
  },
  "units": {
    "ph": "pH",
    "Hardness": "mg/L",
    "Solids": "mg/L",
    "Chloramines": "mg/L",
    "Sulfate": "mg/L",
    "Conductivity": "uS/cm",
    "Organic_carbon": "mg/L",
    "Trihalomethanes": "ug/L",
    "Turbidity": "NTU"
  }
}
```

### Example Response Structure (`200 OK`)
```json
{
  "sample_id": "demo_001",
  "assessment": {
    "status": "NOT_POTABLE_STANDARDS_VIOLATED",
    "summary": "Sample 'demo_001' is assessed as NOT_POTABLE_STANDARDS_VIOLATED...",
    "narrative_source": "deterministic_fallback"
  },
  "ml_assessment": {
    "prediction": "not_potable",
    "model_details": {
      "random_forest": { "label": "not_potable", "raw_label": "Non-Potable", "probability": 0.4631 },
      "xgboost": { "label": "not_potable", "raw_label": null, "probability": 0.2259 },
      "final_probability": 0.4631
    }
  },
  "wqi_assessment": {
    "score": 72.53,
    "category": "Good",
    "interpretation": "Stage 2 WQI score=72.53, category='Good'."
  },
  "reconciliation": { "reconciliation_status": "ALIGNED_NON_POTABLE", "bis_violation_count": 2, "who_violation_count": 2 },
  "standards_validation": { "bis": { "...": "..." }, "who": { "...": "..." }, "parameter_results": [ "..." ] },
  "contamination_drivers": [ "..." ],
  "treatment_advisories": [ "..." ],
  "additional_tests_required": [ "..." ],
  "sdg6_report": { "..." }
}
```

## 4. Common Validation Errors (`HTTP 422`)
- **Nested parameter objects:** Sending `{"ph": {"value": 7.2, "unit": "pH"}}` to `/api/v1/predict-and-advise` (use flat numbers; nested objects are for `/api/v1/advisory/evaluate`).
- **Wrong feature names or missing keys:** Must use exact keys (`ph`, `Solids`, `Sulfate`, `Conductivity`, `Organic_carbon`, etc.).
- **Invalid physical values:** Negative measurements or `ph` outside `[0, 14]`, booleans, `NaN`, or non-numeric strings.
