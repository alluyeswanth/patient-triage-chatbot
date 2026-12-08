import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ResultCard from "../components/ResultCard.jsx";

const doctor = (id, name, slots, extra = {}) => ({
  doctor_id: id,
  name,
  qualification: "MD, DM Medical Oncology",
  specialty: "Oncology",
  specialist_title: "Oncologist",
  experience_years: 12,
  available_days: ["Mon", "Thu"],
  slot_times: ["10:00", "11:00"],
  available_slots: slots,
  description: `${name} treats cancers and tumors.`,
  is_demo: true,
  ...extra,
});

const base = {
  log_id: 7,
  message: "We found 3 available Oncologists for you.",
  outcome: "DOCTOR_FOUND",
  submitted_symptoms: "Cancer",
  existing_conditions: "HIV",
  detected_conditions: ["Cancer / tumor (mentioned in symptoms)", "HIV/AIDS (existing condition)"],
  priority: "MEDIUM",
  route: "SPECIALIST",
  specialty: "Oncology",
  specialist_title: "Oncologist",
  reason: "Based on Cancer / tumor (mentioned in symptoms), an Oncologist (Oncology) is the most suitable doctor.",
  analyzer: "rules",
  emergency: false,
  emergency_instructions: [],
  doctors: [
    doctor("SP035", "Dr. Divya Rao", ["Wed 11:00", "Wed 12:00"]),
    doctor("SP036", "Dr. Kiran Sharma", ["Mon 14:00", "Mon 15:00"], { experience_years: 9 }),
    doctor("SP034", "Dr. Suresh Kumar", ["Tue 09:00"]),
  ],
  doctor_source: "sqlite_specialist",
  referral: null,
  next_steps: ["Pick a doctor and choose a time slot that suits you."],
  disclaimer: "This chatbot is not a medical diagnosis system.",
};

afterEach(() => vi.restoreAllMocks());

describe("Recommended Doctors", () => {
  it("shows a card for EVERY recommended doctor, not only the first", () => {
    render(<ResultCard result={base} />);
    expect(screen.getByRole("heading", { name: "Recommended Doctors (3)" })).toBeInTheDocument();
    const cards = screen.getAllByTestId("doctor-card");
    expect(cards).toHaveLength(3);
    for (const name of ["Dr. Divya Rao", "Dr. Kiran Sharma", "Dr. Suresh Kumar"]) {
      expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    }
    const kiran = within(screen.getByRole("article", { name: "Dr. Kiran Sharma" }));
    expect(kiran.getByText("KS")).toBeInTheDocument(); // initials avatar
    expect(kiran.getByText("9 years")).toBeInTheDocument();
    expect(kiran.getByText("MD, DM Medical Oncology")).toBeInTheDocument();
    expect(kiran.getByText("Mon, Thu")).toBeInTheDocument();
    expect(kiran.getByText(/treats cancers/)).toBeInTheDocument();
    expect(kiran.getByLabelText("Choose a slot")).toHaveValue("Mon 14:00");
    expect(kiran.getByText("Demo")).toBeInTheDocument();
  });

  it("still shows symptoms, context, specialist and disclaimer", () => {
    render(<ResultCard result={base} />);
    expect(screen.getByText("HIV/AIDS (existing condition)")).toBeInTheDocument();
    expect(screen.getAllByText("Oncologist").length).toBeGreaterThan(0);
    expect(screen.getByText(/not a medical diagnosis system/i)).toBeInTheDocument();
  });

  it("books only after selecting a doctor and confirming", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        appointment_id: 42,
        doctor_name: "Dr. Kiran Sharma",
        message: "Appointment confirmed with Dr. Kiran Sharma on Mon 15:00.",
      }),
    });
    render(<ResultCard result={base} />);

    const kiran = within(screen.getByRole("article", { name: "Dr. Kiran Sharma" }));
    await user.selectOptions(kiran.getByLabelText("Choose a slot"), "Mon 15:00");
    await user.click(kiran.getByRole("button", { name: /book appointment with dr. kiran sharma/i }));
    expect(fetchMock).not.toHaveBeenCalled(); // selecting is not booking

    const panel = screen.getByRole("region", { name: "Confirm appointment" });
    expect(panel).toHaveTextContent("Dr. Kiran Sharma");
    expect(panel).toHaveTextContent("Mon 15:00");
    await user.click(within(panel).getByRole("button", { name: "Confirm Appointment" }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      log_id: 7,
      doctor_id: "SP036",
      slot: "Mon 15:00",
    });
    expect(await screen.findByText(/Appointment #42/)).toBeInTheDocument();
    // all booking buttons are disabled after a successful booking
    for (const btn of screen.getAllByRole("button", { name: /book appointment with/i })) {
      expect(btn).toBeDisabled();
    }
  });

  it("shows the server error when a slot was already taken", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ detail: "Slot 'Wed 11:00' is already booked for this doctor. Please choose another slot." }),
    });
    render(<ResultCard result={base} />);
    await user.click(screen.getByRole("button", { name: /book appointment with dr. divya rao/i }));
    await user.click(screen.getByRole("button", { name: "Confirm Appointment" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/already booked/);
  });

  it("shows REFER and no doctor cards when none are available", () => {
    render(
      <ResultCard
        result={{ ...base, outcome: "REFER", doctors: [], referral: "REFER: No Oncologist is available right now." }}
      />
    );
    expect(screen.getByText(/REFER: No Oncologist/)).toBeInTheDocument();
    expect(screen.queryByTestId("doctor-card")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /book appointment/i })).not.toBeInTheDocument();
  });
});
