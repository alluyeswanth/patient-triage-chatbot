import { useState } from "react";

const EMPTY = {
  patient_id: "",
  age: "",
  gender: "",
  symptoms: "",
  days_suffering: "",
  existing_conditions: "",
};

// Mirrors the backend rules so users get instant feedback.
export function validatePatient(v) {
  const errors = {};
  if (!v.patient_id.trim()) errors.patient_id = "Patient ID is required.";
  else if (!/^[A-Za-z0-9_-]{1,32}$/.test(v.patient_id.trim()))
    errors.patient_id = "Use up to 32 letters, numbers, - or _.";

  const age = Number(v.age);
  if (v.age === "") errors.age = "Age is required.";
  else if (!Number.isInteger(age) || age < 0 || age > 120) errors.age = "Age must be a whole number from 0 to 120.";

  if (!v.gender) errors.gender = "Please select a gender.";

  const s = v.symptoms.trim();
  if (!s) errors.symptoms = "Please describe your symptoms.";
  else if (s.length < 3) errors.symptoms = "Please describe your symptoms in a bit more detail.";
  else if (s.length > 1000) errors.symptoms = "Symptoms must be under 1000 characters.";

  const days = Number(v.days_suffering);
  if (v.days_suffering === "") errors.days_suffering = "Number of days is required.";
  else if (!Number.isInteger(days) || days < 0 || days > 3650)
    errors.days_suffering = "Days must be a whole number from 0 to 3650.";

  if (v.existing_conditions.length > 500) errors.existing_conditions = "Keep this under 500 characters.";
  return errors;
}

export default function PatientForm({ onSubmit, loading = false }) {
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState({});

  const update = (e) => setValues({ ...values, [e.target.name]: e.target.value });

  function handleSubmit(e) {
    e.preventDefault();
    const found = validatePatient(values);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    onSubmit({
      patient_id: values.patient_id.trim(),
      age: Number(values.age),
      gender: values.gender,
      symptoms: values.symptoms.trim(),
      days_suffering: Number(values.days_suffering),
      existing_conditions: values.existing_conditions.trim(),
    });
  }

  const field = (name) => ({
    id: name,
    name,
    value: values[name],
    onChange: update,
    "aria-invalid": errors[name] ? "true" : "false",
    "aria-describedby": errors[name] ? `${name}-error` : undefined,
  });

  const errorText = (name) =>
    errors[name] && (
      <span className="field-error" id={`${name}-error`}>
        {errors[name]}
      </span>
    );

  return (
    <form className="patient-form" onSubmit={handleSubmit} noValidate>
      <div className="field">
        <label htmlFor="patient_id">Patient ID</label>
        <input type="text" placeholder="e.g. P1001" {...field("patient_id")} />
        {errorText("patient_id")}
      </div>

      <div className="row">
        <div className="field">
          <label htmlFor="age">Age</label>
          <input type="number" min="0" max="120" {...field("age")} />
          {errorText("age")}
        </div>
        <div className="field">
          <label htmlFor="gender">Gender</label>
          <select {...field("gender")}>
            <option value="">Select…</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
            <option value="other">Other</option>
          </select>
          {errorText("gender")}
        </div>
      </div>

      <div className="field">
        <label htmlFor="symptoms">Symptoms</label>
        <textarea rows="3" placeholder="e.g. mild fever and sore throat" {...field("symptoms")} />
        {errorText("symptoms")}
      </div>

      <div className="field">
        <label htmlFor="days_suffering">Number of days suffering</label>
        <input type="number" min="0" {...field("days_suffering")} />
        {errorText("days_suffering")}
      </div>

      <div className="field">
        <label htmlFor="existing_conditions">Existing health conditions (optional)</label>
        <input type="text" placeholder="e.g. diabetes, asthma" {...field("existing_conditions")} />
        {errorText("existing_conditions")}
      </div>

      <button type="submit" className="primary" disabled={loading}>
        {loading ? "Analyzing…" : "Get Recommendation"}
      </button>
    </form>
  );
}
