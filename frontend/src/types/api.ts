export type ComplaintStatus =
  | "draft"
  | "awaiting_approval"
  | "approved"
  | "submitted"
  | "closed"
  | "rejected";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface Case {
  id: string;
  user_id?: string;
  title: string;
  service_type: string;
  description?: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  case_id: string;
  content: string;
  created_at: string;
}

export interface SourceCitation {
  document_title: string;
  source_url: string;
  heading_path?: string;
  page_number?: number;
  authority_name?: string;
}

export interface ComplaintDraftSummary {
  id: string;
  case_id: string;
  category?: string;
  status: ComplaintStatus;
  location_address?: string;
  location_ward?: string;
  authority_name?: string;
  channel_name?: string;
  expected_resolution_days?: number;
  is_complete: boolean;
  missing_fields: string[];
  draft_description?: string;
  payload_checksum_sha256?: string;
  assigned_officer_tier?: string;
  first_appellate_authority?: string;
}

export interface CaseApprovalResponse {
  case_id: string;
  complaint_id?: string;
  status: string;
  approved: boolean;
  payload_checksum_sha256: string;
  external_grievance_id?: string;
  reply_message: string;
}

export interface ChatTurnResponse {
  reply: string;
  intent: "informational" | "grievance_filing" | "clarification" | "unsupported" | "already_approved";
  citations: SourceCitation[];
  complaint_draft?: ComplaintDraftSummary;
  action_required: "none" | "provide_clarification" | "review_and_approve";
}

export interface TimelineEvent {
  event_type: string;
  title: string;
  description: string;
  timestamp: string;
  officer_tier?: string;
}

export interface GrievanceTrackingResponse {
  complaint_id: string;
  case_id: string;
  external_grievance_id?: string;
  status: ComplaintStatus;
  category?: string;
  location_address?: string;
  location_ward?: string;
  authority_name?: string;
  channel_name?: string;
  submitted_at?: string;
  expected_completion_date?: string;
  expected_resolution_days?: number;
  days_elapsed: number;
  days_remaining: number;
  is_overdue: boolean;
  days_overdue: number;
  escalation_level: number;
  reminder_count: number;
  assigned_officer_tier?: string;
  timeline: TimelineEvent[];
}

export interface DispatchReceipt {
  complaint_id: string;
  external_grievance_id: string;
  channel_name: string;
  authority_name: string;
  submitted_at: string;
  expected_completion_date: string;
  expected_resolution_days: number;
  assigned_officer_tier: string;
  acknowledgement_message: string;
}

export interface ReminderResponse {
  complaint_id: string;
  external_grievance_id: string;
  reminder_count: number;
  escalation_level: number;
  escalated_at: string;
  previous_officer_tier: string;
  new_officer_tier: string;
  acknowledgement_message: string;
}

export interface ImageQualityAssessment {
  is_valid: boolean;
  width: number;
  height: number;
  blur_score: number;
  is_blurry: boolean;
  mean_brightness: number;
  is_low_light: boolean;
  is_overexposed: boolean;
  has_exif_gps: boolean;
  gps_latitude?: number | null;
  gps_longitude?: number | null;
  exif_timestamp?: string | null;
  quality_verdict: string;
  citizen_guidance_hi: string;
  citizen_guidance_en: string;
}

export interface VoiceTurnResponse {
  audio_transcript: string;
  detected_language: string;
  reply_message: string;
  intent?: string | null;
  category?: string | null;
  missing_fields: string[];
  requires_approval: boolean;
  draft_description?: string | null;
  approval_hash?: string | null;
  expected_days?: number | null;
  assigned_officer_tier?: string | null;
}

export interface VoiceTranscriptionResponse {
  transcript: string;
  language: string;
  language_probability: number;
  duration_seconds: number;
  is_silent: boolean;
}
