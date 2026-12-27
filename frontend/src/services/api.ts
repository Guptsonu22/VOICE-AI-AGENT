import type {
  AgentTurnResponse,
  Appointment,
  Customer,
  HealthResponse,
  HumanHandoff,
  MonitoringResponse,
  OverviewStats,
  RAGAnswerResult,
  RAGChunk,
  TechnicianScheduleResponse,
  WaitingListEntry,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // keep default status text
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>("/health"),
  resetDemoData: () => request<{ status: string; message: string }>("/reset-demo-data", { method: "POST" }),
  getOverview: () => request<OverviewStats>("/dashboard/overview"),
  getCustomers: () => request<Customer[]>("/customers"),
  getAppointments: () => request<Appointment[]>("/appointments"),
  getAppointmentDetail: (appointmentId: string) =>
    request<{
      appointment: Appointment;
      transcript: Array<{ role: string; node?: string; content: string; timestamp: string }>;
      extracted_details: Record<string, unknown> | null;
      call_responses: Array<Record<string, unknown>>;
    }>(`/appointments/${appointmentId}`),
  startCall: (customerId: string, appointmentId?: string) =>
    request<AgentTurnResponse>("/calls/start", {
      method: "POST",
      body: JSON.stringify({ customer_id: customerId, appointment_id: appointmentId }),
    }),
  simulateCall: (payload: {
    customer_id: string;
    appointment_id?: string;
    customer_input: string;
    simulate_no_answer?: boolean;
    language?: "English" | "Hindi" | "Hinglish";
  }) =>
    request<AgentTurnResponse>("/calls/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  collectDetails: (payload: {
    customer_id: string;
    appointment_id?: string;
    message: string;
    input_mode?: "text" | "voice";
  }) =>
    request<AgentTurnResponse>("/details/collect", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getTechnicianSchedules: () => request<TechnicianScheduleResponse>("/schedule/technicians"),
  assignSchedule: (payload: {
    action: "assign" | "promote_waitlist";
    customer_id?: string;
    appointment_id?: string;
    waiting_id?: string;
    preferred_time_slot?: string;
    technician_id?: string;
  }) =>
    request<{
      booked?: boolean;
      promoted?: boolean;
      technician_id?: string;
      time_slot?: string;
      reason: string;
      alternative_slots?: string[];
      trace_id: string;
    }>("/schedule/assign", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getWaitingList: () => request<WaitingListEntry[]>("/waiting-list"),
  getHandoffs: () => request<{ handoffs: HumanHandoff[] }>("/handoffs"),
  updateHandoff: (
    handoffId: string,
    payload: { review_status: HumanHandoff["review_status"]; resolution_notes?: string }
  ) =>
    request<{ handoff: HumanHandoff }>(`/handoffs/${handoffId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getRagDocuments: () =>
    request<{
      sources: Array<{ filename: string; title: string; content: string }>;
      chunk_count: number;
      chunks: RAGChunk[];
    }>("/rag/documents"),
  queryRag: (payload: { question: string; customer_id?: string; top_k?: number }) =>
    request<RAGAnswerResult>("/rag/query", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMonitoringLogs: () => request<MonitoringResponse>("/monitoring/logs"),
};
