import React from "react";
import { Plus, FolderKanban, CheckCircle2, Clock, AlertCircle } from "lucide-react";
import type { Case } from "../types/api";

interface CaseSidebarProps {
  cases: Case[];
  selectedCaseId: string | null;
  onSelectCase: (caseId: string) => void;
  onNewCase: () => void;
}

export const CaseSidebar: React.FC<CaseSidebarProps> = ({
  cases,
  selectedCaseId,
  onSelectCase,
  onNewCase,
}) => {
  const getStatusBadge = (status: string) => {
    switch (status.toLowerCase()) {
      case "submitted":
      case "completed":
        return (
          <span className="inline-flex items-center text-[10px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Submitted
          </span>
        );
      case "in_progress":
        return (
          <span className="inline-flex items-center text-[10px] font-semibold text-sky-700 bg-sky-50 border border-sky-200 px-1.5 py-0.5 rounded">
            <Clock className="w-3 h-3 mr-1" />
            In Progress
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center text-[10px] font-semibold text-slate-600 bg-slate-100 border border-slate-200 px-1.5 py-0.5 rounded">
            <AlertCircle className="w-3 h-3 mr-1" />
            Draft
          </span>
        );
    }
  };

  return (
    <aside className="w-full md:w-80 bg-white border-r border-slate-200 flex flex-col h-[calc(100vh-4rem)]">
      {/* Top Action */}
      <div className="p-4 border-b border-slate-100">
        <button
          onClick={onNewCase}
          className="w-full flex items-center justify-center space-x-2 bg-slate-900 hover:bg-slate-800 text-white px-4 py-2.5 rounded-md text-xs font-semibold shadow-xs transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Assistance Case</span>
        </button>
      </div>

      {/* Case List Header */}
      <div className="px-4 py-2 bg-slate-50 border-b border-slate-100 flex items-center justify-between">
        <span className="text-[11px] font-bold tracking-wider text-slate-500 uppercase">
          My Active Cases ({cases.length})
        </span>
      </div>

      {/* Cases List */}
      <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
        {cases.length === 0 ? (
          <div className="p-6 text-center text-slate-400">
            <FolderKanban className="w-8 h-8 mx-auto mb-2 opacity-40" />
            <p className="text-xs">No active cases yet.</p>
            <p className="text-[11px] text-slate-400 mt-1">
              Click &quot;New Assistance Case&quot; to report an issue.
            </p>
          </div>
        ) : (
          cases.map((c) => {
            const isSelected = c.id === selectedCaseId;
            const dateStr = new Date(c.created_at).toLocaleDateString(undefined, {
              day: "numeric",
              month: "short",
            });

            return (
              <div
                key={c.id}
                onClick={() => onSelectCase(c.id)}
                className={`p-3.5 cursor-pointer transition-colors ${
                  isSelected
                    ? "bg-slate-50 border-l-4 border-slate-900"
                    : "hover:bg-slate-50/70"
                }`}
              >
                <div className="flex items-start justify-between mb-1">
                  <h4 className="text-xs font-semibold text-slate-900 line-clamp-1">
                    {c.title}
                  </h4>
                  <span className="text-[10px] text-slate-400 font-medium ml-2 shrink-0">
                    {dateStr}
                  </span>
                </div>
                <div className="flex items-center justify-between mt-2">
                  <span className="text-[11px] text-slate-500 font-medium truncate max-w-[140px]">
                    {c.service_type}
                  </span>
                  {getStatusBadge(c.status)}
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
};
