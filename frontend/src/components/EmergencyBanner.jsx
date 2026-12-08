export default function EmergencyBanner({ instructions = [], reason }) {
  return (
    <div className="emergency-banner" role="alert">
      <h3>⚠ EMERGENCY: Seek help immediately</h3>
      {reason && <p>{reason}</p>}
      <ol>
        {instructions.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
    </div>
  );
}
