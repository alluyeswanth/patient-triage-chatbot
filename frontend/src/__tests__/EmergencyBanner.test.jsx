import { render, screen, within } from "@testing-library/react";
import EmergencyBanner from "../components/EmergencyBanner.jsx";
import ResultCard from "../components/ResultCard.jsx";

const emergencyResult = {
  log_id: 1,
  message: "EMERGENCY",
  priority: "HIGH",
  route: "EMERGENCY",
  outcome: "EMERGENCY",
  submitted_symptoms: "severe chest pain",
  existing_conditions: "",
  detected_conditions: [],
  specialty: null,
  specialist_title: null,
  reason: "Possible life-threatening symptom detected: chest pain.",
  analyzer: "rules",
  emergency: true,
  emergency_instructions: ["Call your local emergency number right now.", "Do not drive yourself."],
  doctors: [],
  doctor_source: null,
  referral: null,
  next_steps: ["Follow the emergency instructions above immediately."],
  disclaimer: "This chatbot is not a medical diagnosis system.",
};

describe("EmergencyBanner", () => {
  it("renders as an alert with every instruction", () => {
    render(<EmergencyBanner instructions={emergencyResult.emergency_instructions} reason="chest pain" />);
    const alert = screen.getByRole("alert");
    expect(within(alert).getByText(/emergency: seek help immediately/i)).toBeInTheDocument();
    expect(within(alert).getAllByRole("listitem")).toHaveLength(2);
  });

  it("is shown by ResultCard for emergencies, with disclaimer and no booking", () => {
    render(<ResultCard result={emergencyResult} />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText(/not a medical diagnosis system/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /book appointment/i })).not.toBeInTheDocument();
  });

  it("is NOT shown for a non-emergency result", () => {
    render(
      <ResultCard
        result={{
          ...emergencyResult,
          emergency: false,
          route: "GENERAL_PHYSICIAN",
          priority: "LOW",
          emergency_instructions: [],
          doctors: [
            {
              doctor_id: "GP001",
              name: "Dr. Ravi Kumar",
              qualification: "MBBS",
              specialty: "General Physician",
              specialist_title: "General Physician",
              experience_years: 15,
              available_days: ["Mon"],
              slot_times: ["09:00"],
              available_slots: ["Mon 09:00"],
              description: "General care",
              is_demo: true,
            },
          ],
          doctor_source: "excel_gp",
        }}
      />
    );
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByText("Dr. Ravi Kumar")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /book appointment with dr. ravi kumar/i })).toBeEnabled();
  });
});
