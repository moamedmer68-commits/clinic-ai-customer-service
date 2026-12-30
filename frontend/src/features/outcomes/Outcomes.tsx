import { useEffect, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { FinanceError, financeRequest, financeWrite } from "../finance/api";
import { workplaceApi } from "../workplace-grants/api";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../finance/finance.css";

const copy = {
  "en-EG": {
    review: "Verified visit review", moderation: "Review moderation", reports: "Clinic performance",
    stars: "Rating", note: "Private comment for the reviewer", submit: "Submit review", pending: "Submitted for moderation.",
    empty: "No records to show.", error: "This view is unavailable.", loading: "Loading…", access: "Only completed visits can be reviewed.",
    approve: "Publish the rating", hide: "Withhold the rating", verify: "Review decision recorded.", workplace: "Workplace",
    attendance: "Attendance", revenue: "Settled revenue", performance: "Performance", staff: "Staff activity",
    suppressed: "This group has too few eligible records to show a result.", month: "Reporting month", noScope: "No workplaces available.",
    back: "Back to visits", skip: "Skip to content",
    reviews: "Visit ratings", growth: "Clinic growth", cost: "Assistant cost and usage", complain: "Report a rating",
    appeal: "Appeal the decision", received: "The case was recorded.", eligible: "Eligible", content: "Content", privacy: "Privacy",
    terms: { publication: "Publication", complaint: "Complaint", appeal: "Appeal", pending: "Pending", published: "Published",
      accepted: "Accepted", dismissed: "Dismissed", hidden: "Withheld", completed: "Completed visits", no_show: "No-shows",
      attendance_ratio: "Attendance rate", active_staff: "Active staff", active_new_clinics: "New active clinics",
      currency: "Currency", settled_minor: "Net settlement (minor units)", calls: "Calls", cost_micros: "Cost (millionths)",
      submission: "Submission", privacy: "Privacy", eligibility: "Eligibility", eligible: "Eligible", content: "Content" },
  },
  "ar-EG": {
    review: "تقييم زيارة مؤكدة", moderation: "مراجعة التقييمات", reports: "أداء العيادة",
    stars: "التقييم", note: "تعليق خاص للمراجع", submit: "أرسل التقييم", pending: "التقييم اتبعت للمراجعة.",
    empty: "مفيش سجلات للعرض.", error: "القسم ده مش متاح.", loading: "جارٍ التحميل…", access: "التقييم متاح للزيارات المكتملة.",
    approve: "انشر التقييم", hide: "احجب التقييم", verify: "اتسجّل قرار المراجعة.", workplace: "مكان العمل",
    attendance: "الحضور", revenue: "الإيراد المحصّل", performance: "الأداء", staff: "نشاط الموظفين",
    suppressed: "عدد السجلات المؤهلة قليل لعرض النتيجة.", month: "شهر التقرير", noScope: "مفيش أماكن عمل متاحة.",
    back: "ارجع للزيارات", skip: "انتقل للمحتوى",
    reviews: "تقييمات الزيارات", growth: "نمو العيادات", cost: "تكلفة واستخدام المساعد", complain: "بلّغ عن تقييم",
    appeal: "استأنف القرار", received: "اتسجّل الطلب.", eligible: "مؤهل", content: "المحتوى", privacy: "الخصوصية",
    terms: { publication: "النشر", complaint: "بلاغ", appeal: "استئناف", pending: "قيد المراجعة", published: "منشور",
      accepted: "مقبول", dismissed: "مرفوض", hidden: "محجوب", completed: "الزيارات المكتملة", no_show: "عدم الحضور",
      attendance_ratio: "نسبة الحضور", active_staff: "الموظفون النشطون", active_new_clinics: "العيادات الجديدة النشطة",
      currency: "العملة", settled_minor: "صافي التحصيل (أصغر وحدة)", calls: "الطلبات", cost_micros: "التكلفة (بأجزاء من المليون)",
      submission: "تقديم تقييم", privacy: "الخصوصية", eligibility: "الأهلية", eligible: "مؤهل", content: "المحتوى" },
  },
};

function errorText(error: unknown, locale: Locale) {
  return error instanceof FinanceError && error.message ? error.message : copy[locale].error;
}

function term(value: string, locale: Locale) {
  const terms: Record<string, string> = copy[locale].terms;
  return terms[value] ?? value;
}

type Visit = { id: string; clinic_id: string; branch_id: string; status: string };
type Case = { id: string; version: number; kind: string; reason: string; stars: number; private_comment?: string };
type Workplace = Awaited<ReturnType<typeof workplaceApi.workplaces>>[number];
type Report = { month: string; metrics: Record<string, string | number> | Record<string, string | number>[] | null; suppressed: boolean };
type PracticeRating = { id: string; stars: number; status: string; can_report: boolean;
  own_case: { id: string; status: string; kind: string; decision_reason?: string } | null };

export default function Outcomes() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  const content = copy[locale];
  const visit = location.pathname.match(/^\/visits\/([a-f0-9-]{36})\/review$/i);
  const admin = location.pathname === "/admin/reviews";
  const reviews = location.pathname === "/work/reviews";
  const platformMetric = location.pathname === "/admin/analytics" ? "growth"
    : location.pathname === "/admin/ai" ? "cost" : undefined;
  const title = visit ? content.review : admin ? content.moderation : platformMetric ? content[platformMetric]
    : reviews ? content.reviews : content.reports;
  const next = locale === "ar-EG" ? "en-EG" : "ar-EG";

  return <LocaleProvider locale={locale}>
    <div className="cd-shell finance-shell">
      <a href="#outcomes-main" className="cd-skip">{content.skip}</a>
      <header className="finance-header">
        <Brand locale={locale} />
        <Button variant="quiet" lang={next} onClick={() => setLocale(next)}>{next === "ar-EG" ? "العربية" : "English"}</Button>
      </header>
      <main id="outcomes-main" tabIndex={-1} className="finance-main">
        <h1>{title}</h1>
        {visit ? <Review key={locale} id={visit[1]} locale={locale} /> :
          admin ? <Moderation key={locale} locale={locale} /> :
            platformMetric ? <PlatformReport key={locale} locale={locale} metric={platformMetric} />
              : <Reports key={locale} locale={locale} reviews={reviews} />}
      </main>
    </div>
  </LocaleProvider>;
}

