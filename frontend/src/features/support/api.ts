import type { Locale } from "../../ui/locale/messages";

export interface BilingualLabels {
  ar: string;
  en: string;
}

export interface StaffedHours {
  tz: string;
  days: string[];
  open: string;
  close: string;
}

export interface SupportReply {
  id: string;
  sequence: number;
  visible_sequence: number | null;
  audience: "requester" | "internal";
  author_id?: string | null;
  author_role: "patient" | "system" | "staff";
  body: string;
  created_at: string;
}

export interface SupportGrantRecord {
  id: string;
  user_id: string;
  approver_id: string;
  scope: { verbs: string[]; fields: string[] };
  reason: string;
  expires_at: string;
  revoked_at?: string | null;
  revoke_reason?: string | null;
  active?: boolean;
}

export interface ContactEvidence {
  channel: string;
  provider_ref: string;
  contacted_at: string;
}

export interface SupportCase {
  id: string;
  version: number;
  public_reference: string;
  kind: string;
  priority: "urgent" | "routine";
  status: "pending" | "acknowledged" | "resolved" | "cancelled";
  delivery_status: "saved" | "queued" | "delivered" | "failed" | "exhausted";
  contact_claimed: boolean;
  contact_evidence: ContactEvidence | null;
  summary: string;
  masked: boolean;
  viewer_mode: "staff" | "requester" | "support_masked" | "support_granted";
  clinic_id: string | null;
  branch_id: string | null;
  clinic_labels: BilingualLabels | null;
  branch_labels: BilingualLabels | null;
  appointment_id: string | null;
  appointment_reference: string | null;
  patient_display_name: string | null;
  assigned_to: string | null;
  assigned_owner_name: string | null;
  escalated_to: string | null;
  escalated_to_name: string | null;
  escalated_at: string | null;
  due_at: string;
  is_overdue: boolean;
  closed_at: string | null;
  fallback_contact: string | null;
  fallback_contacts: BilingualLabels | null;
  staffed_hours: StaffedHours | null;
  active_grant: SupportGrantRecord | null;
  grants: SupportGrantRecord[];
  replies: SupportReply[];
  created_at: string;
  updated_at: string;
}

export interface BranchAlert {
  id: string;
  ticket_id: string | null;
  ticket_reference: string | null;
  appointment_id: string | null;
  channel: string;
  template: string;
  status: "queued" | "delivered" | "skipped" | "failed" | "exhausted";
  attempts: number;
  provider_ref: string | null;
  error_code: string | null;
  read_at: string | null;
  deliver_at: string;
  created_at: string;
}

export interface BranchAlertsResponse {
  clinic_id: string;
  branch_id: string;
  roles: string[];
  routing: {
    fallback_contact_ar: string;
    fallback_contact_en: string;
    staffed_hours: StaffedHours;
  };
  items: BranchAlert[];
  generated_at: string;
}

export interface AuditEntry {
  id: string;
  created_at: string;
  actor_id: string | null;
  actor_name?: string | null;
  clinic_id?: string | null;
  branch_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  result: string;
  reason_code: string | null;
  request_id: string;
}

export interface AdminOverviewResponse {
  masked: boolean;
  aggregates: {
    pending_verifications: number;
    active_clinics: number;
    suspended_clinics: number;
    open_support_cases: number;
    overdue_support_cases: number;
    failed_delivery_cases: number;
    active_support_grants: number;
    open_privacy_requests: number;
  };
  linked_surfaces: Array<{ code: string; path: string }>;
  generated_at: string;
}

export interface AdminHealthResponse {
  components: {
    database: { status: string };
    booking_authority: { status: string };
    ai_assistant: { status: string };
    notification_worker: { status: string; queued: number; failed: number; exhausted: number };
    outbox: { ready: number; dead: number };
  };
  incidents: Array<{
    code: string;
    component: string;
    severity: string;
    booking_impacted?: boolean;
    failed_count?: number;
    exhausted_count?: number;
    overdue_count?: number;
  }>;
  generated_at: string;
}

