import { Globe2, Shield, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { AdminPrivacy } from "./AdminPrivacy";
import { privacyCopy } from "./messages";
import { PatientPrivacy } from "./PatientPrivacy";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./privacy.css";

type PrivacyView = "patient" | "admin";

function parseView(pathname: string): PrivacyView {
  return pathname === "/admin/privacy" ? "admin" : "patient";
}

function loadCsrfToken(): string {
  try {
    return sessionStorage.getItem("caredesk_csrf_token") ?? "";
  } catch {
    return "";
  }
}

export default function PrivacyRights() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <PrivacyWorkspace onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function PrivacyWorkspace({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = privacyCopy(locale);
  const [view, setView] = useState<PrivacyView>(() => parseView(location.pathname));
  const [csrf] = useState<string>(loadCsrfToken);
  const [announcement, setAnnouncement] = useState("");
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const onPop = () => setView(parseView(location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const announce = useCallback((message: string) => {
    setAnnouncement("");
    queueMicrotask(() => setAnnouncement(message));
  }, []);

  function navigate(event: MouseEvent<HTMLAnchorElement>, path: "/me/privacy" | "/admin/privacy") {
    event.preventDefault();
    const url = new URL(path, location.origin);
    url.searchParams.set("lang", locale);
    history.pushState(null, "", url);
    setView(parseView(path));
    queueMicrotask(() => mainRef.current?.focus());
  }

  return (
    <div className="cd-shell pr-shell" lang={locale} dir={locale === "ar-EG" ? "rtl" : "ltr"}>
      <a className="cd-skip" href="#privacy-main">{copy.skipToMain}</a>
      <header className="pr-topbar">
        <div className="pr-topbar-inner">
          <Brand locale={locale} />
          <nav className="pr-nav" aria-label="Privacy navigation">
            <a
              href={`/me/privacy?lang=${locale}`}
              aria-current={view === "patient" ? "page" : undefined}
              onClick={(e) => navigate(e, "/me/privacy")}
            >
              <ShieldCheck size={18} aria-hidden="true" />
              {copy.navPatient}
            </a>
            <a
              href={`/admin/privacy?lang=${locale}`}
              aria-current={view === "admin" ? "page" : undefined}
              onClick={(e) => navigate(e, "/admin/privacy")}
            >
              <Shield size={18} aria-hidden="true" />
              {copy.navAdmin}
            </a>
          </nav>
          <Button
            variant="quiet"
            onClick={() => onChangeLocale(locale === "ar-EG" ? "en-EG" : "ar-EG")}
          >
            <Globe2 size={18} aria-hidden="true" /> {copy.switchLangLabel}
          </Button>
        </div>
      </header>

      <div className="pr-sr-only" role="status" aria-live="polite" aria-atomic="true">
        {announcement}
      </div>

      <main id="privacy-main" ref={mainRef} tabIndex={-1}>
        {view === "admin" ? (
          <AdminPrivacy locale={locale} csrf={csrf} onAnnounce={announce} />
        ) : (
          <PatientPrivacy locale={locale} csrf={csrf} onAnnounce={announce} />
        )}
      </main>
    </div>
  );
}
