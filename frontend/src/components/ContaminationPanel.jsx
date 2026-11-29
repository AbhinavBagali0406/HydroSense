import React from "react";

function severityClass(severity) {
  if (severity === "CRITICAL") return "pill tone-danger";
  if (severity === "HIGH") return "pill tone-warn";
  if (severity === "MODERATE") return "pill tone-info";
  return "pill tone-neutral";
}

export default function ContaminationPanel({ drivers = [] }) {
  return (
    <section className="card">
      <h3>Contamination Drivers &amp; Root-Cause Screening</h3>
      {drivers.length === 0 ? (
        <p className="muted-text">No parameter violations or screening alerts identified among assessed parameters.</p>
      ) : (
        <div className="stack-list">
          {drivers.map((driver) => (
            <div key={`${driver.rank}-${driver.parameter}`} className="driver-card">
              <div className="driver-header">
                <strong>
                  #{driver.rank} {driver.parameter}
                  {driver.observed_value !== null && driver.observed_value !== undefined
                    ? ` (${driver.observed_value} ${driver.unit || ""})`
                    : ""}
                </strong>
                <span className={severityClass(driver.severity)}>{driver.severity}</span>
              </div>
              <p className="muted-small">
                <strong>Benchmark:</strong> {driver.applicable_benchmark}
              </p>
              <p>{driver.explanation}</p>
              <p className="muted-text">
                <strong>Concern:</strong> {driver.potential_concern}
              </p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
