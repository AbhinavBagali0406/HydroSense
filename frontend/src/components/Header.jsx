import React from "react";

export default function Header({ apiStatus }) {
  const badgeClass =
    apiStatus === "connected"
      ? "status-badge status-ok"
      : apiStatus === "checking"
      ? "status-badge status-warn"
      : "status-badge status-err";

  const badgeText =
    apiStatus === "connected"
      ? "API Connected"
      : apiStatus === "checking"
      ? "Checking API..."
      : "API Offline";

  return (
    <header className="app-header">
      <div className="header-inner">
        <div>
          <div className="brand-row">
            <h1>HydroSense</h1>
            <span className="sdg-pill">UN SDG 6 · Clean Water &amp; Sanitation</span>
          </div>
          <p className="subtitle">AI-Powered Water Quality Evaluation &amp; Remediation Advisor</p>
        </div>
        <div className={badgeClass} title="FastAPI Backend Status">
          <span className="status-dot" />
          {badgeText}
        </div>
      </div>
    </header>
  );
}
