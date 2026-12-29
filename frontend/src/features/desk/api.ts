import type { Locale } from "../../ui/locale/messages";

export interface BilingualLabels {
  ar: string;
  en: string;
}

export interface QueueEntry {
  id: string;
  version: number;
  doctor_id: string;
  doctor_labels: BilingualLabels;
  local_day: string;
  number: number;
  display_token: string;
  status: "waiting" | "called" | "serving" | "done" | "left";
  delay_minutes: number;
  called_at: string | null;
  served_at: string | null;
  estimated_at: string | null;
  appointment_id?: string;
  appointment_status?: string;
  appointment_version?: number;
  public_reference?: string;
  patient_name?: string;
  local_ref?: string;
  starts_at?: string;
}

export interface ShiftAppointment {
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
  clinic_patient_id: string;
  patient_name: string;
  patient_phone: string | null;
  local_ref: string;
  patient_status: string;
  starts_at: string;
  ends_at: string;
  tz: string;
  amount_minor: number | null;
  currency: string;
  policy_version: number;
  source: "online" | "phone" | "walk_in" | "assisted";
  clinic_labels: BilingualLabels;
  branch_labels: BilingualLabels;
  doctor_labels: BilingualLabels;
  service_labels: BilingualLabels;
  permitted_transitions: string[];
  grace_eligible_for_no_show: boolean;
  queue_entry: QueueEntry | null;
  invoice: {
    id: string;
    number: string;
    status: string;
    amount_minor: number;
    currency: string;
  } | null;
  history: Array<{
    sequence: number;
    from_status: string | null;
    to_status: string;
    reason_code: string;
    at: string;
  }>;
}

export interface BusyInterval {
  starts_at: string;
  ends_at: string;
  busy_from: string;
  busy_until: string;
  kind: "other_clinic_busy";
}

export interface ShiftCapabilities {
  can_desk: boolean;
  can_doctor: boolean;
  can_finance_collect: boolean;
  can_close: boolean;
  can_provisional_register: boolean;
}

export interface ShiftAgendaResponse {
  clinic_id: string;
  branch_id: string;
  clinic_labels: BilingualLabels;
  branch_labels: BilingualLabels;
  local_day: string;
  branch_clock_utc: string;
  tz: string;
  actor_id: string;
  actor_name: string;
  roles: string[];
  doctor_id: string | null;
  capabilities: ShiftCapabilities;
  items: ShiftAppointment[];
  busy_intervals: BusyInterval[];
}

export interface BranchPatient {
  id: string;
  patient_id: string;
  local_ref: string;
  display_name: string;
  phone: string | null;
  status: string;
  first_seen: string;
  branch_visit_count: number;
  recent_visits: Array<{
    id: string;
    public_reference: string;
    status: string;
    source: string;
    starts_at: string;
  }>;
}

export interface ShiftInvoice {
  id: string;
  version: number;
  clinic_id: string;
  branch_id: string;
  appointment_id: string | null;
  appointment_reference: string | null;
  patient_name: string | null;
  local_ref: string | null;
  doctor_labels: BilingualLabels | null;
  number: string;
  amount_minor: number;
  captured_minor: number;
  refunded_minor: number;
  net_paid_minor: number;
  balance_due_minor: number;
  currency: string;
  status: "issued" | "paid" | "void";
  issued_at: string;
  due_at: string;
  payments: Array<{
    id: string;
    method: string;
    provider: string;
    reference: string;
    amount_minor: number;
    currency: string;
    status: string;
    receipt_no: string | null;
    collected_by: string | null;
    collector_name: string | null;
    refund_of_payment_id: string | null;
    refund_reason: string | null;
    captured_at: string | null;
  }>;
}

export interface PaymentReceipt {
  id: string;
  receipt_no: string | null;
  invoice_id: string;
  invoice_number: string;
  invoice_status: string;
  invoice_total_minor: number;
  appointment_id: string | null;
  appointment_reference: string | null;
  patient_name: string | null;
  local_ref: string | null;
  clinic_labels: BilingualLabels;
  branch_labels: BilingualLabels;
  method: string;
  settlement_channel: "branch_cash_drawer" | "online_settlement";
  provider: string;
  reference: string;
  amount_minor: number;
  currency: string;
  status: string;
  collected_by: string | null;
  collector_name: string | null;
  captured_at: string | null;
  refunded_minor: number;
  refundable_minor: number;
  refunds: Array<{
    id: string;
    amount_minor: number;
    currency: string;
    reference: string;
    reason: string | null;
    recorded_by: string | null;
    recorded_by_name: string | null;
    captured_at: string | null;
  }>;
  reprint_side_effects: false;
}

