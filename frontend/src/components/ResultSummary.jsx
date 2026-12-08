import React from "react";

function formatLabel(value) {
  if (!value) return "Not Provided";
  return String(value).replace(/_/g, " ");
}

export default function ResultSummary({ result }) {
  const { sample_id, assessment, ml_assessment, wqi_assessment, reconciliation, standards_validation } = result;
  const bisViolations = standards_validation?.bis?.violation_count ?? 0;
  const whoViolations = standards_validation?.who?.violation_count ?? 0;

  const statusTone =
    assessment.status === "POTABLE_SCREENING_PASSED"
      ? "tone-ok"
      : assessment.status === "CONDITIONAL_PERMISSIBLE_ONLY"
      ? "tone-warn"
      : "tone-danger";

  const cardToneClass =
    assessment.status === "POTABLE_SCREENING_PASSED"
      ? "result-card-ok"
      : assessment.status === "CONDITIONAL_PERMISSIBLE_ONLY"
      ? "result-card-warn"
      : "result-card-danger";

  return (
    <section className={`card result-hero-card ${cardToneClass}`}>
      <div className="section-header">
        <div>
          <span className="section-kicker">WATER QUALITY ASSESSMENT · {sample_id}</span>
          <h2 className="result-classification-title">{formatLabel(assessment.status)}</h2>
        </div>
        <span className={`pill ${statusTone}`}>{formatLabel(assessment.status)}</span>
      </div>

      <p className="summary-text">{assessment.summary}</p>

      <div className="summary-split-grid">
        <div className="mini-stat">
          <span className="mini-label">Primary ML Prediction (Random Forest)</span>
          <strong className="mini-value">{formatLabel(ml_assessment?.prediction)}</strong>
        </div>
        <div className="mini-stat">
          <span className="mini-label">WQI Score &amp; Category</span>
          <strong className="mini-value">
            {wqi_assessment?.score ?? "—"} / 100 ({wqi_assessment?.category ?? "—"})
          </strong>
        </div>
        <div className="mini-stat">
          <span className="mini-label">Standards Compliance (BIS / WHO)</span>
          <strong className="mini-value">
            {bisViolations} BIS violation(s) · {whoViolations} WHO exceedance(s)
          </strong>
        </div>
      </div>

      {reconciliation?.conflicts_detected?.length > 0 && (
        <div className="alert alert-warn">
          <strong>Evidence Reconciliation Notice ({formatLabel(reconciliation.reconciliation_status)}):</strong>
          <ul>
            {reconciliation.conflicts_detected.map((conflict, idx) => (
              <li key={idx}>{conflict}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
