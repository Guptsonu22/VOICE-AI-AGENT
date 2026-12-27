import React from "react";
import { Loader2 } from "lucide-react";

export const LoadingSkeleton: React.FC<{ label?: string }> = ({
  label = "Loading live telemetry...",
}) => (
  <div className="bg-white rounded-xl border border-[#DEDAD0] p-10 flex flex-col items-center justify-center gap-3 text-slate-500">
    <Loader2 className="w-6 h-6 animate-spin text-tealSignal" />
    <span className="font-mono-code text-xs uppercase tracking-wider">{label}</span>
  </div>
);
