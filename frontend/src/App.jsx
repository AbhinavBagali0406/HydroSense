import React, { useEffect, useRef, useState } from "react";
import { API_BASE_URL, ApiError, checkApiHealth, predictAndAdvise } from "./api/hydroSenseApi";
import ContaminationPanel from "./components/ContaminationPanel";
import Header from "./components/Header";
import ModelPredictionCard from "./components/ModelPredictionCard";
import ResultSummary from "./components/ResultSummary";
import SDG6Panel from "./components/SDG6Panel";
import StandardsPanel from "./components/StandardsPanel";
import TreatmentPanel from "./components/TreatmentPanel";
import WaterInputForm from "./components/WaterInputForm";
import WQICard from "./components/WQICard";
import ParticleField from "./components/ParticleField";
import WaterDropCanvas from "./components/WaterDropCanvas";

export default function App() {
  const [apiStatus, setApiStatus] = useState("checking");
  const [isLoading, setIsLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState(null);
  const [result, setResult] = useState(null);
  const resultsRef = useRef(null);

  useEffect(() => {
    let active = true;
    checkApiHealth()
      .then(() => {
        if (active) setApiStatus("connected");
      })
      .catch(() => {
        if (active) setApiStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const targets = document.querySelectorAll(".results-stack > *, .card, .disclaimer-footer");
    if (prefersReducedMotion || !("IntersectionObserver" in window)) {
      targets.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
    );

    targets.forEach((el, idx) => {
      el.classList.add("reveal-on-scroll");
      el.style.transitionDelay = `${Math.min(idx * 55, 240)}ms`;
      observer.observe(el);
    });

    return () => observer.disconnect();
  }, [result]);

  async function handleAnalyze(payload) {
    setIsLoading(true);
    setErrorBanner(null);
    try {
      const data = await predictAndAdvise(payload);
      setResult(data);
      setApiStatus("connected");
      setTimeout(() => {
        resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 80);
    } catch (err) {
      setResult(null);
      if (err instanceof ApiError) {
        if (err.status === 422) {
          setErrorBanner({
            title: "Input Validation Error (HTTP 422)",
            message: err.message,
          });
        } else if (err.status >= 500) {
          setErrorBanner({
            title: `Backend Server Error (HTTP ${err.status})`,
            message: err.message,
          });
        } else {
          setErrorBanner({
            title: "Backend Connection Error",
            message: `${err.message} (Configured URL: ${API_BASE_URL})`,
          });
          if (err.status === 0) setApiStatus("offline");
        }
      } else {
        setErrorBanner({
          title: "Unexpected Error",
          message: err?.message || "Failed to evaluate water sample.",
        });
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <ParticleField />
      <Header apiStatus={apiStatus} />

      <main className="main-container">
        <section className="hero-section">
          <div className="hero-copy">
            <div className="hero-kicker">UN SDG 6 · CLEAN WATER &amp; SANITATION</div>
            <h1 className="hero-title">HydroSense</h1>
            <p className="hero-subtitle">
              AI-POWERED WATER QUALITY EVALUATION &amp; REMEDIATION ADVISOR
            </p>
          </div>
          <WaterDropCanvas />
        </section>

        <WaterInputForm onSubmit={handleAnalyze} isLoading={isLoading} />

        {isLoading && (
          <div className="card loading-box">
            Running ML inference (Random Forest &amp; XGBoost), WQI scoring, and BIS/WHO standards validation...
          </div>
        )}

        {errorBanner && (
          <div className="alert alert-error" role="alert">
            <strong>{errorBanner.title}:</strong> {errorBanner.message}
          </div>
        )}

        {result && (
          <div className="results-stack" ref={resultsRef} id="results-section">
            <ResultSummary result={result} />

            <div className="two-col-grid">
              <WQICard wqiAssessment={result.wqi_assessment} />
              <ModelPredictionCard mlAssessment={result.ml_assessment} />
            </div>

            <StandardsPanel standardsValidation={result.standards_validation} />
            <ContaminationPanel drivers={result.contamination_drivers} />
            <TreatmentPanel
              advisories={result.treatment_advisories}
              additionalTests={result.additional_tests_required}
            />
            <SDG6Panel sdg6Report={result.sdg6_report} />
          </div>
        )}

        <footer className="disclaimer-footer">
          <strong>Scientific &amp; Regulatory Disclaimer:</strong> HydroSense provides a preliminary water-quality
          decision-support assessment based on the supplied measurements. It does not replace accredited laboratory
          testing or official drinking-water certification. Microbiological testing may be required before determining
          drinking-water safety.
        </footer>
      </main>
    </div>
  );
}
