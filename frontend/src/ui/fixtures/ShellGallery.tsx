import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Button } from "../controls/Inputs";
import { Feedback } from "../feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../locale/LocaleProvider";
import { PatientNav } from "../navigation/PatientNav";
import { Shell } from "../navigation/Shell";
import { WorkNav } from "../navigation/WorkNav";
import { AuxiliarySamples } from "./AuxiliarySamples";
import { presentation } from "./decision";
import { DeskSample } from "./DeskSample";
import { PatientSample } from "./PatientSample";
import { canRead, decision, newView, readKey, scopeFor, type Audience, type Branch, type Intent, type Phase, type Route } from "./state";
import "../tokens.css";
import "../typography.css";
import "../layout.css";
import "../motion.css";
import "./gallery.css";

const audiences: Audience[] = ["public", "patient", "staff", "admin"];
function initialAudience(): Audience {
  const target = new URLSearchParams(location.search).get("view") as Audience;
  return audiences.includes(target) ? target : "patient";
}

export default function ShellGallery() {
  const [locale, setLocale] = useState(initialLocale);
  return <LocaleProvider locale={locale}>
    <Gallery onLanguage={() => setLocale(locale === "en-EG" ? "ar-EG" : "en-EG")} />
  </LocaleProvider>;
}

function Gallery({ onLanguage }: { onLanguage: () => void }) {
  const { locale, t } = useLocale();
  const [audience, setAudience] = useState(initialAudience);
  const [branch, setBranch] = useState<Branch>("a");
  const [phase, setPhase] = useState<Phase>("ready");
  const [reason, setReason] = useState<keyof typeof t>();
  const [filter, setFilter] = useState("");
  const [alternate, setAlternate] = useState(false);
  const [focusTarget, setFocusTarget] = useState(0);
  const [revision, setRevision] = useState(0);
  const generation = useRef(0);
  const cancellation = useRef<AbortController>();
  const events = useRef<Intent[]>([]);
  const evidence = useRef<ReturnType<typeof decision>>();
  const authority = useRef(true);
  const returnScroll = useRef(0);
  const restoreDiscovery = useRef(false);
  const route: Route = { audience, title: audience, id: audience, returnPoint: "shell-main" };
  const scope = scopeFor(audience, branch);
  const key = readKey(route, scope, newView(locale, generation.current));
  const activeKey = useRef(key);

  function invalidate() {
    generation.current++;
    cancellation.current?.abort();
    events.current = [];
    evidence.current = undefined;
  }
  useLayoutEffect(() => { activeKey.current = key; });
  useLayoutEffect(() => {
    if (phase === "loading") setPhase("stale");
    return invalidate;
  }, [locale]);
  useLayoutEffect(() => {
    if (!focusTarget) return;
    document.querySelector<HTMLElement>("#shell-main h1")?.focus({ preventScroll: true });
    if (restoreDiscovery.current && audience === "public") {
      restoreDiscovery.current = false;
      window.scrollTo(0, returnScroll.current);
    }
  }, [focusTarget, audience]);

  function navigate(next: Audience) {
    invalidate();
    authority.current = true;
    setPhase("ready");
    setReason(undefined);
    setAudience(next);
    setFocusTarget((value) => value + 1);
  }
  function workplace(next: Branch) {
    invalidate();
    setBranch(next);
    if (authority.current) setPhase(phase === "loading" || phase === "stale" ? "stale" : "ready");
    setFocusTarget((value) => value + 1);
  }
  function clear(next: Phase) {
    invalidate();
    authority.current = false;
    setPhase(next);
    setReason(undefined);
    setFocusTarget((value) => value + 1);
  }
  useEffect(() => {
    function restored(event: PageTransitionEvent) { if (event.persisted) clear("expired"); }
    function back() { if (audience !== "public" && location.hash !== "#shell-main") clear("expired"); }
    window.addEventListener("pageshow", restored);
    window.addEventListener("popstate", back);
    return () => {
      window.removeEventListener("pageshow", restored);
      window.removeEventListener("popstate", back);
    };
  }, [audience]);

  function read(code?: string, delayed = false) {
    invalidate();
    setRevision(generation.current);
    setReason(undefined);
    const session = new AbortController();
    cancellation.current = session;
    const expected = readKey(route, scope, newView(locale, generation.current));
    activeKey.current = expected;
    setPhase("loading");
    setTimeout(() => {
      if (session.signal.aborted || activeKey.current !== expected) return;
      if (!authority.current || !canRead(route, scope)) code = "denied";
      evidence.current = decision(!code, generation.current);
      if (code) {
        const next = presentation(code);
        setReason(next.text);
        setPhase(next.phase);
        if (next.phase === "expired" || next.phase === "denied") authority.current = false;
      } else {
        setPhase("ready");
      }
    }, delayed ? 1400 : 250);
  }
  function simulate(value: string) {
    if (value === "offline" || value === "empty") {
      invalidate();
      setReason(undefined);
      setPhase(value);
    } else if (value === "missing") {
      clear("denied");
    } else if (value) {
      read(value);
    }
  }
  const recordIntent = (intent: Intent) => { events.current = [...events.current.slice(-19), intent]; };
  const ready = phase === "ready" && authority.current && canRead(route, scope);
  const feedbackText = reason ?? (phase === "idle" ? "ready" : phase);
  return <Shell audience={audience} onAudience={navigate} onLanguage={onLanguage}>
    {audience === "patient" && <PatientSample alternate={alternate} onReturn={() => {
      restoreDiscovery.current = true;
      navigate("public");
    }} event={recordIntent} />}
    {audience === "public" && <PatientNav filter={filter} setFilter={setFilter} onChoose={(value) => {
      returnScroll.current = window.scrollY;
      setAlternate(value);
      navigate("patient");
    }} />}
    {(audience === "staff" || audience === "admin") && <>
      <div className="cd-page-top"><h1 tabIndex={-1}>{t[audience]}</h1>
        <p>{audience === "staff" ? t.deskIntro : t.adminIntro}</p></div>
      {audience === "staff" && <WorkNav branch={branch} onBranch={workplace} />}
      {ready ? (audience === "staff" ? <DeskSample key={`${branch}:${revision}`} branch={branch} /> : <AuxiliarySamples key={revision} />)
        : <div className="cd-panel cd-work-feedback"><Feedback phase={phase} title={t[feedbackText]}
          action={phase === "expired" || phase === "denied"
            ? <Button variant="secondary" onClick={() => navigate(audience)}>{t.signIn}</Button>
            : phase !== "loading" && <Button variant="secondary" onClick={() => {
              recordIntent({ kind: "retryRead", generation: generation.current });
              read();
            }}>{t.retry}</Button>}
        /></div>}
      <details className="cd-demo cd-desk-demo">
        <summary>{t.demoControls}</summary>
        <div className="cd-demo-fields">
          <Button variant="secondary" onClick={() => read(undefined, true)} disabled={!authority.current}>{t.load}</Button>
          <Button variant="secondary" onClick={() => read("unavailable", true)} disabled={!authority.current}>{t.loadError}</Button>
          <Button variant="quiet" onClick={() => clear("denied")}>{t.revoke}</Button>
          <Button variant="quiet" onClick={() => clear("expired")}>{t.expire}</Button>
          <Button variant="quiet" onClick={() => clear("expired")}>{t.logout}</Button>
          <label>{t.readCases}<select aria-label={t.readCases} value="" onChange={(event) => simulate(event.target.value)} disabled={!authority.current}>
            <option value="">{t.map}</option><option value="empty">{t.empty}</option><option value="offline">{t.offline}</option>
            <option value="validation_error">422 · {t.formError}</option><option value="unauthorized">401 · {t.expired}</option>
            <option value="denied">403 · {t.denied}</option><option value="not_found">404 · {t.denied}</option>
            <option value="scope_changed">409 · {t.stale}</option><option value="unavailable">503 · {t.error}</option>
            <option value="audit_unavailable">{t.audit}</option><option value="unknown">{t.error}</option>
            <option value="missing">{t.purpose} · {t.unavailable}</option>
          </select></label>
        </div>
      </details>
    </>}
  </Shell>;
}
