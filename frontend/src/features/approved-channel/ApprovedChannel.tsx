import { useEffect, useRef, useState } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { FinanceError, financeRequest, financeWrite } from "../finance/api";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../finance/finance.css";

const copy = {
  "en-EG": {
    title: "Calendar connection", approvals: "Channel approvals", skip: "Skip to content", branch: "Branch",
    preview: "Review shared fields", sandbox: "Offline calendar sandbox", start: "Start time", end: "End time", busy: "Busy status",
    price: "Sandbox cost: EGP 0", purpose: "Purpose: preview proposed busy intervals",
    term: "Trial period: seven days", manual: "Manual booking remains available.",
    agree: "I agree to share only these fields for this trial", connect: "Request approval", disconnect: "Disconnect",
    noLinks: "No connections yet.", wait: "Loading connections…", error: "The channel is unavailable.",
    noWorkplaces: "No owned branches are available.", confirm: "Approve connection", decline: "Decline connection",
    saved: "Connection updated.", expires: "Expires (Cairo time)",
    lastSync: "Last received (Cairo time)", intervals: "Busy interval preview",
    states: { pending: "Awaiting independent approval", active: "Active", declined: "Declined", disconnected: "Disconnected", expired: "Expired" },
    checks: { demand: "Need confirmed", privacy: "Privacy reviewed", cost: "Cost reviewed",
      fallback: "Manual fallback verified", safety: "Safety reviewed" },
  },
  "ar-EG": {
    title: "اتصال التقويم", approvals: "موافقات القنوات", skip: "انتقل للمحتوى", branch: "الفرع",
    preview: "راجع البيانات المشتركة", sandbox: "تقويم تجريبي بدون اتصال خارجي", start: "وقت البداية", end: "وقت النهاية", busy: "حالة الانشغال",
    price: "تكلفة التجربة: ٠ جنيه", purpose: "الغرض: معاينة فترات الانشغال المقترحة",
    term: "مدة التجربة: سبعة أيام", manual: "الحجز اليدوي متاح.",
    agree: "أوافق على مشاركة البيانات دي بس للتجربة", connect: "اطلب الموافقة", disconnect: "افصل الاتصال",
    noLinks: "لسه مفيش اتصالات.", wait: "جارٍ تحميل الاتصالات…", error: "القناة مش متاحة.",
    noWorkplaces: "مفيش فروع متاحة لإدارتك.", confirm: "اعتمد الاتصال", decline: "ارفض الاتصال",
    saved: "اتحدّث الاتصال.", expires: "ينتهي (بتوقيت القاهرة)",
    lastSync: "آخر استقبال (بتوقيت القاهرة)", intervals: "معاينة فترات الانشغال",
    states: { pending: "في انتظار مراجعة مستقلة", active: "نشط", declined: "مرفوض", disconnected: "مفصول", expired: "انتهت المدة" },
    checks: { demand: "الاحتياج متأكد", privacy: "تمت مراجعة الخصوصية", cost: "تمت مراجعة التكلفة",
      fallback: "البديل اليدوي متاح", safety: "تمت مراجعة السلامة" },
  },
};

type Link = { id: string; revision: number; status: keyof typeof copy["en-EG"]["states"]; expires_at: string;
  clinic_id?: string; last_received_at?: string | null; preview?: { starts_at: string; ends_at: string }[] };
type Branch = { clinic_id: string; branch_id: string; name_ar: string; name_en: string; branch_ar: string; branch_en: string };
type Check = keyof typeof copy["en-EG"]["checks"];
type Checks = Record<Check, boolean>;

function failure(error: unknown, locale: Locale) {
  return error instanceof FinanceError && error.message ? error.message : copy[locale].error;
}

export default function ApprovedChannel() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  const strings = copy[locale];
  const admin = location.pathname === "/admin/channel-approvals";
  const language = locale === "ar-EG" ? "en-EG" : "ar-EG";
  return <LocaleProvider locale={locale}>
    <div className="cd-shell finance-shell">
      <a className="cd-skip" href="#channel-main">{strings.skip}</a>
      <header className="finance-header">
        <Brand locale={locale} />
        <Button variant="quiet" lang={language} onClick={() => setLocale(language)}>
          {language === "ar-EG" ? "العربية" : "English"}
        </Button>
      </header>
      <main id="channel-main" tabIndex={-1} className="finance-main">
        <h1>{admin ? strings.approvals : strings.title}</h1>
        <p>{strings.manual}</p>
        {admin ? <ApprovalQueue key={locale} locale={locale} /> : <Owner key={locale} locale={locale} />}
      </main>
    </div>
  </LocaleProvider>;
}

