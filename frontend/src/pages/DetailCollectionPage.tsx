import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle, Mic, MicOff, Send, Sparkles } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type {
  AgentTurnResponse,
  Appointment,
  ConversationMessage,
  ExtractedRepairDetails,
} from "../types";

interface DetailCollectionPageProps {
  appointments: Appointment[];
  selectedCustomerId: string;
  onSelectCustomer: (customerId: string) => void;
  onDataMutated: () => void;
}

const MULTILINGUAL_PRESETS = [
  {
    label: "English Complete",
    text: "My washing machine is not draining water, I live near City Mall, please send someone 14:00-16:00.",
  },
  {
    label: "Hindi (Devanagari)",
    text: "मेरी फ्रिज नीचे से ठंडी नहीं हो रही है। हनुमान मंदिर चौक के पास घर है। सुबह 9 से 11 बजे भेज दीजिए।",
  },
  {
    label: "Hinglish",
    text: "Mera split AC thandi hawa nahi de raha hai, Sector 18 Metro Gate 2 ke paas, 12 se 2 baje bhej dena.",
  },
  {
    label: "Case 3: Not Home",
    text: "Actually, I will not be home.",
  },
  {
    label: "Case 4: Ambiguous Time",
    text: "Come sometime after lunch, maybe. Microwave is not heating near Green Park Market.",
  },
  {
    label: "Case 5: Full Slot (10-12)",
    text: "Washing machine is not draining water near City Mall, send technician 10:00-12:00.",
  },
  {
    label: "Case 6: Burning Smell",
    text: "There is a strong burning smell and smoke coming from the appliance!",
  },
  {
    label: "Case 7: Repair Cost?",
    text: "How much will the repair cost?",
  },
];

