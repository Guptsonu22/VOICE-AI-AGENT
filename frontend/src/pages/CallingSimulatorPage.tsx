import React, { useEffect, useState } from "react";
import {
  Ban,
  Mic,
  MicOff,
  PhoneCall,
  PhoneMissed,
  Send,
  Volume2,
  VolumeX,
  ArrowRight,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { AgentTurnResponse, Appointment, ConversationMessage, NavTab } from "../types";

interface CallingSimulatorPageProps {
  appointments: Appointment[];
  selectedCustomerId: string;
  onSelectCustomer: (customerId: string) => void;
  onDataMutated: () => void;
  onNavigate: (tab: NavTab, customerId?: string) => void;
}

export const CallingSimulatorPage: React.FC<CallingSimulatorPageProps> = ({
  appointments,
  selectedCustomerId,
  onSelectCustomer,
  onDataMutated,
  onNavigate,
}) => {
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [callStatus, setCallStatus] = useState<string>("scheduled");
  const [customInput, setCustomInput] = useState("");
  const [lastResult, setLastResult] = useState<AgentTurnResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [listening, setListening] = useState(false);

  const selectedAppt =
    appointments.find((a) => a.customer_id === selectedCustomerId) || appointments[0];

  useEffect(() => {
    if (!selectedAppt) return;
    setCallStatus(selectedAppt.status);
    setError(null);
    api
      .getAppointmentDetail(selectedAppt.appointment_id)
      .then((res) => {
        setMessages(res.transcript || []);
      })
      .catch(() => setMessages([]));
  }, [selectedAppt?.appointment_id]);

  const speakText = (text: string) => {
    if (!voiceEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  };

  const handleStartCall = async () => {
    if (!selectedAppt) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.startCall(selectedAppt.customer_id, selectedAppt.appointment_id);
      setMessages(res.conversation_history);
      setCallStatus(res.call_status);
      setLastResult(res);
      speakText(res.agent_message);
      onDataMutated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start call");
    } finally {
      setBusy(false);
    }
  };

  const handleCallInput = async (input: string, simulateNoAnswer = false) => {
    if (!selectedAppt) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.simulateCall({
        customer_id: selectedAppt.customer_id,
        appointment_id: selectedAppt.appointment_id,
        customer_input: input,
        simulate_no_answer: simulateNoAnswer,
      });
      setMessages(res.conversation_history);
      setCallStatus(res.call_status);
      setLastResult(res);
      setCustomInput("");
      speakText(res.agent_message);
      onDataMutated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Simulation turn failed");
    } finally {
      setBusy(false);
    }
  };

  const handleVoiceCapture = () => {
    const SpeechRec =
      (window as unknown as { webkitSpeechRecognition?: new () => unknown; SpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setError("Web Speech recognition is unavailable in this browser; please type or click quick buttons.");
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
        setCustomInput(transcript);
        void handleCallInput(transcript);
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  return (
    <div className="space-y-5 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
            Agent 1 • Outbound Voice Simulator
          </p>
          <h1 className="text-2xl font-display font-bold text-ink">
            Calling Agent Simulation
          </h1>
        </div>

        <button
          onClick={() => setVoiceEnabled((v) => !v)}
          className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium border transition-colors ${
            voiceEnabled
              ? "bg-tealSignal text-white border-tealSignal"
              : "bg-white text-slate-700 border-[#DEDAD0] hover:bg-slate-50"
          }`}
        >
          {voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
          {voiceEnabled ? "Browser TTS Voice On" : "Browser TTS Off (Text Mode)"}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Customer Profile & Controls */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-4">
            <div>
              <label className="block text-xs font-mono-code uppercase text-slate-500 mb-1.5">
                Select Tomorrow&apos;s Customer
              </label>
              <select
                value={selectedAppt?.customer_id || ""}
                onChange={(e) => onSelectCustomer(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg border border-[#D4CFC3] bg-[#FAF9F5] text-sm font-medium focus:outline-none focus:ring-2 focus:ring-tealSignal"
              >
                {appointments.map((a) => (
                  <option key={a.appointment_id} value={a.customer_id}>
                    {a.customer_id} — {a.customer_name} ({a.appliance_type}) [{a.status}]
                  </option>
                ))}
              </select>
            </div>

            {selectedAppt && (
              <div className="p-4 rounded-lg bg-[#F8F7F4] border border-[#E7E3D9] space-y-2.5 text-sm">
                <div className="flex items-center justify-between">
                  <span className="font-display font-bold text-base text-ink">
                    {selectedAppt.customer_name}
                  </span>
                  <StatusBadge value={callStatus} />
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs text-slate-600">
                  <div>
                    <span className="text-slate-400 block">Phone</span>
                    <span className="font-mono-code">{selectedAppt.customer_phone}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Preferred Language</span>
                    <span>{selectedAppt.preferred_language}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Appliance</span>
                    <span>{selectedAppt.appliance_type}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Preferred Slot</span>
                    <span className="font-mono-code">
                      {selectedAppt.preferred_time_slot || "Unset"}
                    </span>
                  </div>
                </div>
                <div className="text-xs text-slate-600">
                  <span className="text-slate-400 block">Landmark</span>
                  <span>{selectedAppt.address_landmark}</span>
                </div>
                {selectedAppt.dnd_opt_out && (
                  <div className="p-2 rounded bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
                    DND Opt-Out Active — Outbound calls are blocked for this customer.
                  </div>
                )}
              </div>
            )}

            <button
              onClick={handleStartCall}
              disabled={busy || !selectedAppt}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-rail hover:bg-slate-800 disabled:opacity-50 text-white text-sm font-medium transition-colors"
            >
              <PhoneCall className="w-4 h-4 text-teal-400" />
              Start Simulated Outbound Call
            </button>

            <div className="pt-2 border-t border-[#EBE8DF]">
              <div className="text-xs font-mono-code uppercase text-slate-500 mb-2.5">
                IVR Keypad &amp; Edge-Case Simulators
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => handleCallInput("1")}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-teal-50 hover:bg-teal-100 text-teal-900 border border-teal-200 text-xs font-semibold text-left"
                >
                  Press 1 • Confirm
                </button>
                <button
                  onClick={() => handleCallInput("2")}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-zinc-100 hover:bg-zinc-200 text-zinc-900 border border-zinc-300 text-xs font-semibold text-left"
                >
                  Press 2 • Cancel
                </button>
                <button
                  onClick={() => handleCallInput("3")}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-900 border border-indigo-200 text-xs font-semibold text-left"
                >
                  Press 3 • Reschedule
                </button>
                <button
                  onClick={() => handleCallInput("7")}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-yellow-50 hover:bg-yellow-100 text-yellow-900 border border-yellow-300 text-xs font-semibold text-left"
                >
                  Wrong Key (7) • Case 1
                </button>
                <button
                  onClick={() => handleCallInput("", true)}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-orange-50 hover:bg-orange-100 text-orange-900 border border-orange-200 text-xs font-semibold text-left flex items-center gap-1.5"
                >
                  <PhoneMissed className="w-3.5 h-3.5" />
                  No Answer • Case 2
                </button>
                <button
                  onClick={() => handleCallInput("Do not call me again.")}
                  disabled={busy}
                  className="px-3 py-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-900 border border-rose-200 text-xs font-semibold text-left flex items-center gap-1.5"
                >
                  <Ban className="w-3.5 h-3.5" />
                  DND Opt-Out • Case 8
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Simulated Conversation Transcript */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-[#DEDAD0] flex flex-col min-h-[520px]">
          <div className="px-5 py-4 border-b border-[#EBE8DF] flex items-center justify-between">
            <div>
              <h2 className="font-display font-semibold text-base text-ink">
                Call Transcript &amp; State
              </h2>
              <p className="text-xs font-mono-code text-slate-500">
                {lastResult ? `Trace: ${lastResult.trace_id}` : "Ready to dial"}
              </p>
            </div>
            {(callStatus === "confirmed" || callStatus === "rescheduled") && selectedAppt && (
              <button
                onClick={() => onNavigate("details", selectedAppt.customer_id)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-tealSignal text-white text-xs font-medium hover:bg-teal-800"
              >
                Continue to Detail Agent
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          <div className="flex-1 p-5 space-y-3 overflow-y-auto max-h-[420px] bg-[#FAF9F5]">
            {messages.length === 0 ? (
              <div className="text-center py-14 text-slate-400 text-sm">
                Click <strong>Start Simulated Outbound Call</strong> to initiate the exact required voice prompt.
              </div>
            ) : (
              messages.map((msg, idx) => {
                const isAgent = msg.role === "agent";
                return (
                  <div
                    key={idx}
                    className={`flex flex-col ${isAgent ? "items-start" : "items-end"}`}
                  >
                    <span className="text-[10px] font-mono-code text-slate-400 mb-1">
                      {isAgent ? `AI (${msg.node || "agent"})` : "Customer"}
                    </span>
                    <div
                      className={`max-w-[85%] px-4 py-2.5 rounded-xl text-sm leading-relaxed ${
                        isAgent
                          ? "bg-white border border-[#DEDAD0] text-ink shadow-2xs"
                          : "bg-rail text-white"
                      }`}
                    >
                      {msg.content}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {lastResult?.scheduling_decision && (
            <div className="px-5 py-3 bg-[#F3F1EA] border-t border-[#DEDAD0] text-xs flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-mono-code font-semibold uppercase text-slate-600 mr-2">
                  Decision:
                </span>
                <StatusBadge value={lastResult.scheduling_decision.decision} />
                <span className="ml-2 text-slate-700">{lastResult.scheduling_decision.reason}</span>
              </div>
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (customInput.trim()) void handleCallInput(customInput.trim());
            }}
            className="p-4 border-t border-[#EBE8DF] flex items-center gap-2 bg-white rounded-b-xl"
          >
            <button
              type="button"
              onClick={handleVoiceCapture}
              title="Speak customer response"
              className={`p-2.5 rounded-lg border transition-colors ${
                listening
                  ? "bg-red-50 border-red-300 text-red-600"
                  : "bg-[#F8F7F4] border-[#D4CFC3] text-slate-600 hover:bg-slate-100"
              }`}
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
            <input
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              placeholder='Type key (1, 2, 3, 7) or phrase (e.g. "Do not call me again")...'
              className="flex-1 px-3 py-2 rounded-lg border border-[#D4CFC3] text-sm focus:outline-none focus:ring-2 focus:ring-tealSignal"
            />
            <button
              type="submit"
              disabled={busy || !customInput.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-tealSignal hover:bg-teal-800 disabled:opacity-50 text-white text-sm font-medium"
            >
              <Send className="w-4 h-4" />
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