function Review({ id, locale }: { id: string; locale: Locale }) {
  const content = copy[locale];
  const [visit, setVisit] = useState<Visit>();
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    financeRequest<Visit>("/visits/" + encodeURIComponent(id), locale, { signal: controller.signal })
      .then(setVisit).catch(err => { if (!controller.signal.aborted) setError(errorText(err, locale)); });
    return () => controller.abort();
  }, [id, locale]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!visit || busy || sent) return;
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await financeWrite("/clinics/" + encodeURIComponent(visit.clinic_id) + "/branches/" +
        encodeURIComponent(visit.branch_id) + "/appointments/" + encodeURIComponent(id) + "/review",
      locale, { body: { stars: Number(form.get("stars")), comment: String(form.get("comment") || "") } });
      setSent(true);
    } catch (err) { setError(errorText(err, locale)); }
    finally { setBusy(false); }
  }

  return <section className="finance-panel">
    <a href="/me/visits">{content.back}</a>
    {!visit && !error && <p role="status">{content.loading}</p>}
    {error && <p role="alert">{error}</p>}
    {sent && <p role="status">{content.pending}</p>}
    {visit && visit.status !== "completed" && <p>{content.access}</p>}
    {visit?.status === "completed" && !sent && <form className="finance-form" onSubmit={event => void submit(event)}>
      <Field label={content.stars}><select name="stars" defaultValue="5">
        {[1, 2, 3, 4, 5].map(value => <option key={value}>{value}</option>)}
      </select></Field>
      <Field label={content.note}><textarea name="comment" maxLength={2000} /></Field>
      <Button type="submit" disabled={busy}>{content.submit}</Button>
    </form>}
  </section>;
}

