import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  X,
} from "lucide-react";
import { api } from "../../api";
import type {
  NoticeType,
  OfficialScorecardResponse,
} from "../../types/api";
import {
  ComplaintStatusBadge,
  PriorityBadge,
  RiskStatusBadge,
  formatCategoryLabel,
} from "./adminBadges";

interface OfficialScorecardModalProps {
  officialId: string | null;
  onClose: () => void;
  onOpenComplaint: (complaintId: string) => void;
  onUpdated: () => void;
}

export const OfficialScorecardModal: React.FC<OfficialScorecardModalProps> = ({
  officialId,
  onClose,
  onOpenComplaint,
  onUpdated,
}) => {
  const [data, setData] = useState<OfficialScorecardResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [noticeType, setNoticeType] = useState<NoticeType>("show_cause");
  const [linkedComplaintId, setLinkedComplaintId] = useState("");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadScorecard = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.admin.getOfficialScorecard(id);
      setData(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to load official scorecard"
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (officialId) {
      loadScorecard(officialId);
      setReason("");
      setLinkedComplaintId("");
    } else {
      setData(null);
    }
  }, [officialId]);

  if (!officialId) return null;

  const handleIssueNotice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.admin.issueNotice(data.accountability.official_id, {
        notice_type: noticeType,
        complaint_id: linkedComplaintId || undefined,
        reason,
      });
      setReason("");
      setLinkedComplaintId("");
      await loadScorecard(data.accountability.official_id);
      onUpdated();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to issue accountability notice"
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleResolveNotice = async (noticeId: string) => {
    if (!data) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.admin.resolveNotice(noticeId);
      await loadScorecard(data.accountability.official_id);
      onUpdated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to resolve notice");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
      <div className="bg-[#12161f] rounded-xl shadow-2xl border border-zinc-800 w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden text-zinc-100">
        {/* Header */}
        <div className="px-6 py-4 bg-[#171d28] border-b border-zinc-800 text-zinc-100 flex items-center justify-between">
          <div>
            <p className="text-[10px] uppercase tracking-wider text-amber-300/85 font-semibold">
              Official Accountability Scorecard
            </p>
            <h3 className="text-base font-semibold">
              {data?.accountability.full_name || "Loading..."}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 text-zinc-400 hover:text-zinc-100 rounded-md cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {error && (
            <div className="p-3 bg-rose-950/50 border border-rose-800/60 text-rose-200 text-xs rounded-lg flex items-start space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {loading || !data ? (
            <div className="py-12 flex items-center justify-center space-x-2 text-xs text-zinc-400">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Loading official dossier...</span>
            </div>
          ) : (
            <>
              {/* Profile + Status */}
              <div className="p-4 rounded-lg bg-[#161b25] border border-zinc-800 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center space-x-2">
                    <RiskStatusBadge status={data.accountability.risk_status} />
                    <span className="text-xs font-mono font-semibold text-zinc-300">
                      Risk Score: {data.accountability.inaction_risk_score}
                    </span>
                  </div>
                  <p className="text-xs text-zinc-300 mt-1 font-medium">
                    {data.accountability.designation} •{" "}
                    {data.accountability.authority_name || "All Wings"} •{" "}
                    {data.accountability.jurisdiction_name || "Jaipur"}
                  </p>
                </div>
                <div className="text-right text-xs text-zinc-400">
                  <p>
                    Ignored Repeated:{" "}
                    <strong className="text-rose-300">
                      {data.accountability.ignored_repeated_complaints_count}
                    </strong>
                  </p>
                  <p>
                    Untouched 24h+:{" "}
                    <strong className="text-zinc-200">
                      {data.accountability.unacknowledged_overdue_count}
                    </strong>{" "}
                    • SLA Breached:{" "}
                    <strong className="text-zinc-200">{data.accountability.sla_breached_count}</strong>
                  </p>
                </div>
              </div>

              {/* Stalled & Repeated Complaints */}
              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
                  Stalled &amp; Repeated Complaints Under Official (
                  {data.stalled_and_repeated_complaints.length})
                </h4>
                {data.stalled_and_repeated_complaints.length === 0 ? (
                  <p className="text-xs text-zinc-400 p-3 bg-[#161b25] rounded-lg border border-zinc-800">
                    No stalled or repeated unactioned grievances on this official&apos;s queue.
                  </p>
                ) : (
                  <div className="divide-y divide-zinc-800/80 border border-zinc-800 rounded-lg overflow-hidden">
                    {data.stalled_and_repeated_complaints.map((c) => (
                      <div
                        key={c.id}
                        onClick={() => onOpenComplaint(c.id)}
                        className="p-3 bg-[#141923] hover:bg-[#191f2c] flex items-center justify-between gap-3 cursor-pointer text-xs"
                      >
                        <div>
                          <div className="flex items-center space-x-2">
                            <PriorityBadge
                              band={c.priority_band}
                              score={c.priority_score}
                            />
                            <span className="font-mono font-semibold text-zinc-100">
                              {c.external_grievance_id}
                            </span>
                            <ComplaintStatusBadge status={c.status} />
                          </div>
                          <p className="text-zinc-300 mt-1 font-medium">
                            {formatCategoryLabel(c.category)} • {c.area_name} (
                            {c.zone_name})
                          </p>
                        </div>
                        <div className="text-right shrink-0 text-[11px]">
                          {c.reminder_count > 0 && (
                            <span className="inline-flex items-center px-2 py-0.5 rounded bg-amber-950/60 text-amber-200 border border-amber-800/60 font-semibold">
                              <BellRing className="w-3 h-3 mr-1" />
                              {c.reminder_count}× 181
                            </span>
                          )}
                          <span className="block text-zinc-400 mt-1">
                            Click to inspect / reassign →
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Issue Show-Cause / Warning Notice */}
              <form
                onSubmit={handleIssueNotice}
                className="p-4 rounded-lg border border-rose-900/60 bg-rose-950/20 space-y-3"
              >
                <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-200 flex items-center">
                  <ShieldAlert className="w-4 h-4 mr-1.5 text-rose-400" />
                  Issue Formal Show-Cause / Accountability Notice
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <select
                    value={noticeType}
                    onChange={(e) =>
                      setNoticeType(e.target.value as NoticeType)
                    }
                    className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
                  >
                    <option value="show_cause">Show-Cause Notice</option>
                    <option value="warning">Formal Inaction Warning</option>
                    <option value="escalation_directive">
                      Immediate Escalation Directive
                    </option>
                    <option value="reassignment_penalty">
                      Reassignment Accountability Memo
                    </option>
                  </select>

                  <select
                    value={linkedComplaintId}
                    onChange={(e) => setLinkedComplaintId(e.target.value)}
                    className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
                  >
                    <option value="">General Area Watchlist Notice</option>
                    {data.all_open_complaints.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.external_grievance_id} — {c.area_name} (Score{" "}
                        {c.priority_score})
                      </option>
                    ))}
                  </select>
                </div>

                <textarea
                  rows={2}
                  required
                  minLength={5}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Specify repeated complaint lapses, SLA breach details, and deadline for corrective action..."
                  className="w-full text-xs p-2.5 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                />

                <button
                  type="submit"
                  disabled={submitting || reason.trim().length < 5}
                  className="px-4 py-2 rounded-md bg-rose-900/90 hover:bg-rose-800 text-rose-50 border border-rose-700/70 text-xs font-semibold cursor-pointer disabled:opacity-50"
                >
                  {submitting ? "Issuing Notice..." : "Issue Official Notice"}
                </button>
              </form>

              {/* Notice History */}
              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
                  Accountability Notice History ({data.notices.length})
                </h4>
                {data.notices.length === 0 ? (
                  <p className="text-xs text-zinc-400">
                    No prior accountability notices issued to this official.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {data.notices.map((n) => (
                      <div
                        key={n.id}
                        className="p-3 rounded-lg border border-zinc-800 bg-[#141923] text-xs space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center space-x-2">
                            <span className="px-2 py-0.5 rounded bg-zinc-800 text-zinc-200 border border-zinc-700 text-[10px] font-semibold uppercase">
                              {n.notice_type.replace("_", " ")}
                            </span>
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase border ${
                                n.status === "resolved"
                                  ? "bg-emerald-950/60 text-emerald-300 border-emerald-800/60"
                                  : n.status === "responded"
                                  ? "bg-slate-800 text-slate-200 border-slate-700"
                                  : "bg-rose-950/60 text-rose-300 border-rose-800/60"
                              }`}
                            >
                              {n.status}
                            </span>
                            {n.external_grievance_id && (
                              <span className="font-mono text-[11px] text-zinc-400">
                                {n.external_grievance_id}
                              </span>
                            )}
                          </div>
                          <span className="text-[11px] text-zinc-400">
                            {new Date(n.created_at).toLocaleString()}
                          </span>
                        </div>

                        <p className="text-zinc-200">{n.reason}</p>

                        {n.official_response && (
                          <div className="p-2 rounded bg-[#181e29] border border-zinc-700 text-zinc-200 text-[11px]">
                            <strong>Official Response:</strong>{" "}
                            {n.official_response}
                          </div>
                        )}

                        {n.status !== "resolved" && (
                          <button
                            type="button"
                            disabled={submitting}
                            onClick={() => handleResolveNotice(n.id)}
                            className="inline-flex items-center space-x-1 text-[11px] font-semibold text-emerald-300 hover:text-emerald-200 cursor-pointer pt-1"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Mark Notice Resolved</span>
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
