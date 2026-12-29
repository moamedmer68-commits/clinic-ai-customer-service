import type { Labels, Workplace } from "../workplace-grants/api";
import type { Locale } from "../../ui/locale/messages";

export type Scope = Pick<Workplace, "clinic_id" | "branch_id">;
export type Rule = { weekday: number; opens: string; closes: string; valid_from: string; valid_until: string | null };
export type Assignment = {
  id: string; doctor_id: string; labels: Labels; rules: Rule[]; services?: { id: string; labels: Labels }[];
};
export type Hours = { revision: number; zone: string; assignments: Assignment[]; branch_labels: Labels };
export type Slot = {
  id: string; doctor_id: string; doctor_labels?: Labels; starts_at: string; ends_at: string; tz: string;
  slot_version: number; pricing_id: string; price_version: number; amount_minor: number; currency: string; policy_version: number;
};
export type Slots = { items: Slot[]; branch_labels: Labels; service_labels: Labels; doctor_labels?: Labels };
export type ExceptionKind = "emergency" | "closure" | "extra_hours";
export type ExceptionInput = {
  kind: ExceptionKind; starts_local: string; ends_local: string; reason_code: string;
  starts_offset?: string; ends_offset?: string; assignment_id?: string;
};
export type Impact = {
  preview_id: string; affected_count: number; revision: number; counts: Record<string, number>; unavailable?: boolean;
};
export type Case = { id: string; visit_status: string; owner_id: string; required_action: string };
export type Exception = {
  id: string; kind: ExceptionKind; starts_at: string; ends_at: string; reason_code: string; reopened_at?: string | null;
  cases?: Case[]; notification_status?: string; assignment_id?: string | null;
};
type Exceptions = { items: Exception[]; revision: number };

export class SchedulingError extends Error {
  constructor(readonly status: number, readonly code: string, readonly details?: {
    field?: string; offsets?: string[]; starts_offsets?: string[]; ends_offsets?: string[];
  }) {
    super(code);
  }
}

const base = ({ clinic_id, branch_id }: Scope) =>
  "/api/v1/clinics/" + encodeURIComponent(clinic_id) + "/branches/" + encodeURIComponent(branch_id);
type Options = { signal?: AbortSignal; csrf?: string; revision?: number; key?: string; body?: unknown; method?: string };

async function request<T>(url: string, locale: Locale, options: Options = {}): Promise<T> {
  const headers = new Headers({ Accept: "application/json", "Accept-Language": locale });
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (options.csrf) headers.set("X-CSRF-Token", options.csrf);
  if (options.key) headers.set("Idempotency-Key", options.key);
  if (options.revision !== undefined) headers.set("If-Match", '"' + options.revision + '"');
  const response = await fetch(url, {
    method: options.method ?? "GET", credentials: "same-origin", cache: "no-store", headers,
    signal: options.signal, body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (!response.ok) {
    const value = await response.json().catch(() => null);
    const error = value?.error;
    throw new SchedulingError(response.status, error?.code ?? "unavailable", error?.details ?? error);
  }
  return await response.json() as T;
}

export const schedulingApi = {
  hours: (scope: Scope, locale: Locale, signal: AbortSignal) =>
    request<Hours>(base(scope) + "/hours", locale, { signal }),
  saveHours: (scope: Scope, locale: Locale, csrf: string, revision: number, body: {
    assignment_id: string; zone: string; rules: Rule[];
  }) => request<{ revision: number }>(base(scope) + "/hours", locale, {
    method: "PUT", body, csrf, revision, key: crypto.randomUUID(),
  }),
  slots: (scope: Scope, locale: Locale, service: string, start: string, end: string, signal: AbortSignal) =>
    request<Slots>(base(scope) + "/slots?" + new URLSearchParams({ service_id: service, start_date: start, end_date: end }),
      locale, { signal }),
  exceptions: (scope: Scope, locale: Locale, signal?: AbortSignal) =>
    request<Exceptions>(base(scope) + "/exceptions", locale, { signal }),
  preview: (scope: Scope, locale: Locale, csrf: string, input: ExceptionInput) =>
    request<Impact>(base(scope) + "/exceptions/preview", locale, { method: "POST", body: input, csrf }),
  commit: (scope: Scope, locale: Locale, csrf: string, revision: number, key: string, body: ExceptionInput & { preview_id: string }) =>
    request<Exception>(base(scope) + "/exceptions", locale, { method: "POST", body, csrf, revision, key }),
  reopen: (scope: Scope, locale: Locale, csrf: string, revision: number, key: string, item: Exception) =>
    request<Exception>(base(scope) + "/exceptions/" + encodeURIComponent(item.id) + "/reopen",
      locale, { method: "POST", body: item.assignment_id ? { assignment_id: item.assignment_id } : {}, csrf, revision, key }),
};
