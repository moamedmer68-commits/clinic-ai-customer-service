import type { Locale } from "../../ui/locale/messages";

const CSRF_KEY = "caredesk_v1_csrf";

export function readCsrfToken(): string {
  try {
    return sessionStorage.getItem(CSRF_KEY) ?? "";
  } catch {
    return "";
  }
}

export class DelegationApiError extends Error {
  status: number;
  code: string;
  currentTerms?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, currentTerms?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.currentTerms = currentTerms;
  }
}

export interface BilingualLabels {
  ar: string;
  en: string;
}

export interface AvailabilityLink {
  clinic_id: string;
  clinic_slug: string;
  clinic_labels: BilingualLabels;
  branch_id: string;
  branch_labels: BilingualLabels;
  service_id: string;
  service_labels: BilingualLabels;
  amount_minor: number | null;
  currency: string | null;
  availability_path: string;
}

export interface FavoriteDoctor {
  id: string;
  version: number;
  doctor_id: string;
  doctor_labels: BilingualLabels;
  gender: string | null;
  specializations: Array<{ code: string; ar: string; en: string }>;
  availability_links: AvailabilityLink[];
  saved_at: string;
}

export interface FavoritesResponse {
  subject_user_id: string;
  patient_id: string;
  items: FavoriteDoctor[];
  generated_at: string;
}

export type DelegationRight = "view" | "book" | "reschedule" | "cancel";
export type DelegationAuthority = "parent_guardian" | "caregiver" | "family_member" | "power_of_attorney";
export type DelegationStatus = "pending_review" | "active" | "declined" | "revoked" | "expired";

export interface ActingUser {
  user_id: string;
  patient_id?: string;
  display_name: string;
}

