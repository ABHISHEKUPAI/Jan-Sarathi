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
    <section className="bg-white border border-slate-200 rounded-xl shadow-2xs overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-100 bg-slate-50/80 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center space-x-2">
          <MapPin className="w-4 h-4 text-slate-700" />
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">
              Respective Area Priority Order
            </h3>
            <p className="text-[11px] text-slate-500">
              Areas ranked by peak issue severity, ignored repeats, and SLA breaches. Click an area to filter queue.
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {selectedAreaKey && (
            <button
              type="button"
              onClick={() => onSelectArea(null)}
              className="text-[11px] font-semibold px-2.5 py-1 rounded border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 cursor-pointer"
            >
              Show All Areas
            </button>
          )}
          <div className="inline-flex rounded-md border border-slate-200 bg-slate-100 p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => onGroupByChange("ward")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                groupBy === "ward"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              By Ward
            </button>
            <button
              type="button"
              onClick={() => onGroupByChange("zone")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                groupBy === "zone"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-500 hover:text-slate-800"
              }`}
            >
              By Zone
            </button>
          </div>
        </div>
      </div>

      <div className="p-4">
        {loading && !data ? (
          <p className="text-xs text-slate-500 py-4 text-center">
            Calculating area priority rankings...
          </p>
        ) : areas.length === 0 ? (
          <p className="text-xs text-slate-500 py-4 text-center">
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
                      ? "border-slate-900 bg-slate-900 text-white shadow-sm"
                      : "border-slate-200 bg-white hover:border-slate-400 hover:bg-slate-50/70"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center space-x-1.5">
                        <span
                          className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            isSelected
                              ? "bg-white/20 text-white"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          #{idx + 1}
                        </span>
                        <h4 className="text-xs font-bold truncate">
                          {area.area_name}
                        </h4>
                      </div>
                      {groupBy === "ward" && (
                        <p
                          className={`text-[11px] mt-0.5 ${
                            isSelected ? "text-slate-300" : "text-slate-500"
                          }`}
                        >
                          {area.zone_name}
                        </p>
                      )}
                    </div>

                    <span
                      className={`text-[11px] font-bold px-2 py-0.5 rounded shrink-0 ${
                        area.max_priority_score >= 70
                          ? "bg-rose-600 text-white"
                          : area.max_priority_score >= 45
                          ? "bg-amber-500 text-white"
                          : "bg-slate-200 text-slate-800"
                      }`}
                    >
                      Peak {area.max_priority_score}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 mt-3 text-[11px]">
                    <div
                      className={`px-2 py-1 rounded ${
                        isSelected ? "bg-white/10" : "bg-slate-50"
                      }`}
                    >
                      <span className="block opacity-75 text-[10px]">Open</span>
                      <span className="font-bold">{area.open_count}</span>
                    </div>
                    <div
                      className={`px-2 py-1 rounded ${
                        isSelected
                          ? "bg-white/10"
                          : area.breached_count > 0
                          ? "bg-rose-50 text-rose-800"
                          : "bg-slate-50"
                      }`}
                    >
                      <span className="block opacity-75 text-[10px] flex items-center">
                        <AlertTriangle className="w-2.5 h-2.5 mr-0.5" />
                        SLA Breach
                      </span>
                      <span className="font-bold">{area.breached_count}</span>
                    </div>
                    <div
                      className={`px-2 py-1 rounded ${
                        isSelected
                          ? "bg-white/10"
                          : area.repeated_unactioned_count > 0
                          ? "bg-amber-50 text-amber-900"
                          : "bg-slate-50"
                      }`}
                    >
                      <span className="block opacity-75 text-[10px] flex items-center">
                        <BellRing className="w-2.5 h-2.5 mr-0.5" />
                        Ignored Rep
                      </span>
                      <span className="font-bold">
                        {area.repeated_unactioned_count}
                      </span>
                    </div>
                  </div>

                  <div
                    className={`mt-2.5 pt-2 border-t flex items-center justify-between text-[10px] ${
                      isSelected
                        ? "border-white/15 text-slate-300"
                        : "border-slate-100 text-slate-500"
                    }`}
                  >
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
