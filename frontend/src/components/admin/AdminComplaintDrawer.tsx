import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  Camera,
  ThumbsUp,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  MapPin,
  ShieldAlert,
  UserCheck,
  X,
} from "lucide-react";
import { api } from "../../api";
import type {
  AdminComplaintDetailResponse,
  AuthorityInfo,
  ComplaintStatus,
  OfficialAccountResponse,
  User,
} from "../../types/api";
import {
  ComplaintStatusBadge,
  PriorityBadge,
  formatCategoryLabel,
} from "./adminBadges";

interface AdminComplaintDrawerProps {
  complaintId: string | null;
  currentUser: User;
  officials: OfficialAccountResponse[];
  authorities: AuthorityInfo[];
  onClose: () => void;
  onUpdated: () => void;
}

export const AdminComplaintDrawer: React.FC<AdminComplaintDrawerProps> = ({
  complaintId,
  currentUser,
  officials,
  authorities,
  onClose,
  onUpdated,
}) => {
  const [detail, setDetail] = useState<AdminComplaintDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState("");

  // Main authority controls
  const [reassignOfficialId, setReassignOfficialId] = useState("");
  const [reassignAuthorityId, setReassignAuthorityId] = useState("");
  const [reassignTier, setReassignTier] = useState("");
  const [reassignReason, setReassignReason] = useState("");

  const [overrideScore, setOverrideScore] = useState("");
  const [overrideReason, setOverrideReason] = useState("");

  const isMainAuthority = currentUser.role === "authority_admin";

  const loadDetail = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.admin.getComplaintDetail(id);
      setDetail(res);
      setReassignOfficialId(res.assigned_official_id || "");
      setReassignAuthorityId(res.authority_id || "");
      setReassignTier(res.assigned_officer_tier || "");
      setOverrideScore(
        res.is_manual_override ? String(res.priority_score) : ""
      );
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to load grievance detail"
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (complaintId) {
      loadDetail(complaintId);
      setNotes("");
      setReassignReason("");
      setOverrideReason("");
    } else {
      setDetail(null);
    }
  }, [complaintId]);

  if (!complaintId) return null;

  const handleStatusChange = async (targetStatus: ComplaintStatus) => {
    if (!detail) return;
    setActionLoading(true);
    setError(null);
    try {
      const updated = await api.admin.updateComplaintStatus(
        detail.id,
        targetStatus,
        notes.trim() || undefined
      );
      setDetail(updated);
      setNotes("");
      onUpdated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Status update failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleReassign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setActionLoading(true);
    setError(null);
    try {
      const updated = await api.admin.reassignComplaint(detail.id, {
        assigned_official_id: reassignOfficialId || undefined,
        authority_id: reassignAuthorityId || undefined,
        assigned_officer_tier: reassignTier || undefined,
        reason: reassignReason,
      });
      setDetail(updated);
      setReassignReason("");
      onUpdated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Reassignment failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handlePriorityOverride = async (clear: boolean) => {
    if (!detail) return;
    setActionLoading(true);
    setError(null);
    try {
      const parsed = clear ? null : Number(overrideScore);
      const updated = await api.admin.overridePriority(
        detail.id,
        parsed,
        overrideReason
      );
      setDetail(updated);
      setOverrideReason("");
      onUpdated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Priority override failed");
    } finally {
      setActionLoading(false);
    }
  };

  const renderStatusActions = () => {
    if (!detail) return null;
    const s = detail.status;
    return (
      <div className="flex flex-wrap gap-2">
        {s === "submitted" && (
          <button
            type="button"
            disabled={actionLoading}
            onClick={() => handleStatusChange("acknowledged")}
            className="px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-zinc-100 border border-slate-700 text-xs font-semibold cursor-pointer disabled:opacity-50"
          >
            Acknowledge Receipt
          </button>
        )}
        {(s === "submitted" || s === "acknowledged") && (
          <button
            type="button"
            disabled={actionLoading}
            onClick={() => handleStatusChange("in_progress")}
            className="px-3 py-1.5 rounded-md bg-amber-950/70 hover:bg-amber-900/80 text-amber-100 border border-amber-800/60 text-xs font-semibold cursor-pointer disabled:opacity-50"
          >
            Start Field Work
          </button>
        )}
        {(s === "submitted" || s === "acknowledged" || s === "in_progress") && (
          <>
            <button
              type="button"
              disabled={actionLoading}
              onClick={() => handleStatusChange("resolved")}
              className="px-3 py-1.5 rounded-md bg-emerald-900/80 hover:bg-emerald-800 text-emerald-50 border border-emerald-700/70 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              Mark Resolved
            </button>
            <button
              type="button"
              disabled={actionLoading}
              onClick={() => handleStatusChange("rejected")}
              className="px-3 py-1.5 rounded-md bg-rose-950/70 hover:bg-rose-900 text-rose-100 border border-rose-800/60 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              Reject
            </button>
          </>
        )}
        {s === "resolved" && (
          <>
            <button
              type="button"
              disabled={actionLoading}
              onClick={() => handleStatusChange("closed")}
              className="px-3 py-1.5 rounded-md bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              Verify &amp; Close
            </button>
            <button
              type="button"
              disabled={actionLoading}
              onClick={() => handleStatusChange("in_progress")}
              className="px-3 py-1.5 rounded-md border border-amber-800/60 bg-amber-950/60 hover:bg-amber-900/70 text-amber-200 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              Reopen Issue
            </button>
          </>
        )}
        {isMainAuthority && (s === "closed" || s === "rejected") && (
          <button
            type="button"
            disabled={actionLoading}
            onClick={() =>
              handleStatusChange(s === "closed" ? "in_progress" : "submitted")
            }
            className="px-3 py-1.5 rounded-md border border-amber-800/60 bg-amber-950/60 hover:bg-amber-900/70 text-amber-200 text-xs font-semibold cursor-pointer disabled:opacity-50"
          >
            Main Authority Reopen
          </button>
        )}
      </div>
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-xs"
        onClick={onClose}
      />
      <aside className="relative w-full max-w-2xl bg-[#12161f] text-zinc-100 border-l border-zinc-800 h-full shadow-2xl z-10 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-zinc-800 bg-[#171d28] text-zinc-100 flex items-center justify-between">
          <div>
            <p className="text-[10px] uppercase tracking-wider text-zinc-400 font-semibold">
              Grievance Inspection &amp; Resolution
            </p>
            <h3 className="text-sm sm:text-base font-semibold font-mono">
              {detail?.external_grievance_id || "Loading..."}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-md text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {error && (
            <div className="p-3 bg-rose-950/50 border border-rose-800/60 text-rose-200 text-xs rounded-lg flex items-start space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {loading || !detail ? (
            <div className="py-12 flex items-center justify-center space-x-2 text-xs text-zinc-400">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Loading grievance dossier...</span>
            </div>
          ) : (
            <>
              {/* Top badges */}
              <div className="flex flex-wrap items-center gap-2">
                <PriorityBadge
                  band={detail.priority_band}
                  score={detail.priority_score}
                />
                <ComplaintStatusBadge status={detail.status} />
                {detail.is_overdue && (
                  <span className="px-2 py-0.5 rounded bg-rose-950/70 text-rose-200 border border-rose-800/60 text-[10px] font-semibold">
                    SLA BREACHED ({detail.days_overdue}d overdue)
                  </span>
                )}
                {detail.is_repeated_unactioned && (
                  <span className="px-2 py-0.5 rounded bg-amber-950/70 text-amber-200 border border-amber-800/60 text-[10px] font-semibold inline-flex items-center">
                    <BellRing className="w-3 h-3 mr-1" />
                    Repeated / Ignored Alert
                  </span>
                )}
                {detail.evidence_verified && (
                  <span className="px-2 py-0.5 rounded bg-emerald-950/70 text-emerald-300 border border-emerald-800/60 text-[10px] font-semibold inline-flex items-center">
                    <Camera className="w-3 h-3 mr-1" />
                    Photo Verified (
                    {Math.round((detail.evidence_confidence || 0.7) * 100)}%)
                  </span>
                )}
                <span className="px-2 py-0.5 rounded bg-amber-950/70 text-amber-300 border border-amber-800/60 text-[10px] font-semibold inline-flex items-center">
                  <ThumbsUp className="w-3 h-3 mr-1" />
                  {detail.upvote_count ?? 0}{" "}
                  {(detail.upvote_count ?? 0) === 1 ? "Upvote" : "Upvotes"}
                </span>
              </div>

              {/* Core metadata grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 rounded-lg bg-[#161b25] border border-zinc-800 text-xs">
                <div>
                  <span className="text-[10px] font-semibold uppercase text-zinc-400 block">
                    Category &amp; Wing
                  </span>
                  <p className="font-semibold text-zinc-100">
                    {formatCategoryLabel(detail.category)}
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    {detail.authority_name || "Jaipur Municipal Corporation"}
                  </p>
                </div>
                <div>
                  <span className="text-[10px] font-semibold uppercase text-zinc-400 flex items-center">
                    <MapPin className="w-3 h-3 mr-1" /> Area / Ward
                  </span>
                  <p className="font-semibold text-zinc-100">
                    {detail.area_name} • {detail.zone_name}
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    {detail.location_address || "Address in petition"}
                  </p>
                  {detail.gps_latitude !== null &&
                    detail.gps_latitude !== undefined && (
                      <p className="text-[10px] font-mono text-emerald-300 mt-0.5">
                        EXIF GPS: {detail.gps_latitude}, {detail.gps_longitude}
                      </p>
                    )}
                </div>
                <div>
                  <span className="text-[10px] font-semibold uppercase text-zinc-400 flex items-center">
                    <UserCheck className="w-3 h-3 mr-1" /> Accountable Official
                  </span>
                  <p className="font-semibold text-zinc-100">
                    {detail.assigned_official_name || "Unassigned"}
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    {detail.assigned_officer_tier || "Nodal Officer"}
                  </p>
                </div>
                <div>
                  <span className="text-[10px] font-semibold uppercase text-zinc-400 flex items-center">
                    <Clock className="w-3 h-3 mr-1" /> Citizen &amp; Repetition
                  </span>
                  <p className="font-semibold text-zinc-100">
                    {detail.citizen_name || "Citizen"} ({detail.citizen_email})
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    181 Reminders: <strong className="text-zinc-200">{detail.reminder_count}</strong> •
                    Area repeats: <strong className="text-zinc-200">{detail.repeat_area_count}</strong>
                  </p>
                </div>
              </div>

              {/* Priority Breakdown */}
              <div className="p-4 rounded-lg border border-zinc-800 bg-[#141923] space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
                    Priority Score Breakdown
                  </h4>
                  <span className="text-xs font-mono text-zinc-400">
                    Auto: {detail.automated_priority_score}
                    {detail.is_manual_override
                      ? ` → Override: ${detail.priority_score}`
                      : ""}
                  </span>
                </div>
                {detail.priority_override_reason && (
                  <p className="text-[11px] text-amber-200 bg-amber-950/40 px-2.5 py-1.5 rounded border border-amber-800/60">
                    Manual override reason: {detail.priority_override_reason}
                  </p>
                )}
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {detail.priority_factors.map((f) => (
                    <span
                      key={f.key}
                      className="inline-flex items-center px-2 py-1 rounded bg-[#181e29] border border-zinc-800 text-zinc-300 text-[11px]"
                    >
                      <span>{f.label}</span>
                      <span className="ml-1.5 font-mono font-semibold text-zinc-100">
                        +{f.points}
                      </span>
                    </span>
                  ))}
                </div>
              </div>

              {/* Petition Text */}
              <div className="p-4 rounded-lg border border-zinc-800 bg-[#141923] space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 flex items-center">
                  <FileText className="w-3.5 h-3.5 mr-1.5" />
                  Formulated Statutory Petition
                </h4>
                <p className="text-xs text-zinc-200 whitespace-pre-wrap leading-relaxed bg-[#0e121a] p-3 rounded border border-zinc-800">
                  {detail.description_draft || detail.description_original}
                </p>
                {detail.resolution_notes && (
                  <div className="p-2.5 rounded bg-emerald-950/40 border border-emerald-800/50 text-xs text-emerald-200">
                    <strong>Official Resolution Notes:</strong>{" "}
                    {detail.resolution_notes}
                  </div>
                )}
              </div>

              {/* Official Action Controls */}
              <div className="p-4 rounded-lg border border-zinc-800 bg-[#161b25] space-y-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                  Take Action / Update Status
                </h4>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Enter inspection findings, crew dispatch note, or resolution remarks (required for Resolve/Reject)..."
                  className="w-full text-xs p-2.5 rounded-md border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500 focus:outline-hidden focus:ring-1 focus:ring-zinc-500"
                />
                {renderStatusActions()}
              </div>

              {/* Main Authority Controls */}
              {isMainAuthority && (
                <div className="grid grid-cols-1 gap-4">
                  {/* Reassign */}
                  <form
                    onSubmit={handleReassign}
                    className="p-4 rounded-lg border border-amber-900/50 bg-amber-950/15 space-y-2.5"
                  >
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-200 flex items-center">
                      <ShieldAlert className="w-3.5 h-3.5 mr-1.5 text-amber-300/85" />
                      Main Authority: Reassign Officer / Wing
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <select
                        value={reassignOfficialId}
                        onChange={(e) => setReassignOfficialId(e.target.value)}
                        className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
                      >
                        <option value="">Keep / Select Official</option>
                        {officials
                          .filter((o) => o.is_active)
                          .map((o) => (
                            <option key={o.id} value={o.id}>
                              {o.full_name} ({o.jurisdiction_name || "All"})
                            </option>
                          ))}
                      </select>
                      <select
                        value={reassignAuthorityId}
                        onChange={(e) => setReassignAuthorityId(e.target.value)}
                        className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
                      >
                        <option value="">Keep / Select Authority Wing</option>
                        {authorities.map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <input
                      type="text"
                      value={reassignTier}
                      onChange={(e) => setReassignTier(e.target.value)}
                      placeholder="Assigned officer tier / designation"
                      className="w-full text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                    />
                    <input
                      type="text"
                      required
                      minLength={5}
                      value={reassignReason}
                      onChange={(e) => setReassignReason(e.target.value)}
                      placeholder="Mandatory reassignment reason (e.g., official non-responsive)..."
                      className="w-full text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                    />
                    <button
                      type="submit"
                      disabled={actionLoading}
                      className="px-3 py-1.5 rounded bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-semibold cursor-pointer disabled:opacity-50"
                    >
                      Reassign Grievance
                    </button>
                  </form>

                  {/* Priority Override */}
                  <div className="p-4 rounded-lg border border-zinc-800 bg-[#141923] space-y-2.5">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                      Main Authority: Manual Priority Override (0–200)
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                      <input
                        type="number"
                        min={0}
                        max={200}
                        value={overrideScore}
                        onChange={(e) => setOverrideScore(e.target.value)}
                        placeholder="Score e.g. 150"
                        className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                      />
                      <input
                        type="text"
                        value={overrideReason}
                        onChange={(e) => setOverrideReason(e.target.value)}
                        placeholder="Reason for priority change..."
                        className="sm:col-span-2 text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                      />
                    </div>
                    <div className="flex items-center space-x-2">
                      <button
                        type="button"
                        disabled={
                          actionLoading ||
                          !overrideScore ||
                          overrideReason.trim().length < 5
                        }
                        onClick={() => handlePriorityOverride(false)}
                        className="px-3 py-1.5 rounded bg-amber-950/70 hover:bg-amber-900 text-amber-100 border border-amber-800/60 text-xs font-semibold cursor-pointer disabled:opacity-40"
                      >
                        Apply Override
                      </button>
                      {detail.is_manual_override && (
                        <button
                          type="button"
                          disabled={
                            actionLoading || overrideReason.trim().length < 5
                          }
                          onClick={() => handlePriorityOverride(true)}
                          className="px-3 py-1.5 rounded border border-zinc-700 bg-[#181e29] hover:bg-zinc-800 text-zinc-300 text-xs font-semibold cursor-pointer disabled:opacity-40"
                        >
                          Clear Override
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Audit Timeline */}
              <div className="p-4 rounded-lg border border-zinc-800 bg-[#141923]">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 mb-3">
                  Immutable Audit Timeline
                </h4>
                {detail.events.length === 0 ? (
                  <p className="text-xs text-zinc-400">
                    No recorded lifecycle events yet.
                  </p>
                ) : (
                  <div className="relative pl-5 border-l-2 border-zinc-800 space-y-4">
                    {detail.events.map((ev) => (
                      <div key={ev.id} className="relative">
                        <div className="absolute -left-[27px] top-0.5 w-4 h-4 rounded-full bg-[#1d2432] border border-zinc-700 text-zinc-100 flex items-center justify-center">
                          <CheckCircle2 className="w-2.5 h-2.5 text-emerald-400/85" />
                        </div>
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-zinc-100">
                            {ev.title}
                          </span>
                          <span className="text-zinc-400">
                            {new Date(ev.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="text-xs text-zinc-400 mt-0.5">
                          {ev.description}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </aside>
    </div>
  );
};
