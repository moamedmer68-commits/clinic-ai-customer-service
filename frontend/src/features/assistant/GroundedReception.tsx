import { BookOpen, Globe2, Headphones, History, MessageSquareText, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { ConversationHistory } from "./ConversationHistory";
import { HandoffQueue } from "./HandoffQueue";
import { KnowledgeManager } from "./KnowledgeManager";
import { assistantCopy } from "./messages";
import { PatientAssistant, type ClinicOption } from "./PatientAssistant";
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

function readClinicsAndScope(): { clinics: ClinicOption[]; defaultClinicId: string; csrf: string } {
  const params = new URLSearchParams(location.search);
  const clinicA = params.get("clinic") || sessionStorage.getItem("caredesk_assistant_clinic") || "11111111-1111-4111-8111-111111111111";
  const clinicB = params.get("clinic_b") || "22222222-2222-4222-8222-222222222222";
  const csrf = sessionStorage.getItem("caredesk_csrf") || "";
  if (params.get("clinic")) sessionStorage.setItem("caredesk_assistant_clinic", clinicA);
  const clinics: ClinicOption[] = [
    { id: clinicA, name_ar: "عيادة النيل التخصصية", name_en: "Nile Specialty Clinic" },
    { id: clinicB, name_ar: "عيادة المعادي التخصصية", name_en: "Maadi Specialty Clinic" },
  ];
  return { clinics, defaultClinicId: clinicA, csrf };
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
  const [{ clinics, defaultClinicId, csrf }] = useState(readClinicsAndScope);
  const [route, setRoute] = useState<AssistantRoute>(() => parseRoute(location.pathname, location.search));
  const mainRef = useRef<HTMLElement>(null);

  const isStaffSurface = route.kind === "settings" || route.kind === "knowledge" || route.kind === "handoffs";

  const navigate = useCallback(
    (nextPath: string, query: Record<string, string> = {}) => {
      const target = new URL(nextPath, location.origin);
      target.searchParams.set("lang", locale);
      if (defaultClinicId) target.searchParams.set("clinic", defaultClinicId);
      for (const [k, v] of Object.entries(query)) {
        if (v) target.searchParams.set(k, v);
      }
      history.pushState(null, "", target);
      setRoute(parseRoute(target.pathname, target.search));
      queueMicrotask(() => mainRef.current?.focus());
    },
    [defaultClinicId, locale],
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
            clinics={clinics}
            initialClinicId={route.clinicId || defaultClinicId}
            initialConversationId={route.conversationId}
            csrf={csrf}
            onNavigate={(path) => navigate(path)}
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
            clinicId={defaultClinicId}
            csrf={csrf}
            onOpenKnowledge={() => navigate("/work/knowledge")}
          />
        )}
        {route.kind === "knowledge" && (
          <KnowledgeManager clinicId={defaultClinicId} csrf={csrf} />
        )}
        {route.kind === "handoffs" && (
          <HandoffQueue clinicId={defaultClinicId} csrf={csrf} />
        )}
      </main>
    </div>
  );
}
