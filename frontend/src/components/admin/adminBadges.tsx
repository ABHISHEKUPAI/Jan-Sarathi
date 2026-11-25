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
      ? "bg-rose-50 text-rose-800 border-rose-200"
      : upper === "HIGH"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : upper === "MEDIUM"
      ? "bg-blue-50 text-blue-800 border-blue-200"
      : "bg-slate-100 text-slate-700 border-slate-200";

  return (
    <span
      className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded border text-[11px] font-bold ${styles}`}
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
    submitted: "bg-blue-50 text-blue-800 border-blue-200",
    acknowledged: "bg-indigo-50 text-indigo-800 border-indigo-200",
    in_progress: "bg-amber-50 text-amber-800 border-amber-200",
    resolved: "bg-emerald-50 text-emerald-800 border-emerald-200",
    closed: "bg-slate-100 text-slate-700 border-slate-200",
    rejected: "bg-rose-50 text-rose-800 border-rose-200",
  };
  const cls = map[status] || "bg-slate-100 text-slate-700 border-slate-200";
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
      ? "bg-rose-600 text-white border-rose-700"
      : upper === "AT_RISK"
      ? "bg-amber-100 text-amber-900 border-amber-300"
      : "bg-emerald-50 text-emerald-800 border-emerald-200";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded border text-[10px] font-bold uppercase tracking-wide ${cls}`}
    >
      {upper.replace("_", " ")}
    </span>
  );
};
