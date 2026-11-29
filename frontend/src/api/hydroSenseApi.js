const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8003").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export async function checkApiHealth() {
  const response = await fetch(`${API_BASE_URL}/api/v1/advisory/health`);
  if (!response.ok) {
    throw new ApiError("Health check failed", response.status);
  }
  return response.json();
}

export async function predictAndAdvise(payload) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1/predict-and-advise`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    throw new ApiError(
      `Unable to reach HydroSense backend at ${API_BASE_URL}. Ensure the FastAPI server is running.`,
      0,
      err?.message || null
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail = data?.detail
      ? typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail)
      : response.statusText;
    throw new ApiError(detail || `HTTP ${response.status}`, response.status, data);
  }

  return data;
}

export { API_BASE_URL };
