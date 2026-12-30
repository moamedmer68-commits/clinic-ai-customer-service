import { useEffect, useRef, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { FinanceError, financeRequest, financeWrite } from "../finance/api";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../finance/finance.css";
import { copy, views, type View } from "./messages";

const prefix = "/admin/platform";
const availableViews = views.filter(view => view !== "subscriptions" || import.meta.env.VITE_SUBSCRIPTIONS_ENABLED === "1");
type Clinic = { id: string; name_ar: string; name_en: string; status: string; policy_version: number };
type Decision = { id: string; clinic_id: string | null; action: string; state: string; version: number;
  before_status: string; after_status: string | null; expected_revision: number; after_revision: number | null;
  expires_at: string; reason_code: string };
type Flag = { key: string; clinic_id: string | null; enabled: boolean; version: number };
type AuditJob = { id: string; expires_at: string };

function viewFromPath(): View {
  const last = location.pathname.split("/").filter(Boolean).at(-1);
  return availableViews.find(key => key === last) ?? "overview";
}

export default function PlatformAdmin() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  return <LocaleProvider locale={locale}><Workspace locale={locale} setLocale={setLocale} /></LocaleProvider>;
}

function Workspace({ locale, setLocale }: { locale: Locale; setLocale: (loc: Locale) => void }) {
  const strings = copy[locale];
  const view = viewFromPath();
  const other = locale === "ar-EG" ? "en-EG" : "ar-EG";
  const [signingIn, setSigningIn] = useState(false);
  return <div className="cd-shell finance-shell">
    <a className="cd-skip" href="#platform-main">{strings.skip}</a>
    <header className="finance-header">
      <Brand locale={locale} />
      <div className="finance-date-filter">
        <Button variant="quiet" onClick={() => setSigningIn(true)}>{strings.signIn}</Button>
        <Button variant="quiet" lang={other} onClick={() => setLocale(other)}>
          {other === "ar-EG" ? "العربية" : "English"}
        </Button>
      </div>
    </header>
    <main id="platform-main" tabIndex={-1} className="finance-main">
      <h1>{strings.views[view]}</h1>
      <nav aria-label={strings.navigation} className="finance-date-filter">
        {availableViews.map(key => <a key={key} href={prefix + "/" + key + "?lang=" + locale}
          aria-current={view === key ? "page" : undefined}>{strings.views[key]}</a>)}
        <a href={"/admin/support?lang=" + locale}>{strings.support}</a>
        {import.meta.env.VITE_OUTCOMES_ENABLED === "1" && <a href={"/admin/reviews?lang=" + locale}>
          {locale === "ar-EG" ? "مراجعة التقييمات" : "Review moderation"}
        </a>}
        {import.meta.env.VITE_APPROVED_CHANNEL_ENABLED === "1" && <a href={"/admin/channel-approvals?lang=" + locale}>
          {locale === "ar-EG" ? "موافقات القنوات" : "Channel approvals"}
        </a>}
      </nav>
      {signingIn ? <PlatformSignIn key={locale} locale={locale} onClose={() => setSigningIn(false)} />
        : <PlatformView key={locale + view} view={view} locale={locale} />}
    </main>
  </div>;
}

function PlatformSignIn({ locale, onClose }: { locale: Locale; onClose: () => void }) {
  const strings = copy[locale];
  const [challenge, setChallenge] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = event.currentTarget;
    const values = new FormData(form);
    const args = challenge ? { challenge_token: challenge, code: values.get("code") }
      : { email: values.get("email"), password: values.get("password") };
    form.reset();
    try {
      const response = await financeWrite<{ status: string; csrf_token?: string; challenge_token?: string }>(
        challenge ? "/auth/mfa/verify" : "/auth/login", locale, { body: { ...args, audience: "platform" } },
      );
      if (response.status === "mfa_required" && response.challenge_token) setChallenge(response.challenge_token);
      else if (response.status === "authenticated" && response.csrf_token) {
        sessionStorage.setItem("caredesk_csrf", response.csrf_token);
        onClose();
      } else setError(strings.unavailable);
    } catch (err) {
      setError(err instanceof FinanceError && err.message ? err.message : strings.unavailable);
    } finally { setBusy(false); }
  }

  return <section className="finance-panel">
    <h2>{strings.signIn}</h2>
    <form key={challenge || "login"} className="finance-form" onSubmit={event => void submit(event)}>
      {challenge ? <Field label={strings.code}>
        <input name="code" inputMode="numeric" autoComplete="one-time-code" required />
      </Field> : <>
        <Field label={strings.email}><input name="email" type="email" autoComplete="username" required /></Field>
        <Field label={strings.password}><input name="password" type="password" autoComplete="current-password" required /></Field>
      </>}
      {error && <p role="alert">{error}</p>}
      <Button type="submit" disabled={busy}>{challenge ? strings.verify : strings.signIn}</Button>
      <Button variant="quiet" onClick={onClose} disabled={busy}>{strings.back}</Button>
    </form>
  </section>;
}

