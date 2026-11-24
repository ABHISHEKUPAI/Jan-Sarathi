import type {
  AuthResponse,
  Case,
  CaseApprovalResponse,
  ChatTurnResponse,
  DispatchReceipt,
  GrievanceTrackingResponse,
  ImageQualityAssessment,
  Message,
  ReminderResponse,
  User,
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
    chat: async (caseId: string, message: string, language = "en"): Promise<ChatTurnResponse> => {
      return request<ChatTurnResponse>(`/cases/${caseId}/chat`, {
        method: "POST",
        body: JSON.stringify({ message, language }),
      });
    },
    approve: async (caseId: string, payloadChecksum: string, notes?: string): Promise<CaseApprovalResponse> => {
      return request<CaseApprovalResponse>(`/cases/${caseId}/approve`, {
        method: "POST",
        body: JSON.stringify({ payload_checksum_sha256: payloadChecksum, notes }),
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
  },

  voice: {
    transcribe: async (audioBlob: Blob, language?: string): Promise<VoiceTranscriptionResponse> => {
      const formData = new FormData();
      formData.append("audio_file", audioBlob, "recording.webm");
      const url = language ? `/voice/transcribe?language=${encodeURIComponent(language)}` : "/voice/transcribe";
      return request<VoiceTranscriptionResponse>(url, {
        method: "POST",
        body: formData,
      });
    },
    voiceTurn: async (caseId: string, audioBlob: Blob): Promise<VoiceTurnResponse> => {
      const formData = new FormData();
      formData.append("audio_file", audioBlob, "voice-input.webm");
      return request<VoiceTurnResponse>(`/cases/${caseId}/voice-turn`, {
        method: "POST",
        body: formData,
      });
    },
  },

  vision: {
    uploadEvidence: async (caseId: string, imageFile: File): Promise<ImageQualityAssessment> => {
      const formData = new FormData();
      formData.append("image_file", imageFile);
      return request<ImageQualityAssessment>(`/cases/${caseId}/evidence`, {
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
};
