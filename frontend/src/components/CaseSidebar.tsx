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
          <span className="inline-flex items-center text-[10px] font-medium text-emerald-300 bg-emerald-950/60 border border-emerald-800/60 px-1.5 py-0.5 rounded">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            {status.toLowerCase() === "completed" ? "Resolved" : "Submitted"}
          </span>
        );
      case "in_progress":
        return (
          <span className="inline-flex items-center text-[10px] font-medium text-zinc-300 bg-zinc-800/90 border border-zinc-700 px-1.5 py-0.5 rounded">
            <Clock className="w-3 h-3 mr-1" />
            In Progress
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center text-[10px] font-medium text-slate-300 bg-slate-800/80 border border-slate-700 px-1.5 py-0.5 rounded">
            <Clock className="w-3 h-3 mr-1" />
            Active
          </span>
        );
    }
  };

  return (
    <aside className="w-full md:w-80 bg-[#11151e] border-r border-zinc-800/90 flex flex-col h-full">
      {/* Top Action */}
      <div className="p-3.5 border-b border-zinc-800/80 flex items-center justify-between">
        <button
          onClick={onNewCase}
          className="flex-1 flex items-center justify-center space-x-2 bg-[#1c2331] hover:bg-[#232c3d] text-zinc-100 border border-zinc-700/80 px-3.5 py-2 rounded-md text-xs font-medium transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4 text-zinc-300" />
          <span>New Chat</span>
        </button>

        {onCloseMobile && (
          <button
            onClick={onCloseMobile}
            className="md:hidden ml-2 p-2 text-zinc-400 hover:text-zinc-100 rounded-md"
            title="Close Drawer"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Case List Header */}
      <div className="px-3.5 py-2 bg-[#0e121a] border-b border-zinc-800/80 flex items-center justify-between">
        <span className="text-[11px] font-semibold text-zinc-400 uppercase tracking-wider">
          Recent Cases ({cases.length})
        </span>
      </div>

      {/* Cases List */}
      <div className="flex-1 overflow-y-auto divide-y divide-zinc-800/70">
        {cases.length === 0 ? (
          <div className="p-6 text-center text-zinc-400">
            <FolderKanban className="w-7 h-7 mx-auto mb-2 opacity-40" />
            <p className="text-xs">No active cases yet.</p>
            <p className="text-[11px] text-zinc-500 mt-1">
              Click &quot;New Chat&quot; to begin.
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
                    ? "bg-[#181e29] border-l-2 border-emerald-500/70"
                    : "hover:bg-[#151a24]"
                }`}
              >
                <div className="flex items-start justify-between mb-1">
                  <h4 className="text-xs font-medium text-zinc-100 line-clamp-1">
                    {c.title}
                  </h4>
                  <span className="text-[10px] text-zinc-400 font-normal ml-2 shrink-0">
                    {dateStr}
                  </span>
                </div>
                <div className="flex items-center justify-between mt-1.5 gap-2">
                  <span className="text-[11px] text-zinc-400 truncate max-w-[125px]">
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
                            className="text-[10px] font-semibold bg-rose-900 hover:bg-rose-800 text-rose-100 border border-rose-700/70 px-1.5 py-0.5 rounded cursor-pointer disabled:opacity-50"
                          >
                            {deletingId === c.id ? "..." : "Delete"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmingDeleteId(null)}
                            className="text-[10px] text-zinc-400 hover:text-zinc-100 px-1 py-0.5 cursor-pointer"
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
                          className="p-1 text-zinc-500 hover:text-rose-300 rounded hover:bg-rose-950/50 transition-colors cursor-pointer"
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
