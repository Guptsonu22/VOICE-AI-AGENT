import React, { useState } from "react";
import { AlertCircle, CheckCircle2, Clock, ShieldCheck, UserPlus } from "lucide-react";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { TechnicianScheduleResponse } from "../types";

interface TechnicianSchedulePageProps {
  scheduleData: TechnicianScheduleResponse | null;
  loading: boolean;
  onDataMutated: () => void;
}

export const TechnicianSchedulePage: React.FC<TechnicianSchedulePageProps> = ({
  scheduleData,
  loading,
  onDataMutated,
}) => {
  const [selectedSlot, setSelectedSlot] = useState("14:00-16:00");
  const [selectedTech, setSelectedTech] = useState("");
  const [selectedCustomer, setSelectedCustomer] = useState("C001");
  const [actionMsg, setActionMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  if (loading && !scheduleData) {
    return <LoadingSkeleton label="Loading technician roster and slot availability..." />;
  }
  if (!scheduleData) {
    return (
      <div className="bg-white rounded-xl border border-[#DEDAD0] p-10 text-center text-sm text-slate-500">
        Unable to load technician schedule. Verify backend connectivity and click Retry.
      </div>
    );
  }

  const handleAssignVisit = async () => {
    setBusy(true);
    setActionMsg(null);
    try {
      const res = await api.assignSchedule({
        action: "assign",
        customer_id: selectedCustomer,
        preferred_time_slot: selectedSlot,
        technician_id: selectedTech || undefined,
      });
      setActionMsg({
        ok: Boolean(res.booked),
        text: res.booked
          ? `${res.reason}`
          : `${res.reason} Alternatives: ${(res.alternative_slots || []).join(", ")}`,
      });
      onDataMutated();
    } catch (e) {
      setActionMsg({ ok: false, text: e instanceof Error ? e.message : "Assignment failed" });
    } finally {
      setBusy(false);
    }
  };

  const handlePromoteWaitlist = async (waitingId: string, prefSlot: string) => {
    setBusy(true);
    setActionMsg(null);
    try {
      const res = await api.assignSchedule({
        action: "promote_waitlist",
        waiting_id: waitingId,
        preferred_time_slot: selectedSlot || prefSlot,
      });
      setActionMsg({
        ok: Boolean(res.promoted),
        text: res.reason,
      });
      onDataMutated();
    } catch (e) {
      setActionMsg({ ok: false, text: e instanceof Error ? e.message : "Promotion failed" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
            Agent 3 • Conflict-Free Technician Roster
          </p>
          <h1 className="text-2xl font-display font-bold text-ink">
            Tomorrow&apos;s Technician Schedule ({scheduleData.scheduled_date})
          </h1>
        </div>

        <div
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-mono-code border ${
            scheduleData.conflicts_detected === 0
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-red-50 border-red-300 text-red-900"
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          Conflicts Detected: {scheduleData.conflicts_detected} • Unique Index Protected
        </div>
      </div>

      {actionMsg && (
        <div
          className={`p-3.5 rounded-xl border text-sm flex items-start gap-2.5 ${
            actionMsg.ok
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-amber-50 border-amber-300 text-amber-900"
          }`}
        >
          {actionMsg.ok ? (
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          )}
          <span>{actionMsg.text}</span>
        </div>
      )}

      {/* Slot Availability Strip & Manual Decision Trigger */}
      <div className="bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h2 className="font-display font-semibold text-base text-ink">
              Slot Capacity Matrix &amp; Conflict Tester
            </h2>
            <p className="text-xs text-slate-500">
              Test Case 5 directly by trying to book 10:00-12:00 when all 3 technicians are full.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedCustomer}
              onChange={(e) => setSelectedCustomer(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-[#D4CFC3] text-xs font-medium bg-[#FAF9F5]"
            >
              {scheduleData.pending_appointments.map((a) => (
                <option key={a.appointment_id} value={a.customer_id}>
                  {a.customer_id} — {a.customer_name} ({a.appliance_type})
                </option>
              ))}
              {scheduleData.pending_appointments.length === 0 && (
                <option value="C001">C001 — Priya Sharma</option>
              )}
            </select>
            <select
              value={selectedSlot}
              onChange={(e) => setSelectedSlot(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-[#D4CFC3] text-xs font-mono-code bg-[#FAF9F5]"
            >
              {scheduleData.time_slots.map((slot) => (
                <option key={slot} value={slot}>
                  {slot} ({(scheduleData.slot_availability[slot] || []).length} tech free)
                </option>
              ))}
            </select>
            <select
              value={selectedTech}
              onChange={(e) => setSelectedTech(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg border border-[#D4CFC3] text-xs font-mono-code bg-[#FAF9F5]"
            >
              <option value="">Auto-Match Best Tech</option>
              {scheduleData.technicians.map((t) => (
                <option key={t.technician_id} value={t.technician_id}>
                  {t.technician_id} ({t.technician_name})
                </option>
              ))}
            </select>
            <button
              onClick={handleAssignVisit}
              disabled={busy}
              className="px-3.5 py-1.5 rounded-lg bg-tealSignal hover:bg-teal-800 disabled:opacity-50 text-white text-xs font-medium"
            >
              Run Decision Assign
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
          {scheduleData.time_slots.map((slot) => {
            const free = scheduleData.slot_availability[slot] || [];
            const isFull = free.length === 0;
            return (
              <div
                key={slot}
                className={`p-3 rounded-lg border ${
                  isFull
                    ? "bg-red-50/70 border-red-200"
                    : "bg-[#F8F7F4] border-[#E5E1D8]"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono-code text-xs font-semibold text-ink">{slot}</span>
                  <span
                    className={`text-[10px] font-mono-code font-semibold px-1.5 py-0.5 rounded ${
                      isFull ? "bg-red-600 text-white" : "bg-emerald-100 text-emerald-800"
                    }`}
                  >
                    {isFull ? "FULL" : `${free.length} FREE`}
                  </span>
                </div>
                <div className="mt-1 text-[11px] font-mono-code text-slate-500">
                  {isFull ? "No techs open" : free.join(", ")}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Three Technician Columns */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {scheduleData.technicians.map((tech) => (
          <div
            key={tech.technician_id}
            className="bg-white rounded-xl border border-[#DEDAD0] flex flex-col overflow-hidden"
          >
            <div className="p-4 bg-[#0F1722] text-white space-y-2">
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-[11px] font-mono-code text-teal-300">
                    {tech.technician_id} • {tech.service_zone}
                  </span>
                  <h3 className="font-display font-bold text-lg">{tech.technician_name}</h3>
                </div>
                <div className="text-right">
                  <div className="font-mono-code text-sm font-bold">
                    {tech.schedule.length} / {tech.max_daily_capacity}
                  </div>
                  <div className="text-[10px] text-slate-400">Slots Booked</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {tech.specialties.map((sp) => (
                  <span
                    key={sp}
                    className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 text-[10px] font-mono-code"
                  >
                    {sp}
                  </span>
                ))}
              </div>
            </div>

            <div className="p-4 space-y-3 flex-1 bg-[#FAF9F5]">
              {tech.schedule.length === 0 ? (
                <div className="text-center py-8 text-xs text-slate-400 font-mono-code">
                  No appointments locked yet
                </div>
              ) : (
                tech.schedule.map((slot) => (
                  <div
                    key={slot.schedule_id}
                    className="p-3.5 rounded-xl bg-white border border-[#DEDAD0] shadow-2xs space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1 font-mono-code text-xs font-semibold text-tealSignal">
                        <Clock className="w-3.5 h-3.5" />
                        {slot.time_slot}
                      </span>
                      <StatusBadge value={slot.appointment_status} />
                    </div>
                    <div>
                      <div className="font-medium text-sm text-ink flex items-center gap-2">
                        <span>{slot.customer_name}</span>
                        <span className="font-mono-code text-xs text-slate-400">
                          {slot.customer_id}
                        </span>
                        {slot.is_waitlist_promotion && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-mono-code">
                            PROMOTED
                          </span>
                        )}
                      </div>
                      <div className="text-xs font-medium text-slate-700 mt-0.5">
                        {slot.appliance_type}
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">{slot.problem_description}</p>
                    </div>
                    <div className="text-[11px] font-mono-code text-slate-400 pt-1 border-t border-[#F0EDE6]">
                      {slot.address_landmark}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Waiting List Queue */}
      <div className="bg-white rounded-xl border border-[#DEDAD0] p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-display font-semibold text-base text-ink">
              Waiting List Queue ({scheduleData.waiting_list.length})
            </h2>
            <p className="text-xs text-slate-500">
              Automatically promoted when confirmed slots cancel, or promote manually into an open slot.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
          {scheduleData.waiting_list.map((wl) => (
            <div
              key={wl.waiting_id}
              className="p-4 rounded-xl bg-[#FAF9F5] border border-[#E5E1D8] flex flex-col justify-between space-y-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono-code text-xs font-semibold text-slate-500">
                    {wl.waiting_id} • P{wl.priority}
                  </span>
                  <StatusBadge value={wl.status} />
                </div>
                <div className="font-display font-semibold text-sm text-ink">
                  {wl.customer_name} ({wl.customer_id})
                </div>
                <div className="text-xs font-medium text-tealSignal">{wl.appliance_type}</div>
                <p className="text-xs text-slate-600">{wl.problem_description}</p>
                <div className="text-[11px] font-mono-code text-slate-500">
                  Prefers: {wl.preferred_time_slot}
                </div>
              </div>

              {wl.status === "waiting" ? (
                <button
                  onClick={() => void handlePromoteWaitlist(wl.waiting_id, wl.preferred_time_slot)}
                  disabled={busy}
                  className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-rail hover:bg-slate-800 text-white text-xs font-medium"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  Promote into {selectedSlot}
                </button>
              ) : (
                <div className="text-[11px] font-mono-code text-emerald-700 bg-emerald-50 px-2.5 py-1.5 rounded border border-emerald-200">
                  Assigned {wl.promoted_technician_id} @ {wl.promoted_time_slot}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
