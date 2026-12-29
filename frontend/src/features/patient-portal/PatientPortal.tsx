import { Banknote, CalendarDays, Globe2, Heart, HelpCircle, Home, LogOut, UserRound, Users } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { CancelVisit } from "../booking/CancelVisit";
import { MoveVisit } from "../booking/MoveVisit";
import { VisitDetail } from "../booking/VisitDetail";
import {
  bookingApi,
  BookingApiError,
  portalApi,
  PortalApiError,
  type AuthResult,
  type PatientProfile,
  type VisitReceipt,
} from "./api";
import { Dashboard } from "./Dashboard";
import { GuestSlotPicker } from "./GuestSlotPicker";
import { portalCopy } from "./messages";
import { PatientAuth } from "./PatientAuth";
import { PatientReview } from "./PatientReview";
import { PrintableReceipt } from "./PrintableReceipt";
import { Profile } from "./Profile";
import {
  clearGuestSelection,
  clearPrivatePortalState,
  getStoredSubject,
  loadCsrf,
  loadGuestSelection,
  saveCsrf,
  setStoredSubject,
  validateReturnPath,
  type GuestSelection,
} from "./state";
import { SupportHelp } from "./SupportHelp";
import { VisitsList } from "./VisitsList";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "../booking/booking.css";
import "./portal.css";

type Route =
  | { kind: "dashboard" }
  | { kind: "visits" }
  | { kind: "profile" }
  | { kind: "help" }
  | { kind: "sign-in" }
  | { kind: "pick"; serviceId: string }
  | { kind: "review" }
  | { kind: "receipt"; id: string }
  | { kind: "visit"; id: string }
  | { kind: "move"; id: string }
  | { kind: "cancel"; id: string };

function parseRoute(pathname: string): Route {
  if (pathname === "/me") return { kind: "dashboard" };
  if (pathname === "/me/visits") return { kind: "visits" };
  if (pathname === "/me/profile") return { kind: "profile" };
  if (pathname === "/me/help") return { kind: "help" };
  if (pathname === "/me/sign-in") return { kind: "sign-in" };
  if (pathname === "/book/review") return { kind: "review" };
  let match = pathname.match(/^\/book\/([^/]+)$/);
  if (match) return { kind: "pick", serviceId: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)\/receipt$/);
  if (match) return { kind: "receipt", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)\/move$/);
  if (match) return { kind: "move", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)\/cancel$/);
  if (match) return { kind: "cancel", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)$/);
  if (match) return { kind: "visit", id: decodeURIComponent(match[1]) };
  return { kind: "dashboard" };
}

