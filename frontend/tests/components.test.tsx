import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LoadingSkeleton } from "../src/components/LoadingSkeleton";
import { StatusBadge } from "../src/components/StatusBadge";
import { CallingSimulatorPage } from "../src/pages/CallingSimulatorPage";
import { HumanHandoffPage } from "../src/pages/HumanHandoffPage";
import { OverviewPage } from "../src/pages/OverviewPage";
import { api } from "../src/services/api";
import type { Appointment, HumanHandoff, OverviewStats } from "../src/types";

const MOCK_APPOINTMENT: Appointment = {
  appointment_id: "A001",
  customer_id: "C001",
  customer_name: "Priya Sharma",
  customer_phone: "+91-98201-00001",
  address: "Flat 402, Lotus Residency, Sector 14",
  address_landmark: "Near City Mall",
  preferred_language: "English",
  dnd_opt_out: false,
  appliance_type: "Washing Machine",
  problem_description: "Machine is not draining water properly",
  scheduled_date: "2026-12-28",
  preferred_time_slot: "14:00-16:00",
  confirmed_time_slot: null,
  assigned_technician_id: null,
  technician_name: null,
  status: "scheduled",
  urgency: "normal",
  notes: "Scheduled for outbound call",
};

const MOCK_OVERVIEW: OverviewStats = {
  total_appointments: 10,
  confirmed_appointments: 3,
  assigned_appointments: 3,
  rescheduled_appointments: 0,
  cancelled_appointments: 1,
  no_answer_cases: 1,
  dnd_cases: 0,
  human_handoff_appointments: 1,
  pending_appointments: 4,
  waitlisted_appointments: 0,
  total_technicians: 3,
  waiting_list_customers: 4,
  waiting_list_total: 4,
  waitlist_promoted: 0,
  human_handoffs: 1,
  open_human_handoffs: 1,
  completion_rate_pct: 50,
  handled_count: 5,
  technician_utilization: [
    { technician_id: "T001", name: "Rajesh Kumar", max_daily_capacity: 5, booked_slots: 1 },
    { technician_id: "T002", name: "Amit Verma", max_daily_capacity: 5, booked_slots: 1 },
    { technician_id: "T003", name: "Priya Nair", max_daily_capacity: 5, booked_slots: 1 },
  ],
  status_breakdown: [
    { status: "scheduled", count: 4 },
    { status: "confirmed", count: 3 },
    { status: "cancelled", count: 1 },
    { status: "no_answer", count: 1 },
    { status: "human_handoff", count: 1 },
  ],
  recent_decisions: [],
};

describe("Core UI Components", () => {
  it("renders StatusBadge labels for all key workflow states", () => {
    const { rerender } = render(<StatusBadge value="confirmed" />);
    expect(screen.getByText("Confirmed")).toBeInTheDocument();

    rerender(<StatusBadge value="urgent" />);
    expect(screen.getByText("URGENT")).toBeInTheDocument();

    rerender(<StatusBadge value="do_not_call" />);
    expect(screen.getByText("DND / Opt-Out")).toBeInTheDocument();

    rerender(<StatusBadge value="wrong_key" />);
    expect(screen.getByText("Wrong Key")).toBeInTheDocument();
  });

  it("renders LoadingSkeleton with custom and default labels", () => {
    const { rerender } = render(<LoadingSkeleton />);
    expect(screen.getByText("Loading live telemetry...")).toBeInTheDocument();

    rerender(<LoadingSkeleton label="Syncing schedule matrix..." />);
    expect(screen.getByText("Syncing schedule matrix...")).toBeInTheDocument();
  });
});

