import { AlertTriangle, Banknote, CheckCircle2, Clock, CreditCard, ShieldAlert, XCircle } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { branchPath, FinanceError, financeRequest, financeWrite, money, type Checkout,
  type Quote, type Refund, type Settlement } from "./api";
import { financeCopy, refundReasons } from "./messages";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./finance.css";

function route() {
  const path = location.pathname;
  if (path === "/admin/payments") return { kind: "admin" } as const;
  if (path === "/work/settlements") return { kind: "staff" } as const;
  const sandbox = path.match(/^\/payments\/sandbox\/([a-f0-9-]{36})$/i);
  if (sandbox) return { kind: "sandbox", id: sandbox[1] } as const;
  const visit = path.match(/^\/visits\/([a-f0-9-]{36})\/pay$/i);
  if (visit) return { kind: "quote", id: visit[1] } as const;
  return { kind: "history" } as const;
}

function localized(path: string, locale: Locale) {
  const url = new URL(path, location.origin);
  url.searchParams.set("lang", locale);
  return url.pathname + url.search;
}

function Price({ value, currency }: { value: number; currency: string }) {
  const { locale } = useLocale();
  return <bdi>{money(value, currency, locale)}</bdi>;
}

function ErrorNotice({ error }: { error: string }) {
  return error ? <p className="finance-message" role="alert" data-state="error">{error}</p> : null;
}

function useRequest<T>(path: string | null) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(path));
  const [revision, refresh] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    if (!path) return;
    setLoading(true);
    setError("");
    setData(null);
    financeRequest<T>(path, locale, { signal: abort.signal })
      .then(setData)
      .catch((err) => {
        if (!abort.signal.aborted) setError(err instanceof FinanceError && err.message ? err.message : copy.error);
      })
      .finally(() => { if (!abort.signal.aborted) setLoading(false); });
    return () => abort.abort();
  }, [locale, path, revision, copy.error]);

  useEffect(() => {
    const handlePageShow = (event: PageTransitionEvent) => {
      if (event.persisted) refresh((current) => current + 1);
    };
    window.addEventListener("pageshow", handlePageShow);
    return () => window.removeEventListener("pageshow", handlePageShow);
  }, []);
  return { data, setData, error, setError, loading, refresh: () => refresh((current) => current + 1) };
}

function useAction() {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const locked = useRef(false);
  async function perform(operation: () => Promise<void>) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await operation();
    } catch (err) {
      setError(err instanceof FinanceError && err.message ? err.message : copy.error);
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  return { busy, message, setMessage, error, setError, perform };
}

export default function Finance() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  return <LocaleProvider locale={locale}><FinanceShell setLocale={setLocale} /></LocaleProvider>;
}

function FinanceShell({ setLocale }: { setLocale: (locale: Locale) => void }) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const current = route();
  const nextLanguage = locale === "ar-EG" ? "en-EG" : "ar-EG";
  const title = current.kind === "staff" ? copy.settlement : current.kind === "admin" ? copy.monitoring
    : current.kind === "sandbox" ? copy.sandbox : current.kind === "quote" ? copy.quote : copy.history;
  useEffect(() => {
    document.title = `${title} — ${copy.brandName}`;
  }, [title, copy.brandName]);
  return <div className="cd-shell finance-shell">
    <a className="cd-skip" href="#finance-main">{copy.skipToContent}</a>
    <header className="finance-header">
      <Brand locale={locale} />
      <Button variant="quiet" lang={nextLanguage} onClick={() => {
        const next = new URL(location.href);
        next.searchParams.set("lang", nextLanguage);
        history.replaceState(null, "", next);
        setLocale(nextLanguage);
      }}>{nextLanguage === "ar-EG" ? "العربية" : "English"}</Button>
    </header>
    <main id="finance-main" tabIndex={-1} className="finance-main">
      <h1>{title}</h1>
      {current.kind === "quote" && <CheckoutScreen holdId={current.id} />}
      {current.kind === "sandbox" && <SandboxScreen id={current.id} />}
      {current.kind === "history" && <PaymentHistory />}
      {current.kind === "staff" && <SettlementScreen />}
      {current.kind === "admin" && <Monitoring />}
    </main>
  </div>;
}

function Amounts({ payment }: { payment: Pick<Checkout, "amount_minor" | "remaining_minor" | "currency"> }) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  return <dl className="finance-amounts">
    <div><dt>{copy.deposit}</dt><dd><Price value={payment.amount_minor} currency={payment.currency} /></dd></div>
    <div><dt>{copy.remaining}</dt><dd><Price value={payment.remaining_minor} currency={payment.currency} /></dd></div>
  </dl>;
}

