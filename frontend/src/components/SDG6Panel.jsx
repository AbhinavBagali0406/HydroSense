import React from "react";

export default function SDG6Panel({ sdg6Report }) {
  if (!sdg6Report) return null;

  return (
    <section className="card">
      <h3>UN SDG 6 Alignment Report</h3>
      <p>{sdg6Report.sdg6_impact_narrative}</p>

      <div className="sdg-targets">
        {sdg6Report.sdg_alignment_targets?.map((target, idx) => (
          <span key={idx} className="tag">
            {target}
          </span>
        ))}
      </div>

      {sdg6Report.expected_monitoring_actions?.length > 0 && (
        <div className="lab-tests-box">
          <strong>Expected Monitoring Actions:</strong>
          <ul>
            {sdg6Report.expected_monitoring_actions.map((action, idx) => (
              <li key={idx}>{action}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="muted-small">{sdg6Report.disclaimer}</p>
    </section>
  );
}
