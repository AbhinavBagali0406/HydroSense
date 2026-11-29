# HydroSense — UN SDG 6 Impact & Project Conclusion

## 1. Alignment with UN Sustainable Development Goal 6
HydroSense is a decision-support prototype aligned with **UN SDG 6 (Clean Water and Sanitation)**:
- **Target 6.1 (Safe and Affordable Drinking Water):** Supports preliminary screening of drinking-water samples against BIS IS 10500:2012 and WHO Guidelines for Drinking-water Quality.
- **Target 6.3 (Improve Water Quality and Reduce Contamination):** Identifies specific physicochemical drivers of non-compliance (e.g., high turbidity, pH imbalance, elevated TDS/solids, excess chloramines, elevated THMs) and links them to targeted remediation barriers.
- **Target 6.b (Support Local Water Management):** Translates raw numbers into structured, transparent advisories and monitoring checklists for local operators and stakeholders.

> **Scope Disclaimer:** HydroSense is an academic decision-support prototype. It does not measure population-level impact, replace accredited laboratory testing, or issue official drinking-water safety certifications.

## 2. How Each Component Contributes
- **WQI Scoring (`0–100`):** Summarizes multi-parameter water quality into an intuitive tier (`Excellent` to `Unsuitable`).
- **Random Forest & XGBoost Classifiers:** Provide independent ML potability predictions and probability estimates (`rf_tuned.joblib` test accuracy `97.16%`, ROC-AUC `0.9960`).
- **BIS/WHO Standards Validation & Root-Cause Analysis:** Explains *why* a sample fails standards rather than returning an opaque ML label, and reconciles cases where ML, WQI, and regulatory limits disagree.
- **Targeted Treatment & Lab Advisories:** Recommends domain-grounded interventions (e.g., coagulation/filtration for turbidity, neutralization for pH, RO/desalination for high TDS/sulfates), blocks blind chlorination when Trihalomethanes are elevated, and mandates microbiological (`E. coli` / total coliforms) verification.

## 3. Technical Achievements
- Integrated team ML/WQI pipeline (`src/`) with decoupled Stage 3 advisory (`stage3/`) and a React + Vite dashboard (`frontend/`).
- Preserved scientific safeguards (explicit `Trihalomethanes` `ug/L → mg/L` conversion, no invented chemical dosages, no fabricated WHO health-based limits).
- Automated verification across `pytest` and `unittest` suites.

## 4. Current Limitations & Future Enhancements
- **Limitations:** Microbiological parameters (`E. coli`, coliforms) are absent from the 9-feature dataset; aggregate THMs require GC speciation for strict BIS/WHO compliance; WQI uses a simplified ratio formula rather than full weighted sub-indices.
- **Future Enhancements:** Add species-level THM & microbiological lab inputs, batch CSV evaluation in the dashboard, and persistent audit logging.

## 5. Conclusion
HydroSense demonstrates how machine learning potability classifiers can be safely paired with deterministic regulatory standards, transparent reconciliation, and actionable remediation guidance to support informed water-quality decision-making under UN SDG 6.
