import React, { useState } from "react";
import { Activity, AlertTriangle, Database, RefreshCw } from "lucide-react";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";
import type { HealthResponse, MonitoringResponse } from "../types";

interface MonitoringPageProps {
  health: HealthResponse | null;
  monitoring: MonitoringResponse | null;
  loading: boolean;
  onRefresh: () => Promise<void> | void;
}

export const MonitoringPage: React.FC<MonitoringPageProps> = ({
  health,
  monitoring,
  loading,
  onRefresh,
}) => {
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  if (loading && !monitoring) {
    return <LoadingSkeleton label="Loading LangGraph execution logs and DB telemetry..." />;
  }

  return (
    <div className="space-y-6 animate-panel-enter">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
            Observability • LangGraph, LangSmith &amp; Dual Databases
          </p>
          <h1 className="text-2xl font-display font-bold text-ink">
            System Monitoring &amp; Execution Logs
          </h1>
        </div>
        <button
          onClick={() => void handleRefresh()}
          disabled={refreshing}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white border border-[#D4CFC3] hover:bg-slate-50 disabled:opacity-50 text-xs font-medium text-ink"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Refreshing..." : "Refresh Telemetry"}
        </button>
      </div>

      {/* Health & LangSmith Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-[#DEDAD0] p-4 space-y-1.5">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>API &amp; PostgreSQL</span>
            <Database className="w-4 h-4 text-tealSignal" />
          </div>
          <div className="font-display font-bold text-lg text-ink">
            {health?.databases?.postgresql?.status === "healthy" ? "Connected" : "Degraded"}
          </div>
          <div className="text-[11px] font-mono-code text-slate-500 truncate">
            {health?.databases?.postgresql?.version || "PostgreSQL"}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-[#DEDAD0] p-4 space-y-1.5">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>MongoDB Collections</span>
            <Database className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="font-display font-bold text-lg text-ink">
            {health?.databases?.mongodb?.status === "healthy" ? "Connected" : "Degraded"}
          </div>
          <div className="text-[11px] font-mono-code text-slate-500">
            {monitoring?.decision_logs?.length ?? 0} decision logs •{" "}
            {monitoring?.transcripts?.length ?? 0} transcripts
          </div>
        </div>

        <div className="bg-white rounded-xl border border-[#DEDAD0] p-4 space-y-1.5">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>LangSmith Tracing</span>
            <Activity className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="font-display font-bold text-lg text-ink">
            {monitoring?.langsmith?.tracing_v2_enabled ? "Cloud Sync Active" : "Local Trace IDs"}
          </div>
          <div className="text-[11px] font-mono-code text-slate-500">
            Project: {monitoring?.langsmith?.project || "shramii-voice-ai-agent"}
          </div>
        </div>
      </div>

      {monitoring?.langsmith && !monitoring.langsmith.tracing_v2_enabled && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-950">
          {monitoring.langsmith.note} Add <code>LANGCHAIN_API_KEY</code> in <code>.env</code> to stream live spans to{" "}
          <code>https://smith.langchain.com</code>.
        </div>
      )}

      {/* LangGraph Decision Execution Table */}
      <div className="bg-white rounded-xl border border-[#DEDAD0] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#EBE8DF] flex items-center justify-between">
          <h2 className="font-display font-semibold text-base text-ink">
            LangGraph Agent Execution Logs ({monitoring?.decision_logs?.length ?? 0})
          </h2>
          <span className="text-xs font-mono-code text-slate-500">MongoDB: agent_decision_logs</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F8F7F4] font-mono-code uppercase text-slate-500 border-b border-[#EBE8DF]">
              <tr>
                <th className="px-4 py-3">Trace / Run ID</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Nodes Executed</th>
                <th className="px-4 py-3">Decision</th>
                <th className="px-4 py-3">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0EDE6]">
              {(monitoring?.decision_logs || []).map((log, i) => (
                <tr key={`${log.trace_id}-${i}`} className="hover:bg-[#FAF9F5]">
                  <td className="px-4 py-3 font-mono-code text-[11px] text-slate-500 max-w-[160px] truncate" title={log.trace_id}>
                    <button
                      type="button"
                      onClick={() => void navigator.clipboard?.writeText(log.trace_id)}
                      className="hover:text-tealSignal underline-offset-2 hover:underline text-left truncate max-w-[150px] block"
                    >
                      {log.trace_id}
                    </button>
                  </td>
                  <td className="px-4 py-3 font-mono-code font-semibold text-ink">
                    {log.customer_id}
                  </td>
                  <td className="px-4 py-3 font-mono-code text-[11px] text-slate-700">
                    {log.nodes_executed?.join(" → ")}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={log.decision || log.call_status} />
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-md">{log.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Escalated / Warning / Failed Requests + MongoDB Sample */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            <h2 className="font-display font-semibold text-base text-ink">
              Escalated, Blocked &amp; Warning Runs ({monitoring?.failed_or_escalated?.length ?? 0})
            </h2>
          </div>
          <div className="space-y-2.5 max-h-80 overflow-y-auto">
            {(monitoring?.failed_or_escalated || []).map((item, idx) => (
              <div
                key={`${item.trace_id}-${idx}`}
                className="p-3 rounded-lg bg-[#FAF9F5] border border-[#E5E1D8] space-y-1 text-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono-code font-semibold">{item.customer_id}</span>
                  <StatusBadge value={item.decision || item.status} />
                </div>
                <p className="text-slate-700">{item.reason}</p>
                {item.error_message && (
                  <p className="text-red-600 font-mono-code">{item.error_message}</p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
          <h2 className="font-display font-semibold text-base text-ink">
            Latest MongoDB Extracted JSON Document
          </h2>
          <pre className="p-4 rounded-lg bg-[#0F1722] text-teal-300 font-mono-code text-xs overflow-x-auto max-h-80">
            {JSON.stringify(monitoring?.extracted_details?.[0] || { info: "No extractions yet" }, null, 2)}
          </pre>
        </div>
      </div>

      {/* Required Database Demo Queries (Live PostgreSQL Grouped Schedule & MongoDB Handoffs) */}
      {monitoring?.demo_queries && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
            <h2 className="font-display font-semibold text-base text-ink">
              PostgreSQL Demo Query: Tomorrow&apos;s Schedule by Technician
            </h2>
            <pre className="p-3 rounded-lg bg-[#F8F7F4] border border-[#EBE8DF] text-slate-700 font-mono-code text-[11px] overflow-x-auto whitespace-pre-wrap">
              {monitoring.demo_queries.postgres_schedule_sql}
            </pre>
            <pre className="p-3.5 rounded-lg bg-[#0F1722] text-emerald-300 font-mono-code text-[11px] overflow-x-auto max-h-60">
              {JSON.stringify(monitoring.demo_queries.postgres_schedule_result, null, 2)}
            </pre>
          </div>

          <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
            <h2 className="font-display font-semibold text-base text-ink">
              MongoDB Demo Query: Human Handoff Cases
            </h2>
            <pre className="p-3 rounded-lg bg-[#F8F7F4] border border-[#EBE8DF] text-slate-700 font-mono-code text-[11px] overflow-x-auto whitespace-pre-wrap">
              {monitoring.demo_queries.mongodb_handoffs_query}
            </pre>
            <pre className="p-3.5 rounded-lg bg-[#0F1722] text-amber-200 font-mono-code text-[11px] overflow-x-auto max-h-60">
              {JSON.stringify(monitoring.demo_queries.mongodb_handoffs_result, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
