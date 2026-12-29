/** Typed API client for Feature 014 (AI-01 + AI-02 Ground clinic reception). */

export interface BilingualLabels {
  ar: string;
  en: string;
}

export interface FallbackContact {
  clinic_id: string;
  clinic_labels?: BilingualLabels;
  branch_id?: string | null;
  branch_labels?: BilingualLabels | null;
  phone: string;
  handoff_target: string;
  support_hours: string;
}

export interface BranchOption {
  id: string;
  code: string;
  labels: BilingualLabels;
  public_phone?: string | null;
  tz: string;
}

export interface ReceptionistConfig {
  id: string;
  version: number;
  clinic_id: string;
  branch_id: string | null;
  revision: number;
  languages: Array<"ar-EG" | "en-EG">;
  policy: {
    greeting_ar?: string | null;
    greeting_en?: string | null;
    support_hours?: string | null;
    tone?: "warm_formal" | "concise_neutral";
    fallback_phone?: string | null;
    proposals_enabled?: boolean;
    spend_ceiling_micros?: number | null;
  };
  knowledge_base_id: string;
  model_key: "deterministic-only" | "gemini-2.5-flash-lite" | "gemini-3.5-flash-lite";
  handoff_target: string;
  enabled: boolean;
  approved_by?: string | null;
  approved_by_name?: string | null;
  updated_at: string;
}

export interface ConfigResponse {
  clinic_id: string;
  clinic_labels: BilingualLabels;
  active: ReceptionistConfig | null;
  revisions: ReceptionistConfig[];
  branches: BranchOption[];
  today_cost_micros: number;
  manual_booking_always_available: boolean;
}

export interface ScanFinding {
  code: string;
  severity: string;
  message_en?: string;
  message_ar?: string;
}

export interface KnowledgeDocument {
  id: string;
  version: number;
  clinic_id: string;
  knowledge_base_id: string;
  locale: "ar-EG" | "en-EG";
  revision: number;
  source_key: string;
  title: string;
  content: string;
  checksum: string;
  drafted_by: string;
  drafted_by_name?: string | null;
  approved_by?: string | null;
  approved_by_name?: string | null;
  review_note?: string | null;
  status: "draft" | "published" | "withdrawn" | "rejected";
  branch_id: string | null;
  branch_labels?: BilingualLabels | null;
  audience: "patient" | "public";
  valid_from?: string | null;
  expires_at?: string | null;
  published_at?: string | null;
  scan_findings: ScanFinding[];
  chunk_count: number;
  is_active_revision: boolean;
  updated_at: string;
}

export interface KnowledgeListResponse {
  clinic_id: string;
  can_publish: boolean;
  actor_id: string;
  knowledge_bases: Array<{
    id: string;
    name: string;
    locale: string;
    active_revision: number | null;
    status: string;
    published_at?: string | null;
  }>;
  documents: KnowledgeDocument[];
}

export interface CitationRef {
  source_key: string;
  title: string;
  revision: number;
  published_at?: string | null;
}

export interface CandidateItem {
  kind: string;
  label: string;
  branch_id?: string;
  doctor_id?: string;
  service_id?: string;
  slot_id?: string | null;
  appointment_id?: string;
  amount_minor?: number;
  currency?: string;
  local_day?: string;
  local_time?: string | null;
}

export interface PendingAction {
  id: string;
  version: number;
  expected_version: number;
  clinic_id: string;
  branch_id: string;
  conversation_id: string;
  conversation_version: number;
  operation: "book" | "cancel" | "reschedule";
  appointment_id?: string | null;
  slot_id?: string | null;
  pricing_id?: string | null;
  price_version?: number | null;
  policy_version: number;
  quote: {
    clinic_labels?: BilingualLabels;
    branch_labels?: BilingualLabels;
    doctor_labels?: BilingualLabels;
    service_labels?: BilingualLabels;
    local_day?: string;
    local_time?: string;
    tz?: string;
    amount_minor?: number;
    currency?: string;
    appointment_reference?: string;
    current_starts_at?: string;
  };
  status: string;
  outcome_ref?: string | null;
  expires_at: string;
}

export interface ConversationMessage {
  id: string;
  sequence: number;
  role: "user" | "assistant" | "system";
  body: string;
  client_ref?: string | null;
  source_refs?: CitationRef[];
  created_at?: string;
}