export default function PatientPortal() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <PortalWorkspace onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function PortalWorkspace({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);

  const [route, setRoute] = useState<Route>(() => parseRoute(location.pathname));
  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [csrf, setCsrf] = useState<string>(loadCsrf);
  const [selection, setSelection] = useState<GuestSelection | null>(loadGuestSelection);
  const [activeVisit, setActiveVisit] = useState<VisitReceipt | null>(null);
  const [visitLoading, setVisitLoading] = useState(false);
  const [visitForbidden, setVisitForbidden] = useState(false);
  const [visitError, setVisitError] = useState("");
  const [switchedNotice, setSwitchedNotice] = useState(false);
  const mainRef = useRef<HTMLElement>(null);

  const navigate = useCallback(
    (nextPath: string, opts: { search?: Record<string, string>; visit?: VisitReceipt | null } = {}) => {
      const url = new URL(nextPath, location.origin);
      url.searchParams.set("lang", locale);
      if (opts.search) {
        for (const [k, v] of Object.entries(opts.search)) {
          if (v) url.searchParams.set(k, v);
        }
      }
      history.pushState(null, "", url);
      if (opts.visit !== undefined) setActiveVisit(opts.visit);
      setVisitForbidden(false);
      setVisitError("");
      setRoute(parseRoute(url.pathname));
      queueMicrotask(() => mainRef.current?.focus());
    },
    [locale],
  );

  // Strict subject check & Scenario 3 account-switch isolation!
  const verifySession = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const me = await portalApi.me(locale, signal);
        const prevSubject = getStoredSubject();
        if (prevSubject && prevSubject !== me.user.id) {
          // Account switched! Wipe ALL previous subject private data and guest review immediately.
          clearPrivatePortalState({ clearSelection: true });
          setSelection(null);
          setActiveVisit(null);
          setSwitchedNotice(true);
        }
        setStoredSubject(me.user.id);
        setProfile(me);
      } catch (caught) {
        if (signal?.aborted) return;
        if (caught instanceof PortalApiError && caught.status === 401) {
          clearPrivatePortalState({ clearSelection: false });
          setProfile(null);
          setActiveVisit(null);
        }
      } finally {
        if (!signal?.aborted) setAuthChecked(true);
      }
    },
    [locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void verifySession(controller.signal);
    return () => controller.abort();
  }, [verifySession]);

  // Re-verify session on browser back/forward, bfcache pageshow, or tab visibility restore.
  useEffect(() => {
    const onPop = () => {
      setVisitForbidden(false);
      setVisitError("");
      setRoute(parseRoute(location.pathname));
    };
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) void verifySession();
    };
    const onVis = () => {
      if (document.visibilityState === "visible") void verifySession();
    };
    window.addEventListener("popstate", onPop);
    window.addEventListener("pageshow", onPageShow);
    document.addEventListener("visibilitychange", onVis);
    return () => {
      window.removeEventListener("popstate", onPop);
      window.removeEventListener("pageshow", onPageShow);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [verifySession]);

  // Load individual visit details for B03/B04/B05/B06 routes (strictly checking server ownership!).
  useEffect(() => {
    if (!profile) return;
    if (route.kind !== "receipt" && route.kind !== "visit" && route.kind !== "move" && route.kind !== "cancel") {
      return;
    }
    if (activeVisit && activeVisit.id === route.id && activeVisit.patient_id === profile.patient?.id) {
      return;
    }
    const controller = new AbortController();
    setVisitLoading(true);
    setVisitForbidden(false);
    setVisitError("");
    bookingApi
      .visit(route.id, locale, controller.signal)
      .then((loaded) => {
        setActiveVisit(loaded);
      })
      .catch((caught) => {
        if (controller.signal.aborted) return;
        if (caught instanceof BookingApiError && (caught.status === 404 || caught.status === 403)) {
          // Scenario 3: Foreign visit link -> wipe stale state, show zero foreign history, guide to re-select.
          setActiveVisit(null);
          clearGuestSelection();
          setSelection(null);
          setVisitForbidden(true);
        } else if (caught instanceof BookingApiError && caught.status === 401) {
          clearPrivatePortalState({ clearSelection: false });
          setProfile(null);
        } else {
          setVisitError(caught instanceof BookingApiError ? caught.message : copy.unavailable);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setVisitLoading(false);
      });
    return () => controller.abort();
  }, [route, profile, activeVisit, locale, copy.unavailable]);

  async function handleSignOut() {
    try {
      if (csrf) await portalApi.logout(csrf, locale);
    } catch {
      // Clear local session regardless of network outcome.
    }
    clearPrivatePortalState({ clearSelection: true });
    setProfile(null);
    setCsrf("");
    setSelection(null);
    setActiveVisit(null);
    setSwitchedNotice(false);
    navigate("/me/sign-in", { visit: null });
  }

  function handleAuthenticated(result: AuthResult) {
    const prevSubject = getStoredSubject();
    const switched = Boolean(prevSubject && prevSubject !== result.user.id);
    if (switched) {
      clearPrivatePortalState({ clearSelection: true });
      setSelection(null);
      setActiveVisit(null);
      setSwitchedNotice(true);
    }
    saveCsrf(result.csrf_token);
    setCsrf(result.csrf_token);
    setStoredSubject(result.user.id);
    setProfile({
      user: result.user,
      patient: result.patient ?? null,
      session: result.session,
    });
    setAuthChecked(true);

    const rawNext = new URLSearchParams(location.search).get("next");
    const safeTarget = switched
      ? "/me"
      : validateReturnPath(rawNext, selection ? "/book/review" : "/me");
    navigate(safeTarget);
  }

  function handleNavClick(event: MouseEvent<HTMLAnchorElement>, path: string) {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(path);
  }

  const query = new URLSearchParams(location.search);
  const requiresAuth = route.kind !== "pick" && route.kind !== "sign-in";
  const navItems = [
    { path: "/me", label: copy.navDashboard, Icon: Home },
    { path: "/me/visits", label: copy.navVisits, Icon: CalendarDays },
    { path: "/me/profile", label: copy.navProfile, Icon: UserRound },
    { path: "/me/help", label: copy.navHelp, Icon: HelpCircle },
  ];

  return (
    <div className="cd-shell pp-shell">
      <a className="cd-skip" href="#portal-main">
        {copy.skip}
      </a>

      <header className="pp-topbar">
        <div className="pp-topbar-inner">
          <Brand locale={locale} />
          {profile && (
            <nav className="pp-nav" aria-label={copy.navLabel}>
              {navItems.map(({ path, label, Icon }) => (
                <a
                  key={path}
                  href={`${path}?lang=${locale}`}
                  aria-current={location.pathname === path ? "page" : undefined}
                  onClick={(event) => handleNavClick(event, path)}
                >
                  <Icon size={17} aria-hidden="true" />
                  <span>{label}</span>
                </a>
              ))}
              {import.meta.env.VITE_SANDBOX_PAYMENTS_ENABLED === "1" && (
                <a href={`/me/payments?lang=${locale}`}>
                  <Banknote size={17} aria-hidden="true" />
                  <span>{locale === "ar-EG" ? "المدفوعات" : "Payments"}</span>
                </a>
              )}
              {import.meta.env.VITE_DELEGATED_ACCESS_ENABLED === "1" && (
                <a href={`/me/family?lang=${locale}`}>
                  <Users size={17} aria-hidden="true" />
                  <span>{locale === "ar-EG" ? "تفويض العائلة" : "Family access"}</span>
                </a>
              )}
              {(import.meta.env.VITE_DELEGATED_ACCESS_ENABLED === "1"
                || import.meta.env.VITE_PATIENT_FAVORITES_ENABLED === "1") && (
                <a href={`/me/favorites?lang=${locale}`}>
                  <Heart size={17} aria-hidden="true" />
                  <span>{locale === "ar-EG" ? "المفضلة" : "Favorites"}</span>
                </a>
              )}
            </nav>
          )}
          <div className="pp-topbar-actions">
            <Button
              type="button"
              variant="quiet"
              lang={locale === "en-EG" ? "ar" : "en"}
              onClick={() => onChangeLocale(locale === "en-EG" ? "ar-EG" : "en-EG")}
            >
              <Globe2 size={17} aria-hidden="true" />
              <span>{copy.switchLang}</span>
            </Button>
            {profile && (
              <Button type="button" variant="quiet" onClick={() => void handleSignOut()}>
                <LogOut size={17} aria-hidden="true" />
                <span>{copy.signOut}</span>
              </Button>
            )}
          </div>
        </div>
      </header>

      <main id="portal-main" ref={mainRef} className="pp-main" tabIndex={-1}>
        {switchedNotice && <Feedback phase="notice" title={copy.accountSwitchedNotice} />}

        {route.kind === "pick" && (
          <GuestSlotPicker
            clinicId={query.get("clinic") ?? ""}
            branchId={query.get("branch") ?? ""}
            serviceId={route.serviceId}
            initialDate={query.get("date") ?? undefined}
            signedIn={Boolean(profile)}
            onContinue={(chosen) => {
              setSelection(chosen);
              if (profile) {
                navigate("/book/review");
              } else {
                navigate("/me/sign-in", { search: { next: "/book/review" } });
              }
            }}
          />
        )}

        {import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1" && profile && route.kind === "pick" &&
          query.get("clinic") && query.get("branch") && (
            <p><a href={`/me/waiting?${new URLSearchParams({clinic: query.get("clinic")!, branch: query.get("branch")!,
              service: route.serviceId, lang: locale})}`}>
              {locale === "ar-EG" ? "انضم لقائمة الانتظار" : "Join the waiting list"}
            </a></p>
          )}

        {import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1" && profile && route.kind === "dashboard" && (
          <p><a href={`/me/notifications?lang=${locale}`}>{locale === "ar-EG" ? "الإشعارات" : "Notifications"}</a></p>
        )}

        {route.kind === "sign-in" && (
          <PatientAuth
            hasPendingSelection={Boolean(selection)}
            onAuthenticated={handleAuthenticated}
          />
        )}

        {requiresAuth && !authChecked && <Feedback phase="loading" title={copy.loading} />}

        {requiresAuth && authChecked && !profile && (
          <PatientAuth
            hasPendingSelection={Boolean(selection)}
            onAuthenticated={handleAuthenticated}
          />
        )}

        {requiresAuth && profile && route.kind === "dashboard" && (
          <Dashboard
            profile={profile}
            csrf={csrf}
            onOpenVisit={(visit) => navigate(`/visits/${visit.id}`, { visit })}
            onOpenVisits={() => navigate("/me/visits")}
            onOpenProfile={() => navigate("/me/profile")}
            onOpenHelp={() => navigate("/me/help")}
            onUnauthorized={() => {
              clearPrivatePortalState({ clearSelection: false });
              setProfile(null);
            }}
          />
        )}

        {requiresAuth && profile && route.kind === "visits" && (
          <VisitsList
            profile={profile}
            csrf={csrf}
            onOpenVisit={(visit) => navigate(`/visits/${visit.id}`, { visit })}
            onMoveVisit={(visit) => navigate(`/visits/${visit.id}/move`, { visit })}
            onCancelVisit={(visit) => navigate(`/visits/${visit.id}/cancel`, { visit })}
            onOpenHelp={() => navigate("/me/help")}
            onUnauthorized={() => {
              clearPrivatePortalState({ clearSelection: false });
              setProfile(null);
            }}
          />
        )}

        {requiresAuth && profile && route.kind === "profile" && (
          <Profile
            profile={profile}
            csrf={csrf}
            returnPath={query.get("next") ? validateReturnPath(query.get("next")) : undefined}
            onUpdated={(updated, nextLoc) => {
              setProfile(updated);
              if (nextLoc) onChangeLocale(nextLoc);
            }}
            onReturn={() => navigate(validateReturnPath(query.get("next"), "/me"))}
          />
        )}

        {requiresAuth && profile && route.kind === "help" && (
          <SupportHelp
            csrf={csrf}
            onUnauthorized={() => {
              clearPrivatePortalState({ clearSelection: false });
              setProfile(null);
            }}
          />
        )}

        {requiresAuth && profile && route.kind === "review" && (
          <PatientReview
            profile={profile}
            csrf={csrf}
            selection={selection}
            onConfirmed={(receipt) => navigate(`/visits/${receipt.id}/receipt`, { visit: receipt })}
            onChooseAnother={(clinic, branch, service, date) =>
              navigate(`/book/${encodeURIComponent(service)}`, { search: { clinic, branch, date } })
            }
            onOpenVisits={() => navigate("/me/visits")}
            onOpenHelp={() => navigate("/me/help")}
          />
        )}

        {requiresAuth &&
          profile &&
          (route.kind === "receipt" || route.kind === "visit" || route.kind === "move" || route.kind === "cancel") && (
            <>
              {visitLoading && <Feedback phase="loading" title={copy.loading} />}
              {!visitLoading && visitForbidden && (
                <section className="pp-card" aria-labelledby="pp-foreign-h1">
                  <h1 id="pp-foreign-h1">{copy.foreignVisitTitle}</h1>
                  <Feedback
                    phase="denied"
                    title={copy.foreignVisitTitle}
                    description={copy.foreignVisitDesc}
                    action={
                      <div className="pp-actions">
                        <Button type="button" onClick={() => navigate("/me/visits")}>
                          {copy.openMyVisits}
                        </Button>
                        <Button type="button" variant="secondary" onClick={() => navigate("/me")}>
                          {copy.startFreshBooking}
                        </Button>
                      </div>
                    }
                  />
                </section>
              )}
              {!visitLoading && !visitForbidden && visitError && <Feedback phase="error" title={visitError} />}

              {!visitLoading && !visitForbidden && activeVisit && route.kind === "receipt" && (
                <PrintableReceipt
                  visit={activeVisit}
                  onManage={() => navigate(`/visits/${activeVisit.id}`, { visit: activeVisit })}
                  onHome={() => navigate("/me")}
                  onMove={() => navigate(`/visits/${activeVisit.id}/move`, { visit: activeVisit })}
                  onCancel={() => navigate(`/visits/${activeVisit.id}/cancel`, { visit: activeVisit })}
                />
              )}

              {!visitLoading && !visitForbidden && activeVisit && route.kind === "visit" && (
                <VisitDetail
                  visit={activeVisit}
                  onMove={() => navigate(`/visits/${activeVisit.id}/move`, { visit: activeVisit })}
                  onCancel={() => navigate(`/visits/${activeVisit.id}/cancel`, { visit: activeVisit })}
                />
              )}

              {!visitLoading && !visitForbidden && activeVisit && route.kind === "move" && (
                <MoveVisit
                  visit={activeVisit}
                  csrf={csrf}
                  onMoved={(successor) => navigate(`/visits/${successor.id}/receipt`, { visit: successor })}
                  onBack={() => navigate(`/visits/${activeVisit.id}`, { visit: activeVisit })}
                />
              )}

              {!visitLoading && !visitForbidden && activeVisit && route.kind === "cancel" && (
                <CancelVisit
                  visit={activeVisit}
                  csrf={csrf}
                  onCancelled={(updated) => navigate(`/visits/${updated.id}`, { visit: updated })}
                  onBack={() => navigate(`/visits/${activeVisit.id}`, { visit: activeVisit })}
                />
              )}
            </>
          )}
      </main>
    </div>
  );
}
