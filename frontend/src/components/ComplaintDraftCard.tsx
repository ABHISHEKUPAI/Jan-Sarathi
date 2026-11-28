import React, { useState } from "react";
import {
  FileText,
  MapPin,
  Building2,
  Clock,
  ExternalLink,
  Loader2,
  Send,
  CheckCircle2,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import type { ComplaintDraftSummary } from "../types/api";

interface ComplaintDraftCardProps {
  draft: ComplaintDraftSummary;
  onApproveAndSubmit: (caseId: string, payloadChecksum: string) => Promise<void>;
  onOpenTracking: (complaintId: string) => void;
}

export const ComplaintDraftCard: React.FC<ComplaintDraftCardProps> = ({
  draft,
  onApproveAndSubmit,
  onOpenTracking,
}) => {
  const [submitting, setSubmitting] = useState(false);
  const [showFullDraft, setShowFullDraft] = useState(false);

  const isSubmittedOrLater = [
    "submitted",
    "acknowledged",
    "in_progress",
    "resolved",
    "closed",
    "rejected",
  ].includes(draft.status);

  const handleAction = async () => {
    if (isSubmittedOrLater) {
      onOpenTracking(draft.id);
      return;
    }
    setSubmitting(true);
    try {
      await onApproveAndSubmit(draft.case_id, draft.payload_checksum_sha256 || "");
    } finally {
      setSubmitting(false);
    }
  };

  const getStatusBadge = () => {
    switch (draft.status) {
      case "resolved":
      case "closed":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 inline-flex items-center">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            {draft.status === "resolved" ? "Resolved" : "Closed"}
          </span>
        );
      case "acknowledged":
      case "in_progress":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-indigo-50 text-indigo-800 border border-indigo-200 inline-flex items-center">
            <Clock className="w-3 h-3 mr-1" />
            {draft.status === "acknowledged" ? "Acknowledged" : "In Progress"}
          </span>
        );
      case "submitted":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 inline-flex items-center">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Transmitted to Gateway
          </span>
        );
      case "approved":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-800 border border-slate-200">
            Citizen Approved
          </span>
        );
      default:
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
            Awaiting Citizen Review
          </span>
        );
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-xs overflow-hidden my-3">
      {/* Header */}
      <div className="px-4 py-3 bg-slate-900 text-white flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <FileText className="w-4 h-4 text-emerald-400" />
          <span className="text-xs font-semibold tracking-wide">
            Statutory Grievance Petition (धारा 4, राजस्थान लोक सेवा गारंटी 2011)
          </span>
        </div>
        <div>{getStatusBadge()}</div>
      </div>

      {/* Verified Grid */}
      <div className="p-4 bg-slate-50/60 border-b border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div>
          <span className="text-[11px] text-slate-500 font-medium block">Category</span>
          <span className="font-semibold text-slate-900 capitalize">
            {draft.category?.replace("_", " ") || "Municipal Grievance"}
          </span>
        </div>

        <div>
          <span className="text-[11px] text-slate-500 font-medium flex items-center">
            <MapPin className="w-3 h-3 mr-1 text-slate-400" /> Location & Ward
          </span>
          <span className="font-semibold text-slate-900">
            {draft.location_address || "Specified in petition"},{" "}
            <span className="text-slate-800 font-bold">{draft.location_ward || "Ward Resolved"}</span>
          </span>
        </div>

        <div>
          <span className="text-[11px] text-slate-500 font-medium flex items-center">
            <Building2 className="w-3 h-3 mr-1 text-slate-400" /> Competent Authority
          </span>
          <span className="font-semibold text-slate-900">
            {draft.authority_name || "Jaipur Municipal Corporation"}
          </span>
          {draft.assigned_officer_tier && (
            <span className="text-[10px] text-slate-500 block mt-0.5">
              Assigned: {draft.assigned_officer_tier}
            </span>
          )}
        </div>

        <div>
          <span className="text-[11px] text-slate-500 font-medium flex items-center">
            <Clock className="w-3 h-3 mr-1 text-slate-400" /> Statutory SLA Commitment
          </span>
          <span className="font-semibold text-emerald-800 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200 inline-block text-[11px]">
            {draft.expected_resolution_days
              ? `${draft.expected_resolution_days} Working Days (${draft.expected_resolution_days * 24} Hours)`
              : "As per Citizen Charter"}
          </span>
        </div>

        {/* Category-Specific Dynamic Fields */}
        {draft.structured_fields &&
          draft.structured_fields.map((field) => (
            <div key={field.key}>
              <span className="text-[11px] text-slate-500 font-medium block">
                {field.label}
              </span>
              <span className="font-semibold text-slate-900 text-xs">
                {field.value}
              </span>
            </div>
          ))}
      </div>

      {/* Formulated Formal Petition Text */}
      {draft.draft_description && (
        <div className="px-4 py-3 bg-white border-b border-slate-100 text-xs">
          <button
            type="button"
            onClick={() => setShowFullDraft((prev) => !prev)}
            className="flex items-center justify-between w-full text-slate-700 hover:text-slate-900 font-medium text-left cursor-pointer"
          >
            <span className="flex items-center text-[11px]">
              <ShieldCheck className="w-3.5 h-3.5 mr-1.5 text-emerald-600" />
              View Formulated Administrative Petition Text
            </span>
            {showFullDraft ? (
              <ChevronUp className="w-4 h-4 text-slate-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-slate-400" />
            )}
          </button>

          {showFullDraft && (
            <div className="mt-2.5 p-3 bg-slate-50 rounded-md border border-slate-200 font-sans text-slate-800 whitespace-pre-wrap leading-relaxed text-[11px]">
              {draft.draft_description}
            </div>
          )}
        </div>
      )}

      {/* SHA-256 Cryptographic Verification Banner */}
      {draft.payload_checksum_sha256 && (
        <div className="px-4 py-2 bg-slate-100/70 border-b border-slate-200 flex items-center justify-between text-[10px] text-slate-600 font-mono">
          <span>SHA-256 Consent Checksum:</span>
          <span className="font-semibold text-slate-900 bg-white px-2 py-0.5 rounded border border-slate-200">
            {draft.payload_checksum_sha256.slice(0, 16)}...{draft.payload_checksum_sha256.slice(-8)}
          </span>
        </div>
      )}

      {/* Action Footer */}
      <div className="p-3.5 bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <p className="text-[11px] text-slate-500 max-w-sm">
          {isSubmittedOrLater
            ? "Your grievance is officially registered. Use tracking to monitor live SLA status & auto-escalations."
            : "Please review the petition above. Click Approve to seal with SHA-256 consent and submit to portal."}
        </p>

        {isSubmittedOrLater ? (
          <button
            onClick={() => onOpenTracking(draft.id)}
            className="flex items-center justify-center space-x-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium px-4 py-2 rounded-md shadow-2xs transition-colors cursor-pointer shrink-0"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Track Progress</span>
          </button>
        ) : (
          <button
            onClick={handleAction}
            disabled={submitting}
            className="flex items-center justify-center space-x-1.5 bg-emerald-700 hover:bg-emerald-800 disabled:opacity-40 text-white text-xs font-semibold px-4 py-2 rounded-md shadow-xs transition-colors cursor-pointer shrink-0"
          >
            {submitting ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>Submitting to Portal...</span>
              </>
            ) : (
              <>
                <Send className="w-3.5 h-3.5" />
                <span>Approve & Submit Petition</span>
              </>
            )}
          </button>
        )}
      </div>
    </div>
  );
};