describe("OverviewPage", () => {
  it("displays loading skeleton initially when overview data is pending", () => {
    render(
      <OverviewPage
        overview={null}
        appointments={[]}
        loading={true}
        onNavigate={vi.fn()}
      />
    );
    expect(
      screen.getByText("Loading telemetry from PostgreSQL & MongoDB...")
    ).toBeInTheDocument();
  });

  it("renders KPI cards and triggers navigation to Calling Simulator", () => {
    const onNavigate = vi.fn();
    render(
      <OverviewPage
        overview={MOCK_OVERVIEW}
        appointments={[MOCK_APPOINTMENT]}
        loading={false}
        onNavigate={onNavigate}
      />
    );

    expect(screen.getByText("Total Appointments")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("1 / 1")).toBeInTheDocument();
    expect(screen.getByText("Priya Sharma")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Simulate Outbound Call/i }));
    expect(onNavigate).toHaveBeenCalledWith("calling", "C001");
  });
});

describe("HumanHandoffPage", () => {
  it("filters handoff categories and submits status update to backend API", async () => {
    const handoffs: HumanHandoff[] = [
      {
        handoff_id: "HH-001",
        customer_id: "C010",
        customer_name: "Arjun Malhotra",
        appointment_id: "A010",
        reason_category: "urgent_safety",
        urgency: "urgent",
        decision_reason: "Safety-critical spark observed near power cord.",
        review_status: "pending",
        created_at: "2026-12-27T10:00:00Z",
        updated_at: "2026-12-27T10:00:00Z",
      },
      {
        handoff_id: "HH-002",
        customer_id: "C004",
        customer_name: "Vikram Joshi",
        appointment_id: "A004",
        reason_category: "unknown_faq_pricing",
        urgency: "normal",
        decision_reason: "Exact repair pricing unavailable in KB.",
        review_status: "pending",
        created_at: "2026-12-27T10:05:00Z",
        updated_at: "2026-12-27T10:05:00Z",
      },
    ];

    const spy = vi
      .spyOn(api, "updateHandoff")
      .mockResolvedValue({ handoff: { ...handoffs[0], review_status: "resolved" } });
    const onDataMutated = vi.fn();

    render(
      <HumanHandoffPage
        handoffs={handoffs}
        loading={false}
        onDataMutated={onDataMutated}
      />
    );

    expect(screen.getByText(/Human Handoff Dashboard \(2\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Urgent Safety \(1\)/i }));
    expect(screen.getByText(/Arjun Malhotra/i)).toBeInTheDocument();
    expect(screen.queryByText(/Vikram Joshi/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Resolve/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith("HH-001", {
        review_status: "resolved",
        resolution_notes: undefined,
      });
      expect(onDataMutated).toHaveBeenCalledTimes(1);
    });
    spy.mockRestore();
  });
});

describe("CallingSimulatorPage UX", () => {
  it("shows transcript loading indicator while fetching appointment history", async () => {
    let resolveFn!: (val: {
      appointment: Appointment;
      transcript: Array<{ role: string; node?: string; content: string; timestamp: string }>;
      extracted_details: Record<string, unknown> | null;
      call_responses: Array<Record<string, unknown>>;
    }) => void;

    const pendingPromise = new Promise<{
      appointment: Appointment;
      transcript: Array<{ role: string; node?: string; content: string; timestamp: string }>;
      extracted_details: Record<string, unknown> | null;
      call_responses: Array<Record<string, unknown>>;
    }>((res) => {
      resolveFn = res;
    });

    const spy = vi.spyOn(api, "getAppointmentDetail").mockReturnValue(pendingPromise);

    render(
      <CallingSimulatorPage
        appointments={[MOCK_APPOINTMENT]}
        selectedCustomerId="C001"
        onSelectCustomer={vi.fn()}
        onDataMutated={vi.fn()}
        onNavigate={vi.fn()}
      />
    );

    expect(screen.getByTestId("transcript-loading")).toHaveTextContent("Loading call transcript...");

    resolveFn({
      appointment: MOCK_APPOINTMENT,
      transcript: [],
      extracted_details: null,
      call_responses: [],
    });

    await waitFor(() => {
      expect(screen.queryByTestId("transcript-loading")).not.toBeInTheDocument();
    });
    spy.mockRestore();
  });
});