function PlatformView({ locale, view }: { locale: Locale; view: View }) {
  const strings = copy[locale];
  const [data, setData] = useState<Record<string, unknown>>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revision, refresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [choice, setChoice] = useState<{ title: string; target: string; version: number; key: string; body: unknown }>();
  const [reason, setReason] = useState("policy");
  const [exportJob, setExportJob] = useState<AuditJob>();
  const [purpose, setPurpose] = useState("decision_review");
  const exportKey = useRef("");
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const abort = new AbortController();
    financeRequest<Record<string, unknown>>(prefix + "/" + view, locale, { signal: abort.signal })
      .then(result => { if (!abort.signal.aborted) setData(result); })
      .catch(err => {
        if (!abort.signal.aborted) {
          setData(undefined);
          setError(err instanceof FinanceError && err.message ? err.message : strings.unavailable);
        }
      });
    return () => abort.abort();
  }, [locale, revision, strings.unavailable, view]);
  useEffect(() => { if (choice) heading.current?.focus(); }, [choice]);

  async function confirm() {
    if (!choice || busy) return;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      await financeWrite(prefix + choice.target, locale, { body: choice.body, key: choice.key, version: choice.version });
      setChoice(undefined);
      setNotice(strings.saved);
      refresh(current => current + 1);
    } catch (err) {
      setError(err instanceof FinanceError && err.message ? err.message : strings.unavailable);
    } finally { setBusy(false); }
  }

  function choose(title: string, target: string, version: number, body: unknown) {
    setChoice({ title, target, version, body, key: crypto.randomUUID() });
  }

  async function exportAudit(action: "create" | "download" | "revoke") {
    if (busy) return;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const endpoint = prefix + "/audit/exports";
      if (action === "create") {
        exportKey.current ||= crypto.randomUUID();
        setExportJob(await financeWrite<AuditJob>(endpoint, locale, { key: exportKey.current, body: { purpose } }));
        exportKey.current = "";
      } else if (exportJob) {
        const receipt = await financeWrite(endpoint + "/" + exportJob.id + "/" + action, locale);
        if (action === "download") {
          const url = URL.createObjectURL(new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" }));
          const link = document.createElement("a");
          link.href = url;
          link.download = "caredesk-platform-audit.json";
          link.click();
          window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        }
        setExportJob(undefined);
        setNotice(action === "download" ? strings.exported : strings.revoked);
      }
    } catch (err) {
      setError(err instanceof FinanceError && err.message ? err.message : strings.unavailable);
      if (action !== "create" && err instanceof FinanceError && err.status === 410) setExportJob(undefined);
    } finally { setBusy(false); }
  }

  const label = (value: string) => strings.labels[value] ?? value.replaceAll("_", " ");
  const format = (value: unknown) => {
    if (typeof value === "number") return new Intl.NumberFormat(locale).format(value);
    if (typeof value === "boolean") return value ? strings.yes : strings.no;
    if (typeof value === "string") return label(value);
    return strings.unknown;
  };
  const clinicName = (clinic: Clinic) => locale === "ar-EG" ? clinic.name_ar : clinic.name_en;
  const items = data && Array.isArray(data.items) ? data.items : undefined;
  const decisionPath = (id: string | null) => id ? "/clinics/" + id + "/decisions" : "/settings/decisions";
  const flags = (items as Flag[] | undefined)?.filter(flag => flag.key === "clinic.published") ?? [];
  const publicationFlags = flags.some(flag => flag.clinic_id === null) ? flags :
    [{ key: "clinic.published", clinic_id: null, enabled: true, version: 1 }, ...flags];

  return <section className="finance-panel" aria-busy={busy}>
    {!data && !error && <p role="status">{strings.loading}</p>}
    {error && <p role="alert">{error}</p>}
    {!data && error && <Button variant="quiet" onClick={() => { setError(""); refresh(x => x + 1); }}>
      {strings.retry}
    </Button>}
    {notice && <p role="status">{notice}</p>}
    {data && view === "clinics" && <>
      <label>{strings.reason}{" "}<select value={reason} onChange={event => setReason(event.target.value)}>
        {["policy", "continuity", "verification"].map(code => <option value={code} key={code}>{label(code)}</option>)}
      </select></label>
      {(items as Clinic[] | undefined)?.map(clinic => <article className="finance-stack" key={clinic.id}>
        <h2>{clinicName(clinic)}</h2>
        <p>{label(clinic.status)} · {strings.revision} {clinic.policy_version}</p>
        {(clinic.status === "active" || clinic.status === "suspended") && (() => {
          const action = clinic.status === "active" ? "suspend" : "reopen";
          return <Button variant="quiet" disabled={busy || !!choice} onClick={() =>
            choose(label(action) + " · " + clinicName(clinic), "/clinics/" + clinic.id + "/decisions",
              clinic.policy_version, { action, reason_code: reason })}>{label(action)}</Button>;
        })()}
      </article>)}
    </>}
    {data && view === "decisions" && (items as Decision[] | undefined)?.map(decision => <article className="finance-stack" key={decision.id}>
      <h2>{label(decision.action)} · {label(decision.state)}</h2>
      <p>{decision.clinic_id ? <>{strings.clinic} <bdi>{decision.clinic_id}</bdi></> : strings.platform}</p>
      <p>{strings.reason} {label(decision.reason_code)} · {strings.revision} {decision.expected_revision}
        {decision.after_revision !== null && <> → {decision.after_revision}</>}</p>
      <p>{label(decision.before_status)}{decision.after_status && <> → {label(decision.after_status)}</>}</p>
      {decision.state === "pending" && <div className="finance-date-filter">
        <Button disabled={busy || !!choice} onClick={() =>
          choose(strings.apply, "/decisions/" + decision.id, decision.version, { decision: "apply" })}>{strings.apply}</Button>
        <Button variant="quiet" disabled={busy || !!choice} onClick={() =>
          choose(strings.decline, "/decisions/" + decision.id, decision.version, { decision: "decline" })}>{strings.decline}</Button>
      </div>}
      {decision.state === "applied" && decision.after_revision !== null && <Button variant="quiet" disabled={busy || !!choice}
        onClick={() => choose(strings.rollback, decisionPath(decision.clinic_id), decision.after_revision!,
          { action: "rollback", reason_code: "rollback", rollback_of: decision.id })}>{strings.rollback}</Button>}
    </article>)}
    {data && view === "settings" && publicationFlags.map(flag => {
      const action = flag.enabled ? "disable_publication" : "enable_publication";
      return <article className="finance-stack" key={flag.clinic_id ?? "platform"}>
        <h2>{strings.publication}</h2>
        <p>{flag.clinic_id ? <bdi>{flag.clinic_id}</bdi> : strings.platform} · {label(flag.enabled ? "enabled" : "disabled")}</p>
        <Button variant="quiet" disabled={busy || !!choice} onClick={() =>
          choose(label(action), decisionPath(flag.clinic_id), flag.version, { action, reason_code: "policy" })}>
          {label(action)}
        </Button>
      </article>;
    })}
    {data && view !== "clinics" && view !== "decisions" && (items ?? [data]).map((item, index) =>
      <dl className="finance-amounts" key={index}>
        {Object.entries(item as Record<string, unknown>).filter(([, value]) => value === null || typeof value !== "object")
          .map(([field, value]) => <div key={field}><dt>{label(field)}</dt><dd><bdi>{format(value)}</bdi></dd></div>)}
      </dl>)}
    {items?.length === 0 && view !== "settings" && <p>{strings.empty}</p>}
    {data && view === "audit" && <section className="finance-panel">
      <h2>{strings.auditExport}</h2>
      {exportJob ? <>
        <p>{strings.exportExpires} <bdi>{new Intl.DateTimeFormat(locale, { timeStyle: "short", timeZone: "Africa/Cairo" })
          .format(new Date(exportJob.expires_at))}</bdi></p>
        <div className="finance-date-filter">
          <Button disabled={busy} onClick={() => void exportAudit("download")}>{strings.download}</Button>
          <Button disabled={busy} variant="quiet" onClick={() => void exportAudit("revoke")}>{strings.revoke}</Button>
        </div>
      </> : <div className="finance-date-filter">
        <label>{strings.purpose}{" "}<select value={purpose} onChange={event => {
          setPurpose(event.target.value); exportKey.current = "";
        }}>
          <option value="decision_review">{strings.decisionReview}</option>
          <option value="compliance_review">{strings.complianceReview}</option>
        </select></label>
        <Button disabled={busy} onClick={() => void exportAudit("create")}>{strings.prepare}</Button>
      </div>}
    </section>}
    {choice && <section className="finance-panel" aria-labelledby="platform-review">
      <h2 id="platform-review" ref={heading} tabIndex={-1}>{choice.title}</h2>
      <p>{strings.revision} {choice.version}</p>
      <div className="finance-date-filter">
        <Button disabled={busy} onClick={() => void confirm()}>{strings.confirm}</Button>
        <Button variant="quiet" disabled={busy} onClick={() => setChoice(undefined)}>{strings.back}</Button>
      </div>
    </section>}
  </section>;
}
