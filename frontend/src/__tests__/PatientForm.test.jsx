import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import PatientForm, { validatePatient } from "../components/PatientForm.jsx";

async function fillValid(user) {
  await user.type(screen.getByLabelText("Patient ID"), "P1001");
  await user.type(screen.getByLabelText("Age"), "30");
  await user.selectOptions(screen.getByLabelText("Gender"), "female");
  await user.type(screen.getByLabelText("Symptoms"), "mild fever");
  await user.type(screen.getByLabelText("Number of days suffering"), "2");
}

describe("PatientForm validation", () => {
  it("shows errors and does not submit when the form is empty", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<PatientForm onSubmit={onSubmit} />);
    await user.click(screen.getByRole("button", { name: /get recommendation/i }));

    expect(screen.getByText("Patient ID is required.")).toBeInTheDocument();
    expect(screen.getByText("Age is required.")).toBeInTheDocument();
    expect(screen.getByText("Please select a gender.")).toBeInTheDocument();
    expect(screen.getByText("Please describe your symptoms.")).toBeInTheDocument();
    expect(screen.getByText("Number of days is required.")).toBeInTheDocument();
    expect(screen.getByLabelText("Age")).toHaveAttribute("aria-invalid", "true");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("rejects an out-of-range age", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<PatientForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.clear(screen.getByLabelText("Age"));
    await user.type(screen.getByLabelText("Age"), "150");
    await user.click(screen.getByRole("button", { name: /get recommendation/i }));
    expect(screen.getByText(/age must be a whole number/i)).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits clean, typed data when valid", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<PatientForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.click(screen.getByRole("button", { name: /get recommendation/i }));
    expect(onSubmit).toHaveBeenCalledWith({
      patient_id: "P1001",
      age: 30,
      gender: "female",
      symptoms: "mild fever",
      days_suffering: 2,
      existing_conditions: "",
    });
  });

  it("disables the button while loading", () => {
    render(<PatientForm onSubmit={() => {}} loading />);
    expect(screen.getByRole("button", { name: /analyzing/i })).toBeDisabled();
  });

  it("validatePatient flags bad patient IDs and short symptoms", () => {
    const errors = validatePatient({
      patient_id: "P 1!",
      age: "40",
      gender: "male",
      symptoms: "ab",
      days_suffering: "-1",
      existing_conditions: "",
    });
    expect(Object.keys(errors).sort()).toEqual(["days_suffering", "patient_id", "symptoms"]);
  });
});
