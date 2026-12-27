import React from "react";

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  scheduled: { label: "Scheduled", cls: "bg-slate-100 text-slate-700 border-slate-300" },
  awaiting_key: { label: "Awaiting Input", cls: "bg-sky-50 text-sky-800 border-sky-200" },
  confirmed: { label: "Confirmed", cls: "bg-teal-50 text-teal-800 border-teal-200" },
  assigned: { label: "Assigned", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  rescheduled: { label: "Rescheduled", cls: "bg-indigo-50 text-indigo-800 border-indigo-200" },
  waiting_list: { label: "Waiting List", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  waiting: { label: "Waiting", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  promoted: { label: "Promoted", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  cancelled: { label: "Cancelled", cls: "bg-zinc-100 text-zinc-600 border-zinc-300" },
  no_answer: { label: "No Answer", cls: "bg-orange-50 text-orange-800 border-orange-200" },
  wrong_key: { label: "Wrong Key", cls: "bg-yellow-50 text-yellow-800 border-yellow-300" },
  do_not_call: { label: "DND / Opt-Out", cls: "bg-rose-50 text-rose-800 border-rose-200" },
  human_handoff: { label: "Human Handoff", cls: "bg-red-50 text-red-800 border-red-300" },
  needs_clarification: { label: "Needs Clarification", cls: "bg-amber-50 text-amber-900 border-amber-300" },
  pending: { label: "Pending Review", cls: "bg-amber-50 text-amber-800 border-amber-300" },
  in_review: { label: "In Review", cls: "bg-sky-50 text-sky-800 border-sky-200" },
  resolved: { label: "Resolved", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  dismissed: { label: "Dismissed", cls: "bg-zinc-100 text-zinc-600 border-zinc-300" },
  urgent: { label: "URGENT", cls: "bg-red-600 text-white border-red-700" },
  high: { label: "HIGH", cls: "bg-amber-500 text-white border-amber-600" },
  normal: { label: "Normal", cls: "bg-slate-100 text-slate-700 border-slate-200" },
};

export const StatusBadge: React.FC<{ value: string; className?: string }> = ({
  value,
  className = "",
}) => {
  const key = (value || "scheduled").toLowerCase();
  const cfg = STATUS_MAP[key] || {
    label: value,
    cls: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border font-mono-code tracking-tight ${cfg.cls} ${className}`}
    >
      {cfg.label}
    </span>
  );
};
