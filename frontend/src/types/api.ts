export type UserRole = "citizen" | "official" | "authority_admin";

export type ComplaintStatus =
  | "draft"
  | "awaiting_approval"
  | "approved"
  | "submitted"
  | "acknowledged"
  | "in_progress"
  | "resolved"
  | "closed"
  | "rejected";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role?: UserRole;
  designation?: string | null;
  authority_id?: string | null;
  jurisdiction_id?: string | null;
  is_active: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  role?: UserRole | null;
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

export interface StructuredFieldItem {
  key: string;
  label: string;
  value: string;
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
  structured_fields?: StructuredFieldItem[];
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
  next_step?: string | null;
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
  auto_escalated?: boolean;
  auto_refiled_count?: number;
  refiled_grievance_id?: string | null;
  last_auto_escalation_at?: string | null;
  next_auto_escalation_at?: string | null;
  auto_escalation_eligible_now?: boolean;
  auto_escalation_reason?: string | null;
  timeline: TimelineEvent[];
}

export interface CitizenNotificationItem {
  id: string;
  complaint_id: string;
  case_id: string;
  notification_type: string;
  title: string;
  message: string;
  refiled_grievance_id?: string | null;
  escalation_level: number;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface CitizenNotificationListResponse {
  unread_count: number;
  items: CitizenNotificationItem[];
}

export interface AutoEscalationActionItem {
  complaint_id: string;
  external_grievance_id?: string | null;
  refiled_grievance_id?: string | null;
  previous_level: number;
  new_level: number;
  previous_officer_tier: string;
  new_officer_tier: string;
  trigger_code: string;
  trigger_reason: string;
  accountability_notice_issued: boolean;
}

export interface AutoEscalationSweepResponse {
  ran_at: string;
  dry_run: boolean;
  scanned_count: number;
  eligible_count: number;
  escalated_count: number;
  accountability_notices_issued: number;
  actions: AutoEscalationActionItem[];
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
  next_step?: string | null;
  intent?: string | null;
  category?: string | null;
  missing_fields: string[];
  requires_approval: boolean;
  draft_description?: string | null;
  approval_hash?: string | null;
  speech_lang_tag?: string;
  expected_days?: number | null;
  assigned_officer_tier?: string | null;
  structured_fields?: StructuredFieldItem[];
}

export interface VoiceTranscriptionResponse {
  transcript: string;
  language: string;
  language_probability: number;
  duration_seconds: number;
  is_silent: boolean;
}

export interface PriorityFactor {
  key: string;
  label: string;
  points: number;
}

export type PriorityBand = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export interface AdminComplaintItem {
  id: string;
  case_id: string;
  external_grievance_id?: string | null;
  status: ComplaintStatus;
  category?: string | null;
  location_address?: string | null;
  location_ward?: string | null;
  area_key: string;
  area_name: string;
  zone_id?: string | null;
  zone_name: string;
  ward_id?: string | null;
  ward_name?: string | null;
  authority_id?: string | null;
  authority_name?: string | null;
  channel_name?: string | null;
  assigned_official_id?: string | null;
  assigned_official_name?: string | null;
  assigned_official_email?: string | null;
  assigned_official_designation?: string | null;
  assigned_officer_tier?: string | null;
  submitted_at?: string | null;
  expected_resolution_days?: number | null;
  expected_completion_date?: string | null;
  acknowledged_at?: string | null;
  last_official_action_at?: string | null;
  resolved_at?: string | null;
  resolution_notes?: string | null;
  escalation_level: number;
  reminder_count: number;
  reopened_count: number;
  auto_escalated?: boolean;
  auto_refiled_count?: number;
  refiled_grievance_id?: string | null;
  next_auto_escalation_at?: string | null;
  has_evidence: boolean;
  evidence_verified: boolean;
  evidence_confidence?: number | null;
  upvote_count?: number;
  gps_latitude?: number | null;
  gps_longitude?: number | null;
  priority_score: number;
  automated_priority_score: number;
  priority_band: PriorityBand | string;
  is_manual_override: boolean;
  priority_override_reason?: string | null;
  repeat_area_count: number;
  is_overdue: boolean;
  days_overdue: number;
  days_remaining: number;
  hours_since_submission: number;
  is_unacknowledged_alert: boolean;
  is_stale_in_progress: boolean;
  is_repeated_unactioned: boolean;
  priority_factors: PriorityFactor[];
}

export interface SharedComplaint {
  id: string;
  category: string | null;
  description: string;
  location_address: string | null;
  location_ward: string | null;
  status: string;
  external_grievance_id: string | null;
  has_evidence: boolean;
  evidence_verified: boolean;
  upvote_count: number;
  has_upvoted: boolean;
  is_owner: boolean;
  share_token: string;
  submitted_at: string | null;
  created_at: string;
}

export interface ShareLinkResponse {
  complaint_id: string;
  share_token: string;
}

export interface UpvoteToggleResponse {
  complaint_id: string;
  upvote_count: number;
  has_upvoted: boolean;
}

export interface AdminComplaintEventItem {
  id: string;
  event_type: string;
  title: string;
  description: string;
  from_status?: string | null;
  to_status?: string | null;
  officer_tier?: string | null;
  actor_role?: string | null;
  actor_name?: string | null;
  created_at: string;
}

export interface AdminComplaintDetailResponse extends AdminComplaintItem {
  description_original: string;
  description_draft?: string | null;
  citizen_name?: string | null;
  citizen_email?: string | null;
  events: AdminComplaintEventItem[];
}

export interface AdminComplaintQueueResponse {
  total: number;
  limit: number;
  offset: number;
  items: AdminComplaintItem[];
}

export interface AdminOverviewMetrics {
  total_visible: number;
  open_count: number;
  critical_count: number;
  high_count: number;
  breached_count: number;
  unacknowledged_count: number;
  repeated_unactioned_count: number;
  resolved_count: number;
}

export interface AreaPrioritySummary {
  area_key: string;
  area_name: string;
  zone_id?: string | null;
  zone_name: string;
  ward_id?: string | null;
  open_count: number;
  critical_count: number;
  high_count: number;
  breached_count: number;
  unacknowledged_count: number;
  repeated_unactioned_count: number;
  total_reminders: number;
  max_priority_score: number;
  avg_priority_score: number;
  top_category?: string | null;
  top_issues: AdminComplaintItem[];
}

export interface AreaPriorityOverviewResponse {
  group_by: "ward" | "zone";
  overview: AdminOverviewMetrics;
  areas: AreaPrioritySummary[];
}

export type RiskStatus = "NON_RESPONSIVE" | "AT_RISK" | "ON_TRACK";

export interface OfficialAccountabilitySummary {
  official_id: string;
  full_name: string;
  email: string;
  designation?: string | null;
  is_active: boolean;
  authority_id?: string | null;
  authority_name?: string | null;
  jurisdiction_id?: string | null;
  jurisdiction_name?: string | null;
  total_assigned: number;
  open_assigned: number;
  resolved_count: number;
  unacknowledged_count: number;
  unacknowledged_overdue_count: number;
  stale_in_progress_count: number;
  sla_breached_count: number;
  ignored_repeated_complaints_count: number;
  total_reminders_received: number;
  chronic_repeat_clusters: number;
  reopened_complaints_count: number;
  avg_first_response_hours?: number | null;
  avg_resolution_hours?: number | null;
  open_notices_count: number;
  total_notices_count: number;
  inaction_risk_score: number;
  risk_status: RiskStatus | string;
  risk_reasons: string[];
}

export interface AccountabilityWatchlistSummary {
  total_officials: number;
  non_responsive_count: number;
  at_risk_count: number;
  on_track_count: number;
  total_ignored_repeated_complaints: number;
  open_notices_count: number;
}

export interface AccountabilityWatchlistResponse {
  summary: AccountabilityWatchlistSummary;
  officials: OfficialAccountabilitySummary[];
}

export type NoticeType =
  | "warning"
  | "show_cause"
  | "escalation_directive"
  | "reassignment_penalty";

export type NoticeStatus = "open" | "responded" | "resolved";

export interface OfficialNoticeItem {
  id: string;
  official_id: string;
  official_name?: string | null;
  official_email?: string | null;
  official_designation?: string | null;
  issued_by_id?: string | null;
  issued_by_name?: string | null;
  complaint_id?: string | null;
  external_grievance_id?: string | null;
  jurisdiction_id?: string | null;
  jurisdiction_name?: string | null;
  notice_type: NoticeType;
  status: NoticeStatus;
  reason: string;
  repeated_complaint_count_snapshot: number;
  official_response?: string | null;
  responded_at?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface OfficialScorecardResponse {
  accountability: OfficialAccountabilitySummary;
  stalled_and_repeated_complaints: AdminComplaintItem[];
  all_open_complaints: AdminComplaintItem[];
  notices: OfficialNoticeItem[];
}

export interface OfficialAccountResponse {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  designation?: string | null;
  authority_id?: string | null;
  authority_name?: string | null;
  jurisdiction_id?: string | null;
  jurisdiction_name?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthorityInfo {
  id: string;
  code: string;
  name: string;
  name_hi?: string | null;
  department?: string | null;
}

export interface JurisdictionTreeItem {
  id: string;
  code: string;
  name: string;
  name_hi?: string | null;
  level: "state" | "district" | "local_body" | "zone" | "ward";
  state_code: string;
  district_code?: string | null;
}
