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
  Trash2,
  Share2,
  Check,
} from "lucide-react";
import { api } from "../api";
import type { ComplaintDraftSummary } from "../types/api";

interface ComplaintDraftCardProps {
  draft: ComplaintDraftSummary;
  onApproveAndSubmit: (caseId: string, payloadChecksum: string) => Promise<void>;
  onOpenTracking: (complaintId: string) => void;
  onConfirmResolved?: (complaintId: string) => Promise<void>;
  onDeleteChat?: (caseId: string) => Promise<void>;
}

export const ComplaintDraftCard: React.FC<ComplaintDraftCardProps> = ({
  draft,
  onApproveAndSubmit,
  onOpenTracking,
  onConfirmResolved,
  onDeleteChat,
}) => {
  const [submitting, setSubmitting] = useState(false);
  const [confirmingResolved, setConfirmingResolved] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deletingChat, setDeletingChat] = useState(false);
  const [showFullDraft, setShowFullDraft] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [shareCopied, setShareCopied] = useState(false);

  const handleShareIssue = async () => {
    setSharing(true);
    try {
      const { share_token } = await api.complaints.share(draft.id);
      const shareUrl = `${window.location.origin}/?issue=${encodeURIComponent(share_token)}`;
      if (navigator.share) {
        try {
          await navigator.share({
            title: "CivicOS Grievance",
            text: "Support & upvote this civic issue so officials prioritize it:",
            url: shareUrl,
          });
          return;
        } catch {
          // Fallback to clipboard if native share is dismissed
        }
      }
      await navigator.clipboard.writeText(shareUrl);
      setShareCopied(true);
      setTimeout(() => setShareCopied(false), 2500);
    } finally {
      setSharing(false);
    }
  };

  const isResolvedOrClosed = ["resolved", "closed"].includes(draft.status);
  const isTerminal = isResolvedOrClosed || draft.status === "rejected";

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
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-950/70 text-emerald-300 border border-emerald-800/60 inline-flex items-center">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            {draft.status === "resolved" ? "Resolved" : "Closed"}
          </span>
        );
      case "acknowledged":
      case "in_progress":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-700 inline-flex items-center">
            <Clock className="w-3 h-3 mr-1" />
            {draft.status === "acknowledged" ? "Acknowledged" : "In Progress"}
          </span>
        );
      case "submitted":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-950/70 text-emerald-300 border border-emerald-800/60 inline-flex items-center">
            <CheckCircle2 className="w-3 h-3 mr-1" />
            Transmitted to Gateway
          </span>
        );
      case "approved":
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-zinc-800 text-zinc-200 border border-zinc-700">
            Citizen Approved
          </span>
        );
      default:
        return (
          <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-amber-950/60 text-amber-200 border border-amber-800/60">
            Awaiting Citizen Review
          </span>
        );
    }
  };

  return (
    <div className="bg-[#12161f] border border-zinc-800 rounded-xl overflow-hidden my-3">
      {/* Header */}
      <div className="px-4 py-3 bg-[#171d28] border-b border-zinc-800 text-zinc-100 flex items-center justify-between gap-2">
        <div className="flex items-center space-x-2">
          <FileText className="w-4 h-4 text-emerald-400/80 shrink-0" />
          <span className="text-xs font-semibold tracking-wide">
            Statutory Grievance Petition (धारा 4, राजस्थान लोक सेवा गारंटी 2011)
          </span>
        </div>
        <div className="shrink-0">{getStatusBadge()}</div>
      </div>

      {/* Verified Grid */}
      <div className="p-4 bg-[#141923] border-b border-zinc-800/80 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div>
          <span className="text-[11px] text-zinc-400 font-medium block">Category</span>
          <span className="font-semibold text-zinc-100 capitalize">
            {draft.category?.replace("_", " ") || "Municipal Grievance"}
          </span>
        </div>

        <div>
          <span className="text-[11px] text-zinc-400 font-medium flex items-center">
            <MapPin className="w-3 h-3 mr-1 text-zinc-500" /> Location & Ward
          </span>
          <span className="font-semibold text-zinc-100">
            {draft.location_address || "Specified in petition"},{" "}
            <span className="text-zinc-200 font-bold">{draft.location_ward || "Ward Resolved"}</span>
          </span>
        </div>

        <div>
          <span className="text-[11px] text-zinc-400 font-medium flex items-center">
            <Building2 className="w-3 h-3 mr-1 text-zinc-500" /> Competent Authority
          </span>
          <span className="font-semibold text-zinc-100">
            {draft.authority_name || "Jaipur Municipal Corporation"}
          </span>
          {draft.assigned_officer_tier && (
            <span className="text-[10px] text-zinc-400 block mt-0.5">
              Assigned: {draft.assigned_officer_tier}
            </span>
          )}
        </div>

        <div>
          <span className="text-[11px] text-zinc-400 font-medium flex items-center">
            <Clock className="w-3 h-3 mr-1 text-zinc-500" /> Statutory SLA Commitment
          </span>
          <span className="font-semibold text-emerald-300 bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-800/60 inline-block text-[11px] mt-0.5">
            {draft.expected_resolution_days
              ? `${draft.expected_resolution_days} Working Days (${draft.expected_resolution_days * 24} Hours)`
              : "As per Citizen Charter"}
          </span>
        </div>

        {/* Category-Specific Dynamic Fields */}
        {draft.structured_fields &&
          draft.structured_fields.map((field) => (
            <div key={field.key}>
              <span className="text-[11px] text-zinc-400 font-medium block">
                {field.label}
              </span>
              <span className="font-semibold text-zinc-100 text-xs">
                {field.value}
              </span>
            </div>
          ))}
      </div>

      {/* Formulated Formal Petition Text */}
      {draft.draft_description && (
        <div className="px-4 py-3 bg-[#12161f] border-b border-zinc-800/80 text-xs">
          <button
            type="button"
            onClick={() => setShowFullDraft((prev) => !prev)}
            className="flex items-center justify-between w-full text-zinc-300 hover:text-zinc-100 font-medium text-left cursor-pointer"
          >
            <span className="flex items-center text-[11px]">
              <ShieldCheck className="w-3.5 h-3.5 mr-1.5 text-emerald-400/80" />
              View Formulated Administrative Petition Text
            </span>
            {showFullDraft ? (
              <ChevronUp className="w-4 h-4 text-zinc-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-zinc-400" />
            )}
          </button>

          {showFullDraft && (
            <div className="mt-2.5 p-3 bg-[#0e121a] rounded-md border border-zinc-800 font-sans text-zinc-200 whitespace-pre-wrap leading-relaxed text-[11px]">
              {draft.draft_description}
            </div>
          )}
        </div>
      )}

      {/* SHA-256 Cryptographic Verification Banner */}
      {draft.payload_checksum_sha256 && (
        <div className="px-4 py-2 bg-[#161b24] border-b border-zinc-800 flex items-center justify-between text-[10px] text-zinc-400 font-mono">
          <span>SHA-256 Consent Checksum:</span>
          <span className="font-semibold text-zinc-200 bg-[#0e121a] px-2 py-0.5 rounded border border-zinc-800">
            {draft.payload_checksum_sha256.slice(0, 16)}...{draft.payload_checksum_sha256.slice(-8)}
          </span>
        </div>
      )}

      {/* Action Footer */}
      <div className="p-3.5 bg-[#12161f] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <p className="text-[11px] text-zinc-400 max-w-sm">
          {isResolvedOrClosed
            ? "Issue marked as resolved. You can review tracking or delete this chat from your account."
            : isSubmittedOrLater
              ? "Your grievance is officially registered. Confirm once the issue is sorted, or track live SLA status."
              : "Please review the petition above. Click Approve to seal with SHA-256 consent and submit to portal."}
        </p>

        {isSubmittedOrLater ? (
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {!isTerminal && onConfirmResolved && (
              <button
                type="button"
                disabled={confirmingResolved}
                onClick={async () => {
                  setConfirmingResolved(true);
                  try {
                    await onConfirmResolved(draft.id);
                  } finally {
                    setConfirmingResolved(false);
                  }
                }}
                className="flex items-center justify-center space-x-1.5 bg-emerald-900/80 hover:bg-emerald-800 disabled:opacity-40 text-emerald-50 border border-emerald-700/70 text-xs font-semibold px-3.5 py-2 rounded-md transition-colors cursor-pointer"
              >
                {confirmingResolved ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Confirming...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Issue Sorted</span>
                  </>
                )}
              </button>
            )}

            <button
              type="button"
              onClick={() => onOpenTracking(draft.id)}
              className="flex items-center justify-center space-x-1.5 bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-medium px-3.5 py-2 rounded-md transition-colors cursor-pointer"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              <span>Track Progress</span>
            </button>

            <button
              type="button"
              disabled={sharing}
              onClick={handleShareIssue}
              className="flex items-center justify-center space-x-1.5 bg-[#1d2432] hover:bg-[#263042] text-amber-200 border border-amber-700/60 text-xs font-medium px-3.5 py-2 rounded-md transition-colors cursor-pointer disabled:opacity-50"
              title="Copy shareable link so other citizens can upvote this issue"
            >
              {sharing ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : shareCopied ? (
                <Check className="w-3.5 h-3.5 text-emerald-400" />
              ) : (
                <Share2 className="w-3.5 h-3.5" />
              )}
              <span>{shareCopied ? "Link Copied!" : "Share & Upvote"}</span>
            </button>

            {isResolvedOrClosed && onDeleteChat && (
              confirmDeleteOpen ? (
                <div className="flex items-center gap-1.5 bg-rose-950/50 border border-rose-800/60 px-2.5 py-1.5 rounded-md">
                  <button
                    type="button"
                    disabled={deletingChat}
                    onClick={async () => {
                      setDeletingChat(true);
                      try {
                        await onDeleteChat(draft.case_id);
                      } finally {
                        setDeletingChat(false);
                      }
                    }}
                    className="text-[11px] font-semibold text-rose-50 bg-rose-900 hover:bg-rose-800 border border-rose-700/70 px-2.5 py-1 rounded cursor-pointer disabled:opacity-50"
                  >
                    {deletingChat ? "Deleting..." : "Confirm Delete"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDeleteOpen(false)}
                    className="text-[11px] text-zinc-300 hover:text-zinc-100 px-1.5 py-1 cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDeleteOpen(true)}
                  className="flex items-center justify-center space-x-1.5 bg-[#181e29] hover:bg-rose-950/60 text-rose-300 border border-rose-800/60 text-xs font-medium px-3 py-2 rounded-md transition-colors cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Delete Chat</span>
                </button>
              )
            )}
          </div>
        ) : (
          <button
            onClick={handleAction}
            disabled={submitting}
            className="flex items-center justify-center space-x-1.5 bg-emerald-900/80 hover:bg-emerald-800 disabled:opacity-40 text-emerald-50 border border-emerald-700/70 text-xs font-semibold px-4 py-2 rounded-md transition-colors cursor-pointer shrink-0"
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