export interface FeatureFlagItem {
  id: string;
  version: number;
  clinic_id: string | null;
  key: string;
  enabled: boolean;
  audience: Record<string, unknown>;
  expires_at: string | null;
  changed_by: string;
  updated_at?: string;
  platform_kill_switch_blocked?: boolean;
}

export interface MaskedUserItem {
  id: string;
  masked_name: string | null;
  masked_email: string | null;
  status: string;
  audience: string;
  active_sessions: number;
  active_grants: number;
  roles: string[];
}

export class SupportApiError extends Error {
  status: number;
  code: string;
  fallbackContactAr?: string;
  fallbackContactEn?: string;
  staffedHours?: StaffedHours;

  constructor(
    status: number,
    code: string,
    message: string,
    extra?: { fallback_contact_ar?: string; fallback_contact_en?: string; staffed_hours?: StaffedHours },
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.fallbackContactAr = extra?.fallback_contact_ar;
    this.fallbackContactEn = extra?.fallback_contact_en;
    this.staffedHours = extra?.staffed_hours;
  }
}

export function newIdempotencyKey(prefix: string): string {
  const rand =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 16)
      : Math.random().toString(36).slice(2, 14);
  return `${prefix}_${rand}`;
}

async function callJson<T>(
  path: string,
  locale: Locale,
  options: {
    method?: string;
    body?: unknown;
    csrf?: string;
    idempotencyKey?: string;
    ifMatch?: number;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": locale,
  };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.csrf) headers["X-CSRF-Token"] = options.csrf;
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;
  if (options.ifMatch !== undefined) headers["If-Match"] = `"${options.ifMatch}"`;

  const response = await fetch(path, {
    method: options.method ?? "GET",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    credentials: "same-origin",
    signal: options.signal,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = payload?.error ?? {};
    throw new SupportApiError(
      response.status,
      String(err.code ?? "unavailable"),
      String(err.message ?? (locale === "ar-EG" ? "تعذر إتمام الطلب." : "Request could not be completed.")),
      {
        fallback_contact_ar: payload?.fallback_contact_ar,
        fallback_contact_en: payload?.fallback_contact_en,
        staffed_hours: payload?.staffed_hours,
      },
    );
  }
  return payload as T;
}

