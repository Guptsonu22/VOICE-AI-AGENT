import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, CheckCircle2, Clock, PhoneOff, ShieldAlert, Users, Wrench } from "lucide-react";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";
import type { Appointment, NavTab, OverviewStats } from "../types";

interface OverviewPageProps {
  overview: OverviewStats | null;
  appointments: Appointment[];
  loading: boolean;
  onNavigate: (tab: NavTab, customerId?: string) => void;
}

const CHART_COLORS: Record<string, string> = {
  confirmed: "#0D7A6F",
  assigned: "#059669",
  rescheduled: "#4F46E5",
  scheduled: "#64748B",
  cancelled: "#71717A",
  no_answer: "#EA580C",
  human_handoff: "#DC2626",
  do_not_call: "#BE123C",
  waiting_list: "#D97706",
  needs_clarification: "#CA8A04",
};

export const OverviewPage: React.FC<OverviewPageProps> = ({
  overview,
  appointments,
  loading,
  onNavigate,
}) => {
  if (loading && !overview) {
    return <LoadingSkeleton label="Loading telemetry from PostgreSQL & MongoDB..." />;
  }

  const kpis = [
    {
      label: "Total Appointments",
      value: overview?.total_appointments ?? 0,
      sub: "Tomorrow's original visits",
      icon: Clock,
      accent: "border-l-slate-700",
    },
    {
      label: "Active Technicians",
      value: overview?.total_technicians ?? 0,
      sub: "T001 • T002 • T003",
      icon: Wrench,
      accent: "border-l-tealSignal",
    },
    {
      label: "Waiting List",
      value: overview?.waiting_list_customers ?? 0,
      sub: `${overview?.waitlist_promoted ?? 0} promoted`,
      icon: Users,
      accent: "border-l-amberSignal",
    },
    {
      label: "Confirmed / Assigned",
      value: overview?.confirmed_appointments ?? 0,
      sub: `${overview?.completion_rate_pct ?? 0}% outreach handled`,
      icon: CheckCircle2,
      accent: "border-l-emerald-600",
    },
    {
      label: "Cancelled / No Answer",
      value: `${overview?.cancelled_appointments ?? 0} / ${overview?.no_answer_cases ?? 0}`,
      sub: "Freed slots & missed calls",
      icon: PhoneOff,
      accent: "border-l-orange-500",
    },
    {
      label: "Human Handoffs",
      value: overview?.human_handoffs ?? 0,
      sub: `${overview?.open_human_handoffs ?? 0} awaiting review`,
      icon: ShieldAlert,
      accent: "border-l-crimsonSignal",
    },
  ];

  return (
    <div className="space-y-6 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
            Live Operations Control
          </p>
          <h1 className="text-2xl sm:text-3xl font-display font-bold text-ink mt-1">
            Tomorrow&apos;s Repair Dispatch Overview
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onNavigate("calling", "C001")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-tealSignal hover:bg-teal-800 text-white text-sm font-medium transition-colors"
          >
            Simulate Outbound Call
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Asymmetric Telemetry KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-6 gap-3.5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className={`bg-white rounded-xl border border-[#DEDAD0] border-l-4 ${kpi.accent} p-4 shadow-xs`}
            >
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>{kpi.label}</span>
                <Icon className="w-4 h-4 text-slate-400" />
              </div>
              <div className="mt-2 font-display text-2xl font-bold text-ink">{kpi.value}</div>
              <div className="mt-1 text-[11px] font-mono-code text-slate-500">{kpi.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Analytics Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 bg-white rounded-xl border border-[#DEDAD0] p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display font-semibold text-base text-ink">
                Appointment Status Breakdown
              </h2>
              <p className="text-xs text-slate-500">Live PostgreSQL distribution across all visits</p>
            </div>
            <span className="text-xs font-mono-code px-2 py-1 rounded bg-[#EBE8DF] text-slate-700">
              {overview?.handled_count ?? 0} / {overview?.total_appointments ?? 0} processed
            </span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview?.status_breakdown || []} margin={{ top: 8, right: 16, left: -16, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E1D8" vertical={false} />
                <XAxis dataKey="status" tick={{ fontSize: 11, fill: "#4E5968" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#4E5968" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "8px",
                    borderColor: "#DEDAD0",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {(overview?.status_breakdown || []).map((entry) => (
                    <Cell key={entry.status} fill={CHART_COLORS[entry.status] || "#0D7A6F"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-5 bg-white rounded-xl border border-[#DEDAD0] p-5">
          <div className="mb-4">
            <h2 className="font-display font-semibold text-base text-ink">
              Technician Slot Load (Tomorrow)
            </h2>
            <p className="text-xs text-slate-500">Booked visits vs daily max capacity (5/tech)</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={overview?.technician_utilization || []}
                layout="vertical"
                margin={{ top: 8, right: 20, left: 10, bottom: 8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E1D8" horizontal={false} />
                <XAxis type="number" domain={[0, 5]} allowDecimals={false} tick={{ fontSize: 11 }} />
                <YAxis dataKey="name" type="category" width={105} tick={{ fontSize: 12, fill: "#121821" }} />
                <Tooltip />
                <Bar dataKey="booked_slots" name="Booked Slots" fill="#0D7A6F" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Appointments Roster + Recent LangGraph Decisions */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 bg-white rounded-xl border border-[#DEDAD0] overflow-hidden">
          <div className="px-5 py-4 border-b border-[#EBE8DF] flex items-center justify-between">
            <h2 className="font-display font-semibold text-base text-ink">
              Tomorrow&apos;s Scheduled Visits ({appointments.length})
            </h2>
            <span className="text-xs font-mono-code text-slate-500">Click row to call</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left table-auto">
              <thead className="bg-[#F8F7F4] text-xs font-mono-code uppercase text-slate-500 border-b border-[#EBE8DF]">
                <tr>
                  <th className="px-3 py-3">ID / Customer</th>
                  <th className="px-3 py-3">Appliance</th>
                  <th className="px-3 py-3">Slot</th>
                  <th className="px-3 py-3">Tech</th>
                  <th className="px-3 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0EDE6]">
                {appointments.map((appt) => (
                  <tr
                    key={appt.appointment_id}
                    onClick={() => onNavigate("calling", appt.customer_id)}
                    className="hover:bg-[#FAF9F5] cursor-pointer transition-colors"
                  >
                    <td className="px-3 py-2.5">
                      <div className="font-medium text-ink flex items-center gap-1.5 flex-wrap">
                        <span className="font-mono-code text-xs text-slate-500">
                          {appt.customer_id}
                        </span>
                        <span className="truncate max-w-[130px]">{appt.customer_name}</span>
                        {appt.is_waitlist_promotion && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-mono-code">
                            WAITLIST
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-500 truncate max-w-[175px]">
                        {appt.address_landmark}
                      </div>
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="font-medium text-slate-800 whitespace-nowrap">
                        {appt.appliance_type}
                      </div>
                      <div className="text-xs text-slate-500 truncate max-w-[140px]">
                        {appt.problem_description}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 font-mono-code text-xs text-slate-700 whitespace-nowrap">
                      {appt.confirmed_time_slot || appt.preferred_time_slot || "TBD"}
                    </td>
                    <td className="px-3 py-2.5 font-mono-code text-xs text-slate-700 whitespace-nowrap">
                      {appt.assigned_technician_id || "—"}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <StatusBadge value={appt.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-4 bg-white rounded-xl border border-[#DEDAD0] p-5">
          <h2 className="font-display font-semibold text-base text-ink mb-3">
            Latest Agent Decisions
          </h2>
          <div className="space-y-3">
            {(overview?.recent_decisions || []).slice(0, 6).map((log, idx) => (
              <div
                key={`${log.trace_id}-${idx}`}
                className="p-3 rounded-lg bg-[#F8F7F4] border border-[#E7E3D9] space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono-code text-xs font-semibold text-ink">
                    {log.customer_id}
                  </span>
                  <StatusBadge value={log.decision || log.call_status} />
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">{log.reason}</p>
                <div className="text-[10px] font-mono-code text-slate-400 truncate">
                  {log.nodes_executed?.join(" → ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