export interface ConversationSummary {
  id: string;
  version: number;
  clinic_id: string;
  clinic_labels?: BilingualLabels;
  branch_id?: string | null;
  branch_labels?: BilingualLabels | null;
  locale: "ar-EG" | "en-EG";
  title: string;
  status: "active" | "handed_off" | "closed";
  last_active_at: string;
  message_count?: number;
  has_pending_action?: boolean;
}

export interface ConversationDetailResponse {
  conversation: ConversationSummary;
  messages: ConversationMessage[];
  pending_action: PendingAction | null;
  branches: BranchOption[];
  fallback_contact: FallbackContact;
  receptionist_enabled: boolean;
  proposals_enabled: boolean;
  invalidated_prior_proposals?: number;
}

export interface SendMessageResponse {
  conversation: ConversationSummary;
  user_message?: ConversationMessage;
  assistant_message: ConversationMessage;
  pending_action: PendingAction | null;
  intent: string;
  citations: CitationRef[];
  candidates: CandidateItem[];
  fallback_contact?: FallbackContact;
  handoff?: {
    case_reference: string;
    message: string;
    fallback_contact?: FallbackContact;
  };
  decision_result?: {
    outcome: string;
    action: PendingAction;
    message?: string;
  };
  replayed?: boolean;
}

export interface HandoffTicket {
  id: string;
  version: number;
  public_reference: string;
  kind: string;
  summary: string;
  status: "pending" | "acknowledged" | "resolved" | "cancelled";
  awaiting_human_response: boolean;
  clinic_id?: string | null;
  branch_id?: string | null;
  assigned_to?: string | null;
  assigned_to_name?: string | null;
  due_at: string;
  created_at: string;
  patient_notified?: boolean;
}

export class AssistantApiError extends Error {
  status: number;
  code: string;
  findings?: ScanFinding[];
  fallbackContact?: FallbackContact;

  constructor(
    status: number,
    code: string,
    message: string,
    extras?: { findings?: ScanFinding[]; fallback_contact?: FallbackContact },
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.findings = extras?.findings;
    this.fallbackContact = extras?.fallback_contact;
  }
}

export function makeKey(prefix: string): string {
  const rand = typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID().replace(/-/g, "").slice(0, 16)
    : Math.random().toString(36).slice(2, 14);
  return `${prefix}-${rand}`;
}