export const DetailCollectionPage: React.FC<DetailCollectionPageProps> = ({
  appointments,
  selectedCustomerId,
  onSelectCustomer,
  onDataMutated,
}) => {
  const [messageInput, setMessageInput] = useState("");
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [extracted, setExtracted] = useState<ExtractedRepairDetails | null>(null);
  const [lastTurn, setLastTurn] = useState<AgentTurnResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [listening, setListening] = useState(false);

  const selectedAppt =
    appointments.find((a) => a.customer_id === selectedCustomerId) || appointments[0];

  useEffect(() => {
    if (!selectedAppt) return;
    setError(null);
    api
      .getAppointmentDetail(selectedAppt.appointment_id)
      .then((res) => {
        setMessages(res.transcript || []);
        if (res.extracted_details) {
          setExtracted(res.extracted_details as unknown as ExtractedRepairDetails);
        } else {
          setExtracted(null);
        }
      })
      .catch(() => {
        setMessages([]);
        setExtracted(null);
      });
  }, [selectedAppt?.appointment_id]);

  const sendMessage = async (text: string, mode: "text" | "voice" = "text") => {
    if (!selectedAppt || !text.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.collectDetails({
        customer_id: selectedAppt.customer_id,
        appointment_id: selectedAppt.appointment_id,
        message: text.trim(),
        input_mode: mode,
      });
      setMessages(res.conversation_history);
      setExtracted(res.extracted_details || null);
      setLastTurn(res);
      setMessageInput("");
      onDataMutated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to collect details");
    } finally {
      setBusy(false);
    }
  };

  const handleVoiceMic = () => {
    const SpeechRec =
      (window as unknown as { webkitSpeechRecognition?: new () => unknown; SpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setError("Speech-to-text requires Chrome/Edge Web Speech support. Use text input or presets.");
      return;
    }
    const rec = new SpeechRec() as {
      lang: string;
      interimResults: boolean;
      onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
      onerror: () => void;
      onend: () => void;
      start: () => void;
    };
    rec.lang = "en-IN";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript || "";
      if (transcript) {
        setMessageInput(transcript);
        void sendMessage(transcript, "voice");
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const confidencePct = extracted ? Math.round(extracted.extraction_confidence * 100) : 0;

  return (
    <div className="space-y-5 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
            Agent 2 • Multilingual Structured Extraction
          </p>
          <h1 className="text-2xl font-display font-bold text-ink">
            Detail Collection Interface
          </h1>
        </div>
        <select
          value={selectedAppt?.customer_id || ""}
          onChange={(e) => onSelectCustomer(e.target.value)}
          className="px-3 py-2 rounded-lg border border-[#D4CFC3] bg-white text-sm font-medium"
        >
          {appointments.map((a) => (
            <option key={a.appointment_id} value={a.customer_id}>
              {a.customer_id} — {a.customer_name} ({a.status})
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      {/* Multilingual & Edge Case Sample Chips */}
      <div className="bg-white rounded-xl border border-[#DEDAD0] p-4">
        <div className="flex items-center gap-2 text-xs font-mono-code uppercase text-slate-500 mb-2.5">
          <Sparkles className="w-3.5 h-3.5 text-tealSignal" />
          One-Click English / Hindi / Hinglish &amp; Test Case Inputs
        </div>
        <div className="flex flex-wrap gap-2">
          {MULTILINGUAL_PRESETS.map((preset) => (
            <button
              key={preset.label}
              onClick={() => void sendMessage(preset.text)}
              disabled={busy}
              className="px-3 py-1.5 rounded-lg bg-[#F4F3EE] hover:bg-[#E7E3D9] border border-[#D4CFC3] text-xs font-medium text-ink transition-colors"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Chat Interface */}
        <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] flex flex-col min-h-[480px]">
          <div className="px-5 py-3.5 border-b border-[#EBE8DF] flex items-center justify-between">
            <span className="font-display font-semibold text-sm text-ink">
              Conversation ({selectedAppt?.customer_name})
            </span>
            <StatusBadge value={lastTurn?.call_status || selectedAppt?.status || "scheduled"} />
          </div>

          <div className="flex-1 p-4 space-y-3 overflow-y-auto max-h-[380px] bg-[#FAF9F5]">
            {messages.length === 0 ? (
              <div className="text-center py-12 text-slate-400 text-sm">
                Send a message in English, Hindi, or Hinglish—or click one of the preset scenarios above.
              </div>
            ) : (
              messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${m.role === "agent" ? "items-start" : "items-end"}`}
                >
                  <span className="text-[10px] font-mono-code text-slate-400 mb-1">
                    {m.role === "agent" ? `AI (${m.node || "detail_agent"})` : "Customer"}
                  </span>
                  <div
                    className={`max-w-[85%] px-3.5 py-2.5 rounded-xl text-sm ${
                      m.role === "agent"
                        ? "bg-white border border-[#DEDAD0] text-ink"
                        : "bg-rail text-white"
                    }`}
                  >
                    {m.content}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(messageInput);
            }}
            className="p-3.5 border-t border-[#EBE8DF] flex items-center gap-2"
          >
            <button
              type="button"
              onClick={handleVoiceMic}
              className={`p-2.5 rounded-lg border ${
                listening
                  ? "bg-red-50 border-red-300 text-red-600"
                  : "bg-[#F8F7F4] border-[#D4CFC3] text-slate-600"
              }`}
              title="Voice STT Input"
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
            <input
              value={messageInput}
              onChange={(e) => setMessageInput(e.target.value)}
              placeholder="Describe appliance issue, landmark, and time slot (Hindi/English/Hinglish)..."
              className="flex-1 px-3 py-2 rounded-lg border border-[#D4CFC3] text-sm focus:outline-none focus:ring-2 focus:ring-tealSignal"
            />
            <button
              type="submit"
              disabled={busy || !messageInput.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-tealSignal hover:bg-teal-800 disabled:opacity-50 text-white text-sm font-medium"
            >
              <Send className="w-4 h-4" />
              Extract
            </button>
          </form>
        </div>

        {/* Right: Validated Pydantic JSON, Urgency, Missing Fields, Confidence */}
        <div className="lg:col-span-6 space-y-4">
          {extracted?.urgency === "urgent" && (
            <div className="p-4 rounded-xl bg-red-600 text-white flex items-start gap-3 shadow-sm">
              <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
              <div className="text-sm">
                <div className="font-display font-bold">
                  SAFETY-CRITICAL URGENT ESCALATION
                </div>
                <p className="text-red-100 mt-0.5">
                  Urgency marked <strong className="underline">urgent</strong>. Remote diagnosis blocked; immediate human handoff created.
                </p>
              </div>
            </div>
          )}

          <div className="bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display font-semibold text-base text-ink">
                Extraction Telemetry
              </h2>
              {extracted && <StatusBadge value={extracted.urgency} />}
            </div>

            {extracted ? (
              <>
                <div>
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <span className="text-slate-500 font-medium">Extraction Confidence</span>
                    <span className="font-mono-code font-semibold text-ink">
                      {confidencePct}%
                    </span>
                  </div>
                  <div className="w-full h-2.5 rounded-full bg-[#EBE8DF] overflow-hidden">
                    <div
                      className="h-full bg-tealSignal transition-all duration-300"
                      style={{ width: `${confidencePct}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="text-xs font-medium text-slate-500 mb-2">
                    Missing / Unclear Fields
                  </div>
                  {extracted.missing_fields.length === 0 ? (
                    <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
                      <CheckCircle className="w-3.5 h-3.5" />
                      All required fields validated
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {extracted.missing_fields.map((field) => (
                        <span
                          key={field}
                          className="px-2.5 py-1 rounded-md bg-amber-50 border border-amber-300 text-amber-900 text-xs font-mono-code"
                        >
                          missing: {field}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <div className="text-xs font-medium text-slate-500 mb-1.5">
                    Validated Pydantic JSON Output
                  </div>
                  <pre className="p-4 rounded-lg bg-[#0F1722] text-emerald-300 font-mono-code text-xs overflow-x-auto leading-relaxed">
                    {JSON.stringify(extracted, null, 2)}
                  </pre>
                </div>
              </>
            ) : (
              <div className="text-sm text-slate-400 py-8 text-center">
                No extracted JSON yet for this customer turn.
              </div>
            )}

            {lastTurn?.scheduling_decision && (
              <div className="p-3.5 rounded-lg bg-[#F4F3EE] border border-[#D4CFC3] space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono-code uppercase text-slate-500">
                    Decision Agent Result
                  </span>
                  <StatusBadge value={lastTurn.scheduling_decision.decision} />
                </div>
                <p className="text-xs text-slate-700">{lastTurn.scheduling_decision.reason}</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
