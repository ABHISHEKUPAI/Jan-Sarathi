import React, { useState } from "react";
import {
  FileText,
  MapPin,
  Building2,
  Clock,
  ExternalLink,
  Loader2,
  Send,
} from "lucide-react";
import type { ComplaintDraftSummary } from "../types/api";

interface ComplaintDraftCardProps {
  draft: ComplaintDraftSummary;
  onApproveAndSubmit: (complaintId: string) => Promise<void>;
  onOpenTracking: (complaintId: string) => void;
}

export const ComplaintDraftCard: React.FC<ComplaintDraftCardProps> = ({
  draft,
  onApproveAndSubmit,
  onOpenTracking,
}) => {
  const [submitting, setSubmitting] = useState(false);

  const handleAction = async () => {
    if (draft.status === "submitted") {
      onOpenTracking(draft.id);
      return;
    }
    setSubmitting(true);
    try {
      await onApproveAndSubmit(draft.id);
    } finally {
      setSubmitting(false);
    }
  };

  const getStatusBadge = () => {
    switch (draft.status) {
      case "submitted":
        return (
          <span className="text-xs font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 border border-emerald-300">
            TRANSMITTED TO PORTAL
          </span>
        );
      case "approved":
        return (
          <span className="text-xs font-semibold px-2 py-0.5 rounded bg-blue-100 text-blue-800 border border-blue-300">
            CITIZEN APPROVED
          </span>
        );
      default:
        return (
          <span className="text-xs font-semibold px-2 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300">
            DRAFT FOR CITIZEN REVIEW
          </span>
        );
    }
  };

  return (
    <div className="bg-white border-2 border-slate-300 rounded-lg shadow-sm overflow-hidden my-3">
      {/* Card Header */}
      <div className="bg-slate-900 text-white px-4 py-2.5 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <FileText className="w-4 h-4 text-emerald-400" />
          <span className="text-xs font-bold tracking-wide uppercase">
            Official Grievance Draft • Jaipur Municipal Corporation
          </span>
        </div>
        <div>{getStatusBadge()}</div>
      </div>

      {/* Grid of Verified Fields */}
      <div className="p-4 bg-slate-50/70 border-b border-slate-200 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div>
          <span className="text-[11px] font-semibold text-slate-500 uppercase block">
            Category
          </span>
          <span className="font-semibold text-slate-900 capitalize">
            {draft.category?.replace("_", " ") || "Municipal Grievance"}
          </span>
        </div>

        <div>
          <span className="text-[11px] font-semibold text-slate-500 uppercase flex items-center">
            <MapPin className="w-3 h-3 mr-1 text-slate-400" /> Location & Ward
          </span>
          <span className="font-semibold text-slate-900">
            {draft.location_address || "Not specified"},{" "}
            <span className="text-blue-900 font-bold">{draft.location_ward || "Ward Pending"}</span>
          </span>
        </div>

        <div>
          <span className="text-[11px] font-semibold text-slate-500 uppercase flex items-center">
            <Building2 className="w-3 h-3 mr-1 text-slate-400" /> Responsible Authority
          </span>
          <span className="font-semibold text-slate-900">
            {draft.authority_name || "Jaipur Municipal Corporation"}
          </span>
        </div>

        <div>
          <span className="text-[11px] font-semibold text-slate-500 uppercase flex items-center">
            <Clock className="w-3 h-3 mr-1 text-slate-400" /> Official Resolution SLA
          </span>
          <span className="font-semibold text-emerald-800 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200 inline-block">
            {draft.expected_resolution_days
              ? `${draft.expected_resolution_days} Working Days (${draft.expected_resolution_days * 24} Hours)`
              : "As per Citizen Charter"}
          </span>
        </div>
      </div>

      {/* Action Footer */}
      <div className="p-3.5 bg-white flex items-center justify-between">
        <p className="text-[11px] text-slate-500 max-w-sm">
          {draft.status === "submitted"
            ? "Grievance has been transmitted to the municipal portal. Live tracking active."
            : "Review the details above. Click Approve to lock the complaint and transmit to the gateway."}
        </p>

        {draft.status === "submitted" ? (
          <button
            onClick={() => onOpenTracking(draft.id)}
            className="flex items-center space-x-1.5 bg-blue-900 hover:bg-blue-800 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-xs transition-colors cursor-pointer"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>View Live Tracking & SLA</span>
          </button>
        ) : (
          <button
            onClick={handleAction}
            disabled={submitting || !draft.is_complete}
            className="flex items-center space-x-1.5 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-xs transition-colors cursor-pointer"
          >
            {submitting ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>Transmitting...</span>
              </>
            ) : (
              <>
                <Send className="w-3.5 h-3.5 text-emerald-400" />
                <span>Approve & Submit Grievance</span>
              </>
            )}
          </button>
        )}
      </div>
    </div>
  );
};