function StateIcon({ state }: { state: Checkout["state"] }) {
  if (state === "confirmed") return <CheckCircle2 size={16} aria-hidden="true" />;
  if (state === "failed") return <XCircle size={16} aria-hidden="true" />;
  if (state === "review") return <AlertTriangle size={16} aria-hidden="true" />;
  return <Clock size={16} aria-hidden="true" />;
}

function Status({ payment }: { payment: Checkout }) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  return <div className="finance-status" role="status" aria-atomic="true">
    <span data-state={payment.state}><StateIcon state={payment.state} />{copy.status[payment.state]}</span>
    {payment.state === "pending" && <p>{payment.capture_verified ? copy.pendingCaptured : copy.pendingHelp}</p>}
    {payment.receipt_no && <p>{copy.receipt}: <bdi>{payment.receipt_no}</bdi></p>}
    {payment.visit_reference && <p>{copy.reference}: <bdi>{payment.visit_reference}</bdi></p>}
  </div>;
}

function CheckoutScreen({ holdId }: { holdId: string }) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const quote = useRequest<Quote>(`/me/payment-quotes/${holdId}`);
  const action = useAction();
  const [accepted, setAccepted] = useState(false);
  const [key] = useState(() => crypto.randomUUID());
  const data = quote.data;
  const payment = data?.checkout;
  const historyLink = <a href={localized("/me/payments", locale)}>{copy.history}</a>;
  function openCheckout(event: FormEvent) {
    event.preventDefault();
    if (!data || !accepted) return;
    void action.perform(async () => {
      const opened = await financeWrite<Checkout>(`${branchPath(data.clinic_id, data.branch_id)}/checkout`, locale, {
        version: data.version, key,
        body: { hold_id: holdId, expected_amount_minor: data.amount_minor, agreed_to_terms: true },
      });
      location.assign(localized(`/payments/sandbox/${opened.id}`, locale));
    });
  }
  if (quote.loading) return <p role="status">{copy.busy}</p>;
  if (!data) return <><ErrorNotice error={quote.error} />{historyLink}</>;
  return <article className="finance-panel">
    <Amounts payment={payment ?? data} />
    {payment ? <>
      <Status payment={payment} />
      <ErrorNotice error={action.error} />
      <div className="finance-actions">
        {payment.state === "pending" && !payment.capture_verified && <a href={localized(`/payments/sandbox/${payment.id}`, locale)}>{copy.start}</a>}
        {payment.state === "pending" && payment.capture_verified && <Button busy={action.busy} onClick={() =>
          void action.perform(async () => {
            const updated = await financeWrite<Checkout>(`/me/payments/${payment.id}/confirm`, locale);
            quote.setData({ ...data, checkout: updated });
          })
        }>{copy.confirm}</Button>}
        <Button variant="secondary" onClick={quote.refresh}>{copy.check}</Button>
        {historyLink}
        {payment.state === "review" && <a href={localized("/me/help", locale)}>{copy.support}</a>}
      </div>
    </> : <form className="finance-form" onSubmit={openCheckout}>
      <h2>{copy.terms}</h2>
      <p>{copy.termsText}</p>
      {data.expires_at && <p>{copy.expires} <bdi>{new Intl.DateTimeFormat(locale, {
        dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Cairo",
      }).format(new Date(data.expires_at))}</bdi> <bdi>Africa/Cairo</bdi></p>}
      <label className="finance-check"><input type="checkbox" required checked={accepted}
        onChange={(event) => setAccepted(event.target.checked)} />{copy.consent}</label>
      <ErrorNotice error={action.error} />
      <div className="finance-actions">
        <Button type="submit" busy={action.busy}>{copy.start}</Button>
        <a href={localized("/me/visits", locale)}>{copy.visit}</a>
      </div>
    </form>}
  </article>;
}

