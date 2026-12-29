import type { Locale } from "../../ui/locale/messages";
import type { Slot } from "../scheduling/api";
import type { Labels } from "../workplace-grants/api";
import { loadCsrf } from "../patient-portal/state";

export type Scope = { clinic: string; branch: string };
export type Entry = {
  id: string; version: number; service_id: string; earliest: string; latest: string; offer_until: string | null;
  status: "queued" | "offered" | "accepted" | "expired" | "declined" | "left";
};
export type Review = Omit<Slot, "id"> & {
  slot_id: string; service_id: string; clinic_labels: Labels; branch_labels: Labels; service_labels: Labels;
};
export type TurnStatus = "waiting" | "called" | "serving" | "done" | "left";
export type Turn = { number: number | null; people_ahead: number | null; status: TurnStatus | null; as_of: string };
export type QueueItem = { id: string; version: number; number: number; status: TurnStatus; delay_minutes: number };
export type Channel = "sms" | "email" | "web_push";
export type Purpose = "reminders" | "clinic_updates";
export type Preference = {
  purpose: Purpose; channel: Channel; enabled: boolean; locale: Locale;
  quiet_hours: { start: string; end: string } | null; version: number; verified: boolean;
};
export type Notice = {
  id: string; version: number; purpose?: Purpose | "credentials"; channel: Channel | "in_app";
  template: "waitlist_offer" | "queue_delay" | "visit_reminder" | "credential_expiry";
  status: "queued" | "delivered" | "skipped" | "exhausted" | "failed";
  attempts: number; reason?: string | null; read_at: string | null; deliver_at: string;
};
type Items<T> = {items: T[]};

export class UpdatesError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

type Options = { method?: string; body?: object; version?: number; key?: string; signal?: AbortSignal };

async function request<T>(path: string, locale: Locale, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = { "Accept-Language": locale };
  if (options.method) {
    headers["X-CSRF-Token"] = loadCsrf();
    if (options.body) headers["Content-Type"] = "application/json";
    if (options.version !== undefined) headers["If-Match"] = `"${options.version}"`;
    if (options.key) headers["Idempotency-Key"] = options.key;
  }
  const response = await fetch("/api/v1" + path, {
    headers, method: options.method, body: options.body && JSON.stringify(options.body),
    credentials: "same-origin", cache: "no-store", signal: options.signal,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new UpdatesError(response.status, payload?.error?.message ?? "");
  }
  return response.json();
}

const branch = (scope: Scope) => `/clinics/${scope.clinic}/branches/${scope.branch}`;
export const queueApi = {
  waiting: (scope: Scope, locale: Locale, signal: AbortSignal) =>
    request<Items<Entry>>(`${branch(scope)}/waitlist`, locale, {signal}),
  join: (scope: Scope, locale: Locale, body: {service_id: string; earliest: string; latest: string}, key: string) =>
    request<Entry>(`${branch(scope)}/waitlist`, locale, { method: "POST", body, key }),
  decide: (scope: Scope, locale: Locale, entry: Entry, decision: "accept" | "decline" | "leave") =>
    request<{entry: Entry; review: Review | null}>(`${branch(scope)}/waitlist/${entry.id}/${decision}`, locale,
      { method: "POST", version: entry.version }),
  turn: (visit: string, locale: Locale, signal: AbortSignal) =>
    request<Turn>(`/me/queue/${encodeURIComponent(visit)}`, locale, {signal}),
  branch: (scope: Scope, locale: Locale, signal: AbortSignal) =>
    request<Items<QueueItem> & {as_of: string}>(`${branch(scope)}/queue/events`, locale, {signal}),
  match: (scope: Scope, locale: Locale, slot: string) =>
    request<{outcome: "offered" | "already_offered" | "none"}>(`${branch(scope)}/waitlist/match`, locale,
      {method: "POST", body: {slot_id: slot}}),
  inbox: (locale: Locale, signal: AbortSignal) => request<Items<Notice>>("/me/notifications", locale, {signal}),
  read: (locale: Locale, notice: Notice) => request<Notice>(`/me/notifications/${notice.id}/read`, locale,
    {method: "POST", version: notice.version}),
  preferences: (locale: Locale, signal: AbortSignal) => request<Items<Preference>>("/me/notification-preferences", locale, {signal}),
  savePreference: (locale: Locale, pref: Preference) => request<Preference>("/me/notification-preferences", locale,
    {method: "PUT", version: pref.version, body: {purpose: pref.purpose, channel: pref.channel,
      enabled: pref.enabled, locale, quiet_start: pref.quiet_hours?.start ?? null, quiet_end: pref.quiet_hours?.end ?? null}}),
  deliveries: (scope: Scope, locale: Locale, signal: AbortSignal) =>
    request<Items<Notice>>(`${branch(scope)}/queue-notifications`, locale, {signal}),
  simulate: (scope: Scope, locale: Locale, id: string) =>
    request<Notice>(`${branch(scope)}/queue-notifications/${id}/simulate`, locale, {method: "POST"}),
  reminders: (scope: Scope, locale: Locale) =>
    request<{queued_count: number}>(`${branch(scope)}/queue-reminders`, locale, {method: "POST"}),
  delay: (scope: Scope, locale: Locale, item: QueueItem) =>
    request<{eligible_count: number}>(`${branch(scope)}/delay-notices`, locale,
      {method: "POST", version: item.version, body: {queue_id: item.id}}),
};
