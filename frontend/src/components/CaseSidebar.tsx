import React, { useState } from "react";
import { Plus, FolderKanban, CheckCircle2, Clock, X, Trash2 } from "lucide-react";
import type { Case } from "../types/api";

interface CaseSidebarProps {
  cases: Case[];
  selectedCaseId: string | null;
  onSelectCase: (caseId: string) => void;
  onNewCase: () => void;
  onDeleteCase?: (caseId: string) => Promise<void>;
  onCloseMobile?: () => void;
}

export const CaseSidebar: React.FC<CaseSidebarProps> = ({
  cases,
  selectedCaseId,
  onSelectCase,
  onNewCase,
  onDeleteCase,
  onCloseMobile,
}) => {
  const [confirmingDeleteId, setConfirmingDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const getStatusBadge = (status: string) => {
    switch (status.toLowerCase()) {
      case "submitted":
      case "completed":
        return (
          <span className="inline-flex items-center text-[10px] font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Submitted
          </span>
        );
      case "in_progress":
        return (
          <span className="inline-flex items-center text-[10px] font-medium text-slate-700 bg-slate-100 border border-slate-200 px-1.5 py-0.5 rounded">
            <Clock className="w-3 h-3 mr-1" />
            In Progress
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center text-[10px] font-medium text-blue-700 bg-blue-50 border border-blue-200 px-1.5 py-0.5 rounded">
            <Clock className="w-3 h-3 mr-1" />
            Active
          </span>
        );
    }
  };

  return (
    <aside className="w-full md:w-80 bg-white border-r border-slate-200 flex flex-col h-full">
      {/* Top Action */}
      <div className="p-3.5 border-b border-slate-100 flex items-center justify-between">
        <button
          onClick={onNewCase}
          className="flex-1 flex items-center justify-center space-x-2 bg-slate-900 hover:bg-slate-800 text-white px-3.5 py-2 rounded-md text-xs font-medium shadow-2xs transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Chat</span>
        </button>

        {onCloseMobile && (
          <button
            onClick={onCloseMobile}
            className="md:hidden ml-2 p-2 text-slate-400 hover:text-slate-800 rounded-md"
            title="Close Drawer"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Case List Header */}
      <div className="px-3.5 py-2 bg-slate-50 border-b border-slate-100 flex items-center justify-between">
        <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
          Recent Cases ({cases.length})
        </span>
      </div>

      {/* Cases List */}
      <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
        {cases.length === 0 ? (
          <div className="p-6 text-center text-slate-400">
            <FolderKanban className="w-7 h-7 mx-auto mb-2 opacity-40" />
            <p className="text-xs">No active cases yet.</p>
            <p className="text-[11px] text-slate-400 mt-1">
              Click &quot;New Case&quot; to begin.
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
                onClick={() => {
                  onSelectCase(c.id);
                  if (onCloseMobile) onCloseMobile();
                }}
                className={`p-3.5 cursor-pointer transition-colors ${
                  isSelected
                    ? "bg-slate-50 border-l-3 border-slate-900"
                    : "hover:bg-slate-50/70"
                }`}
              >
                <div className="flex items-start justify-between mb-1">
                  <h4 className="text-xs font-medium text-slate-900 line-clamp-1">
                    {c.title}
                  </h4>
                  <span className="text-[10px] text-slate-400 font-normal ml-2 shrink-0">
                    {dateStr}
                  </span>
                </div>
                <div className="flex items-center justify-between mt-1.5 gap-2">
                  <span className="text-[11px] text-slate-500 truncate max-w-[125px]">
                    {c.service_type}
                  </span>
                  <div className="flex items-center space-x-1.5 shrink-0">
                    {getStatusBadge(c.status)}
                    {onDeleteCase && (
                      confirmingDeleteId === c.id ? (
                        <div
                          className="flex items-center space-x-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <button
                            type="button"
                            disabled={deletingId === c.id}
                            onClick={async () => {
                              setDeletingId(c.id);
                              try {
                                await onDeleteCase(c.id);
                              } finally {
                                setDeletingId(null);
                                setConfirmingDeleteId(null);
                              }
                            }}
                            className="text-[10px] font-semibold bg-rose-600 hover:bg-rose-700 text-white px-1.5 py-0.5 rounded cursor-pointer disabled:opacity-50"
                          >
                            {deletingId === c.id ? "..." : "Delete"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmingDeleteId(null)}
                            className="text-[10px] text-slate-500 hover:text-slate-800 px-1 py-0.5 cursor-pointer"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setConfirmingDeleteId(c.id);
                          }}
                          title="Delete chat & clear data"
                          className="p-1 text-slate-400 hover:text-rose-600 rounded hover:bg-rose-50 transition-colors cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
};
