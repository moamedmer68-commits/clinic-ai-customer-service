import type { Locale } from "../../ui/locale/messages";

export type Checkout = {
  id: string;
  hold_id: string;
  state: "pending" | "failed" | "expired" | "review" | "confirmed";
  amount_minor: number;
  remaining_minor: number;
  capture_verified: boolean;
  currency: string;
  expires_at: string;
  receipt_no: string | null;
  visit_reference: string | null;
  refunded_minor: number;
  pending_refund_minor: number;
  refundable_minor?: number;
};

export type Quote = {
  hold_id: string;
  clinic_id: string;
  branch_id: string;
  version: number;
  amount_minor: number;
  remaining_minor: number;
  currency: string;
  expires_at: string | null;
  policy_version: number;
  checkout: Checkout | null;
};

export type Refund = {
  id: string;
  checkout_id: string;
  state: "requested" | "processing" | "settled";
  amount_minor: number;
  currency: string;
  version: number;
  original_receipt_no: string | null;
  adjustment_no: string | null;
};

export type Settlement = {
  local_day: string;
  currency: string;
  captured_minor: number;
  credited_minor: number;
  provider_minor: number;
  refunded_minor: number;
  cash_minor: number;
  cash_expenses_minor?: number;
  unexplained_minor: number;
  exceptions: {
    id: string;
    reason: string | null;
    amount_minor: number;
    refunded_minor?: number;
    pending_refund_minor?: number;
    refundable_minor?: number;
  }[];
  payments: Checkout[];
  refunds: Refund[];
  can_approve: boolean;
};

export class FinanceError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function financeRequest<T>(path: string, locale: Locale, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept-Language", locale);
  if (init.method === "POST") {
    headers.set("Content-Type", "application/json");
    headers.set("X-CSRF-Token", sessionStorage.getItem("caredesk_csrf") ?? "");
  }
  const response = await fetch(`/api/v1${path}`, { ...init, headers, credentials: "same-origin", cache: "no-store" });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new FinanceError(response.status, error?.error?.message ?? "");
  }
  return response.json();
}

export function financeWrite<T>(path: string, locale: Locale, options: { body?: unknown; version?: number; key?: string } = {}) {
  const headers = new Headers();
  if (options.key) headers.set("Idempotency-Key", options.key);
  if (options.version != null) headers.set("If-Match", `"${options.version}"`);
  return financeRequest<T>(path, locale, {
    method: "POST", headers, body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
}

export function branchPath(clinic: string, branch: string) {
  return `/clinics/${encodeURIComponent(clinic)}/branches/${encodeURIComponent(branch)}`;
}

export function money(minor: number, currency: string, locale: Locale) {
  return new Intl.NumberFormat(locale, { style: "currency", currency }).format(minor / 100);
}
