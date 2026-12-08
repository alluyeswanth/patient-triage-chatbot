import { useState } from "react";
import { bookAppointment } from "../api.js";

// Books ONLY when the patient clicks confirm. Shows errors such as a slot
// that was just taken (HTTP 409) so they can pick another one.
export default function ConfirmAppointmentButton({ logId, doctorId, slot, onBooked }) {
  const [status, setStatus] = useState("idle"); // idle | loading | done | error
  const [message, setMessage] = useState("");

  async function confirm() {
    setStatus("loading");
    setMessage("");
    try {
      const res = await bookAppointment({ log_id: logId, doctor_id: doctorId, slot });
      setStatus("done");
      setMessage(res.message);
      onBooked?.(res);
    } catch (err) {
      setStatus("error");
      setMessage(err.message);
    }
  }

  if (status === "done") {
    return (
      <p className="success" role="status">
        ✓ {message}
      </p>
    );
  }
  return (
    <div>
      <button className="primary" onClick={confirm} disabled={!slot || status === "loading"}>
        {status === "loading" ? "Booking…" : "Confirm Appointment"}
      </button>
      {status === "error" && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </div>
  );
}
