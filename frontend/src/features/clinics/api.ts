import type { Locale } from "../../ui/locale/messages";

export type Labels = { ar: string; en: string };

export type PreviewService = {
  service_id: string;
  consultation_type: string;
  channel: string;
  labels: Labels;
  minutes: number;
  buffer_before: number;
  buffer_after: number;
  price: {
    id: string;
    amount_minor: number;
    currency: string;
    valid_from: string;
    valid_until: string | null;
  };
};

export type PreviewDoctor = {
  doctor_id: string;
  assignment_id: string;
  name: string;
  labels: Labels;
  gender: string | null;
  photo_key: string | null;
  specializations: { code: string; ar: string; en: string; is_primary: boolean }[];
  qualifications: { title: string; institution: string; year: number }[];
  services: PreviewService[];
};

export type PreviewBranch = {
  id: string;
  code: string | null;
  name: string;
  labels: Labels;
  area: { code: string; ar: string; en: string } | null;
  public_phone: string | null;
  tz: string;
  approved_revision: number | null;
  doctors: PreviewDoctor[];
};

export type PublicClinicPreview = {
  clinic_id: string;
  slug: string | null;
  name: string;
  labels: Labels;
  policy_version: number;
  booking_allowed: boolean;
  branches: PreviewBranch[];
};

export type VerificationItem = {
  id: string;
  clinic_id: string | null;
  branch_id: string | null;
  branch_revision: number | null;
  doctor_id: string | null;
  status: string;
  reason_code: string | null;
  submitted_at?: string;
  expires_at: string | null;
  revision: number;
};

export type ApplicationSummary = {
  clinic_id: string;
  slug: string | null;
  name_ar: string;
  name_en: string;
  status: string;
  verifications: VerificationItem[];
};

export type ImportPreviewResult = {
  accepted_count: number;
  quarantined_count: number;
  accepted: { row_index: number; doctor_id: string; start_time: string; end_time: string }[];
  quarantined: { row_index: number; reason_code: string }[];
};

export type ContinuityList = {
  clinic_id: string;
  clinic_status: string;
  booking_allowed: boolean;
  items: {
    id: string;
    branch_id: string;
    doctor_id: string;
    patient_ref: string;
    scheduled_at: string;
    status: string;
  }[];
};

export class DirectoryApiError extends Error {
  constructor(readonly status: number, readonly code: string) {
    super(code);
  }
}

type Auth = { locale: Locale; csrf: string };

async function request<T>(
  path: string,
  locale: Locale,
  options: { method?: string; body?: unknown; csrf?: string; key?: string; revision?: number; signal?: AbortSignal } = {},
): Promise<T> {
  const headers = new Headers({ "Accept-Language": locale, Accept: "application/json" });
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (options.csrf) headers.set("X-CSRF-Token", options.csrf);
  if (options.key) headers.set("Idempotency-Key", options.key);
  if (options.revision !== undefined) headers.set("If-Match", '"' + options.revision + '"');
  const response = await fetch("/api/v1" + path, {
    method: options.method ?? "GET",
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    headers,
    credentials: "same-origin",
    cache: "no-store",
    signal: options.signal,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { error?: { code?: string } } | null;
    throw new DirectoryApiError(response.status, payload?.error?.code ?? "unavailable");
  }
  return (await response.json()) as T;
}

export const directoryApi = {
  listApplications: (locale: Locale, signal?: AbortSignal) =>
    request<{ items: ApplicationSummary[] }>("/applications", locale, { signal }),
  submitApplication: (auth: Auth, key: string, body: Record<string, unknown>) =>
    request<{ clinic_id: string; branch_id: string; status: string }>("/applications", auth.locale, {
      method: "POST",
      csrf: auth.csrf,
      key,
      body,
    }),
  listQueue: (locale: Locale, signal?: AbortSignal) =>
    request<{ items: VerificationItem[] }>("/admin/verifications", locale, { signal }),
  decideVerification: (
    auth: Auth,
    verificationId: string,
    revision: number,
    key: string,
    body: { decision: "approved" | "declined" | "renewal_required"; reason_code: string },
  ) =>
    request<VerificationItem>("/admin/verifications/" + encodeURIComponent(verificationId) + "/decision", auth.locale, {
      method: "POST",
      csrf: auth.csrf,
      key,
      revision,
      body,
    }),
  controlClinic: (
    auth: Auth,
    clinicId: string,
    key: string,
    body: { action: "suspend" | "reopen" | "disable_publish" | "enable_publish"; reason_code: string },
  ) =>
    request<{ clinic_id: string; status: string; published: boolean }>(
      "/admin/clinics/" + encodeURIComponent(clinicId) + "/status",
      auth.locale,
      { method: "POST", csrf: auth.csrf, key, body },
    ),
  previewImport: (auth: Auth, clinicId: string, branchId: string, rows: Record<string, unknown>[]) =>
    request<ImportPreviewResult>(
      "/clinics/" + encodeURIComponent(clinicId) + "/branches/" + encodeURIComponent(branchId) + "/schedule-imports/preview",
      auth.locale,
      { method: "POST", csrf: auth.csrf, body: { rows } },
    ),
  publicPreview: (clinicId: string, locale: Locale, signal?: AbortSignal) =>
    request<PublicClinicPreview>("/clinics/" + encodeURIComponent(clinicId) + "/preview", locale, { signal }),
  continuity: (clinicId: string, locale: Locale, signal?: AbortSignal) =>
    request<ContinuityList>("/clinics/" + encodeURIComponent(clinicId) + "/continuity", locale, { signal }),
};
