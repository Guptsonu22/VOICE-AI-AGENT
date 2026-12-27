export type NavTab =
  | "overview"
  | "calling"
  | "details"
  | "schedule"
  | "handoffs"
  | "rag"
  | "monitoring";

export interface ConversationMessage {
  role: "agent" | "customer" | string;
  node?: string;
  content: string;
  timestamp: string;
}

export interface ExtractedRepairDetails {
  customer_id: string;
  appliance_type: string;
  problem_description: string;
  address_landmark: string;
  preferred_time_slot: string;
  language: "English" | "Hindi" | "Hinglish";
  urgency: "normal" | "high" | "urgent";
  requires_human: boolean;
  missing_fields: string[];
  extraction_confidence: number;
}

export interface SchedulingDecision {
  customer_id: string;
  decision:
    | "assigned"
    | "cancelled"
    | "rescheduled"
    | "waiting_list"
    | "human_handoff"
    | "no_answer"
    | "do_not_call";
  technician_id?: string | null;
  time_slot?: string | null;
  reason: string;
  alternative_slots: string[];
  waitlist_promotions: Array<{
    waiting_id: string;
    customer_id: string;
    customer_name: string;
    appointment_id: string;
    technician_id: string;
    time_slot: string;
    reason: string;
  }>;
}

export interface RAGChunk {
  chunk_id: string;
  source: string;
  title: string;
  score?: number;
  content: string;
}

export interface RAGAnswerResult {
  question: string;
  answer: string;
  found_in_kb: boolean;
  escalated_to_human: boolean;
  retrieved_context: RAGChunk[];
  confidence: number;
  human_handoff?: HumanHandoff | null;
  trace_id?: string;
}

export interface AgentTurnResponse {
  customer_id: string;
  appointment_id: string;
  call_status: string;
  agent_message: string;
  next_node: string;
  urgency: string;
  needs_clarification: boolean;
  extracted_details?: ExtractedRepairDetails | null;
  faq_answer?: RAGAnswerResult | null;
  scheduling_decision?: SchedulingDecision | null;
  human_handoff?: HumanHandoff | null;
  conversation_history: ConversationMessage[];
  trace_id: string;
  langsmith_enabled: boolean;
  llm_mode: string;
  error_message?: string | null;
}

export interface Customer {
  customer_id: string;
  name: string;
  phone: string;
  address: string;
  address_landmark: string;
  preferred_language: string;
  dnd_opt_out: boolean;
  appointment_id?: string | null;
  appointment_status?: string | null;
  appliance_type?: string | null;
}

export interface Appointment {
  appointment_id: string;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  address: string;
  address_landmark: string;
  preferred_language: string;
  dnd_opt_out: boolean;
  appliance_type: string;
  problem_description: string;
  scheduled_date: string;
  preferred_time_slot: string | null;
  confirmed_time_slot: string | null;
  assigned_technician_id: string | null;
  technician_name?: string | null;
  status: string;
  urgency: string;
  notes?: string | null;
  is_waitlist_promotion?: boolean;
}

export interface TechnicianScheduleSlot {
  schedule_id: number;
  time_slot: string;
  appointment_id: string;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  appliance_type: string;
  problem_description: string;
  address_landmark: string;
  appointment_status: string;
  urgency: string;
  assigned_reason: string;
  is_waitlist_promotion?: boolean;
}

export interface TechnicianColumn {
  technician_id: string;
  technician_name: string;
  phone: string;
  specialties: string[];
  service_zone: string;
  max_daily_capacity: number;
  active: boolean;
  schedule: TechnicianScheduleSlot[];
}

export interface WaitingListEntry {
  waiting_id: string;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  address_landmark: string;
  preferred_language: string;
  appointment_id: string | null;
  appliance_type: string;
  problem_description: string;
  preferred_time_slot: string;
  priority: number;
  status: string;
  promoted_technician_id?: string | null;
  promoted_time_slot?: string | null;
}

export interface TechnicianScheduleResponse {
  scheduled_date: string;
  technicians: TechnicianColumn[];
  slot_availability: Record<string, string[]>;
  time_slots: string[];
  conflicts_detected: number;
  conflicts: Array<Record<string, unknown>>;
  waiting_list: WaitingListEntry[];
  pending_appointments: Appointment[];
}

export interface HumanHandoff {
  handoff_id: string;
  customer_id: string;
  customer_name?: string;
  customer_phone?: string;
  address_landmark?: string;
  dnd_opt_out?: boolean;
  appointment_id: string | null;
  appliance_type?: string | null;
  problem_description?: string | null;
  preferred_time_slot?: string | null;
  reason_category: string;
  urgency: string;
  decision_reason: string;
  review_status: "pending" | "in_review" | "resolved" | "dismissed";
  resolution_notes?: string | null;
  trace_id?: string | null;
  conversation_snapshot?: ConversationMessage[];
  created_at: string;
  updated_at: string;
}

export interface OverviewStats {
  total_appointments: number;
  confirmed_appointments: number;
  assigned_appointments: number;
  rescheduled_appointments: number;
  cancelled_appointments: number;
  no_answer_cases: number;
  dnd_cases: number;
  human_handoff_appointments: number;
  pending_appointments: number;
  waitlisted_appointments: number;
  total_technicians: number;
  waiting_list_customers: number;
  waiting_list_total: number;
  waitlist_promoted: number;
  human_handoffs: number;
  open_human_handoffs: number;
  completion_rate_pct: number;
  handled_count: number;
  technician_utilization: Array<{
    technician_id: string;
    name: string;
    max_daily_capacity: number;
    booked_slots: number;
  }>;
  status_breakdown: Array<{ status: string; count: number }>;
  recent_decisions: DecisionLogEntry[];
}

export interface DecisionLogEntry {
  _id?: string;
  trace_id: string;
  customer_id: string;
  appointment_id?: string | null;
  call_status: string;
  decision: string;
  technician_id?: string | null;
  time_slot?: string | null;
  reason: string;
  nodes_executed: string[];
  status: string;
  error_message?: string | null;
  created_at: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  databases: {
    postgresql: { status: string; version?: string; error?: string };
    mongodb: { status: string; error?: string };
  };
  ai: {
    llm_provider: string;
    llm_mode: string;
    openai_model: string;
  };
  langsmith: {
    tracing_v2_configured: boolean;
    api_key_present: boolean;
    project: string;
  };
}

export interface MonitoringResponse {
  langsmith: {
    project: string;
    tracing_v2_enabled: boolean;
    endpoint: string;
    note: string;
  };
  decision_logs: DecisionLogEntry[];
  failed_or_escalated: DecisionLogEntry[];
  extracted_details: Array<Record<string, unknown>>;
  transcripts: Array<Record<string, unknown>>;
  handoff_cases: Array<Record<string, unknown>>;
  recent_call_responses: Array<Record<string, unknown>>;
  demo_queries?: {
    postgres_schedule_sql: string;
    postgres_schedule_result: TechnicianColumn[];
    mongodb_handoffs_query: string;
    mongodb_handoffs_result: Array<Record<string, unknown>>;
  };
}
