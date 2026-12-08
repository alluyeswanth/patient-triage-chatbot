function initials(name) {
  return name
    .replace(/^Dr\.?\s+/i, "")
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export default function DoctorCard({ doctor, slot, onSlotChange, selected, onSelect, disabled }) {
  const slotId = `slot-${doctor.doctor_id}`;
  return (
    <article
      className={`doctor-card${selected ? " selected" : ""}`}
      aria-label={doctor.name}
      data-testid="doctor-card"
    >
      <header className="doctor-card-header">
        <div className="avatar" aria-hidden="true">
          {initials(doctor.name)}
        </div>
        <div>
          <h5>{doctor.name}</h5>
          <p className="doctor-title">{doctor.specialist_title}</p>
        </div>
        {doctor.is_demo && (
          <span className="demo-badge" title="Sample doctor for development, not a real provider">
            Demo
          </span>
        )}
      </header>

      <dl className="doctor-facts">
        <dt>Qualification</dt>
        <dd>{doctor.qualification}</dd>
        <dt>Specialty</dt>
        <dd>{doctor.specialty}</dd>
        <dt>Experience</dt>
        <dd>{doctor.experience_years != null ? `${doctor.experience_years} years` : "Not listed"}</dd>
        <dt>Available days</dt>
        <dd>{doctor.available_days.join(", ")}</dd>
        <dt>Time slots</dt>
        <dd>{doctor.slot_times.join(", ")}</dd>
      </dl>
      <p className="doctor-desc">{doctor.description}</p>

      <label htmlFor={slotId}>Choose a slot</label>
      <select id={slotId} value={slot} onChange={(e) => onSlotChange(e.target.value)} disabled={disabled}>
        {doctor.available_slots.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </select>
      <button
        type="button"
        className="secondary"
        onClick={onSelect}
        disabled={disabled}
        aria-pressed={selected}
        aria-label={`Book appointment with ${doctor.name}`}
      >
        {selected ? "Selected" : "Book Appointment"}
      </button>
    </article>
  );
}