function SandboxScreen({ id }: { id: string }) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const payment = useRequest<Checkout>(`/me/payments/${id}`);
  const action = useAction();
  const data = payment.data;
  function simulate(outcome: "captured" | "failed") {
    if (!data) return;
    void action.perform(async () => {
      await financeWrite<Checkout>(`/me/payments/${id}/simulate`, locale, { body: { outcome } });
      location.assign(localized(`/visits/${data.hold_id}/pay`, locale));
    });
  }
  return <article className="finance-panel">
    <p>{copy.simulated}</p>
    {payment.loading && <p role="status">{copy.busy}</p>}
    <ErrorNotice error={payment.error || action.error} />
    {data && <>
      <Amounts payment={data} />
      <Status payment={data} />
      <div className="finance-actions">
        {data.state === "pending" && !data.capture_verified && <>
          <Button busy={action.busy} onClick={() => simulate("captured")}>{copy.simulateCapture}</Button>
          <Button variant="secondary" busy={action.busy} onClick={() => simulate("failed")}>{copy.simulateFailure}</Button>
        </>}
        <a href={localized(`/visits/${data.hold_id}/pay`, locale)}>{data.capture_verified ? copy.returnToVisit : copy.cancel}</a>
      </div>
    </>}
  </article>;
}

type HistoryPage = { items: Checkout[]; next_cursor: string | null };

function PaymentHistory() {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const history = useRequest<HistoryPage>("/me/payments");
  const action = useAction();
  const data = history.data;
  return <>
    {history.loading && <p role="status">{copy.busy}</p>}
    <ErrorNotice error={history.error || action.error} />
    {data?.items.length === 0 && <p>{copy.empty}</p>}
    {data && <ul className="finance-list">
      {data.items.map((row) => <li key={row.id}>
        <div className="finance-row">
          <div><Status payment={row} /></div>
          <strong><Price value={row.amount_minor} currency={row.currency} /></strong>
        </div>
        {row.refunded_minor > 0 && <p>{copy.refunded} <Price value={row.refunded_minor} currency={row.currency} /></p>}
        {row.pending_refund_minor > 0 && <p>{copy.pendingRefund} <Price value={row.pending_refund_minor} currency={row.currency} /></p>}
        <a href={localized(`/visits/${row.hold_id}/pay`, locale)}>{copy.check}</a>
      </li>)}
    </ul>}
    {data?.next_cursor && <Button variant="secondary" busy={action.busy} onClick={() =>
      void action.perform(async () => {
        const page = await financeRequest<HistoryPage>(`/me/payments?cursor=${encodeURIComponent(data.next_cursor ?? "")}`, locale);
        history.setData({ items: [...data.items, ...page.items], next_cursor: page.next_cursor });
      })
    }>{copy.loadMore}</Button>}
    <div className="finance-actions"><a href={localized("/me/visits", locale)}>{copy.visit}</a>
      <a href={localized("/me/help", locale)}>{copy.support}</a></div>
  </>;
}

function normalizeMinor(value: string) {
  const translated = value.trim().replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15)).replace("٫", ".");
  if (!/^\d{1,9}(?:\.\d{1,2})?$/.test(translated)) return 0;
  const [major, fraction = ""] = translated.split(".");
  return Number(major) * 100 + Number(fraction.padEnd(2, "0"));
}

function RefundForm({ id, settlementPath, paymentId, refundableMinor, currency, onRefresh }: {
  id: string; settlementPath: string; paymentId: string; refundableMinor?: number; currency: string; onRefresh: () => void;
}) {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const action = useAction();
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState<typeof refundReasons[number]>("approved_adjustment");
  const key = useRef(crypto.randomUUID());
  return <form id={id} className="finance-form finance-refund-form" onSubmit={(event) => {
    event.preventDefault();
    const minor = normalizeMinor(amount);
    if (minor <= 0) { action.setError(copy.invalidAmount); return; }
    void action.perform(async () => {
      await financeWrite<Refund>(`${settlementPath}/refunds`, locale, {
        key: key.current, body: { checkout_id: paymentId, amount_minor: minor, reason_code: reason },
      });
      onRefresh();
    });
  }}>
    {refundableMinor != null && <p className="finance-hint">
      {copy.refundable}: <strong><Price value={refundableMinor} currency={currency} /></strong>
    </p>}
    <Field label={copy.refundAmount}><input inputMode="decimal" required value={amount}
      onChange={(event) => { setAmount(event.target.value); key.current = crypto.randomUUID(); }} /></Field>
    <Field label={copy.reason}><select value={reason}
      onChange={(event) => {
        const selected = refundReasons.find((item) => item === event.target.value);
        if (selected) setReason(selected);
        key.current = crypto.randomUUID();
      }}>
      {refundReasons.map((item) => <option key={item} value={item}>{copy.reasons[item]}</option>)}
    </select></Field>
    <Button type="submit" busy={action.busy}>{copy.requestRefund}</Button>
    <ErrorNotice error={action.error} />
  </form>;
}

