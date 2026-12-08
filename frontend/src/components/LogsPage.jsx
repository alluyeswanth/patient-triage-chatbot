import { useEffect, useState } from "react";
import { fetchLogs } from "../api.js";

export default function LogsPage() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setLogs(await fetchLogs());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <section className="panel logs" aria-labelledby="logs-title">
      <div className="logs-header">
        <h2 id="logs-title">Previous requests</h2>
        <button onClick={load} disabled={loading}>
          Refresh
        </button>
      </div>
      {loading && <p aria-busy="true">Loading logs…</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!loading && !error && logs.length === 0 && <p>No requests yet.</p>}
      {!loading && logs.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Patient</th>
                <th scope="col">Symptoms</th>
                <th scope="col">Route</th>
                <th scope="col">Doctors</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id}>
                  <td>{new Date(log.created_at).toLocaleString()}</td>
                  <td>{log.patient_id || "—"}</td>
                  <td>{log.symptoms || "—"}</td>
                  <td>
                    {log.route || "—"}
                    {log.specialty ? ` (${log.specialty})` : ""}
                  </td>
                  <td>
                    {log.doctor_name ? (
                      <strong>Booked: {log.doctor_name}</strong>
                    ) : (
                      log.recommended_doctor_names || "—"
                    )}
                  </td>
                  <td>
                    <span className={`status status-${log.status}`}>{log.status}</span>
                    {log.error && <small className="log-error">{log.error}</small>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
