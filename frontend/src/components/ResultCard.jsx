import { useState } from "react";
import EmergencyBanner from "./EmergencyBanner.jsx";
import ConfirmAppointmentButton from "./ConfirmAppointmentButton.jsx";
import DoctorCard from "./DoctorCard.jsx";

const ROUTE_LABELS = {
  EMERGENCY: "Emergency",
  GENERAL_PHYSICIAN: "General Physician",
  SPECIALIST: "Specialist",
};

export default function ResultCard({ result }) {
  const doctors = result.doctors || [];
  // One chosen slot per doctor, starting with each doctor's first free slot.
  const [slots, setSlots] = useState(() =>
    Object.fromEntries(doctors.map((d) => [d.doctor_id, d.available_slots[0] || ""]))
  );
  const [selectedId, setSelectedId] = useState(null);
  const [booking, setBooking] = useState(null);
  const selected = doctors.find((d) => d.doctor_id === selectedId);

  return (
    <div className="result-card">
      {result.emergency && (
        <EmergencyBanner instructions={result.emergency_instructions} reason={result.reason} />
      )}

      <div className="badges">
        <span className={`badge priority-${result.priority.toLowerCase()}`}>Priority: {result.priority}</span>
        <span className="badge">
          {ROUTE_LABELS[result.route]}
          {result.specialty ? ` · ${result.specialty}` : ""}
        </span>
      </div>

      <dl className="summary">
        <dt>Your symptoms</dt>
        <dd>{result.submitted_symptoms}</dd>
        {result.existing_conditions && (
          <>
            <dt>Existing conditions</dt>
            <dd>{result.existing_conditions}</dd>
          </>
        )}
        {result.detected_conditions?.length > 0 && (
          <>
            <dt>Relevant medical context</dt>
            <dd>
              <ul className="context-list">
                {result.detected_conditions.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </dd>
          </>
        )}
        {!result.emergency && result.specialist_title && (
          <>
            <dt>Recommended</dt>
            <dd className="recommended">{result.specialist_title}</dd>
          </>
        )}
      </dl>

      {!result.emergency && <p className="reason">{result.reason}</p>}

      {doctors.length > 0 && (
        <section className="recommended-doctors" aria-labelledby={`docs-${result.log_id}`}>
          <h4 id={`docs-${result.log_id}`}>Recommended Doctors ({doctors.length})</h4>
          <p className="demo-note">Sample doctors for demonstration only, not real medical providers.</p>
          <div className="doctor-grid">
            {doctors.map((d) => (
              <DoctorCard
                key={d.doctor_id}
                doctor={d}
                slot={slots[d.doctor_id]}
                onSlotChange={(value) => setSlots({ ...slots, [d.doctor_id]: value })}
                selected={d.doctor_id === selectedId}
                onSelect={() => setSelectedId(d.doctor_id)}
                disabled={Boolean(booking)}
              />
            ))}
          </div>

          {selected && !booking && (
            <div className="confirm-panel" role="region" aria-label="Confirm appointment">
              <p>
                Book <strong>{selected.name}</strong> ({selected.specialist_title}) on{" "}
                <strong>{slots[selected.doctor_id]}</strong>?
              </p>
              <ConfirmAppointmentButton
                key={`${selected.doctor_id}-${slots[selected.doctor_id]}`}
                logId={result.log_id}
                doctorId={selected.doctor_id}
                slot={slots[selected.doctor_id]}
                onBooked={setBooking}
              />
              <button type="button" className="link-button" onClick={() => setSelectedId(null)}>
                Cancel
              </button>
            </div>
          )}
          {booking && (
            <p className="success" role="status">
              ✓ {booking.message} (Appointment #{booking.appointment_id})
            </p>
          )}
        </section>
      )}

      {result.referral && (
        <p className="referral" role="status">
          {result.referral}
        </p>
      )}

      {result.next_steps?.length > 0 && (
        <div className="steps">
          <h4>Next steps</h4>
          <ul className="checklist">
            {result.next_steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="disclaimer">
        <strong>Medical disclaimer:</strong> {result.disclaimer}
      </p>
    </div>
  );
}