export function makeSupportApi(clinicId: string, branchId: string) {
  const branchBase = `/api/v1/clinics/${encodeURIComponent(clinicId)}/branches/${encodeURIComponent(branchId)}`;
  return {
    listCases(locale: Locale, params: { clinic_id?: string; branch_id?: string; status?: string; overdue_only?: boolean } = {}, signal?: AbortSignal) {
      const qs = new URLSearchParams();
      if (params.clinic_id) qs.set("clinic_id", params.clinic_id);
      if (params.branch_id) qs.set("branch_id", params.branch_id);
      if (params.status) qs.set("status", params.status);
      if (params.overdue_only) qs.set("overdue_only", "true");
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<{ items: SupportCase[]; generated_at: string }>(`/api/v1/support/cases${tail}`, locale, { signal });
    },
    getCase(locale: Locale, caseId: string, signal?: AbortSignal) {
      return callJson<SupportCase>(`/api/v1/support/cases/${encodeURIComponent(caseId)}`, locale, { signal });
    },
    createBranchHandoff(
      locale: Locale,
      body: { kind: string; priority: "urgent" | "routine"; summary: string; locale: Locale },
      csrf: string,
      key: string,
    ) {
      return callJson<{ replayed: boolean; case: SupportCase }>(`${branchBase}/handoffs`, locale, {
        method: "POST",
        body,
        csrf,
        idempotencyKey: key,
      });
    },
    updateCase(
      locale: Locale,
      caseId: string,
      body: {
        status?: "acknowledged" | "resolved" | "cancelled";
        assigned_to?: string;
        contact_evidence?: ContactEvidence;
        resolution_note?: string;
      },
      version: number,
      csrf: string,
      key: string,
    ) {
      return callJson<{ replayed: boolean; revoked_grants?: number; case: SupportCase }>(
        `/api/v1/support/cases/${encodeURIComponent(caseId)}`,
        locale,
        { method: "PATCH", body, ifMatch: version, csrf, idempotencyKey: key },
      );
    },
    addReply(
      locale: Locale,
      caseId: string,
      body: { audience: "requester" | "internal"; body: string },
      version: number,
      csrf: string,
      key: string,
    ) {
      return callJson<{ replayed: boolean; case: SupportCase }>(
        `/api/v1/support/cases/${encodeURIComponent(caseId)}/replies`,
        locale,
        { method: "POST", body, ifMatch: version, csrf, idempotencyKey: key },
      );
    },
    escalateOverdue(locale: Locale, csrf: string, key: string) {
      return callJson<{ escalated_count: number; items: Array<{ id: string; public_reference: string; escalated_to_name: string }> }>(
        "/api/v1/support/cases/escalate-overdue",
        locale,
        { method: "POST", body: { clinic_id: clinicId, branch_id: branchId }, csrf, idempotencyKey: key },
      );
    },
    createGrant(
      locale: Locale,
      caseId: string,
      body: { user_id: string; verbs: string[]; fields: string[]; reason: string; ttl_minutes: number },
      csrf: string,
      key: string,
    ) {
      return callJson<{ replayed: boolean; grant: SupportGrantRecord }>(
        `/api/v1/support/cases/${encodeURIComponent(caseId)}/access`,
        locale,
        { method: "POST", body, csrf, idempotencyKey: key },
      );
    },
    revokeGrant(locale: Locale, grantId: string, reason: string, csrf: string, key: string) {
      return callJson<{ grant_id: string; revoked_at: string }>(
        `/api/v1/support/grants/${encodeURIComponent(grantId)}/revoke`,
        locale,
        { method: "POST", body: { reason }, csrf, idempotencyKey: key },
      );
    },
    listBranchAlerts(locale: Locale, signal?: AbortSignal) {
      return callJson<BranchAlertsResponse>(`${branchBase}/alerts`, locale, { signal });
    },
    ackBranchAlert(locale: Locale, alertId: string, csrf: string, key: string) {
      return callJson<{ id: string; read_at: string }>(
        `${branchBase}/alerts/${encodeURIComponent(alertId)}/ack`,
        locale,
        { method: "POST", csrf, idempotencyKey: key },
      );
    },
    listClinicAudit(locale: Locale, signal?: AbortSignal) {
      return callJson<{ items: AuditEntry[]; generated_at: string }>(
        `/api/v1/clinics/${encodeURIComponent(clinicId)}/audit?branch_id=${encodeURIComponent(branchId)}`,
        locale,
        { signal },
      );
    },
    getAdminOverview(locale: Locale, signal?: AbortSignal) {
      return callJson<AdminOverviewResponse>("/api/v1/admin/overview", locale, { signal });
    },
    getAdminHealth(locale: Locale, signal?: AbortSignal) {
      return callJson<AdminHealthResponse>("/api/v1/admin/health", locale, { signal });
    },
    listFlags(locale: Locale, signal?: AbortSignal) {
      return callJson<{ items: FeatureFlagItem[]; generated_at: string }>("/api/v1/admin/settings/flags", locale, { signal });
    },
    upsertFlag(
      locale: Locale,
      body: { key: string; enabled: boolean; clinic_id?: string | null; reason: string; requested_by?: string },
      csrf: string,
      key: string,
      version?: number,
    ) {
      return callJson<{ flag: FeatureFlagItem }>("/api/v1/admin/settings/flags", locale, {
        method: "PUT",
        body,
        csrf,
        idempotencyKey: key,
        ifMatch: version,
      });
    },
    listAdminAudit(locale: Locale, ticketId?: string, signal?: AbortSignal) {
      const tail = ticketId ? `?ticket_id=${encodeURIComponent(ticketId)}` : "";
      return callJson<{ items: AuditEntry[]; scoped_grant_id: string | null }>(`/api/v1/admin/audit${tail}`, locale, { signal });
    },
    listAdminUsers(locale: Locale, q?: string, signal?: AbortSignal) {
      const tail = q ? `?q=${encodeURIComponent(q)}` : "";
      return callJson<{ items: MaskedUserItem[]; generated_at: string }>(`/api/v1/admin/users${tail}`, locale, { signal });
    },
  };
}
