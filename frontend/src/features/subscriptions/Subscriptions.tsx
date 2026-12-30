import { useEffect, useRef, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { FinanceError, financeRequest, financeWrite, money } from "../finance/api";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../finance/finance.css";
import { copy } from "./messages";

type Metric = keyof typeof copy["en-EG"]["metrics"];
type Limits = Record<Metric, number>;
type Plan = { code: string; revision: number; amount_minor: number; limits: Limits };
type Catalog = { plans: Plan[]; currency: string };
type Clinic = { id: string; name_ar: string; name_en: string };
type Status = { plan_code: string; version: number; state: string; period_end: string | null; cancel_at_end: boolean; next_plan_code: string | null };
type Usage = { metrics: Record<Metric, { used: number; reserved: number; limit: number; remaining: number; warning_percent: number }> };
type Quote = { id: string; plan_code: string; version: number; amount_minor: number; currency: string; effective_at: string;
  next_charge_at: string | null; next_charge_minor: number | null; limits: Limits };
type Invoice = { id: string; status: string; amount_minor: number; created_at: string };
type Statement = { currency: string; invoices: Invoice[] };

function message(err: unknown, fallback: string) {
  return err instanceof FinanceError && err.message ? err.message : fallback;
}

export default function Subscriptions() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  const strings = copy[locale];
  const [clinics, setClinics] = useState<Clinic[]>([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    financeRequest<{ items: Clinic[] }>("/subscriptions/workplaces", locale, { signal: controller.signal })
      .then(({ items }) => {
        if (controller.signal.aborted) return;
        setClinics(items);
        setSelected(current => items.find(clinic => clinic.id === current)?.id ?? items[0]?.id ?? "");
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setSelected("");
          setClinics([]);
          setError(message(err, strings.error));
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [locale, strings.error]);

  const nextLocale = locale === "ar-EG" ? "en-EG" : "ar-EG";
  return <LocaleProvider locale={locale}>
    <div className="cd-shell finance-shell">
      <a className="cd-skip" href="#subscription-main">{strings.skip}</a>
      <header className="finance-header">
        <Brand locale={locale} />
        <Button variant="quiet" lang={nextLocale} onClick={() => setLocale(nextLocale)}>
          {nextLocale === "ar-EG" ? "العربية" : "English"}
        </Button>
      </header>
      <main id="subscription-main" tabIndex={-1} className="finance-main">
        <h1>{strings.title}</h1>
        <p className="finance-channel-note">{strings.sandbox}</p>
        {loading && <p role="status">{strings.loading}</p>}
        {error && <p role="alert">{error} <a href="/work/select">{strings.signIn}</a></p>}
        {!loading && !error && !clinics.length && <p>{strings.empty}</p>}
        {!loading && !error && !!clinics.length && <label>
          {strings.clinic}{" "}
          <select value={selected} onChange={event => setSelected(event.target.value)}>
            {clinics.map(clinic => <option key={clinic.id} value={clinic.id}>
              {locale === "ar-EG" ? clinic.name_ar : clinic.name_en}
            </option>)}
          </select>
        </label>}
        {!loading && !error && selected && <ClinicSubscription key={selected + locale} clinic={selected} locale={locale} />}
      </main>
    </div>
  </LocaleProvider>;
}

function ClinicSubscription({ clinic, locale }: { clinic: string; locale: Locale }) {
  const strings = copy[locale];
  const base = "/clinics/" + encodeURIComponent(clinic);
  const route = base + "/subscription";
  const [data, setData] = useState<{ catalog: Catalog; status: Status; usage: Usage; statement: Statement }>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revision, refresh] = useState(0);
  const [plan, setPlan] = useState("");
  const [trial, setTrial] = useState(false);
  const [renew, setRenew] = useState(false);
  const [quote, setQuote] = useState<Quote>();
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const acceptKey = useRef("");
  const cancelKey = useRef("");
  const quoteHeading = useRef<HTMLHeadingElement>(null);
  const date = (value: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short",
    timeZone: "Africa/Cairo" }).format(new Date(value));

  useEffect(() => {
    const abort = new AbortController();
    const load = <T,>(path: string) => financeRequest<T>(path, locale, { signal: abort.signal });
    Promise.all([load<Catalog>("/plans"), load<Status>(route), load<Usage>(base + "/usage"), load<Statement>(route + "/export")])
      .then(([catalog, status, usage, statement]) => {
        if (abort.signal.aborted) return;
        setData({ catalog, status, usage, statement });
        setPlan(current => current || catalog.plans.find(item => item.code !== status.plan_code)?.code || "");
      })
      .catch(err => {
        if (!abort.signal.aborted) { setData(undefined); setError(message(err, strings.error)); }
      });
    return () => abort.abort();
  }, [base, locale, revision, route, strings.error]);

  useEffect(() => { if (quote) quoteHeading.current?.focus(); }, [quote]);
  const loading = !data && !error;

  async function act(operation: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try { await operation(); }
    catch (err) { setError(message(err, strings.error)); }
    finally { setBusy(false); }
  }

  function resetQuote() { setQuote(undefined); setAgreed(false); }
  function preview(event: FormEvent) {
    event.preventDefault();
    resetQuote();
    void act(async () => {
      const result = await financeWrite<Quote>(route + "/preview", locale, {
        body: { plan_code: plan, trial, renewal_opt_in: renew && !trial },
      });
      acceptKey.current = crypto.randomUUID();
      setQuote(result);
    });
  }

  function accept() {
    if (!quote || !agreed) return;
    void act(async () => {
      const checkout = quote.amount_minor > 0;
      await financeWrite(route + (checkout ? "/checkout" : "/change"), locale, {
        body: { quote_id: quote.id, agreed_to_terms: true }, key: acceptKey.current, version: quote.version,
      });
      resetQuote();
      setNotice(checkout ? strings.invoiceOpened : strings.updated);
      refresh(current => current + 1);
    });
  }

  function cancel() {
    if (!data || !confirmCancel) return;
    void act(async () => {
      await financeWrite(route + "/cancel", locale, { key: cancelKey.current, version: data.status.version });
      setConfirmCancel(false);
      resetQuote();
      setNotice(strings.updated);
      refresh(current => current + 1);
    });
  }

  function simulate(invoice: Invoice, outcome: "captured" | "failed") {
    void act(async () => {
      const decision = await financeWrite<{ status: string }>(
        route + "/invoices/" + encodeURIComponent(invoice.id) + "/simulate", locale, { body: { outcome } },
      );
      setNotice(strings.states[decision.status] ?? strings.updated);
      resetQuote();
      refresh(current => current + 1);
    });
  }

  function download() {
    if (!data) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(data.statement, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "caredesk-subscription-invoices.json";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const planName = (code: string) => strings.plans[code] ?? code;
  return <>
    {loading && <p role="status">{strings.loading}</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!data && !loading && <Button onClick={() => { setError(""); refresh(x => x + 1); }}>{strings.retry}</Button>}
    {data && <>
      <section className="finance-panel">
        <h2>{strings.current}</h2>
        <p>{planName(data.status.plan_code)} · {strings.states[data.status.state]}</p>
        {data.status.period_end && <p>{strings.periodEnd} <bdi>{date(data.status.period_end)}</bdi></p>}
        {data.status.next_plan_code && <p>{strings.scheduled} {planName(data.status.next_plan_code)}</p>}
        {data.status.cancel_at_end && <p>{strings.cancelScheduled}</p>}
        <p>{strings.continuity}</p>
        {data.status.period_end && !data.status.cancel_at_end && (
          confirmCancel ? <div className="finance-date-filter">
            <Button disabled={busy} onClick={cancel}>{strings.confirmCancel}</Button>
            <Button variant="quiet" onClick={() => setConfirmCancel(false)}>{strings.back}</Button>
          </div> : <Button disabled={busy} variant="quiet" onClick={() => {
            cancelKey.current = crypto.randomUUID(); setConfirmCancel(true);
          }}>{strings.cancel}</Button>
        )}
      </section>
      <section className="finance-panel">
        <h2>{strings.usage}</h2>
        <dl className="finance-amounts">
          {Object.entries(data.usage.metrics).map(([id, metric]) => <div key={id}>
            <dt>{strings.metrics[id as Metric]}</dt>
            <dd><bdi>{metric.used + metric.reserved} / {metric.limit}</bdi></dd>
            {metric.warning_percent > 0 && <dd><small>{strings.warning} {metric.warning_percent}%</small></dd>}
          </div>)}
        </dl>
      </section>
      <section className="finance-panel">
        <h2>{strings.change}</h2>
        <form className="finance-form" onSubmit={preview}>
          <label>{strings.plan}{" "}
            <select value={plan} onChange={event => { setPlan(event.target.value); resetQuote(); }}>
              {data.catalog.plans.map(item => <option key={item.code} value={item.code}>
                {planName(item.code)} · {money(item.amount_minor, data.catalog.currency, locale)}
              </option>)}
            </select>
          </label>
          <label><input type="checkbox" checked={trial} onChange={event => {
            setTrial(event.target.checked); setRenew(false); resetQuote();
          }} /> {strings.trial}</label>
          <label><input type="checkbox" checked={renew} disabled={trial} onChange={event => {
            setRenew(event.target.checked); resetQuote();
          }} /> {strings.renew}</label>
          <Button type="submit" disabled={busy || !plan}>{strings.preview}</Button>
        </form>
        {quote && <>
          <h3 ref={quoteHeading} tabIndex={-1}>{strings.quote} · {planName(quote.plan_code)}</h3>
          <dl className="finance-amounts">
            <div><dt>{strings.price}</dt><dd><bdi>{money(quote.amount_minor, quote.currency, locale)}</bdi></dd></div>
            <div><dt>{strings.effective}</dt><dd><bdi>{date(quote.effective_at)}</bdi></dd></div>
            <div><dt>{strings.nextCharge}</dt><dd>{quote.next_charge_minor === null ? strings.noCharge : <>
              <bdi>{money(quote.next_charge_minor, quote.currency, locale)}</bdi>
              {quote.next_charge_at && <> · <bdi>{date(quote.next_charge_at)}</bdi></>}
            </>}</dd></div>
            {Object.entries(quote.limits).map(([id, limit]) => <div key={id}>
              <dt>{strings.metrics[id as Metric]}</dt><dd>{limit}</dd>
            </div>)}
          </dl>
          <label><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} /> {strings.agree}</label>
          <Button disabled={busy || !agreed} onClick={accept}>{strings.confirm}</Button>
        </>}
      </section>
      <section className="finance-panel">
        <h2>{strings.invoices}</h2>
        {!data.statement.invoices.length && <p>{strings.noInvoices}</p>}
        {data.statement.invoices.map(invoice => <article key={invoice.id} className="finance-stack">
          <p><bdi>{money(invoice.amount_minor, data.statement.currency, locale)}</bdi> · {strings.states[invoice.status]}
            {" · "}<bdi>{date(invoice.created_at)}</bdi></p>
          {invoice.status === "open" && <div className="finance-date-filter">
            <Button disabled={busy} onClick={() => simulate(invoice, "captured")}>{strings.capture}</Button>
            <Button disabled={busy} variant="quiet" onClick={() => simulate(invoice, "failed")}>{strings.fail}</Button>
          </div>}
        </article>)}
        <Button variant="quiet" onClick={download}>{strings.download}</Button>
      </section>
    </>}
  </>;
}
