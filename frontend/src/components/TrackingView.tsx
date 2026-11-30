import React, { useState } from "react";
import {
  ArrowLeft,
  Calendar,
  Clock,
  UserCheck,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  BellRing,
  Zap,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import type { GrievanceTrackingResponse } from "../types/api";

interface TrackingViewProps {
  trackingData: GrievanceTrackingResponse;
  onBack: () => void;
  onRemind: (reason: string) => Promise<void>;
  onConfirmResolved?: () => Promise<void>;
  onDeleteChat?: () => Promise<void>;
}

export const TrackingView: React.FC<TrackingViewProps> = ({
  trackingData,
  onBack,
  onRemind,
  onConfirmResolved,
  onDeleteChat,
}) => {
  const [remindReason, setRemindReason] = useState("");
  const [isSubmittingRemind, setIsSubmittingRemind] = useState(false);
  const [isConfirmingResolved, setIsConfirmingResolved] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [isDeletingChat, setIsDeletingChat] = useState(false);
  const [showRemindForm, setShowRemindForm] = useState(false);
  const [remindSuccess, setRemindSuccess] = useState<string | null>(null);

  const handleRemindSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmittingRemind(true);
    setRemindSuccess(null);
    try {
      await onRemind(remindReason);
      setRemindSuccess(
        `Formal Reminder #${trackingData.reminder_count + 1} registered. Case escalated to appellate level.`
      );
      setShowRemindForm(false);
      setRemindReason("");
    } finally {
      setIsSubmittingRemind(false);
    }
  };

  const formattedDate = trackingData.submitted_at
    ? new Date(trackingData.submitted_at).toLocaleString(undefined, {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "Pending submission";

  return (
    <div className="flex-1 overflow-y-auto bg-[#0b0e14] p-6 md:p-8">
      {/* Top Navigation */}
      <button
        onClick={onBack}
        className="inline-flex items-center text-xs font-semibold text-zinc-400 hover:text-zinc-100 mb-6 cursor-pointer"
      >
        <ArrowLeft className="w-4 h-4 mr-1.5" />
        <span>Back to Case Chat</span>
      </button>

      {/* Main Container */}
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Banner */}
        <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Official Grievance ID
              </span>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded border uppercase ${
                  trackingData.status === "resolved" ||
                  trackingData.status === "closed"
                    ? "bg-emerald-950/60 text-emerald-300 border-emerald-800/60"
                    : trackingData.status === "rejected"
                    ? "bg-rose-950/60 text-rose-300 border-rose-800/60"
                    : trackingData.status === "in_progress"
                    ? "bg-amber-950/60 text-amber-200 border-amber-800/60"
                    : trackingData.status === "acknowledged"
                    ? "bg-slate-800 text-slate-200 border-slate-700"
                    : "bg-emerald-950/60 text-emerald-300 border-emerald-800/60"
                }`}
              >
                {trackingData.status === "submitted"
                  ? "TRANSMITTED TO PORTAL"
                  : trackingData.status.replace("_", " ")}
              </span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-zinc-100 mt-1 font-mono">
              {trackingData.external_grievance_id || "RJ26-PENDING"}
            </h1>
            <p className="text-xs text-zinc-400 mt-0.5">
              {trackingData.authority_name || "Jaipur Municipal Corporation"} •{" "}
              <span className="capitalize">{trackingData.category?.replace("_", " ")}</span>
            </p>
          </div>

          <div className="text-right">
            <span className="text-[11px] font-semibold text-zinc-400 uppercase block">
              Current Escalation Tier
            </span>
            <span className="inline-flex items-center text-xs font-semibold px-2.5 py-1 rounded-md bg-[#1a202c] border border-zinc-700 text-zinc-100 mt-1">
              Level {trackingData.escalation_level}: {trackingData.assigned_officer_tier || "Nodal Officer"}
            </span>
          </div>
        </div>

        {/* 4 Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-4">
            <div className="flex items-center text-zinc-400 mb-1">
              <Calendar className="w-4 h-4 mr-1.5" />
              <span className="text-[11px] font-semibold uppercase">Filing Date</span>
            </div>
            <p className="text-sm font-semibold text-zinc-100">{formattedDate}</p>
          </div>

          <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-4">
            <div className="flex items-center text-zinc-400 mb-1">
              <Clock className="w-4 h-4 mr-1.5" />
              <span className="text-[11px] font-semibold uppercase">Official SLA</span>
            </div>
            <p className="text-sm font-semibold text-zinc-100">
              {trackingData.expected_resolution_days
                ? `${trackingData.expected_resolution_days} Days (${trackingData.expected_resolution_days * 24} Hours)`
                : "3 Working Days"}
            </p>
          </div>

          <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-4">
            <div className="flex items-center text-zinc-400 mb-1">
              <AlertTriangle
                className={`w-4 h-4 mr-1.5 ${
                  trackingData.is_overdue ? "text-rose-400" : "text-amber-400/80"
                }`}
              />
              <span className="text-[11px] font-semibold uppercase">Status & Timer</span>
            </div>
            <p
              className={`text-sm font-semibold ${
                trackingData.status === "resolved" ||
                trackingData.status === "closed"
                  ? "text-emerald-300"
                  : trackingData.is_overdue
                  ? "text-rose-300"
                  : "text-emerald-300"
              }`}
            >
              {trackingData.status === "resolved" ||
              trackingData.status === "closed"
                ? "Resolved"
                : trackingData.is_overdue
                ? `SLA Breached (${trackingData.days_overdue}d overdue)`
                : `${trackingData.days_remaining} Days Remaining`}
            </p>
          </div>

          <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-4">
            <div className="flex items-center text-zinc-400 mb-1">
              <UserCheck className="w-4 h-4 mr-1.5 text-zinc-300" />
              <span className="text-[11px] font-semibold uppercase">Assigned Official</span>
            </div>
            <p className="text-xs font-semibold text-zinc-100 line-clamp-2">
              {trackingData.assigned_officer_tier || "Junior Engineer"}
            </p>
          </div>
        </div>

        {/* Automated SLA Watchdog & 181 Auto-Refiling Status */}
        {trackingData.status !== "resolved" &&
          trackingData.status !== "closed" &&
          trackingData.status !== "rejected" && (
            <div
              className={`border rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                trackingData.auto_escalated
                  ? "bg-[#1a1317] border-rose-900/60"
                  : "bg-[#141822] border-zinc-800"
              }`}
            >
              <div className="flex items-start space-x-3">
                <div
                  className={`p-2 rounded-md shrink-0 ${
                    trackingData.auto_escalated
                      ? "bg-rose-950/70 text-rose-300 border border-rose-800/60"
                      : "bg-[#1d2432] text-zinc-300 border border-zinc-700"
                  }`}
                >
                  {trackingData.auto_escalated ? (
                    <ShieldAlert className="w-4 h-4" />
                  ) : (
                    <Zap className="w-4 h-4" />
                  )}
                </div>
                <div>
                  <div className="flex items-center flex-wrap gap-2">
                    <h4 className="text-xs font-semibold text-zinc-100">
                      {trackingData.auto_escalated
                        ? "Auto-Escalated & Refiled on Rajasthan Sampark 181"
                        : "Automated SLA Watchdog & Auto-Refiling Active"}
                    </h4>
                    {trackingData.auto_escalated && (
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-rose-900 text-rose-100 border border-rose-700/70 uppercase">
                        Auto-Refiled ×{trackingData.auto_refiled_count || 1}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-zinc-400 mt-0.5 leading-relaxed">
                    {trackingData.auto_escalated
                      ? `Due to official inaction or SLA expiry, Jan Sarathi automatically escalated this case to Level ${trackingData.escalation_level} and generated Sampark 181 Refiling Docket ${trackingData.refiled_grievance_id || "RJ26SAM"}.`
                      : "If no official acknowledgement occurs within 24 hours or the statutory SLA expires without resolution, Jan Sarathi automatically escalates to the appellate officer and refiles under Rajasthan Sampark 181."}
                  </p>
                  {trackingData.next_auto_escalation_at && trackingData.escalation_level < 2 && (
                    <p className="text-[11px] font-medium text-zinc-400 mt-1">
                      Next automatic escalation check:{" "}
                      <span className="font-semibold text-zinc-200">
                        {new Date(trackingData.next_auto_escalation_at).toLocaleString(undefined, {
                          day: "numeric",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </p>
                  )}
                </div>
              </div>

              {trackingData.refiled_grievance_id && (
                <div className="bg-[#12161f] border border-rose-900/60 rounded-md px-3 py-2 shrink-0 text-right">
                  <span className="text-[10px] font-semibold uppercase text-zinc-400 block">
                    181 Auto-Refiled Docket
                  </span>
                  <span className="text-xs font-bold font-mono text-rose-300">
                    {trackingData.refiled_grievance_id}
                  </span>
                </div>
              )}
            </div>
          )}

        {/* Lifecycle Stepper Timeline */}
        <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-6">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400 mb-6">
            Grievance Resolution Lifecycle
          </h3>

          <div className="relative pl-6 border-l-2 border-zinc-800 space-y-6">
            {trackingData.timeline.map((event, index) => {
              const isAutoEsc = event.event_type === "auto_escalated";
              return (
                <div key={index} className="relative">
                  {/* Circle Icon */}
                  <div
                    className={`absolute -left-[31px] top-0.5 w-6 h-6 rounded-full text-zinc-100 flex items-center justify-center border ${
                      isAutoEsc
                        ? "bg-rose-950 border-rose-700"
                        : "bg-[#1a202c] border-zinc-700"
                    }`}
                  >
                    {isAutoEsc ? (
                      <Zap className="w-3.5 h-3.5 text-amber-300" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400/85" />
                    )}
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <h4 className="text-xs font-semibold text-zinc-100">{event.title}</h4>
                      <span className="text-[10px] text-zinc-400 font-medium">
                        {new Date(event.timestamp).toLocaleString(undefined, {
                          day: "numeric",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-400 mt-0.5">{event.description}</p>
                    {event.officer_tier && (
                      <span className="inline-block mt-1 text-[10px] font-medium text-zinc-300 bg-[#181e29] border border-zinc-800 px-2 py-0.5 rounded">
                        Officer: {event.officer_tier}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Rajasthan Sampark Chapter 5 Statutory Escalation Box */}
        <div className="bg-[#151821] border border-zinc-800 rounded-lg p-6">
          {remindSuccess && (
            <div className="mb-4 p-3 bg-emerald-950/60 border border-emerald-800/60 text-emerald-200 text-xs rounded-md flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
              <span>{remindSuccess}</span>
            </div>
          )}

          <div className="flex items-start space-x-3">
            <div className="p-2 bg-amber-950/60 text-amber-300 border border-amber-800/50 rounded-md shrink-0">
              <BellRing className="w-5 h-5" />
            </div>
            <div className="flex-1">
              <h4 className="text-sm font-semibold text-zinc-100">
                Rajasthan Sampark Chapter 5 Guarantee & Escalation (181)
              </h4>
              <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                Under the Jaipur Municipal Corporation Citizen Charter, public complaints must be
                resolved within the official SLA timeline. If your issue is delayed or unresolved,
                you hold the statutory right to file a formal <strong className="text-zinc-200">Reminder (अनुस्मारक)</strong>,
                which automatically escalates the grievance to the First Appellate Authority
                (Executive Engineer / Additional Commissioner).
              </p>

              {trackingData.status === "resolved" ||
              trackingData.status === "closed" ||
              trackingData.status === "rejected" ? (
                <div className="mt-4 p-3 rounded-md bg-emerald-950/40 border border-emerald-800/50 text-emerald-200 text-xs font-medium flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <span>
                    This grievance has reached status{" "}
                    <strong className="uppercase">
                      {trackingData.status.replace("_", " ")}
                    </strong>
                    . Check the lifecycle timeline above for official remarks.
                  </span>
                  {(trackingData.status === "resolved" || trackingData.status === "closed") &&
                    onDeleteChat && (
                      confirmDeleteOpen ? (
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            disabled={isDeletingChat}
                            onClick={async () => {
                              setIsDeletingChat(true);
                              try {
                                await onDeleteChat();
                              } finally {
                                setIsDeletingChat(false);
                              }
                            }}
                            className="px-3 py-1.5 rounded bg-rose-900 hover:bg-rose-800 text-rose-50 border border-rose-700/70 text-[11px] font-semibold cursor-pointer disabled:opacity-50"
                          >
                            {isDeletingChat ? "Deleting..." : "Confirm Delete Chat"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteOpen(false)}
                            className="px-2 py-1.5 text-[11px] text-zinc-300 hover:text-zinc-100 cursor-pointer"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteOpen(true)}
                          className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded bg-[#181e29] hover:bg-rose-950/60 text-rose-300 border border-rose-800/60 text-xs font-medium cursor-pointer shrink-0"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          <span>Delete Chat</span>
                        </button>
                      )
                    )}
                </div>
              ) : showRemindForm ? (
                <form onSubmit={handleRemindSubmit} className="mt-4 space-y-3 bg-[#11151e] p-4 rounded-md border border-zinc-800">
                  <label className="block text-xs font-semibold text-zinc-200">
                    Reason for Reminder / Escalation
                  </label>
                  <textarea
                    required
                    rows={2}
                    value={remindReason}
                    onChange={(e) => setRemindReason(e.target.value)}
                    placeholder="e.g. 72 hours passed, light remains broken and dangerous for pedestrians at night."
                    className="w-full text-xs p-2.5 bg-[#181e29] border border-zinc-700 text-zinc-100 placeholder:text-zinc-500 rounded focus:ring-1 focus:ring-zinc-500 focus:outline-hidden"
                  />
                  <div className="flex items-center space-x-2">
                    <button
                      type="submit"
                      disabled={isSubmittingRemind}
                      className="bg-amber-900/80 hover:bg-amber-800 text-amber-50 border border-amber-700/70 text-xs font-semibold px-4 py-2 rounded transition-colors cursor-pointer flex items-center space-x-1"
                    >
                      {isSubmittingRemind ? (
                        <>
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          <span>Escalating...</span>
                        </>
                      ) : (
                        <span>Submit 181 Reminder</span>
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowRemindForm(false)}
                      className="text-xs text-zinc-400 hover:text-zinc-100 px-3 py-2 cursor-pointer"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              ) : (
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  {onConfirmResolved && (
                    <button
                      type="button"
                      disabled={isConfirmingResolved}
                      onClick={async () => {
                        setIsConfirmingResolved(true);
                        try {
                          await onConfirmResolved();
                        } finally {
                          setIsConfirmingResolved(false);
                        }
                      }}
                      className="bg-emerald-900/80 hover:bg-emerald-800 disabled:opacity-50 text-emerald-50 border border-emerald-700/70 text-xs font-semibold px-4 py-2 rounded-md transition-colors cursor-pointer flex items-center space-x-2"
                    >
                      {isConfirmingResolved ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <CheckCircle2 className="w-3.5 h-3.5" />
                      )}
                      <span>
                        {isConfirmingResolved ? "Confirming..." : "Issue Sorted / Confirm Resolved"}
                      </span>
                    </button>
                  )}
                  <button
                    onClick={() => setShowRemindForm(true)}
                    className="bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-semibold px-4 py-2 rounded-md transition-colors cursor-pointer flex items-center space-x-2"
                  >
                    <BellRing className="w-3.5 h-3.5 text-amber-300/85" />
                    <span>File Formal 181 Reminder / Escalate</span>
                  </button>
                  <span className="text-[11px] text-zinc-400">
                    Current reminders filed: <strong className="text-zinc-200">{trackingData.reminder_count}</strong>
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
