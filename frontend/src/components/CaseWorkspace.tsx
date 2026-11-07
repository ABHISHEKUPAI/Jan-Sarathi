import React, { useState, useEffect, useRef } from "react";
import {
  Send,
  ShieldCheck,
  FileCheck,
  ExternalLink,
  Loader2,
  FolderOpen,
} from "lucide-react";
import { api } from "../api";
import type {
  Case,
  Message,
  SourceCitation,
  ComplaintDraftSummary,
} from "../types/api";
import { ComplaintDraftCard } from "./ComplaintDraftCard";

interface CaseWorkspaceProps {
  currentCase: Case | null;
  language: "en" | "hi";
  onOpenTracking: (complaintId: string) => void;
}

interface EnrichedMessage extends Message {
  citations?: SourceCitation[];
  draft?: ComplaintDraftSummary;
}

export const CaseWorkspace: React.FC<CaseWorkspaceProps> = ({
  currentCase,
  language,
  onOpenTracking,
}) => {
  const [messages, setMessages] = useState<EnrichedMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeDraft, setActiveDraft] = useState<ComplaintDraftSummary | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Load message history on case change
  useEffect(() => {
    if (!currentCase) {
      setMessages([]);
      setActiveDraft(null);
      return;
    }

    const loadMessages = async () => {
      try {
        const rawMsgs = await api.cases.getMessages(currentCase.id);
        setMessages(rawMsgs);
      } catch (err) {
        console.error("Failed to load messages", err);
      }
    };

    loadMessages();
  }, [currentCase]);

  // Scroll to bottom on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeDraft]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || !currentCase || loading) return;

    const userText = inputText.trim();
    setInputText("");
    setLoading(true);

    // Optimistically append user message
    const tempUserMsg: EnrichedMessage = {
      id: "temp-" + Date.now(),
      case_id: currentCase.id,
      content: userText,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const response = await api.cases.chat(currentCase.id, userText, language);

      const assistantMsg: EnrichedMessage = {
        id: "resp-" + Date.now(),
        case_id: currentCase.id,
        content: response.reply,
        created_at: new Date().toISOString(),
        citations: response.citations,
        draft: response.complaint_draft,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (response.complaint_draft) {
        setActiveDraft(response.complaint_draft);
      }
    } catch (err) {
      console.error("Chat error", err);
      const errorMsg: EnrichedMessage = {
        id: "err-" + Date.now(),
        case_id: currentCase.id,
        content: "Error communicating with assistance service. Please retry.",
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleApproveAndSubmit = async (complaintId: string) => {
    await api.complaints.approve(complaintId, "Approved by citizen in portal");
    const receipt = await api.complaints.submit(complaintId);

    // Update active draft state
    if (activeDraft) {
      setActiveDraft({
        ...activeDraft,
        status: "submitted",
      });
    }

    // Append confirmation message to chat
    const sysMsg: EnrichedMessage = {
      id: "sys-" + Date.now(),
      case_id: currentCase?.id || "",
      content: `Your grievance has been officially submitted to the government portal under Grievance ID '${receipt.external_grievance_id}'. Assigned to ${receipt.assigned_officer_tier}.`,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, sysMsg]);
  };

  if (!currentCase) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-8 bg-slate-50 text-center">
        <div className="w-16 h-16 rounded-full bg-slate-100 flex items-center justify-center text-slate-400 mb-3">
          <FolderOpen className="w-8 h-8" />
        </div>
        <h3 className="text-sm font-semibold text-slate-800">No Case Selected</h3>
        <p className="text-xs text-slate-500 max-w-sm mt-1">
          Select an active case from the sidebar or click &quot;New Assistance Case&quot; to begin.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-[calc(100vh-4rem)] bg-white overflow-hidden">
      {/* Workspace Header */}
      <div className="px-6 py-3.5 border-b border-slate-200 bg-white flex items-center justify-between shrink-0">
        <div>
          <div className="flex items-center space-x-2">
            <h2 className="text-sm font-bold text-slate-900 line-clamp-1">
              {currentCase.title}
            </h2>
            <span className="text-[10px] font-mono text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded">
              ID: {currentCase.id.slice(0, 8)}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 mt-0.5">
            Service: {currentCase.service_type} • Location: Jaipur Municipal Corporation
          </p>
        </div>

        {activeDraft?.status === "submitted" && (
          <button
            onClick={() => onOpenTracking(activeDraft.id)}
            className="flex items-center space-x-1.5 bg-blue-900 hover:bg-blue-800 text-white text-xs font-semibold px-3 py-1.5 rounded shadow-xs transition-colors cursor-pointer"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Track Grievance</span>
          </button>
        )}
      </div>

      {/* Message Stream */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4 bg-slate-50/50">
        {messages.length === 0 ? (
          <div className="p-8 text-center text-slate-400">
            <ShieldCheck className="w-8 h-8 mx-auto mb-2 text-slate-300" />
            <p className="text-xs font-medium text-slate-600">
              Welcome to your JanSaarthi Case Assistant
            </p>
            <p className="text-[11px] text-slate-400 mt-1 max-w-md mx-auto">
              Type your municipal inquiry or grievance details below (e.g., &quot;The streetlight near House 42, Sector 3, Mansarovar Ward 24 is broken&quot;).
            </p>
          </div>
        ) : (
          messages.map((m, idx) => {
            const isUser =
              m.id.startsWith("temp-") ||
              idx % 2 === 0; // standard alternating fallback or inspect

            return (
              <div key={m.id} className="space-y-2">
                {/* Message Bubble */}
                <div
                  className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-2xl rounded-lg px-4 py-3 text-xs leading-relaxed shadow-xs ${
                      isUser
                        ? "bg-slate-900 text-white font-normal"
                        : "bg-white border border-slate-200 text-slate-800"
                    }`}
                  >
                    {!isUser && (
                      <div className="flex items-center space-x-1.5 mb-1.5 text-slate-500 font-semibold text-[11px] border-b border-slate-100 pb-1">
                        <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                        <span>JanSaarthi Verified Assistant</span>
                      </div>
                    )}
                    <p className="whitespace-pre-line">{m.content}</p>
                  </div>
                </div>

                {/* Inline Citation Card */}
                {m.citations && m.citations.length > 0 && (
                  <div className="max-w-2xl bg-slate-100 border border-slate-200 rounded-md p-2.5 text-[11px] text-slate-700 ml-0 mr-auto">
                    <span className="font-semibold text-slate-900 block mb-1 flex items-center">
                      <FileCheck className="w-3.5 h-3.5 mr-1 text-blue-900" />
                      Official Government Source Citation:
                    </span>
                    {m.citations.map((c, cIdx) => (
                      <div key={cIdx} className="flex items-center justify-between">
                        <span>
                          {c.document_title}{" "}
                          {c.heading_path && `(${c.heading_path})`}
                        </span>
                        <a
                          href={c.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-blue-700 hover:underline flex items-center ml-2 shrink-0 font-medium"
                        >
                          Source <ExternalLink className="w-2.5 h-2.5 ml-0.5" />
                        </a>
                      </div>
                    ))}
                  </div>
                )}

                {/* Inline Complaint Draft Card */}
                {m.draft && (
                  <div className="max-w-2xl ml-0 mr-auto">
                    <ComplaintDraftCard
                      draft={m.draft}
                      onApproveAndSubmit={handleApproveAndSubmit}
                      onOpenTracking={onOpenTracking}
                    />
                  </div>
                )}
              </div>
            );
          })
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Chat Input Bar */}
      <form
        onSubmit={handleSendMessage}
        className="p-4 border-t border-slate-200 bg-white flex items-center space-x-3 shrink-0"
      >
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder={
            language === "hi"
              ? "अपनी समस्या या प्रश्न लिखें (उदा. मानसरोवर वार्ड 24 में स्ट्रीट लाइट खराब है)..."
              : "Type your query or report (e.g. Street light broken at Sector 3 Mansarovar Ward 24)..."
          }
          disabled={loading}
          className="flex-1 text-xs px-3.5 py-2.5 border border-slate-300 rounded-md focus:outline-hidden focus:ring-1 focus:ring-slate-900 focus:border-slate-900"
        />
        <button
          type="submit"
          disabled={loading || !inputText.trim()}
          className="bg-slate-900 hover:bg-slate-800 disabled:opacity-40 text-white px-4 py-2.5 rounded-md text-xs font-semibold flex items-center space-x-1.5 shadow-xs transition-colors cursor-pointer shrink-0"
        >
          {loading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <>
              <span>Send</span>
              <Send className="w-3.5 h-3.5" />
            </>
          )}
        </button>
      </form>
    </div>
  );
};
