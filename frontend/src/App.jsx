import { useEffect, useState } from "react";
import PatientForm from "./components/PatientForm.jsx";
import ChatWindow from "./components/ChatWindow.jsx";
import LogsPage from "./components/LogsPage.jsx";
import { fetchHealth, sendChat } from "./api.js";

export const FRONTEND_VERSION = "1.2.0";

export default function App() {
  const [page, setPage] = useState("chat");
  const [messages, setMessages] = useState([
    {
      id: "welcome",
      from: "bot",
      text: "Hello! Fill in the form and I'll suggest the right kind of care. I am not a doctor and cannot diagnose.",
    },
  ]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [backendVersion, setBackendVersion] = useState("");

  useEffect(() => {
    fetchHealth()
      .then((h) => setBackendVersion(h.version || "unknown"))
      .catch(() => setBackendVersion("offline"));
  }, []);

  async function handleSubmit(patient) {
    setError("");
    setLoading(true);
    setMessages((m) => [
      ...m,
      {
        id: `p-${Date.now()}`,
        from: "patient",
        text: `${patient.symptoms} (for ${patient.days_suffering} day(s), age ${patient.age}, ${patient.gender}${
          patient.existing_conditions ? `, conditions: ${patient.existing_conditions}` : ""
        })`,
      },
    ]);
    try {
      const result = await sendChat(patient);
      setMessages((m) => [...m, { id: `b-${result.log_id}`, from: "bot", text: result.message, result }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <div>
          <h1>Patient Triage Chatbot</h1>
          <p className="version">
            App v{FRONTEND_VERSION} · Backend{" "}
            {!backendVersion ? "…" : backendVersion === "offline" ? "offline" : `v${backendVersion}`}
          </p>
        </div>
        <nav aria-label="Main">
          <button className={page === "chat" ? "tab active" : "tab"} onClick={() => setPage("chat")}>
            Chat
          </button>
          <button className={page === "logs" ? "tab active" : "tab"} onClick={() => setPage("logs")}>
            Request Logs
          </button>
        </nav>
      </header>

      {page === "chat" ? (
        <main className="layout">
          <section className="panel" aria-labelledby="form-title">
            <h2 id="form-title">Patient details</h2>
            <PatientForm onSubmit={handleSubmit} loading={loading} />
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
          </section>
          <section className="panel chat-panel" aria-labelledby="chat-title">
            <h2 id="chat-title">Conversation</h2>
            <ChatWindow messages={messages} loading={loading} />
          </section>
        </main>
      ) : (
        <main>
          <LogsPage />
        </main>
      )}
    </div>
  );
}
