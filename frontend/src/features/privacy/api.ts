import type { Locale } from "../../ui/locale/messages";

export interface ConsentPurposeItem {
  purpose: string;
  required: boolean;
  labels: { ar: string; en: string };
  descriptions: { ar: string; en: string };
  decision: "granted" | "withdrawn";
  policy_version: string;
  effective_at: string | null;
}

export interface ConsentsPayload {
  subject_user_id: string;
  patient_id: string;
  required_purposes: ConsentPurposeItem[];
  optional_purposes: ConsentPurposeItem[];
  history: Array<{
    id: string;
    purpose: string;
    policy_version: string;
    decision: string;
    effective_at: string;
  }>;
}

export interface ErasureLedgerRow {
  id: string;
  copy_path: string;
  copy_state: string;
  owner_role: string;
  hold_id: string | null;
  next_review_at: string | null;
  reason: string;
}

export interface RetainedHoldItem {
  hold_id: string;
  resource_type: string;
  resource_id: string;
  authority_ref: string;
  scope_reason: string;
  review_at: string;
  explanation_en: string;
  explanation_ar: string;
}

export interface PrivacyRequestItem {
  id: string;
  version: number;
  public_reference: string;
  user_id: string;
  patient_id: string | null;
  kind: "export" | "correction" | "erasure";
  status: string;
  details: Record<string, unknown>;
  due_at: string;
  verified_at: string | null;
  result_file_id: string | null;
  download_available: boolean;
  download_expires_at: string | null;
  download_consumed_at: string | null;
  partial_result: {
    active_visits_protected?: number;
    care_continuity_en?: string;
    care_continuity_ar?: string;
    credentials_revoked?: boolean;
    reminders_disabled?: boolean;
    retained_items?: RetainedHoldItem[];
  };
  decision_reason: string | null;
  appeal_path: string;
  reviewer_id: string | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
  erasure_ledger: ErasureLedgerRow[];
  active_legal_holds_count?: number;
  active_visits_count?: number;
}

export interface LegalHoldItem {
  id: string;
  version: number;
  clinic_id: string | null;
  subject_user_id: string | null;
  resource_type: string;
  resource_id: string;
  authority_ref: string;
  scope_reason: string;
  authorized_by: string;
  active: boolean;
  review_at: string;
  released_at: string | null;
  release_reason: string | null;
  created_at: string;
}

export interface RetentionRuleItem {
  id: string;
  clinic_id: string | null;
  class: string;
  purpose: string;
  days: number | null;
  disposition: string;
  d04_approved: boolean;
  valid_from: string;
  valid_until: string | null;
}

export interface PrivacyAuditItem {
  id: string;
  created_at: string;
  actor_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  result: string;
  reason_code: string | null;
  request_id: string;
}

export class PrivacyApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function makeKey(prefix: string): string {
  const rand = typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID().replace(/-/g, "")
    : `${Date.now()}${Math.random().toString(16).slice(2, 10)}`;
  return `${prefix}_${rand}`.slice(0, 120);
}

async function requestJson<T>(
  path: string,
  locale: Locale,
  init: {
    method?: string;
    body?: unknown;
    csrf?: string;
    idempotencyPrefix?: string;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": locale,
  };
  if (init.body !== undefined) headers["Content-Type"] = "application/json";
  if (init.csrf) headers["X-CSRF-Token"] = init.csrf;
  if (init.idempotencyPrefix) headers["Idempotency-Key"] = makeKey(init.idempotencyPrefix);

  const response = await fetch(path, {
    method: init.method ?? "GET",
    credentials: "include",
    headers,
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    signal: init.signal,
  });
  const text = await response.text();
  const parsed = text ? JSON.parse(text) : {};
  if (!response.ok) {
    const err = parsed?.error ?? {};
    throw new PrivacyApiError(
      response.status,
      String(err.code ?? "unavailable"),
      String(err.message ?? response.statusText),
    );
  }
  return parsed as T;
}