async function req<T>(
  path: string,
  options: {
    method?: string;
    locale: string;
    csrf?: string;
    idempotencyKey?: string;
    ifMatch?: number;
    body?: unknown;
  },
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": options.locale,
  };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.csrf) headers["X-CSRF-Token"] = options.csrf;
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;
  if (options.ifMatch !== undefined) headers["If-Match"] = `"${options.ifMatch}"`;

  const response = await fetch(`/api/v1${path}`, {
    method: options.method ?? "GET",
    credentials: "include",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  if (response.status === 204) {
    return undefined as T;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new AssistantApiError(
      response.status,
      data?.error?.code ?? "unavailable",
      data?.error?.message ?? "Request failed",
      { findings: data?.findings, fallback_contact: data?.fallback_contact },
    );
  }
  return data as T;
}

export const assistantApi = {
  getConfig: (clinicId: string, locale: string) =>
    req<ConfigResponse>(`/clinics/${clinicId}/receptionist`, { locale }),

  updateConfig: (
    clinicId: string,
    body: Record<string, unknown>,
    opts: { locale: string; csrf: string; ifMatch?: number },
  ) =>
    req<{ config: ReceptionistConfig }>(`/clinics/${clinicId}/receptionist`, {
      method: "PUT",
      locale: opts.locale,
      csrf: opts.csrf,
      ifMatch: opts.ifMatch,
      idempotencyKey: makeKey("cfg"),
      body,
    }),

  previewReply: (
    clinicId: string,
    body: { query: string; locale: "ar-EG" | "en-EG"; branch_id?: string | null },
    opts: { locale: string; csrf: string },
  ) =>
    req<{
      preview: boolean;
      intent: string;
      reply: string;
      citations: CitationRef[];
      candidates: CandidateItem[];
    }>(`/clinics/${clinicId}/receptionist/preview`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      body,
    }),

  listKnowledge: (
    clinicId: string,
    filters: { branchId?: string; status?: string; localeFilter?: string },
    locale: string,
  ) => {
    const q = new URLSearchParams();
    if (filters.branchId) q.set("branch_id", filters.branchId);
    if (filters.status) q.set("status", filters.status);
    if (filters.localeFilter) q.set("locale", filters.localeFilter);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return req<KnowledgeListResponse>(`/clinics/${clinicId}/knowledge${qs}`, { locale });
  },

  draftKnowledge: (
    clinicId: string,
    body: Record<string, unknown>,
    opts: { locale: string; csrf: string },
  ) =>
    req<{ document: KnowledgeDocument }>(`/clinics/${clinicId}/knowledge`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      body,
    }),

  publishKnowledge: (
    clinicId: string,
    docId: string,
    reviewNote: string,
    opts: { locale: string; csrf: string; version: number },
  ) =>
    req<{ document: KnowledgeDocument }>(`/clinics/${clinicId}/knowledge/${docId}/publish`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      ifMatch: opts.version,
      idempotencyKey: makeKey("kbpub"),
      body: { review_note: reviewNote },
    }),

  withdrawKnowledge: (
    clinicId: string,
    docId: string,
    reason: string,
    opts: { locale: string; csrf: string; version: number },
  ) =>
    req<{ document: KnowledgeDocument; purged_chunks: number }>(
      `/clinics/${clinicId}/knowledge/${docId}/withdraw`,
      {
        method: "POST",
        locale: opts.locale,
        csrf: opts.csrf,
        ifMatch: opts.version,
        idempotencyKey: makeKey("kbwd"),
        body: { reason },
      },
    ),

  listMyConversations: (locale: string, clinicId?: string) =>
    req<{ items: ConversationSummary[] }>(
      `/me/conversations${clinicId ? `?clinic_id=${encodeURIComponent(clinicId)}` : ""}`,
      { locale },
    ),

  createConversation: (
    clinicId: string,
    body: { branch_id?: string | null; locale: "ar-EG" | "en-EG"; title?: string },
    opts: { locale: string; csrf: string },
  ) =>
    req<ConversationDetailResponse>(`/clinics/${clinicId}/conversations`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      body,
    }),

  getConversation: (clinicId: string, convId: string, locale: string) =>
    req<ConversationDetailResponse>(`/clinics/${clinicId}/conversations/${convId}`, { locale }),

  deleteConversation: (
    clinicId: string,
    convId: string,
    opts: { locale: string; csrf: string },
  ) =>
    req<void>(`/clinics/${clinicId}/conversations/${convId}`, {
      method: "DELETE",
      locale: opts.locale,
      csrf: opts.csrf,
    }),

  sendMessage: (
    clinicId: string,
    convId: string,
    body: Record<string, unknown>,
    opts: { locale: string; csrf: string; version: number },
  ) =>
    req<SendMessageResponse>(`/clinics/${clinicId}/conversations/${convId}/messages`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      ifMatch: opts.version,
      idempotencyKey: makeKey("msg"),
      body,
    }),

  decideAction: (
    clinicId: string,
    branchId: string,
    actionId: string,
    body: { decision: "confirm" | "decline"; conversation_version: number },
    opts: { locale: string; csrf: string; expectedVersion: number },
  ) =>
    req<{
      outcome: string;
      action: PendingAction;
      conversation_version: number;
      message: string;
    }>(`/clinics/${clinicId}/branches/${branchId}/actions/${actionId}/decision`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      ifMatch: opts.expectedVersion,
      idempotencyKey: makeKey("dec"),
      body,
    }),

  requestHandoff: (
    clinicId: string,
    convId: string,
    body: { summary: string; branch_id?: string | null; trigger?: string },
    opts: { locale: string; csrf: string },
  ) =>
    req<{
      case_reference: string;
      conversation_version: number;
      message: string;
      fallback_contact?: FallbackContact;
    }>(`/clinics/${clinicId}/conversations/${convId}/handoff`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      idempotencyKey: makeKey("hnd"),
      body,
    }),

  listHandoffs: (clinicId: string, locale: string, status?: string) =>
    req<{ clinic_id: string; items: HandoffTicket[] }>(
      `/clinics/${clinicId}/handoffs${status ? `?status=${encodeURIComponent(status)}` : ""}`,
      { locale },
    ),

  ackHandoff: (
    clinicId: string,
    ticketId: string,
    body: { status: "acknowledged" | "resolved"; note?: string },
    opts: { locale: string; csrf: string; version: number },
  ) =>
    req<{ ticket: HandoffTicket }>(`/clinics/${clinicId}/handoffs/${ticketId}/acknowledge`, {
      method: "POST",
      locale: opts.locale,
      csrf: opts.csrf,
      ifMatch: opts.version,
      body,
    }),
};
