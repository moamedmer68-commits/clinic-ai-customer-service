import type { ErrorCode } from "./i18n";

export type AuthMode = "login" | "register" | "reset-request" | "reset-confirm";
export type Patient = { status: string; patient_id: string; full_name: string };
export type ChatMessage = { id: string; role: "user" | "assistant"; content: string; error?: ErrorCode };

export const TOKEN_KEY = "caredesk.patient.token";
export const PATIENT_KEY = "caredesk.patient.profile"; // legacy cache; remove on startup
export const SESSION_KEY = "caredesk.patient.chat-session";
export const LANGUAGE_KEY = "caredesk.language";

export async function requestApi(path: string, init: RequestInit = {}, timeout = 15000): Promise<Response> {
  return fetch(path, {
    ...init,
    signal: init.signal
      ? AbortSignal.any([init.signal, AbortSignal.timeout(timeout)])
      : AbortSignal.timeout(timeout),
  });
}

export function getChatSessionId(): string {
  let id = sessionStorage.getItem(SESSION_KEY);
  if (!id) {
    id = typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : "session-" + Date.now() + "-" + Math.random().toString(36).slice(2);
    sessionStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export type ChatSummary = { session_id: string; title: string; created_at: string; updated_at: string };
type SavedMessage = { id: number; role: ChatMessage["role"]; content: string; created_at: string };

export function historyApi(token: string, signal: AbortSignal) {
  async function call<T>(suffix: string, method = "GET"): Promise<T> {
    const response = await requestApi("/api/patients/me/sessions" + suffix, {
      method, signal, headers: { Authorization: "Bearer " + token, Accept: "application/json" },
    });
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  return {
    list: () => call<{ sessions: ChatSummary[] }>(""),
    read: (id: string) => call<{ session: ChatSummary; messages: SavedMessage[] }>("/" + encodeURIComponent(id)),
    remove: (id: string) => call<{ status: "deleted" }>("/" + encodeURIComponent(id), "DELETE"),
  };
}

export function latestAssistantText(messages: unknown): string {
  if (!Array.isArray(messages)) return "";
  const latest = [...messages].reverse().find((item) => item && item.type === "ai");
  if (!latest) return "";
  if (typeof latest.content === "string") return latest.content;
  if (Array.isArray(latest.content)) {
    return (latest.content as Array<{ type?: string; text?: unknown } | null>)
      .flatMap((block) => block?.type === "text" && typeof block.text === "string" ? [block.text] : [])
      .join("\n");
  }
  return "";
}