export const privacyApi = {
  getConsents(locale: Locale, signal?: AbortSignal) {
    return requestJson<ConsentsPayload>("/api/v1/me/consents", locale, { signal });
  },
  recordConsent(
    locale: Locale,
    csrf: string,
    body: { purpose: string; decision: "granted" | "withdrawn"; policy_version: string },
  ) {
    return requestJson("/api/v1/me/consents", locale, {
      method: "POST",
      body,
      csrf,
      idempotencyPrefix: "consent",
    });
  },
  correctContact(
    locale: Locale,
    csrf: string,
    body: { phone?: string | null; display_name?: string | null; reason: string },
  ) {
    return requestJson<{ request_reference: string; corrected_fields: string[] }>(
      "/api/v1/me/contact-correction",
      locale,
      { method: "POST", body, csrf, idempotencyPrefix: "contact" },
    );
  },
  listMyRequests(locale: Locale, signal?: AbortSignal) {
    return requestJson<{ items: PrivacyRequestItem[] }>("/api/v1/me/privacy-requests", locale, { signal });
  },
  createRequest(locale: Locale, csrf: string, body: { kind: "export" | "erasure"; note?: string }) {
    return requestJson<{ privacy_request: PrivacyRequestItem }>("/api/v1/me/privacy-requests", locale, {
      method: "POST",
      body,
      csrf,
      idempotencyPrefix: "preq",
    });
  },
  downloadExport(fileId: string, locale: Locale) {
    return requestJson<{ file_id: string; public_reference: string; consumed_at: string; archive: Record<string, unknown> }>(
      `/api/v1/files/${encodeURIComponent(fileId)}`,
      locale,
    );
  },
  reissueExport(requestId: string, locale: Locale, csrf: string) {
    return requestJson<{ privacy_request: PrivacyRequestItem }>(
      `/api/v1/me/privacy-requests/${encodeURIComponent(requestId)}/reissue`,
      locale,
      { method: "POST", csrf, idempotencyPrefix: "reissue" },
    );
  },
  verifyStepUp(locale: Locale, csrf: string, code: string) {
    return requestJson<{ verified: boolean }>("/api/v1/auth/mfa/verify", locale, {
      method: "POST",
      body: { code },
      csrf,
    });
  },
  adminListRequests(locale: Locale, signal?: AbortSignal) {
    return requestJson<{ items: PrivacyRequestItem[] }>("/api/v1/admin/privacy/requests", locale, { signal });
  },
  adminApplyDecision(
    requestId: string,
    locale: Locale,
    csrf: string,
    body: { decision: "approve" | "defer" | "reject"; reason: string },
  ) {
    return requestJson<{ privacy_request: PrivacyRequestItem }>(
      `/api/v1/admin/privacy/${encodeURIComponent(requestId)}/decision`,
      locale,
      { method: "POST", body, csrf, idempotencyPrefix: "pdec" },
    );
  },
  adminListHolds(locale: Locale, signal?: AbortSignal) {
    return requestJson<{ items: LegalHoldItem[] }>("/api/v1/admin/privacy/holds?include_released=true", locale, { signal });
  },
  adminCreateHold(
    locale: Locale,
    csrf: string,
    body: {
      resource_type: string;
      resource_id: string;
      authority_ref: string;
      scope_reason: string;
      review_at: string;
    },
  ) {
    return requestJson<{ legal_hold: LegalHoldItem }>("/api/v1/admin/privacy/holds", locale, {
      method: "POST",
      body,
      csrf,
      idempotencyPrefix: "hold",
    });
  },
  adminReleaseHold(holdId: string, locale: Locale, csrf: string, release_reason: string) {
    return requestJson<{ legal_hold: LegalHoldItem }>(
      `/api/v1/admin/privacy/holds/${encodeURIComponent(holdId)}/release`,
      locale,
      { method: "POST", body: { release_reason }, csrf, idempotencyPrefix: "hrel" },
    );
  },
  adminListRetentionRules(locale: Locale, signal?: AbortSignal) {
    return requestJson<{
      d04_production_purge_blocked: boolean;
      d04_notice_en: string;
      d04_notice_ar: string;
      items: RetentionRuleItem[];
    }>("/api/v1/admin/privacy/retention-rules", locale, { signal });
  },
  adminCreateRetentionRule(
    locale: Locale,
    csrf: string,
    body: {
      class: string;
      purpose: string;
      days: number;
      disposition: string;
      valid_from: string;
      valid_until?: string | null;
    },
  ) {
    return requestJson<{ retention_rule: RetentionRuleItem }>("/api/v1/admin/privacy/retention-rules", locale, {
      method: "POST",
      body,
      csrf,
      idempotencyPrefix: "ret",
    });
  },
  adminReplayTombstones(locale: Locale, csrf: string) {
    return requestJson<{
      replayed_tombstones: number;
      files_repurged: number;
      exports_rewiped: number;
      retained_under_hold: Array<{ resource_type: string; resource_id: string; authority_ref: string }>;
    }>("/api/v1/admin/privacy/tombstones/replay", locale, { method: "POST", body: {}, csrf });
  },
  adminListAudit(locale: Locale, signal?: AbortSignal) {
    return requestJson<{ items: PrivacyAuditItem[] }>("/api/v1/admin/privacy/audit", locale, { signal });
  },
};
