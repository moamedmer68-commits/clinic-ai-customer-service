import { CalendarDays, Clock3, DoorOpen, Globe2, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import { type Login, type Workplace, workplaceApi, WorkplaceError } from "../workplace-grants/api";
import { SignIn } from "../workplace-grants/SignIn";
import { schedulingApi, SchedulingError, type Hours } from "./api";
import { Calendar } from "./Calendar";
import { Closures } from "./Closures";
import { SlotSelection } from "./SlotSelection";
import { WorkingHours } from "./WorkingHours";
import { copyFor, label } from "./copy";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "../workplace-grants/workplace.css";
import "./scheduling.css";

const calendar = "/work/calendar";
const hoursPath = "/work/hours";
const closures = "/work/closures";
const pathItems = [[calendar, "calendar", CalendarDays], [hoursPath, "hours", Clock3], [closures, "closures", ShieldAlert]] as const;
const scopeKey = (item: Workplace) => item.clinic_id + ":" + item.branch_id;

export default function Scheduling() {
  const [locale, setLocale] = useState(initialLocale);
  function toggle() {
    const next = locale === "en-EG" ? "ar-EG" : "en-EG";
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return <LocaleProvider locale={locale}><Workspace toggle={toggle} /></LocaleProvider>;
}

function Workspace({ toggle }: { toggle: () => void }) {
  const { locale } = useLocale();
  const copy = copyFor(locale);
  const [path, setPath] = useState(location.pathname);
  const [session, setSession] = useState<Login>();
  const [workplaces, setWorkplaces] = useState<Workplace[]>();
  const [selection, setSelection] = useState("");
  const [hours, setHours] = useState<Hours>();
  const [generation, setGeneration] = useState(0);
  const [problem, setProblem] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const publicView = path.startsWith("/book/");
  const main = useRef<HTMLElement>(null);
  const needsFocus = useRef(false);
  const scope = workplaces?.find(item => scopeKey(item) === selection);
  const manages = scope?.role_codes.some(code => ["clinic_owner", "clinic_manager"].includes(code));
  const worksHours = manages || scope?.role_codes.includes("doctor");
  const canOpen = path === calendar || (path === hoursPath && worksHours) || (path === closures && worksHours);

  const invalidate = useCallback(() => {
    setWorkplaces(undefined);
    setHours(undefined);
    setProblem("");
    setGeneration(value => value + 1);
  }, []);
  const denied = useCallback((error: unknown) => {
    if (!(error instanceof SchedulingError || error instanceof WorkplaceError)) return;
    if (error.status === 401) {
      setSession(undefined);
      setSelection("");
      setWorkplaces(undefined);
      setHours(undefined);
      setProblem("signedOut");
    } else if ([403, 404].includes(error.status)) {
      setSelection("");
      setHours(undefined);
      setProblem("denied");
    }
  }, []);

  useEffect(() => {
    if (!session || publicView) return;
    const controller = new AbortController();
    workplaceApi.workplaces(locale, controller.signal).then(items => {
      setWorkplaces(items);
      setSelection(prior => items.some(item => scopeKey(item) === prior) ? prior : "");
    }).catch(error => {
      if (controller.signal.aborted) return;
      setWorkplaces(undefined);
      setProblem("unavailable");
      denied(error);
    });
    return () => controller.abort();
  }, [publicView, session, locale, generation, denied]);

  useEffect(() => {
    if (!scope || publicView || !canOpen) return;
    const controller = new AbortController();
    schedulingApi.hours(scope, locale, controller.signal).then(setHours).catch(error => {
      if (controller.signal.aborted) return;
      setProblem("unavailable");
      denied(error);
    });
    return () => controller.abort();
  }, [scope, locale, generation, publicView, canOpen, denied]);

  useEffect(() => {
    function back() {
      if (!pathItems.some(([url]) => url === location.pathname) && !location.pathname.startsWith("/book/")) {
        location.reload();
        return;
      }
      needsFocus.current = true;
      setPath(location.pathname);
      if (session) invalidate();
    }
    function restored() {
      if (session && document.visibilityState === "visible") invalidate();
    }
    function shown(event: PageTransitionEvent) { if (event.persisted) restored(); }
    window.addEventListener("popstate", back);
    window.addEventListener("pageshow", shown);
    document.addEventListener("visibilitychange", restored);
    return () => {
      window.removeEventListener("popstate", back);
      window.removeEventListener("pageshow", shown);
      document.removeEventListener("visibilitychange", restored);
    };
  }, [session, invalidate]);

  useEffect(() => {
    if (needsFocus.current) main.current?.focus();
    needsFocus.current = false;
  }, [path, selection]);

  function navigate(event: MouseEvent<HTMLAnchorElement>, next: string) {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (path === next) return;
    needsFocus.current = true;
    setProblem("");
    history.pushState(null, "", next + "?lang=" + locale);
    setPath(next);
  }

  async function signOut() {
    if (!session || signingOut) return;
    setSigningOut(true);
    setSession(undefined);
    setWorkplaces(undefined);
    setSelection("");
    setHours(undefined);
    setProblem("");
    try { await workplaceApi.logout({ locale, csrf: session.csrf_token }); }
    catch { setProblem("signedOut"); }
    finally { setSigningOut(false); }
  }

  const query = new URLSearchParams(location.search);
  const HeadingIcon = pathItems.find(([url]) => url === path)?.[2] ?? CalendarDays;
  const title = copy[pathItems.find(([url]) => url === path)?.[1] ?? "calendar"];
  return <div className="cd-shell sch-shell">
    <a href="#schedule-main" className="cd-skip">{copy.skip}</a>
    <header className="sch-header">
      <div className="cd-container sch-header-inner">
        <Brand locale={locale} />
        {scope && !publicView && <nav aria-label={copy.calendar}>
          {pathItems.filter(([url]) => url === calendar || worksHours)
            .map(([url, key, Icon]) => <a key={url} href={url + "?lang=" + locale}
              aria-current={path === url ? "page" : undefined} onClick={event => navigate(event, url)}><Icon size={17} aria-hidden="true" />{copy[key]}</a>)}
        </nav>}
        <Button variant="quiet" onClick={toggle} lang={locale === "en-EG" ? "ar" : "en"}><Globe2 size={17} aria-hidden="true" />{copy.language}</Button>
      </div>
    </header>
    <main className="cd-container sch-main" id="schedule-main" ref={main} tabIndex={-1}>
      {publicView ? <SlotSelection clinic_id={query.get("clinic") ?? ""} branch_id={query.get("branch") ?? ""}
        service={path.split("/")[2] ?? ""} />
        : <div className="sch-stack">
          {problem && <Feedback phase={problem === "unavailable" ? "error" : "denied"}
            title={problem === "signedOut" ? copy.signedOut : problem === "denied" ? copy.denied : copy.unavailable}
            action={session && <Button variant="secondary" onClick={invalidate}>{copy.refresh}</Button>} />}
          {!session && <SignIn onSignIn={value => { setProblem(""); setSession(value); }} />}
          {session && !scope && <section className="sch-card sch-stack">
            <h1>{copy.choose}</h1>
            {!workplaces && !problem && <Feedback phase="loading" title={copy.loading} />}
            {workplaces?.length === 0 && <Feedback phase="empty" title={copy.noWorkplaces} />}
            {workplaces?.map(item => <Button key={scopeKey(item)} variant="secondary" className="sch-workplace"
              onClick={() => { needsFocus.current = true; setProblem(""); setSelection(scopeKey(item)); }}>
              <bdi>{label(item.clinic_label, locale)}</bdi><bdi>{label(item.branch_label, locale)}</bdi>
            </Button>)}
            <Button variant="quiet" onClick={() => void signOut()}><DoorOpen size={18} aria-hidden="true" />{copy.signOut}</Button>
          </section>}
          {session && scope && <><div className="sch-intro">
            <HeadingIcon size={24} aria-hidden="true" />
            <div><h1>{title}</h1><p><bdi>{label(scope.clinic_label, locale)}</bdi> · <bdi>{label(scope.branch_label, locale)}</bdi></p></div>
            <div className="sch-inline"><Button variant="quiet" onClick={() => {
              needsFocus.current = true;
              setSelection("");
              setHours(undefined);
            }}>{copy.switch}</Button><Button variant="quiet" onClick={() => void signOut()}>{copy.signOut}</Button></div>
          </div>
            {!canOpen && <Feedback phase="denied" title={copy.denied} />}
            {canOpen && !hours && !problem && <Feedback phase="loading" title={copy.loading} />}
            {canOpen && hours && path === calendar && <Calendar hours={hours} scope={scope} onDenied={denied} />}
            {canOpen && hours && path === hoursPath && <WorkingHours key={scopeKey(scope)} hours={hours} scope={scope}
              csrf={session.csrf_token} onDenied={denied} assignmentOnly={!manages} />}
            {canOpen && hours && path === closures && <Closures key={scopeKey(scope)} hours={hours} scope={scope}
              csrf={session.csrf_token} onDenied={denied} assignmentOnly={!manages} />}
          </>}
        </div>}
    </main>
  </div>;
}
