import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  Camera,
  ThumbsUp,
  CheckCircle2,
  Clock,
  Filter,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  Users,
  Zap,
} from "lucide-react";
import { api } from "../../api";
import type {
  AdminComplaintItem,
  AreaPriorityOverviewResponse,
  AuthorityInfo,
  AutoEscalationSweepResponse,
  ComplaintStatus,
  OfficialAccountResponse,
  OfficialNoticeItem,
  User,
} from "../../types/api";
import { AreaPriorityPanel } from "./AreaPriorityPanel";
import { AdminComplaintDrawer } from "./AdminComplaintDrawer";
import { OfficialWatchlistTab } from "./OfficialWatchlistTab";
import { OfficialScorecardModal } from "./OfficialScorecardModal";
import { OfficialsManagementModal } from "./OfficialsManagementModal";
import {
  ComplaintStatusBadge,
  PriorityBadge,
  formatCategoryLabel,
} from "./adminBadges";

interface AdminDashboardProps {
  user: User;
}

export const AdminDashboard: React.FC<AdminDashboardProps> = ({ user }) => {
  const isMainAuthority = user.role === "authority_admin";

  const [activeTab, setActiveTab] = useState<"priority" | "accountability">(
    "priority"
  );
  const [groupBy, setGroupBy] = useState<"ward" | "zone">("ward");
  const [areaOverview, setAreaOverview] =
    useState<AreaPriorityOverviewResponse | null>(null);
  const [complaints, setComplaints] = useState<AdminComplaintItem[]>([]);
  const [totalComplaints, setTotalComplaints] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [selectedAreaKey, setSelectedAreaKey] = useState<string | null>(null);
  const [authorityFilter, setAuthorityFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("active");
  const [onlyOverdue, setOnlyOverdue] = useState(false);
  const [onlyRepeated, setOnlyRepeated] = useState(false);
  const [onlyUnacknowledged, setOnlyUnacknowledged] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  // Supporting metadata & drawer
  const [authorities, setAuthorities] = useState<AuthorityInfo[]>([]);
  const [officials, setOfficials] = useState<OfficialAccountResponse[]>([]);
  const [openNotices, setOpenNotices] = useState<OfficialNoticeItem[]>([]);
  const [selectedComplaintId, setSelectedComplaintId] = useState<string | null>(
    null
  );
  const [selectedOfficialId, setSelectedOfficialId] = useState<string | null>(
    null
  );
  const [isOfficialsModalOpen, setIsOfficialsModalOpen] = useState(false);
  const [watchlistRefreshSignal, setWatchlistRefreshSignal] = useState(0);
  const [runningSweep, setRunningSweep] = useState(false);
  const [sweepBanner, setSweepBanner] = useState<AutoEscalationSweepResponse | null>(
    null
  );

  // Notice response state for regular officials
  const [respondingNoticeId, setRespondingNoticeId] = useState<string | null>(
    null
  );
  const [noticeResponseText, setNoticeResponseText] = useState("");
  const [submittingNoticeResp, setSubmittingNoticeResp] = useState(false);

  const loadMetadata = useCallback(async () => {
    try {
      const [authList, noticesList] = await Promise.all([
        api.jurisdiction.listAuthorities(),
        api.admin.listNotices({ status: "open" }),
      ]);
      setAuthorities(authList);
      setOpenNotices(noticesList);

      if (isMainAuthority) {
        const offList = await api.admin.listOfficials();
        setOfficials(offList);
      }
    } catch (err) {
      console.error("Failed to load admin metadata", err);
    }
  }, [isMainAuthority]);

  const loadPriorityAndQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const areaOverviewPromise = api.admin.getAreasPriority({
        group_by: groupBy,
        authority_id: authorityFilter || undefined,
        category: categoryFilter || undefined,
      });

      const isActiveOnly = statusFilter === "active";
      const explicitStatus =
        statusFilter !== "active" && statusFilter !== "all"
          ? (statusFilter as ComplaintStatus)
          : undefined;

      // Support selecting either a ward areaKey ("ward:uuid" / "text_ward:...") or zone areaKey ("zone:uuid")
      let zoneIdParam: string | undefined;
      let areaKeyParam: string | undefined;
      if (selectedAreaKey) {
        if (groupBy === "zone" && selectedAreaKey.startsWith("zone:")) {
          const zVal = selectedAreaKey.replace("zone:", "");
          if (zVal !== "unmapped") zoneIdParam = zVal;
        } else {
          areaKeyParam = selectedAreaKey;
        }
      }

      const queuePromise = api.admin.listComplaints({
        zone_id: zoneIdParam,
        area_key: areaKeyParam,
        authority_id: authorityFilter || undefined,
        category: categoryFilter || undefined,
        status: explicitStatus,
        active_only: isActiveOnly,
        only_overdue: onlyOverdue || undefined,
        only_repeated: onlyRepeated || undefined,
        only_unacknowledged: onlyUnacknowledged || undefined,
        search: searchQuery.trim() || undefined,
        limit: 100,
      });

      const [overviewRes, queueRes] = await Promise.all([
        areaOverviewPromise,
        queuePromise,
      ]);
      setAreaOverview(overviewRes);
      setComplaints(queueRes.items);
      setTotalComplaints(queueRes.total);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to load authority queue"
      );
    } finally {
      setLoading(false);
    }
  }, [
    groupBy,
    selectedAreaKey,
    authorityFilter,
    categoryFilter,
    statusFilter,
    onlyOverdue,
    onlyRepeated,
    onlyUnacknowledged,
    searchQuery,
  ]);

  useEffect(() => {
    loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    loadPriorityAndQueue();
  }, [loadPriorityAndQueue]);

  const handleSubmitNoticeResponse = async (noticeId: string) => {
    if (noticeResponseText.trim().length < 5) return;
    setSubmittingNoticeResp(true);
    try {
      await api.admin.respondNotice(noticeId, noticeResponseText.trim());
      setRespondingNoticeId(null);
      setNoticeResponseText("");
      await loadMetadata();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to submit notice response"
      );
    } finally {
      setSubmittingNoticeResp(false);
    }
  };

  const metrics = areaOverview?.overview;

  const handleRunEscalationSweep = async () => {
    setRunningSweep(true);
    setError(null);
    try {
      const res = await api.admin.runEscalationSweep(false);
      setSweepBanner(res);
      await Promise.all([loadMetadata(), loadPriorityAndQueue()]);
      setWatchlistRefreshSignal((s) => s + 1);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to execute SLA escalation sweep"
      );
    } finally {
      setRunningSweep(false);
    }
  };

  return (
    <div className="flex-1 bg-[#0b0e14] text-zinc-100 overflow-y-auto">
      <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-6 space-y-5">
        {/* Top Command Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <h1 className="text-lg sm:text-xl font-bold text-zinc-100 tracking-tight">
                {isMainAuthority
                  ? "Main Authority Command Center"
                  : "Official Grievance Resolution Desk"}
              </h1>
              <span className="px-2 py-0.5 text-[10px] font-semibold uppercase rounded bg-amber-950/60 text-amber-200 border border-amber-800/60">
                {isMainAuthority ? "Oversight Mode" : "Scoped Official"}
              </span>
            </div>
            <p className="text-xs text-zinc-400 mt-0.5">
              {user.designation || "Municipal Administration"} • Prioritized by
              area urgency, SLA breaches, and repeated citizen complaints
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isMainAuthority && (
              <div className="inline-flex rounded-lg border border-zinc-800 bg-[#12161f] p-1 text-xs">
                <button
                  type="button"
                  onClick={() => setActiveTab("priority")}
                  className={`px-3 py-1.5 rounded-md font-semibold transition-colors cursor-pointer ${
                    activeTab === "priority"
                      ? "bg-[#1f2736] text-zinc-100 border border-zinc-700"
                      : "text-zinc-400 hover:text-zinc-100"
                  }`}
                >
                  Area Priority &amp; Issues
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("accountability")}
                  className={`px-3 py-1.5 rounded-md font-semibold transition-colors cursor-pointer inline-flex items-center space-x-1.5 ${
                    activeTab === "accountability"
                      ? "bg-[#1f2736] text-zinc-100 border border-zinc-700"
                      : "text-zinc-400 hover:text-zinc-100"
                  }`}
                >
                  <ShieldAlert className="w-3.5 h-3.5 text-rose-400/85" />
                  <span>Official Inaction Watchlist</span>
                </button>
              </div>
            )}

            {isMainAuthority && (
              <button
                type="button"
                onClick={handleRunEscalationSweep}
                disabled={runningSweep}
                className="inline-flex items-center space-x-1.5 px-3 py-2 rounded-lg border border-amber-800/60 bg-amber-950/45 hover:bg-amber-950/75 text-xs font-semibold text-amber-200 cursor-pointer disabled:opacity-50"
              >
                {runningSweep ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Zap className="w-3.5 h-3.5 text-amber-300/85" />
                )}
                <span>Run SLA Escalation Check</span>
              </button>
            )}

            {isMainAuthority && (
              <button
                type="button"
                onClick={() => setIsOfficialsModalOpen(true)}
                className="inline-flex items-center space-x-1.5 px-3 py-2 rounded-lg border border-zinc-800 bg-[#12161f] hover:bg-zinc-800 text-xs font-semibold text-zinc-200 cursor-pointer"
              >
                <Users className="w-3.5 h-3.5 text-zinc-400" />
                <span>Manage Officials</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => {
                loadMetadata();
                loadPriorityAndQueue();
                setWatchlistRefreshSignal((s) => s + 1);
              }}
              className="inline-flex items-center space-x-1.5 px-3 py-2 rounded-lg border border-zinc-800 bg-[#12161f] hover:bg-zinc-800 text-xs font-semibold text-zinc-200 cursor-pointer"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 text-zinc-400 ${loading ? "animate-spin" : ""}`}
              />
              <span>Refresh</span>
            </button>
          </div>
        </div>

        {/* SLA Auto-Escalation Sweep Result Banner */}
        {sweepBanner && (
          <div className="bg-amber-950/35 border border-amber-800/50 rounded-xl p-3.5 flex items-center justify-between gap-3 text-xs text-amber-200">
            <div className="flex items-center space-x-2.5">
              <Zap className="w-4 h-4 text-amber-300 shrink-0" />
              <span>
                <strong>SLA Watchdog Sweep Completed:</strong> Scanned{" "}
                <strong>{sweepBanner.scanned_count}</strong> active complaint(s), auto-escalated &amp; refiled{" "}
                <strong>{sweepBanner.escalated_count}</strong> stalled case(s) to Rajasthan Sampark 181
                {sweepBanner.accountability_notices_issued > 0 &&
                  ` (issued ${sweepBanner.accountability_notices_issued} Tier-2 Escalation Directive notice(s))`}
                .
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSweepBanner(null)}
              className="text-[11px] font-semibold text-amber-300 hover:underline cursor-pointer shrink-0"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Open Show-Cause / Accountability Notice Banner for Officials */}
        {!isMainAuthority && openNotices.length > 0 && (
          <div className="bg-rose-950/30 border border-rose-800/60 rounded-xl p-4 space-y-3">
            <div className="flex items-start space-x-2.5">
              <ShieldAlert className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              <div className="flex-1">
                <h3 className="text-xs font-semibold text-rose-200 uppercase tracking-wide">
                  Supervisory Accountability Notice ({openNotices.length} Open)
                </h3>
                <p className="text-xs text-rose-200/80 mt-0.5">
                  The Main Authority has flagged delayed action or unaddressed
                  repeated complaints under your jurisdiction. Please act on
                  stalled issues and submit your explanation below.
                </p>
              </div>
            </div>

            {openNotices.map((n) => (
              <div
                key={n.id}
                className="bg-[#12161f] border border-rose-900/60 rounded-lg p-3 text-xs space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold uppercase text-[10px] px-2 py-0.5 rounded bg-rose-950/70 text-rose-200 border border-rose-800/60">
                    {n.notice_type.replace("_", " ")}
                  </span>
                  <span className="text-[11px] text-zinc-400">
                    Repeated complaints snapshot:{" "}
                    <strong className="text-zinc-200">{n.repeated_complaint_count_snapshot}</strong>
                  </span>
                </div>
                <p className="text-zinc-200">{n.reason}</p>
                {respondingNoticeId === n.id ? (
                  <div className="space-y-2 pt-1">
                    <textarea
                      rows={2}
                      value={noticeResponseText}
                      onChange={(e) => setNoticeResponseText(e.target.value)}
                      placeholder="Explain action taken or scheduled resolution..."
                      className="w-full text-xs p-2 bg-[#181e29] border border-zinc-700 text-zinc-100 placeholder:text-zinc-500 rounded"
                    />
                    <div className="flex space-x-2">
                      <button
                        type="button"
                        disabled={
                          submittingNoticeResp ||
                          noticeResponseText.trim().length < 5
                        }
                        onClick={() => handleSubmitNoticeResponse(n.id)}
                        className="px-3 py-1 rounded bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-[11px] font-semibold cursor-pointer disabled:opacity-50"
                      >
                        Submit Official Response
                      </button>
                      <button
                        type="button"
                        onClick={() => setRespondingNoticeId(null)}
                        className="px-3 py-1 text-[11px] text-zinc-400 hover:text-zinc-100 cursor-pointer"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setRespondingNoticeId(n.id);
                      setNoticeResponseText("");
                    }}
                    className="text-[11px] font-semibold text-rose-300 hover:text-rose-200 underline cursor-pointer"
                  >
                    Respond to Supervisory Notice →
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {error && (
          <div className="p-3 bg-rose-950/50 border border-rose-800/60 text-rose-200 text-xs rounded-lg">
            {error}
          </div>
        )}

        {/* KPI Overview Strip */}
        {metrics && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="bg-[#12161f] border border-zinc-800 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-zinc-400 block">
                Open Queue
              </span>
              <span className="text-xl font-bold text-zinc-100">
                {metrics.open_count}
              </span>
            </div>
            <div className="bg-[#12161f] border border-rose-900/50 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-rose-300/85 block">
                Critical Priority
              </span>
              <span className="text-xl font-bold text-rose-200">
                {metrics.critical_count}
              </span>
            </div>
            <div className="bg-[#12161f] border border-rose-900/50 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-rose-300/85 block">
                SLA Breached
              </span>
              <span className="text-xl font-bold text-rose-200">
                {metrics.breached_count}
              </span>
            </div>
            <div className="bg-[#12161f] border border-amber-900/50 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-amber-300/85 block">
                Ignored Repeats
              </span>
              <span className="text-xl font-bold text-amber-200">
                {metrics.repeated_unactioned_count}
              </span>
            </div>
            <div className="bg-[#12161f] border border-amber-900/50 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-amber-300/85 block">
                Untouched (24h+)
              </span>
              <span className="text-xl font-bold text-amber-200">
                {metrics.unacknowledged_count}
              </span>
            </div>
            <div className="bg-[#12161f] border border-emerald-900/50 rounded-lg p-3.5">
              <span className="text-[10px] font-semibold uppercase text-emerald-300/85 block">
                Resolved / Closed
              </span>
              <span className="text-xl font-bold text-emerald-200">
                {metrics.resolved_count}
              </span>
            </div>
          </div>
        )}

        {activeTab === "priority" ? (
          <>
            {/* Respective Area Priority Matrix */}
            <AreaPriorityPanel
              data={areaOverview}
              loading={loading}
              groupBy={groupBy}
              onGroupByChange={(mode) => {
                setGroupBy(mode);
                setSelectedAreaKey(null);
              }}
              selectedAreaKey={selectedAreaKey}
              onSelectArea={setSelectedAreaKey}
            />

            {/* Priority-Ordered Queue Filter Bar */}
            <section className="bg-[#12161f] border border-zinc-800 rounded-xl overflow-hidden">
              <div className="p-4 border-b border-zinc-800 bg-[#161b25] space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    <Filter className="w-4 h-4 text-zinc-400" />
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                      Priority-Ordered Issue Queue ({totalComplaints})
                    </h3>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-[11px]">
                    <button
                      type="button"
                      onClick={() => setOnlyOverdue((v) => !v)}
                      className={`px-2.5 py-1 rounded-full border font-semibold cursor-pointer ${
                        onlyOverdue
                          ? "bg-rose-900/80 text-rose-100 border-rose-700"
                          : "bg-[#12161f] text-zinc-300 border-zinc-700 hover:border-zinc-600"
                      }`}
                    >
                      SLA Breached
                    </button>
                    <button
                      type="button"
                      onClick={() => setOnlyRepeated((v) => !v)}
                      className={`px-2.5 py-1 rounded-full border font-semibold cursor-pointer ${
                        onlyRepeated
                          ? "bg-amber-900/80 text-amber-100 border-amber-700"
                          : "bg-[#12161f] text-zinc-300 border-zinc-700 hover:border-zinc-600"
                      }`}
                    >
                      Repeated / 181 Escalated
                    </button>
                    <button
                      type="button"
                      onClick={() => setOnlyUnacknowledged((v) => !v)}
                      className={`px-2.5 py-1 rounded-full border font-semibold cursor-pointer ${
                        onlyUnacknowledged
                          ? "bg-zinc-200 text-zinc-950 border-zinc-200"
                          : "bg-[#12161f] text-zinc-300 border-zinc-700 hover:border-zinc-600"
                      }`}
                    >
                      Unacknowledged
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-zinc-500 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search RJ26 ID, ward, address..."
                      className="w-full pl-8 pr-3 py-1.5 text-xs border border-zinc-700 rounded-md bg-[#181e29] text-zinc-100 placeholder:text-zinc-500 focus:outline-hidden focus:ring-1 focus:ring-zinc-500"
                    />
                  </div>

                  <select
                    value={authorityFilter}
                    onChange={(e) => setAuthorityFilter(e.target.value)}
                    className="text-xs px-2.5 py-1.5 border border-zinc-700 rounded-md bg-[#181e29] text-zinc-100"
                  >
                    <option value="">All Authority Wings</option>
                    {authorities.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>

                  <select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                    className="text-xs px-2.5 py-1.5 border border-zinc-700 rounded-md bg-[#181e29] text-zinc-100"
                  >
                    <option value="">All Categories</option>
                    <option value="sanitation_garbage">
                      Garbage &amp; Sanitation (1d SLA)
                    </option>
                    <option value="drainage_waterlogging">
                      Drainage &amp; Waterlogging (2d SLA)
                    </option>
                    <option value="street_lighting">
                      Street Lighting (3d SLA)
                    </option>
                    <option value="road_defects">
                      Roads &amp; Potholes (7d SLA)
                    </option>
                  </select>

                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="text-xs px-2.5 py-1.5 border border-zinc-700 rounded-md bg-[#181e29] text-zinc-100"
                  >
                    <option value="active">Active Queue Only</option>
                    <option value="all">All Visible Statuses</option>
                    <option value="submitted">Submitted (Untouched)</option>
                    <option value="acknowledged">Acknowledged</option>
                    <option value="in_progress">In Progress</option>
                    <option value="resolved">Resolved</option>
                    <option value="closed">Closed</option>
                    <option value="rejected">Rejected</option>
                  </select>
                </div>
              </div>

              {/* Queue Table */}
              {loading && complaints.length === 0 ? (
                <div className="py-12 flex items-center justify-center space-x-2 text-xs text-zinc-400">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Loading prioritized grievance queue...</span>
                </div>
              ) : complaints.length === 0 ? (
                <div className="py-12 text-center text-xs text-zinc-400">
                  <CheckCircle2 className="w-7 h-7 mx-auto mb-2 text-emerald-400/70" />
                  <p>No grievances match the selected area and filters.</p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-zinc-800 bg-[#141923] text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                        <th className="py-2.5 px-4">Priority</th>
                        <th className="py-2.5 px-4">Grievance &amp; Issue</th>
                        <th className="py-2.5 px-4">Respective Area</th>
                        <th className="py-2.5 px-4">Accountable Official</th>
                        <th className="py-2.5 px-4">SLA &amp; Repeats</th>
                        <th className="py-2.5 px-4">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-800/70 text-xs">
                      {complaints.map((item) => (
                        <tr
                          key={item.id}
                          onClick={() => setSelectedComplaintId(item.id)}
                          className="hover:bg-[#181e29] transition-colors cursor-pointer"
                        >
                          <td className="py-3 px-4 align-top whitespace-nowrap">
                            <PriorityBadge
                              band={item.priority_band}
                              score={item.priority_score}
                            />
                            {item.is_manual_override && (
                              <span className="block text-[10px] text-amber-300/85 font-semibold mt-1">
                                Manual Override
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-4 align-top">
                            <div className="flex items-center space-x-2">
                              <span className="font-mono font-semibold text-zinc-100">
                                {item.external_grievance_id || "PENDING"}
                              </span>
                              {item.evidence_verified && (
                                <span
                                  title="OpenCV Photo Verified"
                                  className="text-emerald-300 inline-flex items-center text-[10px] font-semibold bg-emerald-950/60 px-1.5 py-0.5 rounded border border-emerald-800/60"
                                >
                                  <Camera className="w-3 h-3 mr-0.5" />
                                  Verified
                                </span>
                              )}
                              {(item.upvote_count ?? 0) > 0 && (
                                <span
                                  title="Community Upvotes"
                                  className="text-amber-300 inline-flex items-center text-[10px] font-semibold bg-amber-950/60 px-1.5 py-0.5 rounded border border-amber-800/60"
                                >
                                  <ThumbsUp className="w-3 h-3 mr-0.5" />
                                  {item.upvote_count}
                                </span>
                              )}
                            </div>
                            <p className="font-semibold text-zinc-200 mt-0.5">
                              {formatCategoryLabel(item.category)}
                            </p>
                            <p className="text-[11px] text-zinc-400 line-clamp-1 max-w-xs">
                              {item.location_address || "Address specified"}
                            </p>
                          </td>
                          <td className="py-3 px-4 align-top whitespace-nowrap">
                            <p className="font-semibold text-zinc-100">
                              {item.area_name}
                            </p>
                            <p className="text-[11px] text-zinc-400">
                              {item.zone_name}
                            </p>
                          </td>
                          <td className="py-3 px-4 align-top">
                            <p className="font-semibold text-zinc-100">
                              {item.assigned_official_name || "Unassigned"}
                            </p>
                            <p className="text-[11px] text-zinc-400 line-clamp-1 max-w-[210px]">
                              {item.authority_name || item.assigned_officer_tier}
                            </p>
                          </td>
                          <td className="py-3 px-4 align-top whitespace-nowrap">
                            {item.is_overdue ? (
                              <span className="inline-flex items-center text-rose-300 font-semibold text-[11px]">
                                <AlertTriangle className="w-3.5 h-3.5 mr-1" />
                                {item.days_overdue}d overdue
                              </span>
                            ) : (
                              <span className="inline-flex items-center text-zinc-300 text-[11px]">
                                <Clock className="w-3.5 h-3.5 mr-1 text-zinc-400" />
                                {item.days_remaining}d left
                              </span>
                            )}
                            <div className="flex items-center space-x-2 mt-1 text-[10px]">
                              {item.reminder_count > 0 && (
                                <span className="px-1.5 py-0.5 rounded bg-amber-950/60 text-amber-200 border border-amber-800/60 font-semibold inline-flex items-center">
                                  <BellRing className="w-2.5 h-2.5 mr-0.5" />
                                  {item.reminder_count}× 181
                                </span>
                              )}
                              {item.auto_escalated && (
                                <span
                                  title={
                                    item.refiled_grievance_id
                                      ? `Auto-Refiled Docket: ${item.refiled_grievance_id}`
                                      : "Auto-Escalated by SLA Watchdog"
                                  }
                                  className="px-1.5 py-0.5 rounded bg-rose-950/70 text-rose-200 border border-rose-800/60 font-semibold inline-flex items-center"
                                >
                                  <Zap className="w-2.5 h-2.5 mr-0.5" />
                                  Auto-Refiled ×{item.auto_refiled_count || 1}
                                </span>
                              )}
                              {item.repeat_area_count >= 2 && (
                                <span className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 font-semibold">
                                  {item.repeat_area_count}× in area
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="py-3 px-4 align-top whitespace-nowrap">
                            <ComplaintStatusBadge status={item.status} />
                            {item.is_unacknowledged_alert && (
                              <span className="block text-[10px] text-rose-300 font-semibold mt-1">
                                Untouched {Math.floor(item.hours_since_submission)}h
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        ) : (
          <OfficialWatchlistTab
            authorities={authorities}
            onInspectOfficial={(officialId) =>
              setSelectedOfficialId(officialId)
            }
            refreshSignal={watchlistRefreshSignal}
          />
        )}
      </div>

      {/* Inspection & Resolution Slide-Over Drawer */}
      <AdminComplaintDrawer
        complaintId={selectedComplaintId}
        currentUser={user}
        officials={officials}
        authorities={authorities}
        onClose={() => setSelectedComplaintId(null)}
        onUpdated={() => {
          loadPriorityAndQueue();
          loadMetadata();
          setWatchlistRefreshSignal((s) => s + 1);
        }}
      />

      {/* Official Scorecard & Show-Cause Notice Modal */}
      <OfficialScorecardModal
        officialId={selectedOfficialId}
        onClose={() => setSelectedOfficialId(null)}
        onOpenComplaint={(cid) => {
          setSelectedOfficialId(null);
          setSelectedComplaintId(cid);
        }}
        onUpdated={() => {
          loadMetadata();
          setWatchlistRefreshSignal((s) => s + 1);
        }}
      />

      {/* Official Provisioning Modal */}
      {isMainAuthority && (
        <OfficialsManagementModal
          isOpen={isOfficialsModalOpen}
          onClose={() => setIsOfficialsModalOpen(false)}
          authorities={authorities}
          officials={officials}
          onRefresh={() => {
            loadMetadata();
            setWatchlistRefreshSignal((s) => s + 1);
          }}
        />
      )}
    </div>
  );
};
