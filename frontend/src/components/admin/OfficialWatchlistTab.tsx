import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Clock,
  FileWarning,
  Loader2,
  ShieldAlert,
  UserX,
} from "lucide-react";
import { api } from "../../api";
import type {
  AccountabilityWatchlistResponse,
  AuthorityInfo,
} from "../../types/api";
import { RiskStatusBadge } from "./adminBadges";

interface OfficialWatchlistTabProps {
  authorities: AuthorityInfo[];
  onInspectOfficial: (officialId: string) => void;
  refreshSignal: number;
}

export const OfficialWatchlistTab: React.FC<OfficialWatchlistTabProps> = ({
  authorities,
  onInspectOfficial,
  refreshSignal,
}) => {
  const [data, setData] = useState<AccountabilityWatchlistResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [riskFilter, setRiskFilter] = useState<string>("all");
  const [authorityFilter, setAuthorityFilter] = useState<string>("");

  const loadWatchlist = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.admin.getAccountabilityWatchlist({
        risk_status:
          riskFilter !== "all" && riskFilter !== "flagged"
            ? riskFilter
            : undefined,
        only_flagged: riskFilter === "flagged" || undefined,
        authority_id: authorityFilter || undefined,
      });
      setData(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load official accountability watchlist"
      );
    } finally {
      setLoading(false);
    }
  }, [riskFilter, authorityFilter]);

  useEffect(() => {
    loadWatchlist();
  }, [loadWatchlist, refreshSignal]);

  const summary = data?.summary;
  const officials = data?.officials || [];

  return (
    <div className="space-y-4">
      {/* Watchlist KPI Strip */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white border border-slate-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold uppercase text-slate-400 block">
              Tracked Officials
            </span>
            <span className="text-xl font-extrabold text-slate-900">
              {summary.total_officials}
            </span>
          </div>
          <div className="bg-rose-50/70 border border-rose-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-bold uppercase text-rose-700 block">
              Non-Responsive
            </span>
            <span className="text-xl font-extrabold text-rose-700">
              {summary.non_responsive_count}
            </span>
          </div>
          <div className="bg-amber-50/70 border border-amber-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-bold uppercase text-amber-800 block">
              At Risk
            </span>
            <span className="text-xl font-extrabold text-amber-800">
              {summary.at_risk_count}
            </span>
          </div>
          <div className="bg-emerald-50/70 border border-emerald-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-bold uppercase text-emerald-700 block">
              On Track
            </span>
            <span className="text-xl font-extrabold text-emerald-700">
              {summary.on_track_count}
            </span>
          </div>
          <div className="bg-white border border-rose-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-bold uppercase text-rose-700 block">
              Ignored Repeats
            </span>
            <span className="text-xl font-extrabold text-rose-700">
              {summary.total_ignored_repeated_complaints}
            </span>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3.5 shadow-2xs">
            <span className="text-[10px] font-semibold uppercase text-slate-500 block">
              Open Notices
            </span>
            <span className="text-xl font-extrabold text-slate-900">
              {summary.open_notices_count}
            </span>
          </div>
        </div>
      )}

      {error && (
        <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-lg">
          {error}
        </div>
      )}

      {/* Filter Header */}
      <section className="bg-white border border-slate-200 rounded-xl shadow-2xs overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-100 bg-slate-50/80 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center space-x-2">
            <UserX className="w-4 h-4 text-rose-600" />
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                Official Accountability &amp; Inaction Watchlist
              </h3>
              <p className="text-[11px] text-slate-500">
                Ranked worst-first by unactioned repeated complaints, untouched 24h+ queues, and SLA breaches.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 border border-slate-300 rounded-md bg-white"
            >
              <option value="all">All Officials</option>
              <option value="flagged">Flagged Only (Non-Responsive / At Risk)</option>
              <option value="NON_RESPONSIVE">Non-Responsive Only</option>
              <option value="AT_RISK">At Risk Only</option>
              <option value="ON_TRACK">On Track Only</option>
            </select>

            <select
              value={authorityFilter}
              onChange={(e) => setAuthorityFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 border border-slate-300 rounded-md bg-white"
            >
              <option value="">All Authority Wings</option>
              {authorities.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="p-4">
          {loading && !data ? (
            <div className="py-12 flex items-center justify-center space-x-2 text-xs text-slate-500">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Auditing official responsiveness...</span>
            </div>
          ) : officials.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-500">
              <CheckCircle2 className="w-7 h-7 mx-auto mb-2 text-emerald-500 opacity-75" />
              <p>No officials match the selected accountability filter.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {officials.map((off) => (
                <div
                  key={off.official_id}
                  className={`p-4 rounded-xl border transition-colors ${
                    off.risk_status === "NON_RESPONSIVE"
                      ? "border-rose-300 bg-rose-50/30"
                      : off.risk_status === "AT_RISK"
                      ? "border-amber-200 bg-amber-50/20"
                      : "border-slate-200 bg-white"
                  }`}
                >
                  <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="text-sm font-bold text-slate-900">
                          {off.full_name}
                        </h4>
                        <RiskStatusBadge status={off.risk_status} />
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-800 border border-slate-200 font-semibold">
                          Inaction Score: {off.inaction_risk_score}
                        </span>
                        {!off.is_active && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                            INACTIVE
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-600 mt-0.5">
                        {off.designation || "Department Official"} •{" "}
                        <span className="font-medium">
                          {off.authority_name || "All Wings"}
                        </span>{" "}
                        •{" "}
                        <span className="font-semibold text-slate-800">
                          {off.jurisdiction_name || "Jaipur"}
                        </span>
                      </p>
                      <p className="text-[11px] text-slate-400">{off.email}</p>
                    </div>

                    <button
                      type="button"
                      onClick={() => onInspectOfficial(off.official_id)}
                      className="inline-flex items-center justify-center space-x-1.5 px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold cursor-pointer shrink-0 shadow-2xs"
                    >
                      <FileWarning className="w-3.5 h-3.5 text-amber-400" />
                      <span>Scorecard &amp; Show-Cause</span>
                    </button>
                  </div>

                  {/* Accountability Metrics Grid */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 mt-3 text-xs">
                    <div
                      className={`p-2 rounded-lg border ${
                        off.ignored_repeated_complaints_count > 0
                          ? "bg-rose-50 border-rose-200 text-rose-900"
                          : "bg-slate-50 border-slate-100"
                      }`}
                    >
                      <span className="text-[10px] font-semibold flex items-center opacity-80">
                        <BellRing className="w-3 h-3 mr-1" /> Ignored Repeats
                      </span>
                      <span className="text-sm font-extrabold">
                        {off.ignored_repeated_complaints_count}
                      </span>
                    </div>

                    <div
                      className={`p-2 rounded-lg border ${
                        off.unacknowledged_overdue_count > 0
                          ? "bg-amber-50 border-amber-200 text-amber-900"
                          : "bg-slate-50 border-slate-100"
                      }`}
                    >
                      <span className="text-[10px] font-semibold flex items-center opacity-80">
                        <Clock className="w-3 h-3 mr-1" /> Untouched 24h+
                      </span>
                      <span className="text-sm font-extrabold">
                        {off.unacknowledged_overdue_count}
                      </span>
                    </div>

                    <div
                      className={`p-2 rounded-lg border ${
                        off.sla_breached_count > 0
                          ? "bg-rose-50 border-rose-200 text-rose-900"
                          : "bg-slate-50 border-slate-100"
                      }`}
                    >
                      <span className="text-[10px] font-semibold flex items-center opacity-80">
                        <AlertTriangle className="w-3 h-3 mr-1" /> SLA Breached
                      </span>
                      <span className="text-sm font-extrabold">
                        {off.sla_breached_count}
                      </span>
                    </div>

                    <div className="p-2 rounded-lg border bg-slate-50 border-slate-100">
                      <span className="text-[10px] font-semibold opacity-75 block">
                        Open / Resolved
                      </span>
                      <span className="text-sm font-bold text-slate-900">
                        {off.open_assigned} / {off.resolved_count}
                      </span>
                    </div>

                    <div className="p-2 rounded-lg border bg-slate-50 border-slate-100">
                      <span className="text-[10px] font-semibold opacity-75 block">
                        181 Reminders
                      </span>
                      <span className="text-sm font-bold text-slate-900">
                        {off.total_reminders_received}
                      </span>
                    </div>

                    <div className="p-2 rounded-lg border bg-slate-50 border-slate-100">
                      <span className="text-[10px] font-semibold opacity-75 block">
                        Avg First Action
                      </span>
                      <span className="text-sm font-bold text-slate-900">
                        {off.avg_first_response_hours !== null &&
                        off.avg_first_response_hours !== undefined
                          ? `${off.avg_first_response_hours}h`
                          : "—"}
                      </span>
                    </div>

                    <div className="p-2 rounded-lg border bg-slate-50 border-slate-100">
                      <span className="text-[10px] font-semibold opacity-75 block">
                        Open Notices
                      </span>
                      <span className="text-sm font-bold text-slate-900">
                        {off.open_notices_count}
                      </span>
                    </div>
                  </div>

                  {/* Risk Reasons */}
                  {off.risk_reasons.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {off.risk_reasons.map((reason, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center px-2 py-0.5 rounded bg-white border border-rose-200 text-[11px] text-rose-800 font-medium"
                        >
                          <ShieldAlert className="w-3 h-3 mr-1 text-rose-600" />
                          {reason}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
};
