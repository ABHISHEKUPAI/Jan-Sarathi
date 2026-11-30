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
    <div className="flex-1 overflow-y-auto bg-slate-50 p-6 md:p-8">
      {/* Top Navigation */}
      <button
        onClick={onBack}
        className="inline-flex items-center text-xs font-semibold text-slate-600 hover:text-slate-900 mb-6 cursor-pointer"
      >
        <ArrowLeft className="w-4 h-4 mr-1.5" />
        <span>Back to Case Chat</span>
      </button>

      {/* Main Container */}
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Banner */}
        <div className="bg-white border border-slate-200 rounded-lg p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Official Grievance ID
              </span>
              <span
                className={`text-xs font-bold px-2 py-0.5 rounded border uppercase ${
                  trackingData.status === "resolved" ||
                  trackingData.status === "closed"
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                    : trackingData.status === "rejected"
                    ? "bg-rose-50 text-rose-800 border-rose-200"
                    : trackingData.status === "in_progress"
                    ? "bg-amber-50 text-amber-800 border-amber-200"
                    : trackingData.status === "acknowledged"
                    ? "bg-indigo-50 text-indigo-800 border-indigo-200"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
                }`}
              >
                {trackingData.status === "submitted"
                  ? "TRANSMITTED TO PORTAL"
                  : trackingData.status.replace("_", " ")}
              </span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 mt-1 font-mono">
              {trackingData.external_grievance_id || "RJ26-PENDING"}
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              {trackingData.authority_name || "Jaipur Municipal Corporation"} •{" "}
              <span className="capitalize">{trackingData.category?.replace("_", " ")}</span>
            </p>
          </div>

          <div className="text-right">
            <span className="text-[11px] font-semibold text-slate-400 uppercase block">
              Current Escalation Tier
            </span>
            <span className="inline-flex items-center text-xs font-bold px-2.5 py-1 rounded-md bg-slate-900 text-white mt-1">
              Level {trackingData.escalation_level}: {trackingData.assigned_officer_tier || "Nodal Officer"}
            </span>
          </div>
        </div>

        {/* 4 Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
            <div className="flex items-center text-slate-400 mb-1">
              <Calendar className="w-4 h-4 mr-1.5" />
              <span className="text-[11px] font-semibold uppercase">Filing Date</span>
            </div>
            <p className="text-sm font-bold text-slate-900">{formattedDate}</p>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
            <div className="flex items-center text-slate-400 mb-1">
              <Clock className="w-4 h-4 mr-1.5" />
              <span className="text-[11px] font-semibold uppercase">Official SLA</span>
            </div>
            <p className="text-sm font-bold text-slate-900">
              {trackingData.expected_resolution_days
                ? `${trackingData.expected_resolution_days} Days (${trackingData.expected_resolution_days * 24} Hours)`
                : "3 Working Days"}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
            <div className="flex items-center text-slate-400 mb-1">
              <AlertTriangle
                className={`w-4 h-4 mr-1.5 ${
                  trackingData.is_overdue ? "text-rose-500" : "text-amber-500"
                }`}
              />
              <span className="text-[11px] font-semibold uppercase">Status & Timer</span>
            </div>
            <p
              className={`text-sm font-bold ${
                trackingData.status === "resolved" ||
                trackingData.status === "closed"
                  ? "text-emerald-700"
                  : trackingData.is_overdue
                  ? "text-rose-600"
                  : "text-emerald-700"
              }`}
            >
              {trackingData.status === "resolved" ||
              trackingData.status === "closed"
                ? "Resolved by Authority"
                : trackingData.is_overdue
                ? `SLA Breached (${trackingData.days_overdue}d overdue)`
                : `${trackingData.days_remaining} Days Remaining`}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-xs">
            <div className="flex items-center text-slate-400 mb-1">
              <UserCheck className="w-4 h-4 mr-1.5 text-blue-600" />
              <span className="text-[11px] font-semibold uppercase">Assigned Official</span>
            </div>
            <p className="text-xs font-bold text-slate-900 line-clamp-2">
              {trackingData.assigned_officer_tier || "Junior Engineer"}
            </p>
          </div>
        </div>

        {/* Automated SLA Watchdog & 181 Auto-Refiling Status */}
        {trackingData.status !== "resolved" &&
          trackingData.status !== "closed" &&
          trackingData.status !== "rejected" && (
            <div
              className={`border rounded-lg p-4 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                trackingData.auto_escalated
                  ? "bg-rose-50/70 border-rose-200"
                  : "bg-indigo-50/60 border-indigo-200"
              }`}
            >
              <div className="flex items-start space-x-3">
                <div
                  className={`p-2 rounded-md shrink-0 ${
                    trackingData.auto_escalated
                      ? "bg-rose-100 text-rose-700"
                      : "bg-indigo-100 text-indigo-700"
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
                    <h4 className="text-xs font-bold text-slate-900">
                      {trackingData.auto_escalated
                        ? "Auto-Escalated & Refiled on Rajasthan Sampark 181"
                        : "Automated SLA Watchdog & Auto-Refiling Active"}
                    </h4>
                    {trackingData.auto_escalated && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-rose-600 text-white uppercase">
                        Auto-Refiled ×{trackingData.auto_refiled_count || 1}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-600 mt-0.5 leading-relaxed">
                    {trackingData.auto_escalated
                      ? `Due to official inaction or SLA expiry, Jan Sarathi automatically escalated this case to Level ${trackingData.escalation_level} and generated Sampark 181 Refiling Docket ${trackingData.refiled_grievance_id || "RJ26SAM"}.`
                      : "If no official acknowledgement occurs within 24 hours or the statutory SLA expires without resolution, Jan Sarathi automatically escalates to the appellate officer and refiles under Rajasthan Sampark 181."}
                  </p>
                  {trackingData.next_auto_escalation_at && trackingData.escalation_level < 2 && (
                    <p className="text-[11px] font-medium text-slate-500 mt-1">
                      Next automatic escalation check:{" "}
                      <span className="font-semibold text-slate-800">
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
                <div className="bg-white border border-rose-200 rounded-md px-3 py-2 shrink-0 text-right">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    181 Auto-Refiled Docket
                  </span>
                  <span className="text-xs font-bold font-mono text-rose-700">
                    {trackingData.refiled_grievance_id}
                  </span>
                </div>
              )}
            </div>
          )}

        {/* Lifecycle Stepper Timeline */}
        <div className="bg-white border border-slate-200 rounded-lg p-6 shadow-xs">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-6">
            Grievance Resolution Lifecycle
          </h3>

          <div className="relative pl-6 border-l-2 border-slate-200 space-y-6">
            {trackingData.timeline.map((event, index) => {
              const isAutoEsc = event.event_type === "auto_escalated";
              return (
                <div key={index} className="relative">
                  {/* Circle Icon */}
                  <div
                    className={`absolute -left-[31px] top-0.5 w-6 h-6 rounded-full text-white flex items-center justify-center ${
                      isAutoEsc ? "bg-rose-600" : "bg-slate-900"
                    }`}
                  >
                    {isAutoEsc ? (
                      <Zap className="w-3.5 h-3.5 text-amber-200" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                    )}
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <h4 className="text-xs font-bold text-slate-900">{event.title}</h4>
                      <span className="text-[10px] text-slate-400 font-medium">
                        {new Date(event.timestamp).toLocaleString(undefined, {
                          day: "numeric",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600 mt-0.5">{event.description}</p>
                    {event.officer_tier && (
                      <span className="inline-block mt-1 text-[10px] font-semibold text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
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
        <div className="bg-amber-50/70 border border-amber-200 rounded-lg p-6">
          {remindSuccess && (
            <div className="mb-4 p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-md flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
              <span>{remindSuccess}</span>
            </div>
          )}

          <div className="flex items-start space-x-3">
            <div className="p-2 bg-amber-100 text-amber-800 rounded-md shrink-0">
              <BellRing className="w-5 h-5" />
            </div>
            <div className="flex-1">
              <h4 className="text-sm font-bold text-slate-900">
                Rajasthan Sampark Chapter 5 Guarantee & Escalation (181)
              </h4>
              <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                Under the Jaipur Municipal Corporation Citizen Charter, public complaints must be
                resolved within the official SLA timeline. If your issue is delayed or unresolved,
                you hold the statutory right to file a formal <strong>Reminder (अनुस्मारक)</strong>,
                which automatically escalates the grievance to the First Appellate Authority
                (Executive Engineer / Additional Commissioner).
              </p>

              {trackingData.status === "resolved" ||
              trackingData.status === "closed" ||
              trackingData.status === "rejected" ? (
                <div className="mt-4 p-3 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex flex-col sm:flex-row sm:items-center justify-between gap-3">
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
                            className="px-3 py-1.5 rounded bg-rose-600 hover:bg-rose-700 text-white text-[11px] font-semibold cursor-pointer disabled:opacity-50"
                          >
                            {isDeletingChat ? "Deleting..." : "Confirm Delete Chat"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteOpen(false)}
                            className="px-2 py-1.5 text-[11px] text-slate-600 hover:text-slate-900 cursor-pointer"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteOpen(true)}
                          className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded bg-white hover:bg-rose-50 text-rose-700 border border-rose-200 text-xs font-medium cursor-pointer shrink-0"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          <span>Delete Chat</span>
                        </button>
                      )
                    )}
                </div>
              ) : showRemindForm ? (
                <form onSubmit={handleRemindSubmit} className="mt-4 space-y-3 bg-white p-4 rounded-md border border-amber-200">
                  <label className="block text-xs font-semibold text-slate-800">
                    Reason for Reminder / Escalation
                  </label>
                  <textarea
                    required
                    rows={2}
                    value={remindReason}
                    onChange={(e) => setRemindReason(e.target.value)}
                    placeholder="e.g. 72 hours passed, light remains broken and dangerous for pedestrians at night."
                    className="w-full text-xs p-2.5 border border-slate-300 rounded focus:ring-1 focus:ring-slate-900 focus:outline-hidden"
                  />
                  <div className="flex items-center space-x-2">
                    <button
                      type="submit"
                      disabled={isSubmittingRemind}
                      className="bg-amber-700 hover:bg-amber-800 text-white text-xs font-semibold px-4 py-2 rounded shadow-xs transition-colors cursor-pointer flex items-center space-x-1"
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
                      className="text-xs text-slate-500 hover:text-slate-800 px-3 py-2 cursor-pointer"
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
                      className="bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-xs transition-colors cursor-pointer flex items-center space-x-2"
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
                    className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-xs transition-colors cursor-pointer flex items-center space-x-2"
                  >
                    <BellRing className="w-3.5 h-3.5 text-amber-400" />
                    <span>File Formal 181 Reminder / Escalate</span>
                  </button>
                  <span className="text-[11px] text-slate-500">
                    Current reminders filed: <strong>{trackingData.reminder_count}</strong>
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
