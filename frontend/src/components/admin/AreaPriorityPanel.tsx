import React from "react";
import { MapPin, AlertTriangle, BellRing, Clock } from "lucide-react";
import type { AreaPriorityOverviewResponse } from "../../types/api";
import { formatCategoryLabel } from "./adminBadges";

interface AreaPriorityPanelProps {
  data: AreaPriorityOverviewResponse | null;
  loading: boolean;
  groupBy: "ward" | "zone";
  onGroupByChange: (mode: "ward" | "zone") => void;
  selectedAreaKey: string | null;
  onSelectArea: (areaKey: string | null) => void;
}

export const AreaPriorityPanel: React.FC<AreaPriorityPanelProps> = ({
  data,
  loading,
  groupBy,
  onGroupByChange,
  selectedAreaKey,
  onSelectArea,
}) => {
  const areas = data?.areas || [];

  return (
    <section className="bg-[#12161f] border border-zinc-800 rounded-xl overflow-hidden">
      <div className="px-4 py-3 border-b border-zinc-800 bg-[#161b25] flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center space-x-2">
          <MapPin className="w-4 h-4 text-zinc-400" />
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              Respective Area Priority Order
            </h3>
            <p className="text-[11px] text-zinc-400">
              Areas ranked by peak issue severity, ignored repeats, and SLA breaches. Click an area to filter queue.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {selectedAreaKey && (
            <button
              type="button"
              onClick={() => onSelectArea(null)}
              className="text-[11px] font-medium px-2.5 py-1 rounded border border-zinc-700 bg-[#181e29] hover:bg-zinc-800 text-zinc-200 cursor-pointer"
            >
              Show All Areas
            </button>
          )}
          <div className="inline-flex rounded-md border border-zinc-800 bg-[#0e121a] p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => onGroupByChange("ward")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                groupBy === "ward"
                  ? "bg-zinc-800 text-zinc-100"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              By Ward
            </button>
            <button
              type="button"
              onClick={() => onGroupByChange("zone")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                groupBy === "zone"
                  ? "bg-zinc-800 text-zinc-100"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              By Zone
            </button>
          </div>
        </div>
      </div>

      <div className="p-4">
        {loading && !data ? (
          <p className="text-xs text-zinc-400 py-4 text-center">
            Calculating area priority rankings...
          </p>
        ) : areas.length === 0 ? (
          <p className="text-xs text-zinc-400 py-4 text-center">
            No active grievances pending across your assigned areas.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {areas.map((area, idx) => {
              const isSelected = selectedAreaKey === area.area_key;
              return (
                <button
                  key={area.area_key}
                  type="button"
                  onClick={() =>
                    onSelectArea(isSelected ? null : area.area_key)
                  }
                  className={`text-left p-3.5 rounded-lg border transition-all cursor-pointer ${
                    isSelected
                      ? "border-emerald-700/70 bg-[#1b2230] text-zinc-100"
                      : "border-zinc-800 bg-[#161b24] hover:border-zinc-700 hover:bg-[#191f2a]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center space-x-1.5">
                        <span
                          className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            isSelected
                              ? "bg-emerald-950/80 text-emerald-200 border border-emerald-800/60"
                              : "bg-zinc-800 text-zinc-300"
                          }`}
                        >
                          #{idx + 1}
                        </span>
                        <h4 className="text-xs font-semibold text-zinc-100 truncate">
                          {area.area_name}
                        </h4>
                      </div>
                      {groupBy === "ward" && (
                        <p className="text-[11px] mt-0.5 text-zinc-400">
                          {area.zone_name}
                        </p>
                      )}
                    </div>

                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded border shrink-0 ${
                        area.max_priority_score >= 70
                          ? "bg-rose-950/70 text-rose-200 border-rose-800/60"
                          : area.max_priority_score >= 45
                          ? "bg-amber-950/70 text-amber-200 border-amber-800/60"
                          : "bg-zinc-800 text-zinc-300 border-zinc-700"
                      }`}
                    >
                      Peak {area.max_priority_score}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 mt-3 text-[11px]">
                    <div className="px-2 py-1 rounded bg-[#11151e] border border-zinc-800/80">
                      <span className="block text-zinc-400 text-[10px]">Open</span>
                      <span className="font-semibold text-zinc-100">{area.open_count}</span>
                    </div>
                    <div
                      className={`px-2 py-1 rounded border ${
                        area.breached_count > 0
                          ? "bg-rose-950/40 text-rose-200 border-rose-900/50"
                          : "bg-[#11151e] text-zinc-300 border-zinc-800/80"
                      }`}
                    >
                      <span className="block opacity-80 text-[10px] flex items-center">
                        <AlertTriangle className="w-2.5 h-2.5 mr-0.5" />
                        SLA Breach
                      </span>
                      <span className="font-semibold">{area.breached_count}</span>
                    </div>
                    <div
                      className={`px-2 py-1 rounded border ${
                        area.repeated_unactioned_count > 0
                          ? "bg-amber-950/40 text-amber-200 border-amber-900/50"
                          : "bg-[#11151e] text-zinc-300 border-zinc-800/80"
                      }`}
                    >
                      <span className="block opacity-80 text-[10px] flex items-center">
                        <BellRing className="w-2.5 h-2.5 mr-0.5" />
                        Ignored Rep
                      </span>
                      <span className="font-semibold">
                        {area.repeated_unactioned_count}
                      </span>
                    </div>
                  </div>

                  <div className="mt-2.5 pt-2 border-t border-zinc-800/80 flex items-center justify-between text-[10px] text-zinc-400">
                    <span className="truncate">
                      Top: {formatCategoryLabel(area.top_category)}
                    </span>
                    <span className="inline-flex items-center shrink-0 ml-2">
                      <Clock className="w-3 h-3 mr-0.5" />
                      {area.unacknowledged_count} untouched
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
};