export interface ReconciliationRecord {
  id: string;
  version: number;
  clinic_id: string;
  branch_id: string;
  local_day: string;
  currency: string;
  expected_minor: number;
  actual_minor: number;
  variance_minor: number;
  status: "interim" | "pending_approval" | "closed";
  locked: boolean;
  reason: string | null;
  closed_by: string;
  closed_by_name: string | null;
  approved_by: string | null;
  approved_by_name: string | null;
  approved_at: string | null;
  approval_reason: string | null;
  can_approve: boolean;
  created_at: string;
  updated_at: string;
}

export interface CloseSnapshot {
  clinic_id: string;
  branch_id: string;
  local_day: string;
  currency: string;
  snapshot_kind: "interim" | "pending_approval" | "closed";
  captured_cash_minor: number;
  cash_refunds_minor: number;
  cash_expenses_minor: number;
  expected_minor: number;
  receipt_count: number;
  refund_count: number;
  expense_count: number;
  expenses: Array<{
    id: string;
    category: string;
    reason: string;
    amount_minor: number;
    currency: string;
    recorded_by_name: string;
    status: string;
  }>;
  can_close: boolean;
  reconciliation: ReconciliationRecord | null;
}

export interface PublicSlotOption {
  id: string;
  doctor_id: string;
  service_id: string;
  doctor_labels?: BilingualLabels;
  service_labels?: BilingualLabels;
  starts_at: string;
  ends_at: string;
  amount_minor: number;
  currency: string;
  pricing_id: string;
  price_version: number;
  schedule_revision: number;
  policy_version: number;
}

export class ShiftApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function newIdempotencyKey(prefix: string): string {
  const rand = typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID().replace(/-/g, "")
    : `${Date.now()}_${Math.random().toString(36).slice(2, 12)}`;
  return `${prefix}_${rand}`.slice(0, 120);
}