function Moderation({ locale }: { locale: Locale }) {
  const content = copy[locale];
  const [items, setItems] = useState<Case[]>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    financeRequest<{ items: Case[] }>("/admin/moderation", locale, { signal: controller.signal })
      .then(result => setItems(result.items)).catch(err => { if (!controller.signal.aborted) setError(errorText(err, locale)); });
    return () => controller.abort();
  }, [locale]);

  async function decide(item: Case, accept: boolean) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await financeWrite("/admin/moderation/" + encodeURIComponent(item.id) + "/decision", locale, {
        body: { accept, reason: accept ? "eligible" : "content" }, version: item.version,
      });
      setItems(current => current?.filter(row => row.id !== item.id));
      setNotice(content.verify);
    } catch (err) { setError(errorText(err, locale)); }
    finally { setBusy(false); }
  }

  return <section className="finance-panel">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!items && !error && <p role="status">{content.loading}</p>}
    {items?.length === 0 && <p>{content.empty}</p>}
    {items?.map(item => <article className="finance-stack" key={item.id}>
      <h2>{term(item.kind, locale)} · {item.stars}/5</h2>
      <p>{term(item.reason, locale)}</p>
      {item.private_comment && <p>{item.private_comment}</p>}
      <div className="finance-date-filter">
        <Button disabled={busy} onClick={() => void decide(item, item.kind !== "complaint")}>{content.approve}</Button>
        <Button disabled={busy} variant="quiet" onClick={() => void decide(item, item.kind === "complaint")}>{content.hide}</Button>
      </div>
    </article>)}
  </section>;
}

