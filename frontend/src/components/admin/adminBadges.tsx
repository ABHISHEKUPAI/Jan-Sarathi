import React from "react";
import type { ComplaintStatus } from "../../types/api";

export function formatCategoryLabel(category?: string | null): string {
  if (!category) return "Municipal Grievance";
  return category
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export const PriorityBadge: React.FC<{ band: string; score: number }> = ({
  band,
  score,
}) => {
  const upper = band.toUpperCase();
  const styles =
    upper === "CRITICAL"
      ? "bg-rose-950/60 text-rose-300 border-rose-800/60"
      : upper === "HIGH"
      ? "bg-amber-950/60 text-amber-200 border-amber-800/60"
      : upper === "MEDIUM"
      ? "bg-slate-800 text-slate-200 border-slate-700"
      : "bg-zinc-900 text-zinc-300 border-zinc-800";

  return (
    <span
      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded border text-[11px] font-semibold ${styles}`}
    >
      <span>{upper}</span>
      <span className="opacity-75 font-mono">({score})</span>
    </span>
  );
};

export const ComplaintStatusBadge: React.FC<{ status: ComplaintStatus }> = ({
  status,
}) => {
  const map: Record<string, string> = {
    submitted: "bg-slate-800/90 text-slate-200 border-slate-700",
    acknowledged: "bg-zinc-800 text-zinc-200 border-zinc-700",
    in_progress: "bg-amber-950/60 text-amber-200 border-amber-800/60",
    resolved: "bg-emerald-950/60 text-emerald-300 border-emerald-800/60",
    closed: "bg-zinc-900 text-zinc-300 border-zinc-800",
    rejected: "bg-rose-950/60 text-rose-300 border-rose-800/60",
  };
  const cls = map[status] || "bg-zinc-900 text-zinc-300 border-zinc-800";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-semibold uppercase tracking-wide ${cls}`}
    >
      {status.replace("_", " ")}
    </span>
  );
};

export const RiskStatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const upper = status.toUpperCase();
  const cls =
    upper === "NON_RESPONSIVE"
      ? "bg-rose-900/90 text-rose-100 border-rose-700/70"
      : upper === "AT_RISK"
      ? "bg-amber-950/60 text-amber-200 border-amber-800/60"
      : "bg-emerald-950/60 text-emerald-300 border-emerald-800/60";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-semibold uppercase tracking-wide ${cls}`}
    >
      {upper.replace("_", " ")}
    </span>
  );
};