function StaffFacts({ values, currency }: { values: [string, number][]; currency: string }) {
  return <dl className="finance-amounts">
    {values.map(([label, value]) => <div key={label}><dt>{label}</dt><dd><Price value={value} currency={currency} /></dd></div>)}
  </dl>;
}

function SettlementScreen() {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const params = new URLSearchParams(location.search);
  const clinic = params.get("clinic") ?? sessionStorage.getItem("caredesk_shift_clinic");
  const branch = params.get("branch") ?? sessionStorage.getItem("caredesk_shift_branch");
  const path = clinic && branch ? branchPath(clinic, branch) : null;
  const [date, setDate] = useState("");
  const [filter, setFilter] = useState("");
  const report = useRequest<Settlement>(path ? `${path}/settlements${filter ? `?day=${filter}` : ""}` : null);
  const action = useAction();
  const reportData = report.data;
  const [selected, setSelected] = useState<string | null>(null);
  const onRefundSaved = () => {
    setSelected(null);
    action.setMessage(copy.refundSaved);
    report.refresh();
  };
  function scopedLink(destination: string): string {
    const target = new URL(localized(destination, locale), location.origin);
    if (clinic) target.searchParams.set("clinic", clinic);
    if (branch) target.searchParams.set("branch", branch);
    return target.pathname + target.search;
  }
  const formPrefix = useId();
  return <>
    {!path && <p>{copy.chooseScope}</p>}
    {path && <form className="finance-date-filter" onSubmit={(event) => {
      event.preventDefault();
      setFilter(date);
    }}><Field label={copy.day}><input type="date" value={date} onChange={(event) => setDate(event.target.value)} /></Field>
      <Button type="submit" variant="secondary">{copy.apply}</Button></form>}
    {report.loading && <p role="status">{copy.busy}</p>}
    <ErrorNotice error={report.error || action.error} />
    {action.message && <p role="status" className="finance-message" data-state="ok">{action.message}</p>}
    {reportData && path && <div className="finance-stack">
      {reportData.unexplained_minor !== 0 && (
        <div className="finance-alert" role="alert">
          <ShieldAlert size={20} aria-hidden="true" />
          <p>{copy.mismatchAlert}</p>
        </div>
      )}
      <section className="finance-panel" aria-labelledby="finance-electronic-heading">
        <div className="finance-section-head">
          <h2 id="finance-electronic-heading"><CreditCard size={18} aria-hidden="true" />{copy.electronicSection}</h2>
          <span className="finance-channel-note">{copy.channelOnline}</span>
        </div>
        <StaffFacts currency={reportData.currency} values={[
          [copy.captured, reportData.captured_minor], [copy.credited, reportData.credited_minor],
          [copy.provider, reportData.provider_minor], [copy.refunded, reportData.refunded_minor],
          [copy.unexplained, reportData.unexplained_minor],
        ]} />
      </section>
      <section className="finance-panel finance-panel--cash" aria-labelledby="finance-cash-heading">
        <div className="finance-section-head">
          <h2 id="finance-cash-heading"><Banknote size={18} aria-hidden="true" />{copy.cashSection}</h2>
          <span className="finance-channel-note">{copy.channelCash}</span>
        </div>
        <StaffFacts currency={reportData.currency} values={[
          [copy.cashAmount, reportData.cash_minor],
          [copy.cashExpenses, reportData.cash_expenses_minor ?? 0],
        ]} />
        <div className="finance-actions">
          <a href={scopedLink("/work/payments")}>{copy.cash}</a>
          <a href={scopedLink("/work/close")}>{copy.cashClose}</a>
        </div>
      </section>
      <section className="finance-panel" aria-labelledby="finance-review-heading">
        <h2 id="finance-review-heading">{copy.reviewTitle}</h2>
        {reportData.exceptions.length === 0 ? <p>{copy.empty}</p> : <>
          <p>{copy.failedCaption}</p>
          <ul className="finance-list">{reportData.exceptions.map((item) => {
            const refundable = item.refundable_minor ?? Math.max(0, item.amount_minor - (item.refunded_minor ?? 0) - (item.pending_refund_minor ?? 0));
            const formId = `${formPrefix}-exc-${item.id}`;
            return <li key={item.id}>
              <div className="finance-row">
                <div className="finance-status">
                  <span data-state="review"><AlertTriangle size={16} aria-hidden="true" />{reasonLabel(item.reason ?? "return_overdue", locale)}</span>
                  <div className="finance-meta">
                    <span>{copy.refundable}: <Price value={refundable} currency={reportData.currency} /></span>
                  </div>
                </div>
                <div className="finance-actions">
                  <strong><Price value={item.amount_minor} currency={reportData.currency} /></strong>
                  {item.reason !== "amount_mismatch" && item.reason !== null && refundable > 0 && (
                    <Button variant="quiet" aria-expanded={selected === item.id} aria-controls={selected === item.id ? formId : undefined}
                      onClick={() => setSelected(selected === item.id ? null : item.id)}>{copy.requestRefund}</Button>
                  )}
                </div>
              </div>
              {selected === item.id && <RefundForm id={formId} settlementPath={path}
                paymentId={item.id} refundableMinor={refundable} currency={reportData.currency} onRefresh={onRefundSaved} />}
            </li>;
          })}</ul>
        </>}
      </section>
      {!!reportData.payments.length && <section className="finance-panel" aria-labelledby="finance-history-heading">
        <h2 id="finance-history-heading">{copy.history}</h2>
        <ul className="finance-list">{reportData.payments.map((item) => {
          const refundable = item.refundable_minor ?? Math.max(0, item.amount_minor - item.refunded_minor - item.pending_refund_minor);
          const formId = `${formPrefix}-pay-${item.id}`;
          return <li key={item.id}>
            <div className="finance-row">
              <Status payment={item} />
              <strong><Price value={item.amount_minor} currency={item.currency} /></strong>
            </div>
            <div className="finance-meta">
              {item.state === "confirmed" && <span>{copy.refundable}: <Price value={refundable} currency={item.currency} /></span>}
              {item.refunded_minor > 0 && <span>{copy.refunded}: <Price value={item.refunded_minor} currency={item.currency} /></span>}
              {item.pending_refund_minor > 0 && <span>{copy.pendingRefund}: <Price value={item.pending_refund_minor} currency={item.currency} /></span>}
            </div>
            {item.state === "confirmed" && refundable > 0 && <>
              <div className="finance-actions">
                <Button variant="quiet" aria-expanded={selected === item.id} aria-controls={selected === item.id ? formId : undefined}
                  onClick={() => setSelected(selected === item.id ? null : item.id)}>{copy.requestRefund}</Button>
              </div>
              {selected === item.id && <RefundForm id={formId} settlementPath={path} paymentId={item.id}
                refundableMinor={refundable} currency={item.currency} onRefresh={onRefundSaved} />}
            </>}
          </li>;
        })}</ul>
      </section>}
      {!!reportData.refunds.length && <section className="finance-panel" aria-labelledby="finance-refunds-heading">
        <h2 id="finance-refunds-heading">{copy.refunds}</h2>
        <p className="finance-hint">{copy.dualApprovalNote}</p>
        <ul className="finance-list">{reportData.refunds.map((item) => <li key={item.id} className="finance-row">
          <div>
            <strong><Price value={item.amount_minor} currency={item.currency} /></strong>
            {item.original_receipt_no && <p>{copy.receipt}: <bdi>{item.original_receipt_no}</bdi></p>}
          </div>
          {reportData.can_approve && <Button variant="secondary" busy={action.busy} onClick={() =>
            void action.perform(async () => {
              await financeWrite<Refund>(`${path}/refunds/${item.id}/approve`, locale, { version: item.version });
              action.setMessage(copy.refundDone);
              report.refresh();
            })
          }>{copy.approve}</Button>}
        </li>)}</ul>
      </section>}
    </div>}
  </>;
}

function reasonLabel(reason: string, locale: Locale): string {
  const reasons = financeCopy(locale).reasons;
  return Object.hasOwn(reasons, reason) ? reasons[reason as keyof typeof reasons] : financeCopy(locale).reviewTitle;
}

function Monitoring() {
  const { locale } = useLocale();
  const copy = financeCopy(locale);
  const result = useRequest<{ exceptions: { reason: string; count: number }[] }>("/admin/payments");
  let content: ReactNode;
  if (result.loading) content = <p role="status">{copy.busy}</p>;
  else if (result.error) content = <ErrorNotice error={result.error} />;
  else if (!result.data?.exceptions.length) content = <p>{copy.empty}</p>;
  else content = <ul className="finance-list">{result.data.exceptions.map((row) => <li key={row.reason}
    className="finance-row">{reasonLabel(row.reason, locale)} <bdi>{new Intl.NumberFormat(locale).format(row.count)}</bdi></li>)}</ul>;
  return <section className="finance-panel" aria-label={copy.monitoring}>{content}</section>;
}
