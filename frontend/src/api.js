// All calls go to our own backend. The OpenAI key lives ONLY in backend/.env.
const BASE = import.meta.env.VITE_API_URL || "";

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const fieldErrors = data.errors?.map((e) => `${e.field}: ${e.message}`).join("; ");
    throw new Error(fieldErrors || data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const sendChat = (patient) =>
  request("/api/chat", { method: "POST", body: JSON.stringify(patient) });

export const bookAppointment = (booking) =>
  request("/api/appointments", { method: "POST", body: JSON.stringify(booking) });

export const fetchLogs = () => request("/api/logs");

export const fetchHealth = () => request("/health");
