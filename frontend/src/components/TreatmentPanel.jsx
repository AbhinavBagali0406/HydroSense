import React from "react";

export default function TreatmentPanel({ advisories = [], additionalTests = [] }) {
  return (
    <section className="card">
      <h3>Treatment Recommendations &amp; Required Lab Tests</h3>

      {advisories.length === 0 ? (
        <p className="muted-text">No immediate physicochemical treatment category triggered from available readings.</p>
      ) : (
        <div className="stack-list">
          {advisories.map((item, idx) => (
            <div key={`${item.treatment_category}-${idx}`} className="treatment-card">
              <div className="driver-header">
                <strong>{item.treatment_category}</strong>
                <span className="pill tone-info">Priority: {item.priority}</span>
              </div>
              <p>
                <strong>Reason:</strong> {item.reason}
              </p>
              <p className="muted-text">{item.explanation}</p>

              {item.suggested_treatment_process?.length > 0 && (
                <div>
                  <strong>Suggested Actions:</strong>
                  <ul>
                    {item.suggested_treatment_process.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ul>
                </div>
              )}

              {item.prerequisites?.length > 0 && (
                <div className="muted-small">
                  <strong>Prerequisites:</strong> {item.prerequisites.join(" · ")}
                </div>
              )}

              {item.limitations?.length > 0 && (
                <div className="muted-small">
                  <strong>Precautions / Limitations:</strong> {item.limitations.join(" · ")}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {additionalTests.length > 0 && (
        <div className="lab-tests-box">
          <strong>Additional Laboratory Tests Required:</strong>
          <ul>
            {additionalTests.map((test, idx) => (
              <li key={idx}>{test}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
