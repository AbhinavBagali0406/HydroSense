import React from "react";

function statusClass(status) {
  if (status === "WITHIN_ACCEPTABLE_LIMIT" || status === "WITHIN_GUIDELINE") return "pill tone-ok";
  if (status === "ABOVE_ACCEPTABLE_WITHIN_PERMISSIBLE") return "pill tone-warn";
  if (status === "NO_HEALTH_BASED_GUIDELINE" || status === "NO_VERIFIED_REFERENCE_AVAILABLE" || status === "NOT_ASSESSABLE") {
    return "pill tone-neutral";
  }
  return "pill tone-danger";
}

export default function StandardsPanel({ standardsValidation }) {
  const { bis, who, parameter_results = [] } = standardsValidation || {};

  return (
    <section className="card">
      <h3>BIS IS 10500:2012 &amp; WHO GDWQ Standards Validation</h3>

      <div className="standards-summary-grid">
        <div className="mini-stat">
          <span className="mini-label">{bis?.standard_name}</span>
          <strong>{bis?.overall_compliance?.replace(/_/g, " ")}</strong>
          <span className="muted-text">
            Violations: {bis?.violation_count ?? 0} | Permissible-only: {bis?.within_permissible_only_count ?? 0}
          </span>
        </div>
        <div className="mini-stat">
          <span className="mini-label">{who?.standard_name}</span>
          <strong>{who?.overall_compliance?.replace(/_/g, " ")}</strong>
          <span className="muted-text">
            Exceedances: {who?.violation_count ?? 0} | Assessed: {who?.assessed_count ?? 0}
          </span>
        </div>
      </div>

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Parameter</th>
              <th>Observed</th>
              <th>BIS Status &amp; Limit</th>
              <th>WHO Status &amp; Guideline</th>
            </tr>
          </thead>
          <tbody>
            {parameter_results.map((row) => (
              <tr key={row.parameter}>
                <td>
                  <strong>{row.parameter}</strong>
                  {row.conversion_applied && <div className="muted-small">{row.conversion_applied}</div>}
                </td>
                <td>
                  {row.observed_value !== null && row.observed_value !== undefined
                    ? `${row.observed_value} ${row.unit || ""}`
                    : "—"}
                  {row.original_value !== null && row.original_value !== undefined && (
                    <div className="muted-small">
                      Original: {row.original_value} {row.original_unit}
                    </div>
                  )}
                </td>
                <td>
                  <span className={statusClass(row.bis?.status)}>{row.bis?.status?.replace(/_/g, " ")}</span>
                  <div className="muted-small">{row.bis?.applicable_limit_text || row.bis?.remarks || "No limit"}</div>
                </td>
                <td>
                  <span className={statusClass(row.who?.status)}>{row.who?.status?.replace(/_/g, " ")}</span>
                  <div className="muted-small">{row.who?.applicable_limit_text || row.who?.remarks || "No guideline"}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
