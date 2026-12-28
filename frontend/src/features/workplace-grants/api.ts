import type { Locale } from "../../ui/locale/messages";

export type Role = "clinic_owner" | "clinic_manager" | "doctor" | "receptionist" | "accountant";
export type Labels = { ar: string; en: string };
export type Workplace = {
  clinic_id: string;
  branch_id: string;
  clinic_label: Labels;
  branch_label: Labels;
  role_codes: string[];
};
export type Invitation = {
  id: string;
  role: Role;
  clinic_id: string;
  branch_id: string | null;
  clinic_name?: string | null;
  branch_name?: string | null;
  clinic_label?: Labels;
  branch_label?: Labels | null;
  recipient_masked?: string;
  expires_at: string;
  status: string;
  can_approve?: boolean;
  can_revoke?: boolean;
};
export type Grant = { id: string; role: Role; branch_id: string | null; status?: string };
export type Member = { id: string; display_name: string; revision: number; grants: Grant[]; status?: string };
export type MemberChange = { grant_id: string; action: "suspend" | "revoke" | "replace"; role?: Role; branch_id?: string };
export type Login = {
  status: "authenticated";
  user: { id: string; display_name: string };
  session: { mfa_verified: boolean };
  csrf_token: string;
};
type Challenge = { status: "mfa_required"; challenge_token: string };
type Page<T> = { items: T[]; next_cursor?: string | null };
type Scope = Pick<Workplace, "clinic_id" | "branch_id">;
type Auth = { locale: Locale; csrf: string };

export class WorkplaceError extends Error {
  constructor(readonly status: number, readonly code: string) {
    super(code);
  }
}

async function request<T>(path: string, locale: Locale, options: {
  method?: string; body?: unknown; csrf?: string; key?: string; revision?: number; signal?: AbortSignal;
} = {}): Promise<T> {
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
    const value = await response.json().catch(() => null) as { error?: { code?: string } } | null;
    throw new WorkplaceError(response.status, value?.error?.code ?? "unavailable");
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

const clinicPath = (clinic: string) => "/clinics/" + encodeURIComponent(clinic);
const branchQuery = (branch: string) => "?branch_id=" + encodeURIComponent(branch);

export const workplaceApi = {
  login: (locale: Locale, email: string, password: string) =>
    request<Login | Challenge>("/auth/login", locale, { method: "POST", body: { email, password, audience: "staff" } }),
  verify: (locale: Locale, challenge_token: string, code: string) =>
    request<Login>("/auth/mfa/verify", locale, { method: "POST", body: { challenge_token, code, audience: "staff" } }),
  logout: ({ locale, csrf }: Auth) =>
    request<void>("/auth/logout", locale, { method: "POST", csrf }),
  workplaces: async (locale: Locale, signal: AbortSignal) => {
    const items: Workplace[] = [];
    let cursor: string | null | undefined;
    do {
      const query = new URLSearchParams({ limit: "50" });
      if (cursor) query.set("cursor", cursor);
      const page = await request<Page<Workplace>>("/me/workplaces?" + query, locale, { signal });
      items.push(...page.items);
      cursor = page.next_cursor;
    } while (cursor);
    return items;
  },
  members: ({ clinic_id, branch_id }: Scope, locale: Locale, signal: AbortSignal) =>
    request<Page<Member>>(clinicPath(clinic_id) + "/members" + branchQuery(branch_id), locale, { signal }),
  invitations: ({ clinic_id, branch_id }: Scope, locale: Locale, signal: AbortSignal, owner: boolean) =>
    request<Page<Invitation>>(clinicPath(clinic_id) + "/invitations" + (owner ? "" : branchQuery(branch_id)),
      locale, { signal }),
  create: ({ clinic_id, branch_id }: Scope, { locale, csrf }: Auth, key: string,
    body: { recipient_email: string; role: Role; resend?: boolean }) =>
    request<Invitation>(clinicPath(clinic_id) + "/invitations", locale, {
      method: "POST", csrf, key, body: { ...body, branch_id: body.role === "clinic_owner" ? null : branch_id },
    }),
  decide: ({ clinic_id, branch_id, id }: Invitation, { locale, csrf }: Auth, key: string, action: "approve" | "revoke") =>
    request<Invitation | void>(clinicPath(clinic_id) + "/invitations/" + encodeURIComponent(id)
      + (action === "approve" ? "/approve" : "") + (branch_id ? branchQuery(branch_id) : ""), locale, {
      method: action === "approve" ? "POST" : "DELETE", csrf, key,
    }),
  invitationProof: (action: "preview" | "accept" | "decline", { locale, csrf }: Auth, proof: string, key?: string) =>
    request<Invitation>("/invitations/" + action, locale, { method: "POST", csrf, key, body: { proof } }),
  update: ({ clinic_id, branch_id }: Scope, member: Member, { locale, csrf }: Auth, key: string, body: MemberChange) =>
    request<Member>(clinicPath(clinic_id) + "/members/" + encodeURIComponent(member.id) + branchQuery(branch_id), locale, {
      method: "PATCH", csrf, key, revision: member.revision, body,
    }),
};
