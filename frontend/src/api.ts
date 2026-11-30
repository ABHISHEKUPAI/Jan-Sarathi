import type {
  AccountabilityWatchlistResponse,
  AdminComplaintDetailResponse,
  AdminComplaintQueueResponse,
  AreaPriorityOverviewResponse,
  AuthResponse,
  AuthorityInfo,
  AutoEscalationSweepResponse,
  Case,
  CaseApprovalResponse,
  ChatTurnResponse,
  CitizenNotificationItem,
  CitizenNotificationListResponse,
  ComplaintStatus,
  DispatchReceipt,
  GrievanceTrackingResponse,
  ImageQualityAssessment,
  JurisdictionTreeItem,
  Message,
  NoticeStatus,
  NoticeType,
  OfficialAccountResponse,
  OfficialNoticeItem,
  OfficialScorecardResponse,
  ReminderResponse,
  ShareLinkResponse,
  SharedComplaint,
  UpvoteToggleResponse,
  User,
  UserRole,
  VoiceTranscriptionResponse,
  VoiceTurnResponse,
} from "./types/api";

const API_BASE = "/api/v1";

function getAuthHeader(): Record<string, string> {
  const token = localStorage.getItem("jansaarthi_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const isFormData = options.body instanceof FormData;
  const headers: Record<string, string> = {
    ...getAuthHeader(),
    ...(options.headers as Record<string, string>),
  };

  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Request failed with status ${res.status}`);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json();
}

export const api = {
  auth: {
    login: async (email: string, password: string): Promise<AuthResponse> => {
      const data = await request<AuthResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      localStorage.setItem("jansaarthi_token", data.access_token);
      return data;
    },
    register: async (email: string, password: string, fullName: string): Promise<User> => {
      return request<User>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, full_name: fullName }),
      });
    },
    getMe: async (): Promise<User> => {
      return request<User>("/auth/me");
    },
    logout: () => {
      localStorage.removeItem("jansaarthi_token");
    },
  },

  cases: {
    list: async (): Promise<Case[]> => {
      return request<Case[]>("/cases");
    },
    create: async (title = "New Citizen Inquiry", serviceType = "Municipal Grievance", description?: string): Promise<Case> => {
      return request<Case>("/cases", {
        method: "POST",
        body: JSON.stringify({ title, service_type: serviceType, description }),
      });
    },
    get: async (caseId: string): Promise<Case> => {
      return request<Case>(`/cases/${caseId}`);
    },
    getMessages: async (caseId: string): Promise<Message[]> => {
      return request<Message[]>(`/cases/${caseId}/messages`);
    },
    chat: async (caseId: string, message: string, language = "en", offerProof = true): Promise<ChatTurnResponse> => {
      return request<ChatTurnResponse>(`/cases/${caseId}/chat`, {
        method: "POST",
        body: JSON.stringify({ message, language, offer_proof: offerProof }),
      });
    },
    approve: async (caseId: string, payloadChecksum: string, notes?: string): Promise<CaseApprovalResponse> => {
      return request<CaseApprovalResponse>(`/cases/${caseId}/approve`, {
        method: "POST",
        body: JSON.stringify({ payload_checksum_sha256: payloadChecksum, notes }),
      });
    },
    delete: async (caseId: string): Promise<void> => {
      return request<void>(`/cases/${caseId}`, {
        method: "DELETE",
      });
    },
  },

  complaints: {
    list: async (caseId?: string): Promise<any[]> => {
      const url = caseId ? `/complaints?case_id=${encodeURIComponent(caseId)}` : "/complaints";
      return request<any[]>(url);
    },
    approve: async (complaintId: string, notes?: string): Promise<{ status: string }> => {
      return request<{ status: string }>(`/complaints/${complaintId}/approve`, {
        method: "POST",
        body: JSON.stringify({ notes }),
      });
    },
    submit: async (complaintId: string): Promise<DispatchReceipt> => {
      return request<DispatchReceipt>(`/complaints/${complaintId}/submit`, {
        method: "POST",
      });
    },
    track: async (complaintId: string): Promise<GrievanceTrackingResponse> => {
      return request<GrievanceTrackingResponse>(`/complaints/${complaintId}/track`);
    },
    remind: async (complaintId: string, reason?: string): Promise<ReminderResponse> => {
      return request<ReminderResponse>(`/complaints/${complaintId}/remind`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
    },
    confirmResolved: async (complaintId: string, note?: string): Promise<GrievanceTrackingResponse> => {
      return request<GrievanceTrackingResponse>(`/complaints/${complaintId}/confirm-resolved`, {
        method: "POST",
        body: JSON.stringify({ note }),
      });
    },
    share: async (complaintId: string): Promise<ShareLinkResponse> => {
      return request<ShareLinkResponse>(`/complaints/${complaintId}/share`, {
        method: "POST",
      });
    },
    getShared: async (shareToken: string): Promise<SharedComplaint> => {
      return request<SharedComplaint>(`/complaints/shared/${encodeURIComponent(shareToken)}`);
    },
    toggleUpvote: async (complaintId: string): Promise<UpvoteToggleResponse> => {
      return request<UpvoteToggleResponse>(`/complaints/${complaintId}/upvote`, {
        method: "POST",
      });
    },
  },

  notifications: {
    list: async (unreadOnly = false): Promise<CitizenNotificationListResponse> => {
      const qs = unreadOnly ? "?unread_only=true" : "";
      return request<CitizenNotificationListResponse>(`/notifications${qs}`);
    },
    markRead: async (notificationId: string): Promise<CitizenNotificationItem> => {
      return request<CitizenNotificationItem>(`/notifications/${notificationId}/read`, {
        method: "POST",
      });
    },
    markAllRead: async (): Promise<{ marked_read: number }> => {
      return request<{ marked_read: number }>("/notifications/read-all", {
        method: "POST",
      });
    },
  },

  voice: {
    transcribe: async (audioBlob: Blob, language?: string): Promise<VoiceTranscriptionResponse> => {
      const ext = audioBlob.type.includes("mp4")
        ? "mp4"
        : audioBlob.type.includes("ogg")
        ? "ogg"
        : audioBlob.type.includes("wav")
        ? "wav"
        : "webm";
      const formData = new FormData();
      formData.append("audio_file", audioBlob, `recording.${ext}`);
      const url = language ? `/voice/transcribe?language=${encodeURIComponent(language)}` : "/voice/transcribe";
      return request<VoiceTranscriptionResponse>(url, {
        method: "POST",
        body: formData,
      });
    },
    voiceTurn: async (
      caseId: string,
      audioBlob: Blob,
      language?: string
    ): Promise<VoiceTurnResponse> => {
      const ext = audioBlob.type.includes("mp4")
        ? "mp4"
        : audioBlob.type.includes("ogg")
        ? "ogg"
        : audioBlob.type.includes("wav")
        ? "wav"
        : "webm";
      const formData = new FormData();
      formData.append("audio_file", audioBlob, `voice-input.${ext}`);
      const params = new URLSearchParams({ offer_proof: "true" });
      if (language) {
        params.set("language", language);
      }
      return request<VoiceTurnResponse>(`/cases/${caseId}/voice-turn?${params.toString()}`, {
        method: "POST",
        body: formData,
      });
    },
    getStreamUrl: (text: string, language?: string, concise = true): string => {
      const limit = concise ? 450 : 1200;
      const params = new URLSearchParams({
        text: text.slice(0, limit),
        concise: String(concise),
      });
      if (language) {
        params.set("language", language);
      }
      return `${API_BASE}/voice/stream?${params.toString()}`;
    },
    speak: async (text: string, language?: string, concise = true): Promise<Blob> => {
      const res = await fetch(`${API_BASE}/voice/speak`, {
        method: "POST",
        headers: {
          ...getAuthHeader(),
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ text, language, concise }),
      });
      if (!res.ok) {
        throw new Error(`TTS request failed with status ${res.status}`);
      }
      return res.blob();
    },
  },

  vision: {
    uploadEvidence: async (caseId: string, imageFile: File, language?: string): Promise<ImageQualityAssessment> => {
      const formData = new FormData();
      formData.append("image_file", imageFile);
      const qs = language ? `?language=${encodeURIComponent(language)}` : "";
      return request<ImageQualityAssessment>(`/cases/${caseId}/evidence${qs}`, {
        method: "POST",
        body: formData,
      });
    },
    assessQuality: async (imageFile: File): Promise<ImageQualityAssessment> => {
      const formData = new FormData();
      formData.append("image_file", imageFile);
      return request<ImageQualityAssessment>("/vision/assess-quality", {
        method: "POST",
        body: formData,
      });
    },
  },

  jurisdiction: {
    listAuthorities: async (): Promise<AuthorityInfo[]> => {
      return request<AuthorityInfo[]>("/jurisdiction/authorities");
    },
    listTree: async (level?: string): Promise<JurisdictionTreeItem[]> => {
      const url = level ? `/jurisdiction/tree?level=${encodeURIComponent(level)}` : "/jurisdiction/tree";
      return request<JurisdictionTreeItem[]>(url);
    },
  },

  admin: {
    login: async (email: string, password: string): Promise<AuthResponse> => {
      const data = await request<AuthResponse>("/admin/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      localStorage.setItem("jansaarthi_token", data.access_token);
      return data;
    },
    getAreasPriority: async (params?: {
      group_by?: "ward" | "zone";
      authority_id?: string;
      category?: string;
      top_issues_per_area?: number;
    }): Promise<AreaPriorityOverviewResponse> => {
      const qs = new URLSearchParams();
      if (params?.group_by) qs.set("group_by", params.group_by);
      if (params?.authority_id) qs.set("authority_id", params.authority_id);
      if (params?.category) qs.set("category", params.category);
      if (params?.top_issues_per_area) qs.set("top_issues_per_area", String(params.top_issues_per_area));
      const query = qs.toString();
      return request<AreaPriorityOverviewResponse>(
        query ? `/admin/areas/priority?${query}` : "/admin/areas/priority"
      );
    },
    listComplaints: async (params?: {
      zone_id?: string;
      ward_id?: string;
      area_key?: string;
      authority_id?: string;
      assigned_official_id?: string;
      category?: string;
      status?: ComplaintStatus;
      active_only?: boolean;
      priority_band?: string;
      only_overdue?: boolean;
      only_escalated?: boolean;
      only_unacknowledged?: boolean;
      only_repeated?: boolean;
      search?: string;
      limit?: number;
      offset?: number;
    }): Promise<AdminComplaintQueueResponse> => {
      const qs = new URLSearchParams();
      if (params) {
        Object.entries(params).forEach(([k, v]) => {
          if (v !== undefined && v !== null && v !== "") {
            qs.set(k, String(v));
          }
        });
      }
      const query = qs.toString();
      return request<AdminComplaintQueueResponse>(
        query ? `/admin/complaints?${query}` : "/admin/complaints"
      );
    },
    getComplaintDetail: async (complaintId: string): Promise<AdminComplaintDetailResponse> => {
      return request<AdminComplaintDetailResponse>(`/admin/complaints/${complaintId}`);
    },
    updateComplaintStatus: async (
      complaintId: string,
      status: ComplaintStatus,
      notes?: string
    ): Promise<AdminComplaintDetailResponse> => {
      return request<AdminComplaintDetailResponse>(`/admin/complaints/${complaintId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status, notes }),
      });
    },
    reassignComplaint: async (
      complaintId: string,
      payload: {
        assigned_official_id?: string;
        authority_id?: string;
        assigned_officer_tier?: string;
        reason: string;
      }
    ): Promise<AdminComplaintDetailResponse> => {
      return request<AdminComplaintDetailResponse>(`/admin/complaints/${complaintId}/reassign`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    overridePriority: async (
      complaintId: string,
      priorityOverride: number | null,
      reason: string
    ): Promise<AdminComplaintDetailResponse> => {
      return request<AdminComplaintDetailResponse>(`/admin/complaints/${complaintId}/priority`, {
        method: "PATCH",
        body: JSON.stringify({ priority_override: priorityOverride, reason }),
      });
    },
    getAccountabilityWatchlist: async (params?: {
      risk_status?: string;
      authority_id?: string;
      jurisdiction_id?: string;
      only_flagged?: boolean;
    }): Promise<AccountabilityWatchlistResponse> => {
      const qs = new URLSearchParams();
      if (params) {
        Object.entries(params).forEach(([k, v]) => {
          if (v !== undefined && v !== null && v !== "") {
            qs.set(k, String(v));
          }
        });
      }
      const query = qs.toString();
      return request<AccountabilityWatchlistResponse>(
        query ? `/admin/officials/accountability?${query}` : "/admin/officials/accountability"
      );
    },
    getOfficialScorecard: async (officialId: string): Promise<OfficialScorecardResponse> => {
      return request<OfficialScorecardResponse>(`/admin/officials/${officialId}/scorecard`);
    },
    issueNotice: async (
      officialId: string,
      payload: {
        notice_type: NoticeType;
        complaint_id?: string;
        jurisdiction_id?: string;
        reason: string;
      }
    ): Promise<OfficialNoticeItem> => {
      return request<OfficialNoticeItem>(`/admin/officials/${officialId}/notices`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    listNotices: async (params?: {
      official_id?: string;
      status?: NoticeStatus;
    }): Promise<OfficialNoticeItem[]> => {
      const qs = new URLSearchParams();
      if (params?.official_id) qs.set("official_id", params.official_id);
      if (params?.status) qs.set("status", params.status);
      const query = qs.toString();
      return request<OfficialNoticeItem[]>(query ? `/admin/notices?${query}` : "/admin/notices");
    },
    respondNotice: async (noticeId: string, response: string): Promise<OfficialNoticeItem> => {
      return request<OfficialNoticeItem>(`/admin/notices/${noticeId}/respond`, {
        method: "POST",
        body: JSON.stringify({ response }),
      });
    },
    resolveNotice: async (noticeId: string): Promise<OfficialNoticeItem> => {
      return request<OfficialNoticeItem>(`/admin/notices/${noticeId}/resolve`, {
        method: "PATCH",
      });
    },
    listOfficials: async (): Promise<OfficialAccountResponse[]> => {
      return request<OfficialAccountResponse[]>("/admin/officials");
    },
    createOfficial: async (payload: {
      full_name: string;
      email: string;
      password: string;
      role: Extract<UserRole, "official" | "authority_admin">;
      designation: string;
      authority_id?: string | null;
      jurisdiction_id?: string | null;
    }): Promise<OfficialAccountResponse> => {
      return request<OfficialAccountResponse>("/admin/officials", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    updateOfficial: async (
      userId: string,
      payload: {
        full_name?: string;
        designation?: string;
        role?: Extract<UserRole, "official" | "authority_admin">;
        authority_id?: string | null;
        jurisdiction_id?: string | null;
        is_active?: boolean;
      }
    ): Promise<OfficialAccountResponse> => {
      return request<OfficialAccountResponse>(`/admin/officials/${userId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    },
    runEscalationSweep: async (
      dryRun = false,
      complaintId?: string
    ): Promise<AutoEscalationSweepResponse> => {
      const qs = new URLSearchParams();
      if (dryRun) qs.set("dry_run", "true");
      if (complaintId) qs.set("complaint_id", complaintId);
      const query = qs.toString();
      return request<AutoEscalationSweepResponse>(
        query ? `/admin/escalation/run?${query}` : "/admin/escalation/run",
        { method: "POST" }
      );
    },
  },
};
