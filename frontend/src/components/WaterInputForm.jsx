import React, { useState } from "react";

const PARAMETER_FIELDS = [
  { key: "ph", label: "pH", unit: "pH", step: "0.01", min: 0, max: 14, hint: "0 – 14" },
  { key: "Hardness", label: "Hardness", unit: "mg/L", step: "0.1", min: 0, hint: "as CaCO3" },
  { key: "Solids", label: "Total Dissolved Solids (Solids)", unit: "mg/L", step: "1", min: 0, hint: "TDS" },
  { key: "Chloramines", label: "Chloramines", unit: "mg/L", step: "0.01", min: 0, hint: "as Cl2" },
  { key: "Sulfate", label: "Sulfate", unit: "mg/L", step: "0.1", min: 0, hint: "as SO4" },
  { key: "Conductivity", label: "Conductivity", unit: "µS/cm", step: "0.1", min: 0, hint: "EC" },
  { key: "Organic_carbon", label: "Organic Carbon", unit: "mg/L", step: "0.01", min: 0, hint: "TOC" },
  { key: "Trihalomethanes", label: "Trihalomethanes", unit: "µg/L", step: "0.1", min: 0, hint: "TTHM" },
  { key: "Turbidity", label: "Turbidity", unit: "NTU", step: "0.01", min: 0, hint: "Nephelometric" },
];

const INITIAL_VALUES = {
  ph: "",
  Hardness: "",
  Solids: "",
  Chloramines: "",
  Sulfate: "",
  Conductivity: "",
  Organic_carbon: "",
  Trihalomethanes: "",
  Turbidity: "",
};

const DEMO_SAMPLE = {
  sampleId: "demo_001",
  values: {
    ph: "7.2",
    Hardness: "180.0",
    Solids: "12000.0",
    Chloramines: "7.0",
    Sulfate: "250.0",
    Conductivity: "400.0",
    Organic_carbon: "10.0",
    Trihalomethanes: "65.0",
    Turbidity: "3.0",
  },
};

export default function WaterInputForm({ onSubmit, isLoading }) {
  const [sampleId, setSampleId] = useState("sample_001");
  const [values, setValues] = useState(INITIAL_VALUES);
  const [validationError, setValidationError] = useState("");

  function handleFieldChange(key, rawValue) {
    setValues((prev) => ({ ...prev, [key]: rawValue }));
    if (validationError) setValidationError("");
  }

  function handleLoadDemo() {
    setSampleId(DEMO_SAMPLE.sampleId);
    setValues(DEMO_SAMPLE.values);
    setValidationError("");
  }

  function handleReset() {
    setSampleId("sample_001");
    setValues(INITIAL_VALUES);
    setValidationError("");
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    const trimmedId = sampleId.trim();
    if (!trimmedId) {
      setValidationError("Sample ID is required.");
      return;
    }

    const numericParameters = {};
    for (const field of PARAMETER_FIELDS) {
      const raw = values[field.key];
      if (raw === "" || raw === null || raw === undefined) {
        setValidationError(`Please enter a value for ${field.label}.`);
        return;
      }
      const num = Number(raw);
      if (!Number.isFinite(num)) {
        setValidationError(`${field.label} must be a valid number.`);
        return;
      }
      if (num < 0) {
        setValidationError(`${field.label} cannot be negative.`);
        return;
      }
      if (field.key === "ph" && (num < 0 || num > 14)) {
        setValidationError("pH must be between 0 and 14.");
        return;
      }
      numericParameters[field.key] = num;
    }

    setValidationError("");
    onSubmit({
      sample_id: trimmedId,
      parameters: numericParameters,
      units: {
        ph: "pH",
        Hardness: "mg/L",
        Solids: "mg/L",
        Chloramines: "mg/L",
        Sulfate: "mg/L",
        Conductivity: "uS/cm",
        Organic_carbon: "mg/L",
        Trihalomethanes: "ug/L",
        Turbidity: "NTU",
      },
    });
  }

  return (
    <section className="card">
      <div className="section-header">
        <h2>Water Sample Input</h2>
        <div className="btn-group">
          <button type="button" className="btn btn-secondary" onClick={handleLoadDemo} disabled={isLoading}>
            Load Demo Sample
          </button>
          <button type="button" className="btn btn-ghost" onClick={handleReset} disabled={isLoading}>
            Reset
          </button>
        </div>
      </div>

      <p className="info-note">
        <strong>Dataset Note:</strong> The trained 9-feature ML models use <code>Solids</code> (TDS) rather than
        Dissolved Oxygen. Dissolved Oxygen is not part of the current trained model input.
      </p>

      <form onSubmit={handleFormSubmit} noValidate>
        <div className="sample-id-row">
          <label htmlFor="sample-id">
            Sample ID
            <input
              id="sample-id"
              type="text"
              value={sampleId}
              onChange={(e) => setSampleId(e.target.value)}
              placeholder="e.g., demo_001"
              disabled={isLoading}
            />
          </label>
        </div>

        <div className="param-grid">
          {PARAMETER_FIELDS.map((field) => (
            <label key={field.key} htmlFor={`param-${field.key}`} className="param-field">
              <span className="param-label">
                {field.label}
                <span className="unit-tag">{field.unit}</span>
              </span>
              <input
                id={`param-${field.key}`}
                type="number"
                step={field.step}
                min={field.min}
                max={field.max}
                value={values[field.key]}
                onChange={(e) => handleFieldChange(field.key, e.target.value)}
                placeholder={field.hint}
                disabled={isLoading}
              />
            </label>
          ))}
        </div>

        {validationError && <div className="alert alert-error">{validationError}</div>}

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={isLoading}>
            {isLoading ? "Analyzing Water Sample..." : "Analyze Water"}
          </button>
        </div>
      </form>
    </section>
  );
}
