import React from "react";

function formatProb(prob) {
  if (typeof prob !== "number") return "N/A";
  return `${(prob * 100).toFixed(2)}%`;
}

export default function ModelPredictionCard({ mlAssessment }) {
  const rf = mlAssessment?.model_details?.random_forest;
  const xgb = mlAssessment?.model_details?.xgboost;

  return (
    <div className="card">
      <h3>ML Classifier Predictions</h3>
      <p className="muted-text">
        Random Forest (primary) and XGBoost (separate model comparison) are reported independently.
      </p>

      <div className="model-list">
        <div className="model-item">
          <div>
            <strong>Random Forest</strong>
            <span className="tag">Primary</span>
          </div>
          <div className="model-metrics">
            <span className="model-label">{rf?.raw_label || rf?.label || "N/A"}</span>
            <span className="muted-text">Potable Prob: {formatProb(rf?.probability)}</span>
          </div>
        </div>

        <div className="model-item">
          <div>
            <strong>XGBoost</strong>
            <span className="tag tag-secondary">Comparison</span>
          </div>
          <div className="model-metrics">
            <span className="model-label">{xgb?.label ? xgb.label.replace("_", " ") : "N/A"}</span>
            <span className="muted-text">Potable Prob: {formatProb(xgb?.probability)}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
