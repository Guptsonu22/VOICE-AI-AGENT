// ==============================================================================
// Shramii Voice AI Agent - MongoDB Collections, Example Document & Demo Queries
// ==============================================================================

const db = db.getSiblingDB("shramii_voice_agent");

// Ensure indexes across the 4 MongoDB collections
db.call_transcripts.createIndex({ customer_id: 1, updated_at: -1 });
db.call_transcripts.createIndex({ appointment_id: 1 });

db.extracted_customer_details.createIndex({ customer_id: 1, created_at: -1 });
db.extracted_customer_details.createIndex({ urgency: 1, requires_human: 1 });

db.agent_decision_logs.createIndex({ customer_id: 1, created_at: -1 });
db.agent_decision_logs.createIndex({ decision: 1, created_at: -1 });

db.human_handoff_cases.createIndex({ review_status: 1, urgency: 1, created_at: -1 });
db.human_handoff_cases.createIndex({ handoff_id: 1 }, { unique: true });

// ------------------------------------------------------------------------------
// 1. Example Saved Document (extracted_customer_details + call_transcripts)
// ------------------------------------------------------------------------------
const exampleExtractedDetail = {
  customer_id: "C001",
  appointment_id: "A001",
  appliance_type: "Washing Machine",
  problem_description: "Machine is not draining water",
  address_landmark: "Near City Mall",
  preferred_time_slot: "14:00-16:00",
  language: "English",
  urgency: "normal",
  requires_human: false,
  missing_fields: [],
  extraction_confidence: 0.95,
  raw_utterance: "My washing machine is not draining water, I live near City Mall, afternoon 2 to 4 works.",
  trace_id: "langgraph-run-demo-001",
  created_at: new Date()
};

const exampleHandoffCase = {
  handoff_id: "HH-SEED-010",
  customer_id: "C010",
  appointment_id: "A010",
  customer_name: "Arjun Malhotra",
  appliance_type: "Microwave",
  reason_category: "urgent_safety",
  urgency: "urgent",
  decision_reason: "Safety-critical electrical spark reported near microwave power cord; escalated immediately.",
  review_status: "pending",
  conversation_snapshot: [
    {
      role: "agent",
      content: "Hello! This is the Home Appliance Repair Service. Your repair visit is scheduled for tomorrow. Press 1 to confirm, 2 to cancel, or 3 to reschedule."
    },
    {
      role: "customer",
      content: "1"
    },
    {
      role: "customer",
      content: "Slight spark observed near power cord plug"
    },
    {
      role: "agent",
      content: "Please switch off and unplug the microwave immediately if it is safe to do so. I am connecting you with our human support specialist right away."
    }
  ],
  trace_id: "seed-trace-c010",
  created_at: new Date(),
  updated_at: new Date()
};

// ------------------------------------------------------------------------------
// 2. Demo MongoDB Query: Find All Cases Sent to Human Handoff
// ------------------------------------------------------------------------------
// Query A: Active/all human handoff cases sorted with urgent cases first
db.human_handoff_cases
  .find({
    review_status: { $in: ["pending", "in_review", "resolved"] }
  })
  .sort({ urgency: -1, created_at: -1 });

// Query B: Decision logs where LangGraph routed to human handoff
db.agent_decision_logs
  .find({
    decision: "human_handoff"
  })
  .sort({ created_at: -1 });