export interface DelegationGrant {
  id: string;
  version: number;
  patient_id: string;
  beneficiary_name: string | null;
  delegate_id: string;
  delegate_name: string | null;
  requested_by: string;
  role_for_caller: "beneficiary" | "delegate" | "reviewer";
  acting_user: ActingUser;
  authority: DelegationAuthority;
  rights: DelegationRight[];
  permitted_actions: DelegationRight[];
  can_book_now: boolean;
  evidence_file_id: string;
  status: DelegationStatus;
  reason_code: string | null;
  valid_from: string;
  expires_at: string;
  reviewed_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface DelegationsResponse {
  acting_user: ActingUser;
  granted: DelegationGrant[];
  received: DelegationGrant[];
  generated_at: string;
}

export interface DelegatedReceipt {
  id: string;
  version: number;
  status: string;
  public_reference: string;
  clinic_id: string;
  branch_id: string;
  slot_id: string;
  doctor_id: string;
  service_id: string;
  patient_id: string;
  patient_name: string;
  starts_at: string;
  ends_at: string;
  tz: string;
  amount_minor: number | null;
  currency: string;
  policy_version: number;
  price_version: number | null;
  clinic_labels: BilingualLabels;
  branch_labels: BilingualLabels;
  doctor_labels: BilingualLabels;
  service_labels: BilingualLabels;
  permitted_actions: string[];
}

export interface DelegatedAppointmentsResponse {
  delegation_id: string;
  authority: DelegationAuthority;
  acting_user: ActingUser;
  beneficiary_patient_id: string;
  beneficiary_name: string;
  delegation_rights: DelegationRight[];
  items: DelegatedReceipt[];
  generated_at: string;
}

export interface DelegatedBookingResponse {
  replayed?: boolean;
  delegation_id: string;
  authority: DelegationAuthority;
  acting_user: ActingUser;
  beneficiary_patient_id: string;
  beneficiary_name: string;
  permitted_actions: string[];
  delegation_rights: DelegationRight[];
  receipt: DelegatedReceipt;
}

export interface ReviewSlotInput {
  clinic_id: string;
  branch_id: string;
  slot_id: string;
  service_id: string;
  doctor_name_en: string;
  doctor_name_ar: string;
  clinic_name_en: string;
  clinic_name_ar: string;
  starts_at: string;
  ends_at: string;
  amount_minor: number;
  currency: string;
  policy_version: number;
  price_version: number;
}

function makeKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `k_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

async function request<T>(
  path: string,
  locale: Locale,
  init: RequestInit & { idempotencyKey?: string; ifMatch?: number; mutate?: boolean } = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": locale,
  };
  if (init.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (init.mutate) {
    const csrf = readCsrfToken();
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  if (init.idempotencyKey) {
    headers["Idempotency-Key"] = init.idempotencyKey;
  }
  if (init.ifMatch !== undefined) {
    headers["If-Match"] = `"${init.ifMatch}"`;
  }

  const response = await fetch(`/api/v1${path}`, {
    method: init.method ?? "GET",
    headers,
    body: init.body,
    credentials: "include",
    cache: "no-store",
    signal: init.signal,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = payload?.error ?? {};
    throw new DelegationApiError(
      response.status,
      String(err.code ?? "unavailable"),
      String(err.message ?? ""),
      payload?.current_terms,
    );
  }
  return payload as T;
}

export const delegationApi = {
  listFavorites(locale: Locale, signal?: AbortSignal) {
    return request<FavoritesResponse>("/me/favorites", locale, { signal });
  },
  putFavorite(doctorId: string, locale: Locale) {
    return request<{ created: boolean; favorite: FavoriteDoctor }>(
      `/me/favorites/${encodeURIComponent(doctorId)}`,
      locale,
      { method: "PUT", mutate: true },
    );
  },
  deleteFavorite(doctorId: string, locale: Locale) {
    return request<void>(`/me/favorites/${encodeURIComponent(doctorId)}`, locale, {
      method: "DELETE",
      mutate: true,
    });
  },
  listDelegations(locale: Locale, signal?: AbortSignal) {
    return request<DelegationsResponse>("/me/delegations", locale, { signal });
  },
  createDelegation(
    body: {
      beneficiary_patient_id?: string;
      delegate_user_id?: string;
      authority: DelegationAuthority;
      rights: DelegationRight[];
      evidence_file_id: string;
      valid_from: string;
      expires_at: string;
    },
    locale: Locale,
    idempotencyKey = makeKey(),
  ) {
    return request<{ delegation: DelegationGrant }>("/me/delegations", locale, {
      method: "POST",
      body: JSON.stringify(body),
      mutate: true,
      idempotencyKey,
    });
  },
  revokeDelegation(delegationId: string, locale: Locale) {
    return request<void>(`/me/delegations/${encodeURIComponent(delegationId)}`, locale, {
      method: "DELETE",
      mutate: true,
    });
  },
  listDelegatedAppointments(delegationId: string, locale: Locale, signal?: AbortSignal) {
    return request<DelegatedAppointmentsResponse>(
      `/me/delegations/${encodeURIComponent(delegationId)}/appointments`,
      locale,
      { signal },
    );
  },
  bookDelegatedAppointment(
    clinicId: string,
    branchId: string,
    body: {
      delegation_id: string;
      beneficiary_patient_id: string;
      slot_id: string;
      service_id: string;
      expected_amount_minor: number;
      expected_policy_version: number;
      expected_starts_at: string;
      expected_ends_at: string;
      expected_price_version: number;
      source?: "online" | "assisted";
    },
    locale: Locale,
    idempotencyKey = makeKey(),
  ) {
    return request<DelegatedBookingResponse>(
      `/clinics/${encodeURIComponent(clinicId)}/branches/${encodeURIComponent(branchId)}/delegated-appointments`,
      locale,
      {
        method: "POST",
        body: JSON.stringify(body),
        mutate: true,
        idempotencyKey,
      },
    );
  },
  cancelDelegatedAppointment(
    delegationId: string,
    appointmentId: string,
    version: number,
    locale: Locale,
  ) {
    return request<DelegatedBookingResponse>(
      `/me/delegations/${encodeURIComponent(delegationId)}/appointments/${encodeURIComponent(appointmentId)}/cancel`,
      locale,
      {
        method: "POST",
        body: JSON.stringify({ reason_code: "delegated_cancel" }),
        mutate: true,
        ifMatch: version,
      },
    );
  },
};

export function formatMoney(minor: number | null, currency: string | null, locale: Locale): string {
  if (minor === null || minor === undefined) return "";
  const amount = (minor / 100).toFixed(2);
  const code = (currency || "EGP").trim();
  return locale === "ar-EG" ? `${amount} ج.م` : `${code} ${amount}`;
}

export function formatDateTime(iso: string, locale: Locale): string {
  try {
    return new Intl.DateTimeFormat(locale, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Africa/Cairo",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}
