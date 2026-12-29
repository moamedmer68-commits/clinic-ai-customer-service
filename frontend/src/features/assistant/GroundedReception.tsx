import { BookOpen, Globe2, Headphones, History, MessageSquareText, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { readDirectory, type Clinic, type Page } from "../search/api";
import { ConversationHistory } from "./ConversationHistory";
import { HandoffQueue } from "./HandoffQueue";
import { KnowledgeManager } from "./KnowledgeManager";
import { assistantCopy } from "./messages";
import { PatientAssistant } from "./PatientAssistant";
import { ReceptionistSettings } from "./ReceptionistSettings";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./assistant.css";

type AssistantRoute =
  | { kind: "chat"; clinicId?: string; conversationId?: string }
  | { kind: "chats" }
  | { kind: "settings" }
  | { kind: "knowledge" }
  | { kind: "handoffs" };

function parseRoute(pathname: string, search: string): AssistantRoute {
  const params = new URLSearchParams(search);
  if (pathname === "/me/chats") return { kind: "chats" };
  if (pathname === "/work/assistant") return { kind: "settings" };
  if (pathname === "/work/knowledge") return { kind: "knowledge" };
  if (pathname === "/work/handoffs" || pathname === "/work/assistant/handoffs") return { kind: "handoffs" };
  return {
    kind: "chat",
    clinicId: params.get("clinic") ?? undefined,
    conversationId: params.get("conv") ?? undefined,
  };
}

async function listClinics(signal: AbortSignal): Promise<Clinic[]> {
  const clinics: Clinic[] = [];
  let cursor: string | null = null;
  do {
    const params = new URLSearchParams({ limit: "50" });
    if (cursor) params.set("cursor", cursor);
    // Each page contains both labels. Keep the cursor locale stable during a language switch.
    const page: Page<Clinic> = await readDirectory(`clinics?${params}`, "en-EG", signal);
    clinics.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return clinics;
}

export default function GroundedReception() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <ReceptionShell onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function ReceptionShell({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const [clinics, setClinics] = useState<Clinic[]>([]);
  const [clinicStatus, setClinicStatus] = useState<"loading" | "ready" | "error">("loading");
  const [staffClinicId] = useState(() => new URLSearchParams(location.search).get("clinic") || "");
  const csrf = sessionStorage.getItem("caredesk_csrf") || "";
  const [route, setRoute] = useState<AssistantRoute>(() => parseRoute(location.pathname, location.search));
  const mainRef = useRef<HTMLElement>(null);

  const isStaffSurface = route.kind === "settings" || route.kind === "knowledge" || route.kind === "handoffs";
  const isChat = route.kind === "chat";

  useEffect(() => {
    if (!isChat) return;
    const abort = new AbortController();
    listClinics(abort.signal).then(
      (items) => {
        if (abort.signal.aborted) return;
        setClinics(items);
        setClinicStatus("ready");
      },
      () => { if (!abort.signal.aborted) setClinicStatus("error"); },
    );
    return () => abort.abort();
  }, [isChat]);

  const navigate = useCallback(
    (nextPath: string, query: Record<string, string> = {}) => {
      const target = new URL(nextPath, location.origin);
      target.searchParams.set("lang", locale);
      if (staffClinicId && nextPath.startsWith("/work/")) target.searchParams.set("clinic", staffClinicId);
      for (const [k, v] of Object.entries(query)) {
        if (v) target.searchParams.set(k, v);
      }
      history.pushState(null, "", target);
      setRoute(parseRoute(target.pathname, target.search));
      queueMicrotask(() => mainRef.current?.focus());
    },
    [staffClinicId, locale],
  );

  useEffect(() => {
    const onPop = () => setRoute(parseRoute(location.pathname, location.search));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navItems = isStaffSurface
    ? [
        { kind: "settings" as const, path: "/work/assistant", label: copy.nav.settings, Icon: SlidersHorizontal },
        { kind: "knowledge" as const, path: "/work/knowledge", label: copy.nav.knowledge, Icon: BookOpen },
        { kind: "handoffs" as const, path: "/work/assistant/handoffs", label: copy.nav.handoffs, Icon: Headphones },
      ]
    : [
        { kind: "chat" as const, path: "/me/chat", label: copy.nav.chat, Icon: MessageSquareText },
        { kind: "chats" as const, path: "/me/chats", label: copy.nav.chats, Icon: History },
      ];

  function handleNav(event: MouseEvent<HTMLAnchorElement>, path: string) {
    event.preventDefault();
    navigate(path);
  }

  return (
    <div className="cd-shell gr-shell" data-density={isStaffSurface ? "compact" : "comfortable"}>
      <a className="cd-skip" href="#assistant-main">
        {copy.skipToContent}
      </a>

      <header className="gr-topbar">
        <div className="gr-topbar-inner">
          <Brand locale={locale} />
          <nav className="gr-nav" aria-label={copy.ar ? "التنقل الرئيسي" : "Primary navigation"}>
            {navItems.map(({ kind, path, label, Icon }) => (
              <a
                key={kind}
                href={`${path}?lang=${locale}`}
                className="gr-nav-link"
                aria-current={route.kind === kind ? "page" : undefined}
                onClick={(e) => handleNav(e, path)}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{label}</span>
              </a>
            ))}
          </nav>
          <Button
            type="button"
            variant="secondary"
            onClick={() => onChangeLocale(locale === "ar-EG" ? "en-EG" : "ar-EG")}
          >
            <Globe2 size={16} aria-hidden="true" />
            <span>{copy.toggleLanguage}</span>
          </Button>
        </div>
      </header>

      <main id="assistant-main" ref={mainRef} tabIndex={-1} className="gr-main">
        {route.kind === "chat" && (
          <PatientAssistant
            key={`${route.clinicId ?? ""}:${route.conversationId ?? ""}`}
            clinics={clinics}
            clinicStatus={clinicStatus}
            initialClinicId={route.clinicId ?? ""}
            initialConversationId={route.conversationId}
            csrf={csrf}
          />
        )}
        {route.kind === "chats" && (
          <ConversationHistory
            csrf={csrf}
            onOpenThread={(clinicId, convId) => navigate("/me/chat", { clinic: clinicId, conv: convId })}
            onStartNew={() => navigate("/me/chat")}
          />
        )}
        {route.kind === "settings" && (
          <ReceptionistSettings
            clinicId={staffClinicId}
            csrf={csrf}
            onOpenKnowledge={() => navigate("/work/knowledge")}
          />
        )}
        {route.kind === "knowledge" && (
          <KnowledgeManager clinicId={staffClinicId} csrf={csrf} />
        )}
        {route.kind === "handoffs" && (
          <HandoffQueue clinicId={staffClinicId} csrf={csrf} />
        )}
      </main>
    </div>
  );
}