function Reports({ locale, reviews }: { locale: Locale; reviews: boolean }) {
  const content = copy[locale];
  const [scopes, setScopes] = useState<Workplace[]>([]);
  const [scope, setScope] = useState("");
  const [metric, setMetric] = useState<"attendance" | "performance" | "staff" | "revenue">("attendance");
  const [result, setResult] = useState<Report>();
  const [ratings, setRatings] = useState<PracticeRating[]>([]);
  const [changed, refresh] = useState(0);
  const [notice, setNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    workplaceApi.workplaces(locale, controller.signal).then(items => {
      if (controller.signal.aborted) return;
      setScopes(items);
      setScope(items[0]?.branch_id ?? "");
    }).catch(err => { if (!controller.signal.aborted) setError(errorText(err, locale)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [locale]);
  useEffect(() => {
    const selected = scopes.find(item => item.branch_id === scope);
    if (!selected) return;
    const abort = new AbortController();
    setError("");
    setResult(undefined);
    setLoading(true);
    const base = "/clinics/" + encodeURIComponent(selected.clinic_id) + "/branches/" + encodeURIComponent(selected.branch_id);
    setRatings([]);
    const request = reviews ? financeRequest<{ items: PracticeRating[] }>(base + "/reviews", locale, { signal: abort.signal })
      : financeRequest<Report>(base + "/reports/" + metric, locale, { signal: abort.signal });
    request.then(response => {
      if (abort.signal.aborted) return;
      if ("items" in response) setRatings(response.items);
      else setResult(response);
    })
      .catch(err => { if (!abort.signal.aborted) setError(errorText(err, locale)); })
      .finally(() => { if (!abort.signal.aborted) setLoading(false); });
    return () => abort.abort();
  }, [changed, locale, metric, reviews, scope, scopes]);

  async function fileCase(rating: PracticeRating, reason?: string) {
    setSubmitting(true);
    setNotice("");
    setError("");
    try {
      const path = "/reviews/" + encodeURIComponent(rating.id);
      if (rating.own_case) await financeWrite(path + "/appeals", locale, { body: { previous_case_id: rating.own_case.id } });
      else await financeWrite(path + "/reports", locale, { body: { reason } });
      setNotice(content.received);
      refresh(current => current + 1);
    } catch (err) { setError(errorText(err, locale)); }
    finally { setSubmitting(false); }
  }

  const language = locale === "ar-EG" ? "ar" : "en";
  return <section className="finance-panel">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {loading && <p role="status">{content.loading}</p>}
    {!loading && !scopes.length && !error && <p>{content.noScope}</p>}
    {!!scopes.length && <div className="finance-date-filter">
      <Field label={content.workplace}><select value={scope} onChange={event => setScope(event.target.value)}>
        {scopes.map(item => <option key={item.branch_id} value={item.branch_id}>
          {item.clinic_label[language]} · {item.branch_label[language]}
        </option>)}
      </select></Field>
      {!reviews && <Field label={content.reports}><select value={metric} onChange={event => setMetric(event.target.value as typeof metric)}>
        {(["attendance", "performance", "staff", "revenue"] as const).map(item =>
          <option key={item} value={item}>{content[item]}</option>)}
      </select></Field>}
    </div>}
    {reviews && !loading && !!scopes.length && ratings.length === 0 && <p>{content.empty}</p>}
    {ratings.map(rating => <article key={rating.id} className="finance-stack">
      <p><bdi>{rating.stars}/5</bdi> · {term(rating.status, locale)}</p>
      {rating.own_case && <p>{term(rating.own_case.status, locale)}
        {rating.own_case.decision_reason && <> · {term(rating.own_case.decision_reason, locale)}</>}</p>}
      {rating.can_report && !rating.own_case && <form className="finance-date-filter" onSubmit={event => {
        event.preventDefault(); void fileCase(rating, String(new FormData(event.currentTarget).get("reason")));
      }}>
        <select name="reason" aria-label={content.complain}>
          <option value="content">{content.content}</option><option value="privacy">{content.privacy}</option>
        </select>
        <Button type="submit" disabled={submitting}>{content.complain}</Button>
      </form>}
      {rating.own_case && rating.own_case.kind !== "appeal" && rating.own_case.status !== "pending" &&
        <Button disabled={submitting} onClick={() => void fileCase(rating)}>{content.appeal}</Button>}
    </article>)}
    {result && <ReportTable report={result} locale={locale} />}
  </section>;
}

function PlatformReport({ locale, metric }: { locale: Locale; metric: "growth" | "cost" }) {
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  useEffect(() => {
    const abort = new AbortController();
    financeRequest<Report>("/admin/reports/" + metric, locale, { signal: abort.signal })
      .then(value => { if (!abort.signal.aborted) setReport(value); })
      .catch(err => { if (!abort.signal.aborted) setError(errorText(err, locale)); });
    return () => abort.abort();
  }, [locale, metric]);
  return <section className="finance-panel">
    {report ? <ReportTable report={report} locale={locale} /> :
      error ? <p role="alert">{error}</p> : <p role="status">{copy[locale].loading}</p>}
  </section>;
}

function ReportTable({ report, locale }: { report: Report; locale: Locale }) {
  const content = copy[locale];
  const rows = report.metrics && (Array.isArray(report.metrics) ? report.metrics : [report.metrics]);
  return <>
    <p>{content.month} <bdi>{report.month}</bdi></p>
    {report.suppressed && <p role="status">{content.suppressed}</p>}
    {rows?.map((row, index) => <dl key={index} className="finance-amounts">
      {Object.entries(row).map(([key, value]) => <div key={key}><dt>{term(key, locale)}</dt>
        <dd><bdi>{typeof value === "number" ? value.toLocaleString(locale) : value}</bdi></dd></div>)}
    </dl>)}
  </>;
}