function Owner({ locale }: { locale: Locale }) {
  const strings = copy[locale];
  const [branches, setBranches] = useState<Branch[]>([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    financeRequest<{ items: Branch[] }>("/integrations/workplaces", locale, { signal: controller.signal }).then(({ items }) => {
      if (controller.signal.aborted) return;
      setBranches(items);
      setSelected(items[0]?.branch_id ?? "");
    }).catch(err => { if (!controller.signal.aborted) setError(failure(err, locale)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [locale]);
  const branch = branches.find(item => item.branch_id === selected);
  return <>
    {loading && <p role="status">{strings.wait}</p>}
    {error && <p role="alert">{error}</p>}
    {!loading && !branch && !error && <p>{strings.noWorkplaces}</p>}
    {branch && <>
      <Field label={strings.branch}><select value={selected} onChange={event => setSelected(event.target.value)}>
        {branches.map(row => <option key={row.branch_id} value={row.branch_id}>
          {locale === "ar-EG" ? row.name_ar + " · " + row.branch_ar : row.name_en + " · " + row.branch_en}
        </option>)}
      </select></Field>
      <Connection key={branch.branch_id} branch={branch} locale={locale} />
    </>}
  </>;
}

function Connection({ branch, locale }: { branch: Branch; locale: Locale }) {
  const strings = copy[locale];
  const route = "/clinics/" + encodeURIComponent(branch.clinic_id) + "/integrations";
  const [links, setLinks] = useState<Link[]>();
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const key = useRef("");
  const date = (value: string) => new Intl.DateTimeFormat(locale, {
    dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Cairo",
  }).format(new Date(value));
  useEffect(() => {
    const controller = new AbortController();
    financeRequest<{ items: Link[] }>(route, locale, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setLinks(result.items);
    }).catch(err => { if (!controller.signal.aborted) setError(failure(err, locale)); });
    return () => controller.abort();
  }, [route, locale]);

  async function apply(link?: Link) {
    setBusy(true);
    setError("");
    setStatus("");
    try {
      let changed: Link;
      if (link) {
        changed = await financeRequest<Link>(route + "/" + encodeURIComponent(link.id), locale, {
          method: "DELETE",
          headers: { "If-Match": '"' + link.revision + '"', "X-CSRF-Token": sessionStorage.getItem("caredesk_csrf") ?? "" },
        });
      } else {
        key.current ||= crypto.randomUUID();
        changed = await financeWrite<Link>(route, locale, { key: key.current, body: {
          branch_id: branch.branch_id, approved_fields_only: true, consent_revision: 1,
        } });
        key.current = "";
        setAgreed(false);
      }
      setLinks(current => [changed, ...(current ?? []).filter(row => row.id !== changed.id)]);
      setStatus(strings.saved);
    } catch (err) { setError(failure(err, locale)); }
    finally { setBusy(false); }
  }

  return <section className="finance-panel">
    <h2>{strings.sandbox}</h2>
    {error && <p role="alert">{error}</p>}
    {status && <p role="status">{status}</p>}
    {!links && !error && <p role="status">{strings.wait}</p>}
    {links?.length === 0 && <p>{strings.noLinks}</p>}
    {links?.map(link => <article className="finance-stack" key={link.id}>
      <p>{strings.states[link.status]} · {strings.expires} <bdi>{date(link.expires_at)}</bdi></p>
      {link.last_received_at && <p>{strings.lastSync} <bdi>{date(link.last_received_at)}</bdi></p>}
      {!!link.preview?.length && <section>
        <h3>{strings.intervals}</h3>
        <ul>{link.preview.map((interval, index) => <li key={interval.starts_at + index}>
          <bdi>{date(interval.starts_at)}</bdi> · <bdi>{date(interval.ends_at)}</bdi>
        </li>)}</ul>
      </section>}
      {(link.status === "pending" || link.status === "active" || link.status === "expired") &&
        <Button variant="quiet" disabled={busy} onClick={() => void apply(link)}>{strings.disconnect}</Button>}
    </article>)}
    {links && !links.some(link => ["active", "pending", "expired"].includes(link.status)) && <section className="finance-stack">
      <h2>{strings.preview}</h2>
      <ul><li>{strings.start}</li><li>{strings.end}</li><li>{strings.busy}</li></ul>
      <p>{strings.purpose} · {strings.price} · {strings.term}</p>
      <label><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} /> {strings.agree}</label>
      <Button disabled={busy || !agreed} onClick={() => void apply()}>{strings.connect}</Button>
    </section>}
  </section>;
}

function ApprovalQueue({ locale }: { locale: Locale }) {
  const strings = copy[locale];
  const [items, setItems] = useState<Link[]>();
  const [checks, setChecks] = useState<Record<string, Partial<Checks>>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const keys = Object.keys(strings.checks) as Check[];
  useEffect(() => {
    const controller = new AbortController();
    financeRequest<{ items: Link[] }>("/admin/integrations", locale, { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setItems(result.items); })
      .catch(err => { if (!controller.signal.aborted) setError(failure(err, locale)); });
    return () => controller.abort();
  }, [locale]);

  async function review(link: Link, approve: boolean) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await financeWrite("/admin/integrations/" + encodeURIComponent(link.id) + "/decision", locale, {
        body: { decision: approve ? "approve" : "decline", ...(approve ? { checks: checks[link.id] } : {}) },
        version: link.revision,
      });
      setItems(current => current?.filter(item => item.id !== link.id));
      setNotice(strings.saved);
    } catch (err) { setError(failure(err, locale)); }
    finally { setBusy(false); }
  }

  return <section className="finance-panel">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!items && !error && <p role="status">{strings.wait}</p>}
    {items?.length === 0 && <p>{strings.noLinks}</p>}
    {items?.map(link => <article className="finance-stack" key={link.id}>
      <h2>{strings.sandbox}</h2>
      <p><bdi>{link.clinic_id}</bdi></p>
      {keys.map(key => <label key={key}>
        <input type="checkbox" checked={checks[link.id]?.[key] ?? false} onChange={event => {
          const checked = event.target.checked;
          setChecks(current => ({ ...current, [link.id]: { ...current[link.id], [key]: checked } }));
        }} /> {strings.checks[key]}
      </label>)}
      <div className="finance-date-filter">
        <Button disabled={busy || !keys.every(key => checks[link.id]?.[key])} onClick={() => void review(link, true)}>{strings.confirm}</Button>
        <Button disabled={busy} variant="quiet" onClick={() => void review(link, false)}>{strings.decline}</Button>
      </div>
    </article>)}
  </section>;
}
