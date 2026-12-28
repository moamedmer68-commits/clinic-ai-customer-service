import { Building2, CheckCircle2, FileWarning, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { formatDate, formatTime } from "../../ui/locale/format";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import {
  directoryApi,
  DirectoryApiError,
  type ApplicationSummary,
  type ContinuityList,
  type ImportPreviewResult,
  type PublicClinicPreview,
  type VerificationItem,
} from "./api";
import { directoryCopy, formatEgp, statusText } from "./messages";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./directory.css";

type Tab = "apply" | "review" | "preview" | "continuity";

function initialTab(): Tab {
  const path = window.location.pathname;
  if (path.startsWith("/admin/")) return "review";
  if (path === "/work/preview") return "preview";
  if (path === "/work/branches" || path === "/work/offerings") return "continuity";
  return "apply";
}

function queryParam(name: string, fallback: string): string {
  return new URLSearchParams(window.location.search).get(name)?.trim() || fallback;
}

export default function Setup() {
  const [locale, setLocale] = useState(initialLocale);
  return (
    <LocaleProvider locale={locale}>
      <DirectoryWorkspace onLanguage={() => setLocale((prev) => (prev === "ar-EG" ? "en-EG" : "ar-EG"))} />
    </LocaleProvider>
  );
}

function DirectoryWorkspace({ onLanguage }: { onLanguage: () => void }) {
  const { locale } = useLocale();
  const copy = directoryCopy(locale);
  const clinicId = queryParam("clinic", "11111111-1111-4111-8111-111111111111");
  const branchId = queryParam("branch", "22222222-2222-4222-8222-222222222222");
  const csrf = queryParam("csrf", "synthetic-directory-csrf");
  const [tab, setTab] = useState<Tab>(initialTab);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [errorText, setErrorText] = useState<string>();
  const [applications, setApplications] = useState<ApplicationSummary[]>([]);
  const [queue, setQueue] = useState<VerificationItem[]>([]);
  const [preview, setPreview] = useState<PublicClinicPreview | null>();
  const [continuity, setContinuity] = useState<ContinuityList | null>();
  const [x31Result, setX31Result] = useState<ImportPreviewResult>();
  const [pendingDecision, setPendingDecision] = useState<{
    item: VerificationItem;
    decision: "approved" | "declined";
  }>();
  const [decisionError, setDecisionError] = useState<string>();
  const cancelRef = useRef<HTMLButtonElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  const mapError = useCallback(
    (err: unknown) => {
      if (err instanceof DirectoryApiError) {
        if (err.status === 403) return copy.denied;
        if (err.status === 412) return copy.stale;
        if (err.status === 409) return copy.conflict;
        if (err.status === 404) return copy.previewHidden;
      }
      return copy.unavailable;
    },
    [copy],
  );

  const loadTab = useCallback(
    async (active: Tab, signal?: AbortSignal) => {
      setErrorText(undefined);
      try {
        if (active === "apply") {
          const data = await directoryApi.listApplications(locale, signal);
          setApplications(data.items);
        } else if (active === "review") {
          const data = await directoryApi.listQueue(locale, signal);
          setQueue(data.items);
        } else if (active === "preview") {
          const data = await directoryApi.publicPreview(clinicId, locale, signal);
          setPreview(data);
        } else if (active === "continuity") {
          const data = await directoryApi.continuity(clinicId, locale, signal);
          setContinuity(data);
        }
      } catch (err: unknown) {
        if (signal?.aborted) return;
        if (active === "preview" && err instanceof DirectoryApiError && err.status === 404) {
          setPreview(null);
          return;
        }
        setErrorText(mapError(err));
      }
    },
    [clinicId, locale, mapError],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadTab(tab, controller.signal);
    return () => controller.abort();
  }, [tab, loadTab]);

  async function onSubmitDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setNotice(undefined);
    setErrorText(undefined);
    try {
      await directoryApi.submitApplication({ locale, csrf }, crypto.randomUUID(), {
        slug: String(data.get("slug")).trim(),
        legal_name: String(data.get("legal_name")).trim(),
        name_ar: String(data.get("name_ar")).trim(),
        name_en: String(data.get("name_en")).trim(),
        branch: {
          code: String(data.get("branch_code")).trim(),
          name_ar: String(data.get("branch_ar")).trim(),
          name_en: String(data.get("branch_en")).trim(),
          area_code: String(data.get("area_code")),
          public_phone: String(data.get("public_phone")).trim(),
          tz: "Africa/Cairo",
          address: {},
        },
      });
      form.reset();
      setNotice(copy.draftSaved);
      await loadTab("apply");
    } catch (err: unknown) {
      setErrorText(mapError(err));
    } finally {
      setBusy(false);
    }
  }

  async function onConfirmDecision(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!pendingDecision) return;
    const reason = String(new FormData(event.currentTarget).get("reason_code")).trim();
    setBusy(true);
    setDecisionError(undefined);
    try {
      await directoryApi.decideVerification(
        { locale, csrf },
        pendingDecision.item.id,
        pendingDecision.item.revision,
        crypto.randomUUID(),
        { decision: pendingDecision.decision, reason_code: reason },
      );
      setPendingDecision(undefined);
      setNotice(copy.decisionDone);
      await loadTab("review");
    } catch (err: unknown) {
      setDecisionError(mapError(err));
    } finally {
      setBusy(false);
    }
  }

  async function onRunX31() {
    setBusy(true);
    setErrorText(undefined);
    try {
      const result = await directoryApi.previewImport({ locale, csrf }, clinicId, branchId, [
        { doctor_name: "Dr. Sara Mansour", start_time: "09:00", end_time: "12:00", minutes: 20 },
      ]);
      setX31Result(result);
    } catch (err: unknown) {
      setErrorText(mapError(err));
    } finally {
      setBusy(false);
    }
  }

  async function onControlClinic(action: "disable_publish" | "suspend") {
    setBusy(true);
    setNotice(undefined);
    setErrorText(undefined);
    try {
      await directoryApi.controlClinic({ locale, csrf }, clinicId, crypto.randomUUID(), {
        action,
        reason_code: action === "disable_publish" ? "x32_operator_hold" : "compliance_suspension",
      });
      setNotice(copy.x32Done);
      await loadTab("continuity");
    } catch (err: unknown) {
      setErrorText(mapError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="cd-shell cd-directory">
      <a className="cd-skip" href="#directory-main">{copy.skip}</a>
      <header className="cd-dir-header">
        <div className="cd-container cd-dir-header-inner">
          <Brand locale={locale} />
          <nav className="cd-dir-nav" aria-label={copy.navigation}>
            {(
              [
                ["apply", copy.tabApply],
                ["review", copy.tabReview],
                ["preview", copy.tabPreview],
                ["continuity", copy.tabContinuity],
              ] as const
            ).map(([id, label]) => (
              <Button
                key={id}
                variant="quiet"
                aria-pressed={tab === id}
                onClick={() => {
                  setNotice(undefined);
                  setErrorText(undefined);
                  setTab(id);
                }}
              >
                {label}
              </Button>
            ))}
          </nav>
          <Button variant="quiet" onClick={onLanguage} lang={locale === "ar-EG" ? "en" : "ar"}>
            {copy.language}
          </Button>
        </div>
      </header>

      <main id="directory-main" className="cd-container cd-dir-main" tabIndex={-1}>
        <div>
          <h1 ref={headingRef} tabIndex={-1}>{copy.title}</h1>
          <p className="cd-dir-muted cd-prose">{copy.subtitle}</p>
        </div>

        {notice && <Feedback phase="success" title={notice} />}
        {errorText && <Feedback phase="denied" title={errorText} />}

        {tab === "apply" && (
          <div className="cd-dir-grid">
            <section className="cd-dir-card" aria-labelledby="apply-heading">
              <div>
                <h2 id="apply-heading"><Building2 size={20} aria-hidden="true" /> {copy.applyHeading}</h2>
                <p className="cd-dir-muted">{copy.applyHint}</p>
              </div>
              <form className="cd-dir-form" onSubmit={onSubmitDraft} autoComplete="off">
                <div className="cd-dir-form-row">
                  <Field label={copy.slug}><input name="slug" required dir="ltr" pattern="[a-z0-9-]+" /></Field>
                  <Field label={copy.legalName}><input name="legal_name" required /></Field>
                </div>
                <div className="cd-dir-form-row">
                  <Field label={copy.nameAr}><input name="name_ar" required dir="rtl" /></Field>
                  <Field label={copy.nameEn}><input name="name_en" required dir="ltr" /></Field>
                </div>
                <div className="cd-dir-form-row">
                  <Field label={copy.branchCode}><input name="branch_code" required dir="ltr" pattern="[a-z0-9-]+" /></Field>
                  <Field label={copy.area}>
                    <Select name="area_code" defaultValue="cairo-nasr" required>
                      <option value="cairo-nasr">cairo-nasr</option>
                      <option value="cairo-maadi">cairo-maadi</option>
                      <option value="giza-dokki">giza-dokki</option>
                      <option value="alex-smouha">alex-smouha</option>
                    </Select>
                  </Field>
                </div>
                <div className="cd-dir-form-row">
                  <Field label={copy.branchAr}><input name="branch_ar" required dir="rtl" /></Field>
                  <Field label={copy.branchEn}><input name="branch_en" required dir="ltr" /></Field>
                </div>
                <Field label={copy.phone}><input name="public_phone" type="tel" required dir="ltr" /></Field>
                <div className="cd-dir-actions">
                  <Button type="submit" busy={busy}>{copy.submitDraft}</Button>
                </div>
              </form>
            </section>

            <section className="cd-dir-card" aria-labelledby="apps-list-heading">
              <h2 id="apps-list-heading">{copy.applicationsList}</h2>
              {applications.length ? (
                <ul className="cd-dir-list">
                  {applications.map((item) => (
                    <li key={item.clinic_id} className="cd-dir-item">
                      <div className="cd-dir-item-head">
                        <strong><bdi>{locale === "ar-EG" ? item.name_ar : item.name_en}</bdi></strong>
                        <span className="cd-dir-badge">{statusText(copy, item.status)}</span>
                      </div>
                      {item.slug && <p className="cd-dir-muted" dir="ltr">{item.slug}</p>}
                    </li>
                  ))}
                </ul>
              ) : (
                <Feedback phase="empty" title={copy.noApplications} />
              )}
            </section>
          </div>
        )}

        {tab === "review" && (
          <section className="cd-dir-card" aria-labelledby="queue-heading">
            <div>
              <h2 id="queue-heading"><CheckCircle2 size={20} aria-hidden="true" /> {copy.queueHeading}</h2>
              <p className="cd-dir-muted">{copy.queueHint}</p>
            </div>
            {queue.length ? (
              <ul className="cd-dir-list">
                {queue.map((item) => (
                  <li key={item.id} className="cd-dir-item">
                    <div className="cd-dir-item-head">
                      <strong dir="ltr">{item.clinic_id ? `Clinic · ${item.clinic_id.slice(0, 8)}` : `Doctor · ${item.doctor_id?.slice(0, 8)}`}</strong>
                      <span className="cd-dir-badge">{statusText(copy, item.status)}</span>
                    </div>
                    {item.status === "pending" && (
                      <div className="cd-dir-actions">
                        <Button variant="secondary" onClick={() => { setDecisionError(undefined); setPendingDecision({ item, decision: "declined" }); }}>
                          {copy.decline}
                        </Button>
                        <Button onClick={() => { setDecisionError(undefined); setPendingDecision({ item, decision: "approved" }); }}>
                          {copy.approve}
                        </Button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <Feedback phase="empty" title={copy.noQueue} />
            )}
          </section>
        )}

        {tab === "preview" && (
          <div className="cd-dir-grid">
            <section className="cd-dir-card" aria-labelledby="preview-heading">
              <div>
                <h2 id="preview-heading">{copy.previewHeading}</h2>
                <p className="cd-dir-muted">{copy.previewHint}</p>
              </div>
              {preview === undefined ? (
                <Feedback phase="loading" title={copy.loading} />
              ) : preview === null ? (
                <Feedback phase="empty" title={copy.previewHidden} />
              ) : (
                <>
                  <div className="cd-dir-item-head">
                    <h3><bdi>{locale === "ar-EG" ? preview.labels.ar : preview.labels.en}</bdi></h3>
                    <span className="cd-dir-badge">{preview.booking_allowed ? copy.bookingOpen : copy.bookingPaused}</span>
                  </div>
                  <ul className="cd-dir-list">
                    {preview.branches.map((branch) => (
                      <li key={branch.id} className="cd-dir-item">
                        <strong><bdi>{locale === "ar-EG" ? branch.labels.ar : branch.labels.en}</bdi></strong>
                        <ul className="cd-dir-list">
                          {branch.doctors.map((doc) => (
                            <li key={doc.doctor_id} className="cd-dir-item">
                              <div className="cd-dir-item-head">
                                <span><bdi>{locale === "ar-EG" ? doc.labels.ar : doc.labels.en}</bdi></span>
                                <span className="cd-dir-badge">{copy.doctorRef}: <bdi dir="ltr">{doc.doctor_id.slice(0, 8)}</bdi></span>
                              </div>
                              <p className="cd-dir-muted">
                                {doc.specializations.map((s) => (locale === "ar-EG" ? s.ar : s.en)).join(" · ")}
                              </p>
                              <ul className="cd-dir-list">
                                {doc.services.map((svc) => (
                                  <li key={svc.service_id} className="cd-dir-item-head">
                                    <span><bdi>{locale === "ar-EG" ? svc.labels.ar : svc.labels.en}</bdi> ({svc.minutes} {copy.minutes})</span>
                                    <strong><bdi>{formatEgp(locale, svc.price.amount_minor)}</bdi></strong>
                                  </li>
                                ))}
                              </ul>
                            </li>
                          ))}
                        </ul>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </section>

            <section className="cd-dir-card" aria-labelledby="x31-heading">
              <h2 id="x31-heading"><FileWarning size={20} aria-hidden="true" /> {copy.x31Heading}</h2>
              <div className="cd-dir-actions">
                <Button variant="secondary" busy={busy} onClick={onRunX31}>{copy.x31Run}</Button>
              </div>
              {x31Result && (
                <div className="cd-dir-item" role="status">
                  <p>{copy.x31Accepted}: <strong>{x31Result.accepted_count}</strong></p>
                  <p>{copy.x31Quarantined}: <strong>{x31Result.quarantined_count}</strong></p>
                  {x31Result.quarantined.length > 0 && (
                    <ul className="cd-dir-list">
                      {x31Result.quarantined.map((q) => (
                        <li key={q.row_index} dir="ltr">#{q.row_index + 1} · {q.reason_code}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>
          </div>
        )}

        {tab === "continuity" && (
          <section className="cd-dir-card" aria-labelledby="continuity-heading">
            <div>
              <h2 id="continuity-heading"><ShieldAlert size={20} aria-hidden="true" /> {copy.continuityHeading}</h2>
              <p className="cd-dir-muted">{copy.continuityHint}</p>
            </div>
            <div className="cd-dir-actions">
              <Button variant="secondary" busy={busy} onClick={() => onControlClinic("disable_publish")}>
                {copy.disablePublish}
              </Button>
              <Button variant="danger" busy={busy} onClick={() => onControlClinic("suspend")}>
                {copy.suspendClinic}
              </Button>
            </div>
            {continuity === undefined ? (
              <Feedback phase="loading" title={copy.loading} />
            ) : continuity === null ? (
              <Feedback phase="empty" title={copy.noContinuity} />
            ) : (
              <>
                <div className="cd-dir-item-head">
                  <h3>{copy.continuityTable}</h3>
                  <span className="cd-dir-badge" data-tone={continuity.booking_allowed ? undefined : "warn"}>
                    {continuity.booking_allowed ? copy.bookingOpen : copy.bookingPaused}
                  </span>
                </div>
                {continuity.items.length ? (
                  <div className="cd-dir-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th scope="col">{copy.colPatient}</th>
                          <th scope="col">{copy.colTime}</th>
                          <th scope="col">{copy.colStatus}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {continuity.items.map((row) => (
                          <tr key={row.id}>
                            <td dir="ltr">{row.patient_ref}</td>
                            <td>
                              <time dateTime={row.scheduled_at}>
                                <bdi>{formatDate(locale, row.scheduled_at)} · {formatTime(locale, row.scheduled_at)}</bdi>
                              </time>
                            </td>
                            <td><span className="cd-dir-badge" data-tone="warn">{statusText(copy, row.status)}</span></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <Feedback phase="empty" title={copy.noContinuity} />
                )}
              </>
            )}
          </section>
        )}
      </main>

      <Dialog
        open={Boolean(pendingDecision)}
        title={pendingDecision?.decision === "approved" ? copy.approve : copy.decline}
        description={copy.queueHint}
        closeLabel={copy.close}
        onClose={() => setPendingDecision(undefined)}
        initialFocus={() => cancelRef.current}
        returnFocus={() => headingRef.current}
      >
        {pendingDecision && (
          <form className="cd-dir-form" onSubmit={onConfirmDecision}>
            <Field label={copy.reasonCode}>
              <input name="reason_code" required minLength={2} maxLength={64} dir="ltr" defaultValue="verified_manifest" />
            </Field>
            {decisionError && <Feedback phase="denied" title={decisionError} />}
            <div className="cd-dir-actions">
              <Button ref={cancelRef} variant="secondary" onClick={() => setPendingDecision(undefined)}>{copy.cancel}</Button>
              <Button type="submit" variant={pendingDecision.decision === "declined" ? "danger" : "primary"} busy={busy}>
                {copy.confirm}
              </Button>
            </div>
          </form>
        )}
      </Dialog>
    </div>
  );
}
