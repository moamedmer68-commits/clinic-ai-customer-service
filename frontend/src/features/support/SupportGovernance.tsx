import {
  Activity,
  Bell,
  ClipboardList,
  FileSearch,
  Globe2,
  Headphones,
  LayoutDashboard,
  Settings2,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { AdminControls } from "./AdminControls";
import { AdminOverview } from "./AdminOverview";
import { BranchActivity } from "./BranchActivity";
import { HandoffQueue } from "./HandoffQueue";
import { InternalNotices } from "./InternalNotices";
import { supportCopy } from "./messages";
import { SupportDesk } from "./SupportDesk";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./support.css";

type SupportRoute =
  | "handoffs"
  | "activity"
  | "inbox"
  | "overview"
  | "support"
  | "health"
  | "settings"
  | "users"
  | "audit";

function parseSupportRoute(pathname: string): SupportRoute {
  if (pathname === "/work/activity") return "activity";
  if (pathname === "/work/inbox") return "inbox";
  if (pathname === "/admin") return "overview";
  if (pathname === "/admin/support") return "support";
  if (pathname === "/admin/health") return "health";
  if (pathname === "/admin/settings") return "settings";
  if (pathname === "/admin/users") return "users";
  if (pathname === "/admin/audit") return "audit";
  return "handoffs";
}

function readScope(): { clinicId: string; branchId: string; csrf: string } {
  const params = new URLSearchParams(location.search);
  const clinicId = params.get("clinic") || sessionStorage.getItem("caredesk_support_clinic") || "demo-clinic";
  const branchId = params.get("branch") || sessionStorage.getItem("caredesk_support_branch") || "demo-branch";
  const csrf = sessionStorage.getItem("caredesk_csrf") || "";
  if (params.get("clinic")) sessionStorage.setItem("caredesk_support_clinic", clinicId);
  if (params.get("branch")) sessionStorage.setItem("caredesk_support_branch", branchId);
  return { clinicId, branchId, csrf };
}

export default function SupportGovernance() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <SupportShell onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function SupportShell({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = supportCopy(locale);
  const [{ clinicId, branchId, csrf }] = useState(readScope);
  const [route, setRoute] = useState<SupportRoute>(() => parseSupportRoute(location.pathname));
  const mainRef = useRef<HTMLElement>(null);

  const navigate = useCallback(
    (nextPath: string) => {
      const target = new URL(nextPath, location.origin);
      target.searchParams.set("lang", locale);
      if (clinicId && clinicId !== "demo-clinic") target.searchParams.set("clinic", clinicId);
      if (branchId && branchId !== "demo-branch") target.searchParams.set("branch", branchId);
      history.pushState(null, "", target);
      setRoute(parseSupportRoute(target.pathname));
      queueMicrotask(() => mainRef.current?.focus());
    },
    [branchId, clinicId, locale],
  );

  useEffect(() => {
    const onPop = () => setRoute(parseSupportRoute(location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const staffNav: Array<{ kind: SupportRoute; path: string; label: string; Icon: typeof Headphones }> = [
    { kind: "handoffs", path: "/work/handoffs", label: copy.nav.handoffs, Icon: Headphones },
    { kind: "activity", path: "/work/activity", label: copy.nav.activity, Icon: ClipboardList },
    { kind: "inbox", path: "/work/inbox", label: copy.nav.inbox, Icon: Bell },
  ];
  const adminNav: Array<{ kind: SupportRoute; path: string; label: string; Icon: typeof Headphones }> = [
    { kind: "overview", path: "/admin", label: copy.nav.overview, Icon: LayoutDashboard },
    { kind: "support", path: "/admin/support", label: copy.nav.support, Icon: ShieldCheck },
    { kind: "health", path: "/admin/health", label: copy.nav.health, Icon: Activity },
    { kind: "settings", path: "/admin/settings", label: copy.nav.settings, Icon: Settings2 },
    { kind: "users", path: "/admin/users", label: copy.nav.users, Icon: Users },
    { kind: "audit", path: "/admin/audit", label: copy.nav.audit, Icon: FileSearch },
  ];

  function onNavClick(event: MouseEvent<HTMLAnchorElement>, path: string) {
    event.preventDefault();
    navigate(path);
  }

  return (
    <div className="cd-shell sg-shell" data-density="compact">
      <a className="cd-skip" href="#support-main">
        {copy.skipToContent}
      </a>

      <header className="sg-topbar">
        <div className="sg-topbar-inner">
          <div className="sg-context-cluster">
            <Brand locale={locale} />
            <span className="sg-scope-pill">
              <ShieldCheck size={16} aria-hidden="true" />
              <span>{copy.workspaceLabel}</span>
            </span>
          </div>

          <div className="sg-actions">
            <Button
              variant="quiet"
              onClick={() => onChangeLocale(locale === "ar-EG" ? "en-EG" : "ar-EG")}
            >
              <Globe2 size={18} aria-hidden="true" />
              <span>{copy.switchLang}</span>
            </Button>
          </div>
        </div>
      </header>

      <div className="sg-body">
        <nav className="sg-rail" aria-label={copy.workspaceLabel}>
          <span className="sg-rail-heading">{copy.nav.staffGroup}</span>
          {staffNav.map(({ kind, path, label, Icon }) => (
            <a
              key={kind}
              href={path}
              className="sg-nav-link"
              aria-current={route === kind ? "page" : undefined}
              onClick={(e) => onNavClick(e, path)}
            >
              <Icon size={18} aria-hidden="true" />
              <span>{label}</span>
            </a>
          ))}

          <span className="sg-rail-heading">{copy.nav.adminGroup}</span>
          {adminNav.map(({ kind, path, label, Icon }) => (
            <a
              key={kind}
              href={path}
              className="sg-nav-link"
              aria-current={route === kind ? "page" : undefined}
              onClick={(e) => onNavClick(e, path)}
            >
              <Icon size={18} aria-hidden="true" />
              <span>{label}</span>
            </a>
          ))}
        </nav>

        <main id="support-main" ref={mainRef} tabIndex={-1} className="sg-main">
          {route === "handoffs" && (
            <HandoffQueue clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} />
          )}
          {route === "activity" && (
            <BranchActivity clinicId={clinicId} branchId={branchId} locale={locale} />
          )}
          {import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1" && route === "inbox" && (
            <p><a href={`/work/queue/updates?${new URLSearchParams({clinic: clinicId, branch: branchId, lang: locale})}`}>
              {locale === "ar-EG" ? "حالة توصيل تحديثات الانتظار" : "Queue update delivery status"}
            </a></p>
          )}
          {route === "inbox" && (
            <InternalNotices clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} />
          )}
          {route === "support" && (
            <SupportDesk clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} />
          )}
          {route === "overview" && (
            <AdminOverview
              clinicId={clinicId}
              branchId={branchId}
              locale={locale}
              mode="overview"
              onNavigate={navigate}
            />
          )}
          {route === "health" && (
            <AdminOverview
              clinicId={clinicId}
              branchId={branchId}
              locale={locale}
              mode="health"
              onNavigate={navigate}
            />
          )}
          {route === "settings" && (
            <AdminControls clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} mode="flags" />
          )}
          {route === "users" && (
            <AdminControls clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} mode="users" />
          )}
          {route === "audit" && (
            <AdminControls clinicId={clinicId} branchId={branchId} csrf={csrf} locale={locale} mode="audit" />
          )}
        </main>
      </div>
    </div>
  );
}
