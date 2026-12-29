import type { Labels } from "../workplace-grants/api";
import type { Locale } from "../../ui/locale/messages";
import type { Slot, Slots } from "../scheduling/api";

export type VisitStatus =
  | "held"
  | "confirmed"
  | "checked_in"
  | "in_service"
  | "completed"
  | "cancelled"
  | "expired"
  | "no_show"
  | "rescheduled";

export type HistoryEntry = {
  sequence: number;
  from_status: VisitStatus | null;
  to_status: VisitStatus;
  reason_code: string;
  at: string;
};

export type TermsSnapshot = {
  slot_id?: string;
  slot_version?: number;
  doctor_id?: string;
  service_id?: string;
  starts_at?: string;
  ends_at?: string;
  tz?: string;
  pricing_id?: string;
  price_version?: number;
  amount_minor?: number;
  currency?: string;
  policy_version: number;
  cancellation_fee_minor?: number;
  free_before_start?: boolean;
  clinic_labels?: Labels;
  branch_labels?: Labels;
  doctor_labels?: Labels;
  service_labels?: Labels;
};

export type VisitReceipt = {
  id: string;
  version: number;
  status: VisitStatus;
  current_status?: VisitStatus;
  current_version?: number;
  public_reference: string;
  clinic_id: string;
  branch_id: string;
  slot_id: string;
  doctor_id: string;
  service_id: string;
  patient_id: string;
  clinic_patient_id: string;
  patient_name: string;
  starts_at: string;
  ends_at: string;
  tz: string;
  pricing_id: string;
  price_version: number;
  amount_minor: number;
  currency: string;
  policy_version: number;
  current_clinic_policy_version: number;
  source: "online" | "phone" | "walk_in" | "assisted";
  hold_expires_at: string | null;
  previous_id: string | null;
  successor_id: string | null;
  clinic_labels: Labels;
  branch_labels: Labels;
  doctor_labels: Labels;
  service_labels: Labels;
  permitted_actions: ("confirm" | "reschedule" | "cancel")[];
  history: HistoryEntry[];
};

export type CommandResult = {
  replayed?: boolean;
  status_code: number;
  receipt: VisitReceipt;
};

export type LookupResult = {
  operation: string;
  status_code: number;
  resource_id: string;
  receipt: VisitReceipt;
};

export class BookingApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly currentTerms?: TermsSnapshot,
  ) {
    super(message);
  }
}

const branchBase = (clinicId: string, branchId: string) =>
  `/api/v1/clinics/${encodeURIComponent(clinicId)}/branches/${encodeURIComponent(branchId)}`;

type ReqOpts = {
  method?: string;
  body?: unknown;
  csrf?: string;
  idempotencyKey?: string;
  revision?: number;
  signal?: AbortSignal;
};

async function request<T>(url: string, locale: Locale, opts: ReqOpts = {}): Promise<T> {
  const headers = new Headers({ Accept: "application/json", "Accept-Language": locale });
  if (opts.body !== undefined) headers.set("Content-Type", "application/json");
  if (opts.csrf) headers.set("X-CSRF-Token", opts.csrf);
  if (opts.idempotencyKey) headers.set("Idempotency-Key", opts.idempotencyKey);
  if (opts.revision !== undefined) headers.set("If-Match", `"${opts.revision}"`);

  const response = await fetch(url, {
    method: opts.method ?? "GET",
    credentials: "same-origin",
    cache: "no-store",
    headers,
    signal: opts.signal,
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new BookingApiError(
      response.status,
      payload?.error?.code ?? "unavailable",
      payload?.error?.message ?? "Booking service unavailable",
      payload?.current_terms,
    );
  }
  return payload as T;
}

export function termsBodyFromSlot(slot: Slot, serviceId: string, source: "online" | "assisted" = "online") {
  return {
    slot_id: slot.id,
    doctor_id: slot.doctor_id,
    service_id: serviceId,
    expected_slot_version: slot.slot_version,
    expected_starts_at: slot.starts_at,
    expected_pricing_id: slot.pricing_id,
    expected_price_version: slot.price_version,
    expected_amount_minor: slot.amount_minor,
    expected_currency: slot.currency,
    expected_policy_version: slot.policy_version,
    agreed_to_terms: true,
    source,
  };
}

export const bookingApi = {
  slots: (clinicId: string, branchId: string, serviceId: string, start: string, end: string, locale: Locale, signal?: AbortSignal) =>
    request<Slots>(
      `${branchBase(clinicId, branchId)}/slots?` +
        new URLSearchParams({ service_id: serviceId, start_date: start, end_date: end }),
      locale,
      { signal },
    ),
  visit: (appointmentId: string, locale: Locale, signal?: AbortSignal) =>
    request<VisitReceipt>(`/api/v1/visits/${encodeURIComponent(appointmentId)}`, locale, { signal }),
  book: (clinicId: string, branchId: string, body: Record<string, unknown>, locale: Locale, csrf: string, key: string) =>
    request<CommandResult>(`${branchBase(clinicId, branchId)}/appointments`, locale, {
      method: "POST",
      body,
      csrf,
      idempotencyKey: key,
    }),
  hold: (clinicId: string, branchId: string, body: Record<string, unknown>, locale: Locale, csrf: string, key: string) =>
    request<CommandResult>(`${branchBase(clinicId, branchId)}/holds`, locale, {
      method: "POST",
      body,
      csrf,
      idempotencyKey: key,
    }),
  confirmHold: (
    clinicId: string,
    branchId: string,
    appointmentId: string,
    body: Record<string, unknown>,
    locale: Locale,
    csrf: string,
    revision: number,
    key: string,
  ) =>
    request<CommandResult>(
      `${branchBase(clinicId, branchId)}/appointments/${encodeURIComponent(appointmentId)}/confirm`,
      locale,
      { method: "POST", body, csrf, revision, idempotencyKey: key },
    ),
  reschedule: (
    clinicId: string,
    branchId: string,
    appointmentId: string,
    body: Record<string, unknown>,
    locale: Locale,
    csrf: string,
    revision: number,
    key: string,
  ) =>
    request<CommandResult>(
      `${branchBase(clinicId, branchId)}/appointments/${encodeURIComponent(appointmentId)}/reschedule`,
      locale,
      { method: "POST", body, csrf, revision, idempotencyKey: key },
    ),
  cancel: (
    clinicId: string,
    branchId: string,
    appointmentId: string,
    body: { reason_code: string; expected_policy_version: number },
    locale: Locale,
    csrf: string,
    revision: number,
    key: string,
  ) =>
    request<CommandResult>(
      `${branchBase(clinicId, branchId)}/appointments/${encodeURIComponent(appointmentId)}/cancel`,
      locale,
      { method: "POST", body, csrf, revision, idempotencyKey: key },
    ),
  lookup: (
    clinicId: string,
    branchId: string,
    operation: string,
    idempotencyKey: string,
    locale: Locale,
    csrf: string,
  ) =>
    request<LookupResult>("/api/v1/operations/lookup", locale, {
      method: "POST",
      body: { clinic_id: clinicId, branch_id: branchId, operation, idempotency_key: idempotencyKey },
      csrf,
    }),
};