async function callJson<T>(
  path: string,
  locale: Locale,
  opts: {
    method?: string;
    body?: unknown;
    csrf?: string;
    ifMatch?: number;
    idempotencyKey?: string;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": locale,
  };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (opts.csrf) headers["X-CSRF-Token"] = opts.csrf;
  if (opts.ifMatch !== undefined) headers["If-Match"] = `"${opts.ifMatch}"`;
  if (opts.idempotencyKey) headers["Idempotency-Key"] = opts.idempotencyKey;

  const response = await fetch(path, {
    method: opts.method ?? "GET",
    credentials: "include",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    signal: opts.signal,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = (payload as { error?: { code?: string; message?: string } }).error;
    throw new ShiftApiError(
      response.status,
      err?.code ?? "unavailable",
      err?.message ?? (locale === "ar-EG" ? "تعذر إتمام الطلب." : "Request could not be completed."),
    );
  }
  return payload as T;
}

export function makeShiftApi(clinicId: string, branchId: string) {
  const base = `/api/v1/clinics/${encodeURIComponent(clinicId)}/branches/${encodeURIComponent(branchId)}`;
  return {
    listAppointments(
      locale: Locale,
      params: { day?: string; doctor_id?: string; appointment_id?: string; status?: string; q?: string } = {},
      signal?: AbortSignal,
    ) {
      const qs = new URLSearchParams();
      if (params.day) qs.set("day", params.day);
      if (params.doctor_id) qs.set("doctor_id", params.doctor_id);
      if (params.appointment_id) qs.set("appointment_id", params.appointment_id);
      if (params.status) qs.set("status", params.status);
      if (params.q) qs.set("q", params.q);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<ShiftAgendaResponse>(`${base}/appointments${tail}`, locale, { signal });
    },

    searchPatients(
      locale: Locale,
      params: { q?: string; phone?: string } = {},
      signal?: AbortSignal,
    ) {
      const qs = new URLSearchParams();
      if (params.q) qs.set("q", params.q);
      if (params.phone) qs.set("phone", params.phone);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<{
        clinic_id: string;
        branch_id: string;
        shared_phone_merge_policy: string;
        items: BranchPatient[];
      }>(`${base}/patients${tail}`, locale, { signal });
    },

    registerProvisionalPatient(
      locale: Locale,
      body: { display_name: string; phone?: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; receipt: { id: string; local_ref: string; display_name: string } }>(
        `${base}/patients`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    listSlots(locale: Locale, params: { service_id?: string; start_date?: string; end_date?: string } = {}) {
      const qs = new URLSearchParams();
      if (params.service_id) qs.set("service_id", params.service_id);
      if (params.start_date) qs.set("start_date", params.start_date);
      if (params.end_date) qs.set("end_date", params.end_date);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<{ slots: PublicSlotOption[] }>(`${base}/slots${tail}`, locale);
    },

    createBooking(
      locale: Locale,
      body: Record<string, unknown>,
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; receipt: ShiftAppointment }>(
        `${base}/appointments`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    transitionAppointment(
      locale: Locale,
      appointmentId: string,
      body: { target_status: string; reason_code?: string; reason_note?: string },
      version: number,
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; appointment: ShiftAppointment }>(
        `${base}/appointments/${encodeURIComponent(appointmentId)}/transition`,
        locale,
        { method: "POST", body, ifMatch: version, csrf, idempotencyKey },
      );
    },

    listQueue(
      locale: Locale,
      params: { day?: string; doctor_id?: string; view?: "staff" | "public" } = {},
      signal?: AbortSignal,
    ) {
      const qs = new URLSearchParams();
      if (params.day) qs.set("day", params.day);
      if (params.doctor_id) qs.set("doctor_id", params.doctor_id);
      if (params.view) qs.set("view", params.view);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<{ local_day: string; view: "staff" | "public"; items: QueueEntry[] }>(
        `${base}/queue${tail}`,
        locale,
        { signal },
      );
    },

    callQueue(
      locale: Locale,
      entryId: string,
      body: { action: "call" | "delay" | "left"; delay_minutes?: number },
      version: number,
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; entry: QueueEntry }>(
        `${base}/queue/${encodeURIComponent(entryId)}/call`,
        locale,
        { method: "POST", body, ifMatch: version, csrf, idempotencyKey },
      );
    },

    listInvoices(locale: Locale, params: { day?: string; appointment_id?: string } = {}, signal?: AbortSignal) {
      const qs = new URLSearchParams();
      if (params.day) qs.set("day", params.day);
      if (params.appointment_id) qs.set("appointment_id", params.appointment_id);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<{ local_day: string; items: ShiftInvoice[] }>(`${base}/invoices${tail}`, locale, { signal });
    },

    createInvoice(
      locale: Locale,
      body: { appointment_id: string; amount_minor?: number; currency?: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; invoice: ShiftInvoice }>(
        `${base}/invoices`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    collectCash(
      locale: Locale,
      body: { invoice_id: string; amount_minor: number; currency: string; collector_reference: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; receipt: PaymentReceipt }>(
        `${base}/cash`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    getReceipt(locale: Locale, paymentId: string, signal?: AbortSignal) {
      return callJson<PaymentReceipt>(`${base}/receipts/${encodeURIComponent(paymentId)}`, locale, { signal });
    },

    refundCash(
      locale: Locale,
      paymentId: string,
      body: { amount_minor: number; reason: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; refund_id?: string; receipt: PaymentReceipt }>(
        `${base}/payments/${encodeURIComponent(paymentId)}/refund`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    recordExpense(
      locale: Locale,
      body: { local_day?: string; amount_minor: number; currency: string; category: string; reason: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; expense: { id: string } }>(
        `${base}/expenses`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    getClose(locale: Locale, params: { day?: string; currency?: string } = {}, signal?: AbortSignal) {
      const qs = new URLSearchParams();
      if (params.day) qs.set("day", params.day);
      if (params.currency) qs.set("currency", params.currency);
      const tail = qs.toString() ? `?${qs.toString()}` : "";
      return callJson<CloseSnapshot>(`${base}/close${tail}`, locale, { signal });
    },

    submitClose(
      locale: Locale,
      body: { local_day?: string; currency: string; actual_minor: number; reason?: string },
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; reconciliation: ReconciliationRecord }>(
        `${base}/close`,
        locale,
        { method: "POST", body, csrf, idempotencyKey },
      );
    },

    approveClose(
      locale: Locale,
      reconciliationId: string,
      body: { approval_reason: string },
      version: number,
      csrf: string,
      idempotencyKey: string,
    ) {
      return callJson<{ replayed: boolean; reconciliation: ReconciliationRecord }>(
        `${base}/close/${encodeURIComponent(reconciliationId)}/approve`,
        locale,
        { method: "POST", body, ifMatch: version, csrf, idempotencyKey },
      );
    },
  };
}
