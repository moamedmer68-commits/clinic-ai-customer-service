import type { Message } from "../locale/messages";

export type Decision = { code: "allow" | "deny"; requestId: string };
export type ReadCode = "validation_error" | "unauthorized" | "denied" | "not_found" | "scope_changed" | "unavailable";
export function presentation(code: string): { phase: "error" | "expired" | "denied" | "stale"; text: Message } {
  switch (code) {
    case "validation_error": return { phase: "error", text: "formError" };
    case "unauthorized": return { phase: "expired", text: "expired" };
    case "denied":
    case "not_found": return { phase: "denied", text: "unavailable" };
    case "scope_changed": return { phase: "stale", text: "stale" };
    default: return { phase: "error", text: "error" };
  }
}
