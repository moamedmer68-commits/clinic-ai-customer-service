import { direction, type Locale, type Message } from "../locale/messages";
import type { Decision } from "./decision";

export type Audience = "public" | "patient" | "staff" | "admin";
export type Route = { audience: Audience; title: Message; returnPoint: string; id: string };
export type Scope = { subject?: string; purpose: string; clinic?: string; branch?: string; revision?: string; capabilities: readonly string[] };
export type Phase = "idle" | "loading" | "ready" | "empty" | "error" | "offline" | "stale" | "denied" | "expired";
export type Outcome = "none" | "pending" | "unknown" | "success";
export type View = {
  locale: Locale; direction: "rtl" | "ltr"; generation: number; selection?: string; focus?: string;
  feedback?: Message; phase: Phase; outcome: Outcome;
};
export type Review = {
  instant: string; zone: "Africa/Cairo"; amountMinor?: number; currency: "EGP";
  termsRevision: string; expiresAt: string; reference: string;
};
export type Intent =
  | { kind: "select"; selection: string; generation: number }
  | { kind: "confirm"; selection: string; generation: number; termsRevision: string }
  | { kind: "cancel" | "retryRead" | "checkStatus"; generation: number };

export const fixedNow = "2030-12-14T08:00:00+02:00";
export const branches = {
  a: { clinic: "00000000-0000-4000-8000-000000000001", branch: "00000000-0000-4000-8000-000000000011", label: "familyBranch" },
  b: { clinic: "00000000-0000-4000-8000-000000000002", branch: "00000000-0000-4000-8000-000000000022", label: "otherBranch" },
} as const;
export type Branch = keyof typeof branches;

export function newView(locale: Locale, generation = 0): View {
  return { locale, direction: direction(locale), generation, phase: "idle", outcome: "none" };
}
export function scopeFor(audience: Audience, branch: Branch): Scope {
  if (audience === "public") return { purpose: "discovery", capabilities: ["search"] };
  if (audience === "patient") return { subject: "sample-patient", purpose: "self-review", revision: "rev-1", capabilities: ["review"] };
  if (audience === "admin") return { subject: "sample-oversight", purpose: "oversight", revision: "rev-1", capabilities: ["report.read"] };
  const { clinic, branch: scopedBranch } = branches[branch];
  return { subject: "sample-receptionist", purpose: "branch-roster", clinic, branch: scopedBranch, revision: "rev-1", capabilities: ["roster.read"] };
}
export function canRead(route: Route, scope: Scope): boolean {
  if (route.audience === "public") return scope.purpose === "discovery" && !scope.subject && !scope.revision && !scope.clinic && !scope.branch;
  if (!scope.subject || !scope.revision) return false;
  if (route.audience === "staff") {
    return scope.purpose === "branch-roster" && scope.capabilities.includes("roster.read") &&
      Object.values(branches).some((pair) => pair.clinic === scope.clinic && pair.branch === scope.branch);
  }
  if (scope.clinic || scope.branch) return false;
  return route.audience === "patient"
    ? scope.purpose === "self-review" && scope.capabilities.includes("review")
    : scope.purpose === "oversight" && scope.capabilities.includes("report.read");
}
export function readKey(route: Route, scope: Scope, view: View): string {
  return JSON.stringify([route.audience, scope.subject, scope.purpose, scope.clinic, scope.branch, scope.revision,
    route.id, view.locale, view.selection, view.generation]);
}
export function decision(allowed: boolean, generation: number): Decision {
  return { code: allowed ? "allow" : "deny", requestId: `sample-${generation}` };
}
