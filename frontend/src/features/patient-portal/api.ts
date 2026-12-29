import type { Labels } from "../workplace-grants/api";
import type { Locale } from "../../ui/locale/messages";
import type { VisitReceipt, VisitStatus } from "../booking/api";
import { bookingApi, BookingApiError } from "../booking/api";

export { bookingApi, BookingApiError };
export type { VisitReceipt, VisitStatus };

export type PatientProfile = {
  user: {
    id: string;
    display_name: string;
    email: string;
    phone: string | null;
    locale: Locale;
    status: string;
    audience: string;
    version: number;
    mfa_enabled: boolean;
  };
  patient: {
    id: string;
    display_name: string;
    birth_date: string | null;
    status: string;
    version: number;
  } | null;
  session: {
    id: string;
    audience: string;
    mfa_verified: boolean;
    expires_at: string;
  };
  etag?: string;
};

export type AuthResult = {
  status?: string;
  user: PatientProfile["user"];
  patient?: PatientProfile["patient"];
  session: PatientProfile["session"];
  csrf_token: string;
};

export type PortalVisitSummary = VisitReceipt & {
  bucket: "upcoming" | "past";
};

export type PortalVisitsResponse = {
  subject_user_id: string;
  patient_id: string;
  bucket: "upcoming" | "past" | "all";
  items: PortalVisitSummary[];
  next_cursor: string | null;
  generated_at: string;
};

export type TicketKind =
  | "booking_issue"
  | "reschedule_help"
  | "cancellation_help"
  | "account_help"
  | "clinic_feedback"
  | "handoff";

export type TicketStatus = "pending" | "acknowledged" | "resolved" | "cancelled";

export type TicketReply = {
  id: string;
  sequence: number;
  author_role: "patient" | "system" | "staff";
  body: string;
  created_at: string;
};

export type SupportTicket = {
  id: string;
  version: number;
  public_reference: string;
  kind: TicketKind;
  summary: string;
  status: TicketStatus;
  awaiting_human_response: boolean;
  clinic_id: string | null;
  branch_id: string | null;
  appointment_id: string | null;
  appointment_reference: string | null;
  clinic_labels: Labels | null;
  branch_labels: Labels | null;
  due_at: string;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
  permitted_actions: ("reply" | "close")[];
  replies: TicketReply[];
};

export class PortalApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

type ReqOpts = {
  method?: string;
  body?: unknown;
  csrf?: string;
  idempotencyKey?: string;
  revision?: number;
  signal?: AbortSignal;
};

async function req<T>(url: string, locale: Locale, opts: ReqOpts = {}): Promise<{ data: T; etag?: string }> {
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
  if (response.status === 204) {
    return { data: undefined as T };
  }
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new PortalApiError(
      response.status,
      payload?.error?.code ?? "unavailable",
      payload?.error?.message ?? "Service unavailable",
    );
  }
  return { data: payload as T, etag: response.headers.get("ETag") ?? undefined };
}

export const portalApi = {
  me: async (locale: Locale, signal?: AbortSignal): Promise<PatientProfile> => {
    const { data, etag } = await req<PatientProfile>("/api/v1/me", locale, { signal });
    return { ...data, etag };
  },
  updateProfile: async (
    body: { display_name?: string; phone?: string | null; locale?: Locale; birth_date?: string | null },
    revision: number,
    csrf: string,
    locale: Locale,
  ): Promise<PatientProfile> => {
    const { data, etag } = await req<PatientProfile>("/api/v1/me", locale, {
      method: "PATCH",
      body,
      revision,
      csrf,
    });
    return { ...data, etag };
  },
  login: async (email: string, password: string, locale: Locale): Promise<AuthResult> => {
    const { data } = await req<AuthResult>("/api/v1/auth/login", locale, {
      method: "POST",
      body: { email, password, audience: "patient" },
    });
    return data;
  },
  register: async (
    body: {
      display_name: string;
      email: string;
      password: string;
      phone?: string | null;
      locale: Locale;
      accept_terms: boolean;
      policy_version: string;
    },
    locale: Locale,
  ): Promise<AuthResult> => {
    const { data } = await req<AuthResult>("/api/v1/auth/register", locale, {
      method: "POST",
      body,
    });
    return data;
  },
  logout: async (csrf: string, locale: Locale): Promise<void> => {
    await req<void>("/api/v1/auth/logout", locale, { method: "POST", csrf });
  },
  appointments: async (
    params: {
      bucket?: "upcoming" | "past" | "all";
      clinic_id?: string;
      status?: string;
      from_date?: string;
      to_date?: string;
      cursor?: string;
      limit?: number;
    },
    locale: Locale,
    signal?: AbortSignal,
  ): Promise<PortalVisitsResponse> => {
    const qs = new URLSearchParams();
    if (params.bucket) qs.set("bucket", params.bucket);
    if (params.clinic_id) qs.set("clinic_id", params.clinic_id);
    if (params.status) qs.set("status", params.status);
    if (params.from_date) qs.set("from_date", params.from_date);
    if (params.to_date) qs.set("to_date", params.to_date);
    if (params.cursor) qs.set("cursor", params.cursor);
    if (params.limit) qs.set("limit", String(params.limit));
    const { data } = await req<PortalVisitsResponse>(`/api/v1/me/appointments?${qs.toString()}`, locale, { signal });
    return data;
  },
  tickets: async (locale: Locale, signal?: AbortSignal): Promise<{ items: SupportTicket[] }> => {
    const { data } = await req<{ items: SupportTicket[] }>("/api/v1/tickets", locale, { signal });
    return data;
  },
  createTicket: async (
    body: { kind: TicketKind; summary: string; clinic_id?: string; branch_id?: string; appointment_id?: string },
    csrf: string,
    idempotencyKey: string,
    locale: Locale,
  ): Promise<{ replayed: boolean; ticket: SupportTicket }> => {
    const { data } = await req<{ replayed: boolean; ticket: SupportTicket }>("/api/v1/tickets", locale, {
      method: "POST",
      body,
      csrf,
      idempotencyKey,
    });
    return data;
  },
  replyTicket: async (
    ticketId: string,
    bodyText: string,
    revision: number,
    csrf: string,
    idempotencyKey: string,
    locale: Locale,
  ): Promise<{ replayed: boolean; ticket: SupportTicket }> => {
    const { data } = await req<{ replayed: boolean; ticket: SupportTicket }>(
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/replies`,
      locale,
      { method: "POST", body: { body: bodyText }, revision, csrf, idempotencyKey },
    );
    return data;
  },
  closeTicket: async (
    ticketId: string,
    revision: number,
    csrf: string,
    idempotencyKey: string,
    locale: Locale,
  ): Promise<{ replayed: boolean; ticket: SupportTicket }> => {
    const { data } = await req<{ replayed: boolean; ticket: SupportTicket }>(
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/close`,
      locale,
      { method: "POST", body: {}, revision, csrf, idempotencyKey },
    );
    return data;
  },
};
