import React from "react";
import {
  Activity,
  BookOpen,
  CalendarClock,
  LayoutDashboard,
  MessageSquareText,
  PhoneCall,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import type { HealthResponse, NavTab } from "../types";

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  onResetDemo: () => void;
  resetting: boolean;
  health: HealthResponse | null;
  openHandoffsCount: number;
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; hint: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "overview", label: "Overview", hint: "KPIs & Roster", icon: LayoutDashboard },
  { id: "calling", label: "Calling Agent", hint: "IVR & DND", icon: PhoneCall },
  { id: "details", label: "Detail Extraction", hint: "Hindi / English", icon: MessageSquareText },
  { id: "schedule", label: "Tech Scheduling", hint: "3 Techs + Waitlist", icon: CalendarClock },
  { id: "handoffs", label: "Human Handoff", hint: "Urgent & Unclear", icon: ShieldAlert },
  { id: "rag", label: "RAG Knowledge", hint: "FAQ & Price Guard", icon: BookOpen },
  { id: "monitoring", label: "System Monitor", hint: "LangGraph & Logs", icon: Activity },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  onResetDemo,
  resetting,
  health,
  openHandoffsCount,
}) => {
  const pgOk = health?.databases?.postgresql?.status === "healthy";
  const mongoOk = health?.databases?.mongodb?.status === "healthy";

  return (
    <aside className="w-full lg:w-72 bg-rail text-slate-100 flex flex-col justify-between shrink-0 border-b lg:border-b-0 lg:border-r border-slate-800">
      <div className="p-5">
        <div className="flex items-center gap-3 pb-5 border-b border-slate-800">
          <div className="w-10 h-10 rounded-lg bg-tealSignal flex items-center justify-center font-display font-bold text-white shadow-sm">
            SV
          </div>
          <div>
            <div className="font-display font-bold text-base tracking-tight text-white">
              Shramii Voice AI
            </div>
            <div className="text-[11px] font-mono-code text-slate-400 uppercase tracking-wider">
              LangGraph Dispatch Ops
            </div>
          </div>
        </div>

        <nav className="mt-5 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-1 gap-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-left transition-colors ${
                  active
                    ? "bg-tealSignal text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">
                    <span className="block text-sm font-medium leading-tight">{item.label}</span>
                    <span
                      className={`hidden lg:block text-[11px] ${
                        active ? "text-teal-100" : "text-slate-400"
                      }`}
                    >
                      {item.hint}
                    </span>
                  </span>
                </span>
                {item.id === "handoffs" && openHandoffsCount > 0 && (
                  <span className="ml-2 px-1.5 py-0.5 text-[10px] font-mono-code font-semibold rounded bg-red-500 text-white">
                    {openHandoffsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="p-5 border-t border-slate-800 space-y-3 bg-slate-950/40">
        <div className="grid grid-cols-2 gap-2 text-xs font-mono-code">
          <div className="px-2.5 py-1.5 rounded bg-slate-900 border border-slate-800 flex items-center justify-between">
            <span className="text-slate-400">PG</span>
            <span className={pgOk ? "text-emerald-400" : "text-rose-400"}>
              {pgOk ? "UP" : "DOWN"}
            </span>
          </div>
          <div className="px-2.5 py-1.5 rounded bg-slate-900 border border-slate-800 flex items-center justify-between">
            <span className="text-slate-400">MONGO</span>
            <span className={mongoOk ? "text-emerald-400" : "text-rose-400"}>
              {mongoOk ? "UP" : "DOWN"}
            </span>
          </div>
        </div>

        <div className="text-[11px] font-mono-code text-slate-400 flex items-center justify-between">
          <span>LLM Mode</span>
          <span className="text-slate-200">
            {health?.ai?.llm_mode === "openai" ? "OpenAI Live" : "Local Fallback"}
          </span>
        </div>

        <button
          onClick={onResetDemo}
          disabled={resetting}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-60 text-slate-100 text-xs font-medium border border-slate-700 transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${resetting ? "animate-spin" : ""}`} />
          {resetting ? "Resetting Demo State..." : "Reset Demo Data (10 / 3 / 4)"}
        </button>
      </div>
    </aside>
  );
};
