import React from "react";

export default function WQICard({ wqiAssessment }) {
  const score = typeof wqiAssessment?.score === "number" ? wqiAssessment.score : null;
  const clamped = score !== null ? Math.max(0, Math.min(100, score)) : 0;

  const barColor =
    clamped >= 80
      ? "#0d9488"
      : clamped >= 65
      ? "#0284c7"
      : clamped >= 50
      ? "#d97706"
      : "#dc2626";

  return (
    <div className="card">
      <h3>Water Quality Index (WQI)</h3>
      <div className="wqi-score-row">
        <span className="wqi-number">{score !== null ? score.toFixed(2) : "N/A"}</span>
        <span className="wqi-category">{wqiAssessment?.category || "Unavailable"}</span>
      </div>
      <div className="progress-track" aria-label="WQI score bar">
        <div className="progress-fill" style={{ width: `${clamped}%`, backgroundColor: barColor }} />
      </div>
      <p className="muted-text">Scale: 0–100 (higher score indicates better aggregate water quality).</p>
      <p className="muted-text">{wqiAssessment?.interpretation}</p>
      <p className="info-note">
        WQI is an aggregate score and is evaluated separately from individual BIS/WHO parameter limits.
      </p>
    </div>
  );
}
