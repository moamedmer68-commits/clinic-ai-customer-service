import { Download, Lock, RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field, Phone } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import {
  privacyApi,
  PrivacyApiError,
  type ConsentsPayload,
  type PrivacyRequestItem,
} from "./api";
import { formatCairoDateTime, privacyCopy } from "./messages";

interface PatientPrivacyProps {
  locale: Locale;
  csrf: string;
  onAnnounce: (message: string) => void;
}

function statusTone(status: string): "info" | "success" | "warning" | "error" {
  if (status === "completed" || status === "ready") return "success";
  if (status === "partially_completed" || status === "deferred") return "warning";
  if (status === "rejected" || status === "withdrawn") return "error";
  return "info";
}

export function PatientPrivacy({ locale, csrf, onAnnounce }: PatientPrivacyProps) {
  const copy = privacyCopy(locale);
  const isAr = locale === "ar-EG";

  const [consents, setConsents] = useState<ConsentsPayload | null>(null);
  const [requests, setRequests] = useState<PrivacyRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyKey, setBusyKey] = useState("");

  // Attributable contact correction state
  const [phone, setPhone] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [corrReason, setCorrReason] = useState("");
  const [corrError, setCorrError] = useState("");
  const [corrNotice, setCorrNotice] = useState("");
  const phoneRef = useRef<HTMLInputElement>(null);
  const reasonRef = useRef<HTMLInputElement>(null);

  // Request submission & step-up re-authentication state
  const [reqNote, setReqNote] = useState("");
  const [reqNotice, setReqNotice] = useState("");
  const [reqError, setReqError] = useState("");
  const [stepUpOpen, setStepUpOpen] = useState(false);
  const [stepUpCode, setStepUpCode] = useState("");
  const [stepUpError, setStepUpError] = useState("");
  const [pendingAction, setPendingAction] = useState<(() => Promise<void>) | null>(null);
  const stepUpInputRef = useRef<HTMLInputElement>(null);
  const stepUpReturnFocusRef = useRef<HTMLElement | null>(null);

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      const [cData, rData] = await Promise.all([
        privacyApi.getConsents(locale, signal),
        privacyApi.listMyRequests(locale, signal),
      ]);
      if (signal?.aborted) return;
      setConsents(cData);
      setRequests(rData.items);
    } catch (caught) {
      if (signal?.aborted) return;
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [locale, copy.retryLabel]);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll]);

  useEffect(() => {
    if (stepUpOpen) {
      queueMicrotask(() => stepUpInputRef.current?.focus());
    }
  }, [stepUpOpen]);

  function openStepUp(retryFn: () => Promise<void>) {
    stepUpReturnFocusRef.current = document.activeElement as HTMLElement | null;
    setPendingAction(() => retryFn);
    setStepUpCode("");
    setStepUpError("");
    setStepUpOpen(true);
  }

  function closeStepUp() {
    setStepUpOpen(false);
    setPendingAction(null);
    queueMicrotask(() => stepUpReturnFocusRef.current?.focus());
  }

  async function handleConsentToggle(purpose: string, nextDecision: "granted" | "withdrawn", policyVersion: string) {
    setBusyKey(`consent:${purpose}`);
    setError("");
    try {
      await privacyApi.recordConsent(locale, csrf, {
        purpose,
        decision: nextDecision,
        policy_version: policyVersion,
      });
      await loadAll();
      const statusText = nextDecision === "granted" ? copy.grantedBadge : copy.withdrawnBadge;
      onAnnounce(`${purpose}: ${statusText}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleContactCorrection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCorrError("");
    setCorrNotice("");
    const cleanPhone = phone.trim();
    const cleanName = displayName.trim();
    const cleanReason = corrReason.trim();
    if (!cleanPhone && !cleanName) {
      setCorrError(copy.validationContactRequired);
      phoneRef.current?.focus();
      return;
    }
    if (cleanReason.length < 3) {
      setCorrError(copy.validationReasonRequired);
      reasonRef.current?.focus();
      return;
    }
    setBusyKey("correction");
    try {
      const res = await privacyApi.correctContact(locale, csrf, {
        phone: cleanPhone || null,
        display_name: cleanName || null,
        reason: cleanReason,
      });
      setPhone("");
      setDisplayName("");
      setCorrReason("");
      const msg = `${copy.correctionSuccess} (\u2066${res.request_reference}\u2069)`;
      setCorrNotice(msg);
      onAnnounce(msg);
      await loadAll();
    } catch (caught) {
      setCorrError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function submitPrivacyRequest(kind: "export" | "erasure") {
    setBusyKey(`req:${kind}`);
    setReqError("");
    setReqNotice("");
    try {
      const res = await privacyApi.createRequest(locale, csrf, {
        kind,
        note: reqNote.trim() || undefined,
      });
      setReqNote("");
      const ref = res.privacy_request.public_reference;
      const msg = `${copy.kindLabels[kind]} · ${ref} · ${copy.statusLabels[res.privacy_request.status] ?? res.privacy_request.status}`;
      setReqNotice(msg);
      onAnnounce(msg);
      await loadAll();
    } catch (caught) {
      if (caught instanceof PrivacyApiError && caught.code === "mfa_required") {
        openStepUp(() => submitPrivacyRequest(kind));
        return;
      }
      setReqError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleDownload(fileId: string) {
    setBusyKey(`dl:${fileId}`);
    setReqError("");
    setReqNotice("");
    try {
      const data = await privacyApi.downloadExport(fileId, locale);
      const blob = new Blob([JSON.stringify(data.archive, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `caredesk-export-${data.public_reference}.json`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setReqNotice(copy.downloadSuccess);
      onAnnounce(copy.downloadSuccess);
      await loadAll();
    } catch (caught) {
      setReqError(caught instanceof Error ? caught.message : copy.downloadConsumed);
      await loadAll();
    } finally {
      setBusyKey("");
    }
  }

  async function handleReissue(requestId: string) {
    setBusyKey(`reissue:${requestId}`);
    setReqError("");
    setReqNotice("");
    try {
      await privacyApi.reissueExport(requestId, locale, csrf);
      const msg = copy.statusLabels.ready;
      setReqNotice(msg);
      onAnnounce(msg);
      await loadAll();
    } catch (caught) {
      if (caught instanceof PrivacyApiError && caught.code === "mfa_required") {
        openStepUp(() => handleReissue(requestId));
        return;
      }
      setReqError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleStepUpSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStepUpError("");
    if (!stepUpCode.trim()) {
      setStepUpError(copy.validationReasonRequired);
      stepUpInputRef.current?.focus();
      return;
    }
    setBusyKey("stepup");
    try {
      await privacyApi.verifyStepUp(locale, csrf, stepUpCode.trim());
      const action = pendingAction;
      closeStepUp();
      onAnnounce(copy.stepUpVerified);
      if (action) await action();
    } catch (caught) {
      setStepUpError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  if (loading && !consents) {
    return <Feedback phase="loading" title={copy.loadingLabel} />;
  }

  if (error && !consents) {
    return (
      <Feedback
        phase="error"
        title={error}
        action={<Button onClick={() => void loadAll()}>{copy.retryLabel}</Button>}
      />
    );
  }

  return (
    <div className="pr-main">
      <header className="pr-header">
        <h1>{copy.p12Title}</h1>
        <p className="pr-lead">{copy.p12Lead}</p>
        <p className="pr-tz">{copy.tzCaption}</p>
      </header>

      {error && <Feedback phase="error" title={error} />}

      {stepUpOpen && (
        <section
          className="pr-stepup-dialog"
          role="dialog"
          aria-modal="false"
          aria-labelledby="pr-stepup-title"
        >
          <h2 id="pr-stepup-title">
            <Lock size={20} aria-hidden="true" /> {copy.stepUpTitle}
          </h2>
          <p className="pr-lead">{copy.stepUpDesc}</p>
          <form className="pr-form" onSubmit={(e) => void handleStepUpSubmit(e)} noValidate>
            <Field label={copy.stepUpCodeLabel} error={stepUpError || undefined}>
              <input
                ref={stepUpInputRef}
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                dir="ltr"
                value={stepUpCode}
                onChange={(e) => setStepUpCode(e.target.value)}
                required
              />
            </Field>
            <div className="pr-actions">
              <Button type="submit" busy={busyKey === "stepup"}>{copy.stepUpSubmit}</Button>
              <Button variant="secondary" onClick={closeStepUp}>{copy.stepUpCancel}</Button>
            </div>
          </form>
        </section>
      )}

      {/* Separated Required vs Optional Consents */}
      {consents && (
        <section className="pr-card" aria-labelledby="pr-consents-req-h">
          <h2 id="pr-consents-req-h">{copy.requiredHeading}</h2>
          <p className="pr-lead">{copy.requiredNote}</p>
          <ul className="pr-list">
            {consents.required_purposes.map((item) => (
              <li className="pr-item" key={item.purpose}>
                <div className="pr-row-head">
                  <strong>{isAr ? item.labels.ar : item.labels.en}</strong>
                  <span className="pr-badge" data-tone="info">
                    <ShieldCheck size={16} aria-hidden="true" />
                    {item.decision === "granted" ? copy.grantedBadge : copy.withdrawnBadge}
                  </span>
                </div>
                <p className="pr-meta">{isAr ? item.descriptions.ar : item.descriptions.en}</p>
              </li>
            ))}
          </ul>

          <h2 id="pr-consents-opt-h">{copy.optionalHeading}</h2>
          <p className="pr-lead">{copy.optionalNote}</p>
          <ul className="pr-list">
            {consents.optional_purposes.map((item) => {
              const isGranted = item.decision === "granted";
              return (
                <li className="pr-item" key={item.purpose} data-purpose={item.purpose}>
                  <div className="pr-row-head">
                    <strong>{isAr ? item.labels.ar : item.labels.en}</strong>
                    <span className="pr-badge" data-tone={isGranted ? "success" : "warning"}>
                      {isGranted ? copy.grantedBadge : copy.withdrawnBadge}
                    </span>
                  </div>
                  <p className="pr-meta">{isAr ? item.descriptions.ar : item.descriptions.en}</p>
                  <div className="pr-actions">
                    {isGranted ? (
                      <Button
                        variant="secondary"
                        busy={busyKey === `consent:${item.purpose}`}
                        onClick={() => void handleConsentToggle(item.purpose, "withdrawn", item.policy_version)}
                      >
                        {copy.withdrawAction}
                      </Button>
                    ) : (
                      <Button
                        variant="primary"
                        busy={busyKey === `consent:${item.purpose}`}
                        onClick={() => void handleConsentToggle(item.purpose, "granted", item.policy_version)}
                      >
                        {copy.grantAction}
                      </Button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {/* Attributable Contact Correction */}
      <section className="pr-card" aria-labelledby="pr-correction-h">
        <h2 id="pr-correction-h">{copy.correctionHeading}</h2>
        <p className="pr-lead">{copy.correctionNote}</p>
        {corrNotice && <Feedback phase="success" title={corrNotice} />}
        {corrError && <Feedback phase="error" title={corrError} />}
        <form className="pr-form" onSubmit={(e) => void handleContactCorrection(e)} noValidate>
          <Field label={copy.phoneLabel}>
            <Phone
              ref={phoneRef}
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+201099887766"
            />
          </Field>
          <Field label={copy.displayNameLabel}>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              autoComplete="name"
            />
          </Field>
          <Field label={copy.reasonLabel} hint={copy.reasonHint}>
            <input
              ref={reasonRef}
              type="text"
              value={corrReason}
              onChange={(e) => setCorrReason(e.target.value)}
              required
            />
          </Field>
          <div className="pr-actions">
            <Button type="submit" busy={busyKey === "correction"}>{copy.submitCorrection}</Button>
          </div>
        </form>
      </section>

      {/* Export & Erasure Requests */}
      <section className="pr-card" aria-labelledby="pr-requests-h">
        <h2 id="pr-requests-h">{copy.requestsHeading}</h2>
        <p className="pr-lead">{copy.requestsNote}</p>
        {reqNotice && <Feedback phase="success" title={reqNotice} />}
        {reqError && <Feedback phase="error" title={reqError} />}

        <div className="pr-form">
          <Field label={copy.requestNoteLabel}>
            <input
              type="text"
              value={reqNote}
              onChange={(e) => setReqNote(e.target.value)}
            />
          </Field>
          <div className="pr-actions">
            <Button
              variant="primary"
              busy={busyKey === "req:export"}
              onClick={() => void submitPrivacyRequest("export")}
            >
              {copy.requestExport}
            </Button>
            <Button
              variant="danger"
              busy={busyKey === "req:erasure"}
              onClick={() => void submitPrivacyRequest("erasure")}
            >
              {copy.requestErasure}
            </Button>
          </div>
        </div>

        {requests.length === 0 ? (
          <Feedback phase="empty" title={copy.emptyRequests} announce={false} />
        ) : (
          <ul className="pr-list">
            {requests.map((req) => (
              <li className="pr-item" key={req.id}>
                <div className="pr-row-head">
                  <strong>
                    {copy.kindLabels[req.kind] ?? req.kind} · <bdi dir="ltr" className="pr-mono">{req.public_reference}</bdi>
                  </strong>
                  <span className="pr-badge" data-tone={statusTone(req.status)}>
                    {copy.statusLabels[req.status] ?? req.status}
                  </span>
                </div>
                <p className="pr-meta">
                  {copy.dueLabel}: {formatCairoDateTime(req.due_at, locale)}
                </p>
                {req.decision_reason && (
                  <p className="pr-meta">
                    {copy.decisionReasonLabel}: {req.decision_reason}
                  </p>
                )}

                {req.kind === "export" && req.result_file_id && (
                  <div className="pr-actions">
                    {req.download_available ? (
                      <>
                        <Button
                          variant="primary"
                          busy={busyKey === `dl:${req.result_file_id}`}
                          onClick={() => void handleDownload(req.result_file_id!)}
                        >
                          <Download size={18} aria-hidden="true" /> {copy.downloadOnce}
                        </Button>
                        <span className="pr-meta">{copy.downloadHint}</span>
                      </>
                    ) : (
                      <>
                        <span className="pr-meta">{copy.downloadConsumed}</span>
                        <Button
                          variant="secondary"
                          busy={busyKey === `reissue:${req.id}`}
                          onClick={() => void handleReissue(req.id)}
                        >
                          <RefreshCw size={18} aria-hidden="true" /> {copy.reissueAction}
                        </Button>
                      </>
                    )}
                  </div>
                )}

                {req.partial_result?.active_visits_protected ? (
                  <div className="pr-care-box">
                    <strong>{copy.activeCareHeading} ({req.partial_result.active_visits_protected})</strong>
                    <p className="pr-meta">
                      {isAr ? req.partial_result.care_continuity_ar : req.partial_result.care_continuity_en}
                    </p>
                  </div>
                ) : null}

                {req.partial_result?.retained_items && req.partial_result.retained_items.length > 0 && (
                  <div className="pr-hold-box">
                    <strong>
                      <ShieldAlert size={16} aria-hidden="true" /> {copy.retainedHeading}
                    </strong>
                    {req.partial_result.retained_items.map((item) => (
                      <div key={item.hold_id}>
                        <p className="pr-meta">
                          <bdi dir="ltr" className="pr-mono">{item.authority_ref}</bdi> · {item.resource_type}
                        </p>
                        <p className="pr-meta">{isAr ? item.explanation_ar : item.explanation_en}</p>
                        <p className="pr-meta">
                          {copy.nextReviewLabel}: {formatCairoDateTime(item.review_at, locale)}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                <div>
                  <a href={req.appeal_path}>{copy.appealLabel}</a>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
