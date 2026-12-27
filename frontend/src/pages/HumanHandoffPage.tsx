import React, { useState } from "react";
import { Check, ShieldAlert, X } from "lucide-react";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { HumanHandoff } from "../types";

interface HumanHandoffPageProps {
  handoffs: HumanHandoff[];
  loading: boolean;
  onDataMutated: () => void;
}

const CATEGORY_LABELS: Record<string, string> = {
  all: "All Cases",
  urgent_safety: "Urgent Safety",
  unclear_details: "Unclear Details",
  unknown_faq_pricing: "Unknown FAQ / Cost",
  dnd_request: "DND Requests",
};

export const HumanHandoffPage: React.FC<HumanHandoffPageProps> = ({
  handoffs,
  loading,
  onDataMutated,
}) => {
  const [filterCat, setFilterCat] = useState("all");
  const [notesById, setNotesById] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const filtered =
    filterCat === "all"
      ? handoffs
      : handoffs.filter((h) => h.reason_category === filterCat);

  const updateStatus = async (
    handoffId: string,
    reviewStatus: HumanHandoff["review_status"]
  ) => {
    setBusyId(handoffId);
    setError(null);
    try {
      await api.updateHandoff(handoffId, {
        review_status: reviewStatus,
        resolution_notes: notesById[handoffId] || undefined,
      });
      onDataMutated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update handoff");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-crimsonSignal font-semibold">
            Escalation Queue • Safety, Ambiguity, Pricing &amp; DND
          </p>
          <h1 className="text-2xl font-display font-bold text-ink">
            Human Handoff Dashboard ({handoffs.length})
          </h1>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {Object.entries(CATEGORY_LABELS).map(([key, label]) => {
          const count =
            key === "all"
              ? handoffs.length
              : handoffs.filter((h) => h.reason_category === key).length;
          return (
            <button
              key={key}
              onClick={() => setFilterCat(key)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                filterCat === key
                  ? "bg-rail text-white border-rail"
                  : "bg-white text-slate-700 border-[#DEDAD0] hover:bg-slate-50"
              }`}
            >
              {label} ({count})
            </button>
          );
        })}
      </div>

      {loading && handoffs.length === 0 ? (
        <LoadingSkeleton label="Loading human handoff escalation queue..." />
      ) : filtered.length === 0 ? (
        <div className="bg-white rounded-xl border border-[#DEDAD0] p-12 text-center text-slate-400 text-sm">
          No human handoff cases match this category right now.
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          {filtered.map((h) => (
            <div
              key={h.handoff_id}
              className={`bg-white rounded-xl border p-5 space-y-3.5 ${
                h.urgency === "urgent" ? "border-red-300 shadow-sm" : "border-[#DEDAD0]"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono-code text-xs font-semibold text-slate-500">
                      {h.handoff_id}
                    </span>
                    <StatusBadge value={h.urgency} />
                    <span className="px-2 py-0.5 rounded bg-[#EBE8DF] text-slate-700 text-xs font-mono-code">
                      {CATEGORY_LABELS[h.reason_category] || h.reason_category}
                    </span>
                  </div>
                  <h3 className="font-display font-bold text-base text-ink mt-1.5 flex items-center gap-2">
                    <ShieldAlert
                      className={`w-4 h-4 ${
                        h.urgency === "urgent" ? "text-red-600" : "text-amber-600"
                      }`}
                    />
                    {h.customer_name || h.customer_id} ({h.customer_id})
                  </h3>
                </div>
                <StatusBadge value={h.review_status} />
              </div>

              <div className="p-3 rounded-lg bg-[#FAF9F5] border border-[#E7E3D9] text-xs space-y-1">
                <div className="font-mono-code uppercase text-[10px] text-slate-400">
                  One-Line Decision Reason
                </div>
                <p className="text-sm text-ink font-medium">{h.decision_reason}</p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs text-slate-600">
                <div>
                  <span className="text-slate-400 block">Phone</span>
                  <span className="font-mono-code">{h.customer_phone || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Appliance</span>
                  <span>{h.appliance_type || "—"}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Landmark</span>
                  <span className="truncate block">{h.address_landmark || "—"}</span>
                </div>
              </div>

              {h.conversation_snapshot && h.conversation_snapshot.length > 0 && (
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1 max-h-28 overflow-y-auto">
                  <div className="text-[10px] font-mono-code uppercase text-slate-400">
                    Conversation Snapshot (MongoDB)
                  </div>
                  {h.conversation_snapshot.slice(-3).map((msg, i) => (
                    <div key={i} className="text-xs text-slate-700">
                      <strong className="font-mono-code uppercase text-[10px] mr-1.5">
                        {msg.role}:
                      </strong>
                      {msg.content}
                    </div>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-[#EBE8DF] flex flex-col sm:flex-row gap-2">
                <input
                  value={notesById[h.handoff_id] ?? h.resolution_notes ?? ""}
                  onChange={(e) =>
                    setNotesById((prev) => ({ ...prev, [h.handoff_id]: e.target.value }))
                  }
                  placeholder="Add coordinator resolution note..."
                  className="flex-1 px-3 py-1.5 rounded-lg border border-[#D4CFC3] text-xs"
                />
                <div className="flex gap-1.5">
                  <button
                    onClick={() => void updateStatus(h.handoff_id, "in_review")}
                    disabled={busyId === h.handoff_id}
                    className="px-2.5 py-1.5 rounded-lg bg-sky-50 hover:bg-sky-100 text-sky-900 border border-sky-200 text-xs font-medium"
                  >
                    In Review
                  </button>
                  <button
                    onClick={() => void updateStatus(h.handoff_id, "resolved")}
                    disabled={busyId === h.handoff_id}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-tealSignal hover:bg-teal-800 disabled:opacity-50 text-white text-xs font-medium"
                  >
                    <Check className="w-3.5 h-3.5" />
                    Resolve
                  </button>
                  <button
                    onClick={() => void updateStatus(h.handoff_id, "dismissed")}
                    disabled={busyId === h.handoff_id}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-zinc-100 hover:bg-zinc-200 disabled:opacity-50 text-zinc-700 border border-zinc-300 text-xs font-medium"
                  >
                    <X className="w-3.5 h-3.5" />
                    Dismiss
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
