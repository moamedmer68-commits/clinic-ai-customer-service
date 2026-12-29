import type { Labels } from "../workplace-grants/api";
import type { Slot } from "../scheduling/api";

const GUEST_SELECTION_KEY = "caredesk_guest_selection";
const PENDING_OP_KEY = "caredesk_pending_op";
const CSRF_KEY = "caredesk_csrf";
const REVIEW_LEGACY_KEY = "caredesk_booking_review";
const ACTIVE_SUBJECT_KEY = "caredesk_portal_subject";

export type GuestSelection = {
  clinicId: string;
  branchId: string;
  serviceId: string;
  slotId: string;
  day: string;
  observedSlot: Slot;
  clinicLabels?: Labels;
  branchLabels?: Labels;
  doctorLabels?: Labels;
  serviceLabels?: Labels;
};

export type PendingBookingOp = {
  ownerUserId: string;
  clinicId: string;
  branchId: string;
  slotId: string;
  operation: "booking_create" | "booking_confirm";
  idempotencyKey: string;
  startsAt: string;
  amountMinor: number;
  clinicLabels?: Labels;
  branchLabels?: Labels;
  doctorLabels?: Labels;
  serviceLabels?: Labels;
  createdAt: string;
};

const SAFE_RETURN_PATTERN = /^\/(?:book\/review|book\/[A-Za-z0-9_-]{1,80}|me(?:\/(?:visits|profile|help))?|visits\/[A-Za-z0-9_-]{1,80}(?:\/(?:receipt|move|cancel))?)$/;

export function validateReturnPath(raw: string | null | undefined, fallback = "/me"): string {
  if (!raw) return fallback;
  const trimmed = raw.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.includes("\\")) {
    return fallback;
  }
  const [pathname] = trimmed.split("?");
  if (!SAFE_RETURN_PATTERN.test(pathname)) {
    return fallback;
  }
  return pathname;
}

export function saveGuestSelection(selection: GuestSelection): void {
  try {
    sessionStorage.setItem(GUEST_SELECTION_KEY, JSON.stringify(selection));
  } catch {
    // Ignore storage write failures.
  }
}

export function loadGuestSelection(): GuestSelection | null {
  try {
    const raw = sessionStorage.getItem(GUEST_SELECTION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as GuestSelection;
    if (!parsed?.clinicId || !parsed?.branchId || !parsed?.serviceId || !parsed?.slotId || !parsed?.observedSlot) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function clearGuestSelection(): void {
  try {
    sessionStorage.removeItem(GUEST_SELECTION_KEY);
  } catch {
    // Ignore storage removal errors.
  }
}

export function savePendingOp(op: PendingBookingOp): void {
  try {
    sessionStorage.setItem(PENDING_OP_KEY, JSON.stringify(op));
  } catch {
    // Ignore storage errors.
  }
}

export function loadPendingOp(currentUserId: string): PendingBookingOp | null {
  try {
    const raw = sessionStorage.getItem(PENDING_OP_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as PendingBookingOp;
    if (!parsed?.ownerUserId || parsed.ownerUserId !== currentUserId) {
      sessionStorage.removeItem(PENDING_OP_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function clearPendingOp(): void {
  try {
    sessionStorage.removeItem(PENDING_OP_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function saveCsrf(token: string): void {
  try {
    if (token) sessionStorage.setItem(CSRF_KEY, token);
    else sessionStorage.removeItem(CSRF_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function loadCsrf(): string {
  try {
    return sessionStorage.getItem(CSRF_KEY) ?? "";
  } catch {
    return "";
  }
}

export function getStoredSubject(): string {
  try {
    return sessionStorage.getItem(ACTIVE_SUBJECT_KEY) ?? "";
  } catch {
    return "";
  }
}

export function setStoredSubject(userId: string): void {
  try {
    if (userId) sessionStorage.setItem(ACTIVE_SUBJECT_KEY, userId);
    else sessionStorage.removeItem(ACTIVE_SUBJECT_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function clearPrivatePortalState(options: { clearSelection?: boolean } = {}): void {
  try {
    sessionStorage.removeItem(PENDING_OP_KEY);
    sessionStorage.removeItem(REVIEW_LEGACY_KEY);
    sessionStorage.removeItem(CSRF_KEY);
    sessionStorage.removeItem(ACTIVE_SUBJECT_KEY);
    if (options.clearSelection) {
      sessionStorage.removeItem(GUEST_SELECTION_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
}
