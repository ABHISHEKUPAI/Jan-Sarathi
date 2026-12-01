import React, { useEffect, useState } from "react";
import {
  ThumbsUp,
  MapPin,
  CheckCircle2,
  Loader2,
  AlertCircle,
  ArrowLeft,
  ShieldCheck,
  Camera,
} from "lucide-react";
import { api } from "../api";
import type { SharedComplaint, User } from "../types/api";

interface SharedIssueViewProps {
  shareToken: string;
  user: User | null;
  language: "en" | "hi";
  onRequireAuth: () => void;
  onBackToHome: () => void;
}

export const SharedIssueView: React.FC<SharedIssueViewProps> = ({
  shareToken,
  user,
  language,
  onRequireAuth,
  onBackToHome,
}) => {
  const [issue, setIssue] = useState<SharedComplaint | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [upvoting, setUpvoting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadSharedIssue = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.complaints.getShared(shareToken);
      setIssue(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load shared issue");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSharedIssue();
  }, [shareToken, user?.id]);

  const handleUpvote = async () => {
    if (!issue) return;
    if (!user) {
      onRequireAuth();
      return;
    }
    setUpvoting(true);
    setActionError(null);
    try {
      const res = await api.complaints.toggleUpvote(issue.id);
      setIssue({
        ...issue,
        upvote_count: res.upvote_count,
        has_upvoted: res.has_upvoted,
      });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to update upvote");
    } finally {
      setUpvoting(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-4 sm:p-8 bg-[#0b0e14]">
      <div className="max-w-2xl mx-auto space-y-4">
        <button
          type="button"
          onClick={onBackToHome}
          className="inline-flex items-center space-x-1.5 text-xs text-zinc-400 hover:text-zinc-100 transition-colors cursor-pointer"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>{language === "hi" ? "मुख्य पोर्टल पर वापस जाएं" : "Back to CivicOS"}</span>
        </button>

        {loading ? (
          <div className="p-8 bg-[#12161f] border border-zinc-800 rounded-xl flex items-center justify-center space-x-2 text-xs text-zinc-400">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>{language === "hi" ? "शिकायत विवरण लोड हो रहा है..." : "Loading shared issue..."}</span>
          </div>
        ) : error || !issue ? (
          <div className="p-6 bg-[#12161f] border border-rose-800/60 rounded-xl flex items-center space-x-3 text-xs text-rose-200">
            <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
            <span>{error || "Shared issue not found."}</span>
          </div>
        ) : (
          <div className="bg-[#12161f] border border-zinc-800 rounded-xl overflow-hidden shadow-lg">
            {/* Header */}
            <div className="p-4 sm:p-5 border-b border-zinc-800 flex flex-wrap items-center justify-between gap-3 bg-[#151a24]">
              <div>
                <div className="flex items-center space-x-2">
                  <span className="text-[11px] uppercase tracking-wider font-semibold text-amber-300 bg-amber-950/50 border border-amber-800/60 px-2 py-0.5 rounded">
                    {issue.category?.replace(/_/g, " ") || "Civic Issue"}
                  </span>
                  <span className="text-[11px] uppercase tracking-wider font-medium text-emerald-300 bg-emerald-950/50 border border-emerald-800/60 px-2 py-0.5 rounded">
                    {issue.status.replace(/_/g, " ")}
                  </span>
                </div>
                {issue.external_grievance_id && (
                  <p className="text-[11px] font-mono text-zinc-400 mt-1.5">
                    ID: {issue.external_grievance_id}
                  </p>
                )}
              </div>

              <div className="flex items-center space-x-2 text-xs text-zinc-300 bg-[#0e121a] border border-zinc-800 px-3 py-1.5 rounded-lg">
                <ThumbsUp className="w-3.5 h-3.5 text-amber-400" />
                <span className="font-semibold">{issue.upvote_count}</span>
                <span className="text-zinc-400">
                  {issue.upvote_count === 1 ? "Upvote" : "Upvotes"}
                </span>
              </div>
            </div>

            {/* Body */}
            <div className="p-4 sm:p-5 space-y-4">
              <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-300">
                {(issue.location_ward || issue.location_address) && (
                  <div className="flex items-center space-x-1.5">
                    <MapPin className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
                    <span>
                      {[issue.location_ward, issue.location_address].filter(Boolean).join(" — ")}
                    </span>
                  </div>
                )}

                {issue.evidence_verified ? (
                  <span className="inline-flex items-center space-x-1 text-[11px] text-emerald-300 bg-emerald-950/40 border border-emerald-800/50 px-2 py-0.5 rounded">
                    <ShieldCheck className="w-3 h-3" />
                    <span>Verified Photo Evidence</span>
                  </span>
                ) : issue.has_evidence ? (
                  <span className="inline-flex items-center space-x-1 text-[11px] text-zinc-300 bg-zinc-800/60 border border-zinc-700 px-2 py-0.5 rounded">
                    <Camera className="w-3 h-3" />
                    <span>Photo Attached</span>
                  </span>
                ) : null}
              </div>

              <div className="p-3.5 bg-[#0e121a] border border-zinc-800 rounded-lg text-xs text-zinc-200 whitespace-pre-wrap leading-relaxed">
                {issue.description}
              </div>

              {actionError && (
                <div className="text-xs text-rose-300 bg-rose-950/40 border border-rose-800/60 rounded-lg px-3 py-2">
                  {actionError}
                </div>
              )}

              {/* Upvote CTA */}
              <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-t border-zinc-800/80">
                <p className="text-[11px] text-zinc-400">
                  {issue.is_owner
                    ? language === "hi"
                      ? "यह आपकी अपनी शिकायत है। अन्य नागरिकों द्वारा अपवोट करने पर इसकी प्राथमिकता बढ़ेगी।"
                      : "You reported this issue. Other citizens can upvote it to boost its priority for officials."
                    : language === "hi"
                    ? "इस समस्या का समर्थन करने के लिए अपवोट करें — अधिक अपवोट से अधिकारियों के पास इसकी प्राथमिकता बढ़ती है।"
                    : "Upvote to support this issue — higher community upvotes increase its priority for municipal officials."}
                </p>

                {!issue.is_owner && (
                  <button
                    type="button"
                    disabled={upvoting}
                    onClick={handleUpvote}
                    className={`inline-flex items-center justify-center space-x-2 text-xs font-semibold px-4 py-2.5 rounded-lg border transition-colors cursor-pointer shrink-0 disabled:opacity-50 ${
                      issue.has_upvoted
                        ? "bg-emerald-900/70 hover:bg-emerald-800/80 text-emerald-50 border-emerald-700"
                        : "bg-amber-600 hover:bg-amber-500 text-zinc-950 border-amber-500"
                    }`}
                  >
                    {upvoting ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : issue.has_upvoted ? (
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    ) : (
                      <ThumbsUp className="w-3.5 h-3.5" />
                    )}
                    <span>
                      {!user
                        ? language === "hi"
                          ? "अपवोट करने के लिए साइन इन करें"
                          : "Sign in to Upvote"
                        : issue.has_upvoted
                        ? `Upvoted (${issue.upvote_count})`
                        : `Upvote Issue (${issue.upvote_count})`}
                    </span>
                  </button>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
