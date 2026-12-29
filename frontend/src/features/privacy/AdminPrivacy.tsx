import { History, Lock, RotateCcw, Scale, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import {
  privacyApi,
  type LegalHoldItem,
  type PrivacyAuditItem,
  type PrivacyRequestItem,
  type RetentionRuleItem,
} from "./api";
import { formatCairoDateTime, privacyCopy } from "./messages";

interface AdminPrivacyProps {
  locale: Locale;
  csrf: string;
  onAnnounce: (message: string) => void;
}

export function AdminPrivacy({ locale, csrf, onAnnounce }: AdminPrivacyProps) {
  const copy = privacyCopy(locale);
  const isAr = locale === "ar-EG";

  const [requests, setRequests] = useState<PrivacyRequestItem[]>([]);
  const [holds, setHolds] = useState<LegalHoldItem[]>([]);
  const [rules, setRules] = useState<RetentionRuleItem[]>([]);
  const [d04Notice, setD04Notice] = useState("");
  const [audit, setAudit] = useState<PrivacyAuditItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyKey, setBusyKey] = useState("");

  // Decision reasons keyed by request id
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [releaseReasons, setReleaseReasons] = useState<Record<string, string>>({});

  // Create legal hold form
  const [holdType, setHoldType] = useState("invoice");
  const [holdResourceId, setHoldResourceId] = useState("");
  const [holdAuthority, setHoldAuthority] = useState("");
  const [holdReason, setHoldReason] = useState("");
  const [holdReviewAt, setHoldReviewAt] = useState("2027-03-31T10:00");
  const [holdFormError, setHoldFormError] = useState("");

  // Create retention rule form
  const [ruleClass, setRuleClass] = useState("billing_invoice");
  const [rulePurpose, setRulePurpose] = useState("");
  const [ruleDays, setRuleDays] = useState("1825");
  const [ruleDisposition, setRuleDisposition] = useState("archive_restricted");

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      const [reqRes, holdRes, ruleRes, auditRes] = await Promise.all([
        privacyApi.adminListRequests(locale, signal),
        privacyApi.adminListHolds(locale, signal),
        privacyApi.adminListRetentionRules(locale, signal),
        privacyApi.adminListAudit(locale, signal),
      ]);
      if (signal?.aborted) return;
      setRequests(reqRes.items);
      setHolds(holdRes.items);
      setRules(ruleRes.items);
      setD04Notice(isAr ? ruleRes.d04_notice_ar : ruleRes.d04_notice_en);
      setAudit(auditRes.items);
    } catch (caught) {
      if (signal?.aborted) return;
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [locale, isAr, copy.retryLabel]);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll]);

  async function applyDecision(reqId: string, decision: "approve" | "defer" | "reject") {
    const reason = (reasons[reqId] ?? "").trim();
    if (reason.length < 3) {
      setError(copy.validationReasonRequired);
      return;
    }
    setBusyKey(`dec:${reqId}:${decision}`);
    setError("");
    setNotice("");
    try {
      const res = await privacyApi.adminApplyDecision(reqId, locale, csrf, { decision, reason });
      const msg = `${res.privacy_request.public_reference} · ${copy.statusLabels[res.privacy_request.status] ?? res.privacy_request.status}`;
      setNotice(msg);
      onAnnounce(msg);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleCreateHold(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setHoldFormError("");
    if (!holdResourceId.trim() || !holdAuthority.trim() || holdReason.trim().length < 3 || !holdReviewAt) {
      setHoldFormError(copy.validationHoldFields);
      return;
    }
    setBusyKey("create-hold");
    try {
      await privacyApi.adminCreateHold(locale, csrf, {
        resource_type: holdType,
        resource_id: holdResourceId.trim(),
        authority_ref: holdAuthority.trim(),
        scope_reason: holdReason.trim(),
        review_at: new Date(holdReviewAt).toISOString(),
      });
      setHoldResourceId("");
      setHoldAuthority("");
      setHoldReason("");
      onAnnounce(copy.createHoldAction);
      await loadAll();
    } catch (caught) {
      setHoldFormError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleReleaseHold(holdId: string) {
    const reason = (releaseReasons[holdId] ?? "").trim();
    if (reason.length < 3) {
      setError(copy.validationReasonRequired);
      return;
    }
    setBusyKey(`rel:${holdId}`);
    setError("");
    try {
      await privacyApi.adminReleaseHold(holdId, locale, csrf, reason);
      setNotice(copy.releaseHoldAction);
      onAnnounce(copy.releaseHoldAction);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleCreateRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (rulePurpose.trim().length < 2) {
      setError(copy.validationReasonRequired);
      return;
    }
    setBusyKey("create-rule");
    setError("");
    try {
      await privacyApi.adminCreateRetentionRule(locale, csrf, {
        class: ruleClass,
        purpose: rulePurpose.trim(),
        days: Math.max(1, Number(ruleDays) || 365),
        disposition: ruleDisposition,
        valid_from: new Date().toISOString(),
      });
      setRulePurpose("");
      onAnnounce(copy.addRuleAction);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  async function handleReplayTombstones() {
    setBusyKey("replay");
    setError("");
    setNotice("");
    try {
      const res = await privacyApi.adminReplayTombstones(locale, csrf);
      const msg = `${copy.replayResultPrefix}: ${res.replayed_tombstones} (${res.retained_under_hold.length} ${copy.activeHoldsTag})`;
      setNotice(msg);
      onAnnounce(msg);
      await loadAll();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : copy.retryLabel);
    } finally {
      setBusyKey("");
    }
  }

  if (loading && requests.length === 0 && holds.length === 0) {
    return <Feedback phase="loading" title={copy.loadingLabel} />;
  }

  return (
    <div className="pr-main">
      <header className="pr-header">
        <h1>{copy.a13Title}</h1>
        <p className="pr-lead">{copy.a13Lead}</p>
        <p className="pr-tz">{copy.tzCaption}</p>
      </header>

      <div className="pr-care-box">
        <strong><Lock size={16} aria-hidden="true" /> {copy.a13NoBlindPurge}</strong>
        {d04Notice && <p className="pr-meta">{d04Notice}</p>}
      </div>

      {notice && <Feedback phase="success" title={notice} />}
      {error && <Feedback phase="error" title={error} />}

      {/* Review Queue */}
      <section className="pr-card" aria-labelledby="a13-queue-h">
        <h2 id="a13-queue-h">{copy.a13QueueHeading}</h2>
        {requests.length === 0 ? (
          <Feedback phase="empty" title={copy.a13EmptyQueue} announce={false} />
        ) : (
          <ul className="pr-list">
            {requests.map((req) => {
              const actionable = ["submitted", "in_review", "deferred"].includes(req.status);
              return (
                <li className="pr-item" key={req.id}>
                  <div className="pr-row-head">
                    <strong>
                      {copy.kindLabels[req.kind] ?? req.kind} · <bdi dir="ltr" className="pr-mono">{req.public_reference}</bdi>
                    </strong>
                    <span className="pr-badge" data-tone={req.status === "partially_completed" ? "warning" : "info"}>
                      {copy.statusLabels[req.status] ?? req.status}
                    </span>
                  </div>
                  <div className="pr-actions">
                    <span className="pr-badge" data-tone="info">
                      {copy.activeVisitsTag}: {req.active_visits_count ?? req.partial_result?.active_visits_protected ?? 0}
                    </span>
                    <span className="pr-badge" data-tone={(req.active_legal_holds_count ?? 0) > 0 ? "warning" : "info"}>
                      {copy.activeHoldsTag}: {req.active_legal_holds_count ?? req.partial_result?.retained_items?.length ?? 0}
                    </span>
                    <span className="pr-meta">
                      {copy.dueLabel}: {formatCairoDateTime(req.due_at, locale)}
                    </span>
                  </div>

                  {actionable && (
                    <div className="pr-form">
                      <Field label={copy.decisionReasonLabel}>
                        <input
                          type="text"
                          placeholder={copy.a13ReasonPlaceholder}
                          value={reasons[req.id] ?? ""}
                          onChange={(e) => setReasons((prev) => ({ ...prev, [req.id]: e.target.value }))}
                        />
                      </Field>
                      <div className="pr-actions">
                        <Button
                          variant="primary"
                          busy={busyKey === `dec:${req.id}:approve`}
                          onClick={() => void applyDecision(req.id, "approve")}
                        >
                          {copy.approveAction}
                        </Button>
                        <Button
                          variant="secondary"
                          busy={busyKey === `dec:${req.id}:defer`}
                          onClick={() => void applyDecision(req.id, "defer")}
                        >
                          {copy.deferAction}
                        </Button>
                        <Button
                          variant="danger"
                          busy={busyKey === `dec:${req.id}:reject`}
                          onClick={() => void applyDecision(req.id, "reject")}
                        >
                          {copy.rejectAction}
                        </Button>
                      </div>
                    </div>
                  )}

                  {req.erasure_ledger && req.erasure_ledger.length > 0 && (
                    <div className="pr-ledger-grid">
                      <h3>{copy.ledgerHeading}</h3>
                      {req.erasure_ledger.map((row) => (
                        <div className="pr-ledger-row" key={row.id}>
                          <div className="pr-row-head">
                            <strong>{copy.copyPathLabels[row.copy_path] ?? row.copy_path}</strong>
                            <span
                              className="pr-badge"
                              data-tone={row.copy_state === "restricted_by_hold" ? "warning" : "success"}
                            >
                              {copy.copyStateLabels[row.copy_state] ?? row.copy_state}
                            </span>
                          </div>
                          <p className="pr-meta">
                            {copy.ownerLabel}: {row.owner_role}
                            {row.next_review_at ? ` · ${copy.nextReviewLabel}: ${formatCairoDateTime(row.next_review_at, locale)}` : ""}
                          </p>
                          <p className="pr-meta">{row.reason}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* Legal Holds */}
      <section className="pr-card" aria-labelledby="a13-holds-h">
        <h2 id="a13-holds-h">
          <Scale size={20} aria-hidden="true" /> {copy.a13HoldsHeading}
        </h2>
        {holds.length === 0 ? (
          <Feedback phase="empty" title={copy.a13EmptyHolds} announce={false} />
        ) : (
          <ul className="pr-list">
            {holds.map((hold) => (
              <li className="pr-item" key={hold.id}>
                <div className="pr-row-head">
                  <strong>
                    <bdi dir="ltr" className="pr-mono">{hold.authority_ref}</bdi> · {hold.resource_type}
                  </strong>
                  <span className="pr-badge" data-tone={hold.active ? "warning" : "success"}>
                    {hold.active ? copy.activeHoldsTag : copy.statusLabels.completed}
                  </span>
                </div>
                <p className="pr-meta">{hold.scope_reason}</p>
                <p className="pr-meta">
                  {copy.nextReviewLabel}: {formatCairoDateTime(hold.review_at, locale)}
                </p>
                {hold.active && (
                  <div className="pr-form">
                    <Field label={copy.releaseReasonLabel}>
                      <input
                        type="text"
                        value={releaseReasons[hold.id] ?? ""}
                        onChange={(e) => setReleaseReasons((prev) => ({ ...prev, [hold.id]: e.target.value }))}
                      />
                    </Field>
                    <div className="pr-actions">
                      <Button
                        variant="secondary"
                        busy={busyKey === `rel:${hold.id}`}
                        onClick={() => void handleReleaseHold(hold.id)}
                      >
                        {copy.releaseHoldAction}
                      </Button>
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}

        <h3>{copy.createHoldHeading}</h3>
        {holdFormError && <Feedback phase="error" title={holdFormError} />}
        <form className="pr-form" onSubmit={(e) => void handleCreateHold(e)} noValidate>
          <Field label={copy.resourceTypeLabel}>
            <Select value={holdType} onChange={(e) => setHoldType(e.target.value)}>
              <option value="invoice">invoice</option>
              <option value="billing_record">billing_record</option>
              <option value="appointment">appointment</option>
              <option value="file">file</option>
            </Select>
          </Field>
          <Field label={copy.resourceIdLabel}>
            <input type="text" dir="ltr" value={holdResourceId} onChange={(e) => setHoldResourceId(e.target.value)} required />
          </Field>
          <Field label={copy.authorityRefLabel}>
            <input type="text" dir="ltr" value={holdAuthority} onChange={(e) => setHoldAuthority(e.target.value)} required />
          </Field>
          <Field label={copy.scopeReasonLabel}>
            <input type="text" value={holdReason} onChange={(e) => setHoldReason(e.target.value)} required />
          </Field>
          <Field label={copy.reviewAtLabel}>
            <input type="datetime-local" dir="ltr" value={holdReviewAt} onChange={(e) => setHoldReviewAt(e.target.value)} required />
          </Field>
          <div className="pr-actions">
            <Button type="submit" busy={busyKey === "create-hold"}>{copy.createHoldAction}</Button>
          </div>
        </form>
      </section>

      {/* Retention Rules & Tombstone Replay */}
      <section className="pr-card" aria-labelledby="a13-retention-h">
        <div className="pr-row-head">
          <h2 id="a13-retention-h">{copy.a13RetentionHeading}</h2>
          <span className="pr-badge" data-tone="warning">
            <ShieldAlert size={16} aria-hidden="true" /> {copy.d04PendingBadge}
          </span>
        </div>

        <div className="pr-actions">
          <Button variant="secondary" busy={busyKey === "replay"} onClick={() => void handleReplayTombstones()}>
            <RotateCcw size={18} aria-hidden="true" /> {copy.replayTombstonesAction}
          </Button>
        </div>

        {rules.length > 0 && (
          <ul className="pr-list">
            {rules.map((r) => (
              <li className="pr-item" key={r.id}>
                <div className="pr-row-head">
                  <strong>{r.class} · {r.purpose}</strong>
                  <span className="pr-badge" data-tone="warning">{r.disposition}</span>
                </div>
                <p className="pr-meta">
                  {copy.daysLabel}: {r.days ?? "—"} · {formatCairoDateTime(r.valid_from, locale)}
                </p>
              </li>
            ))}
          </ul>
        )}

        <h3>{copy.addRuleHeading}</h3>
        <form className="pr-form" onSubmit={(e) => void handleCreateRule(e)} noValidate>
          <Field label={copy.classLabel}>
            <Select value={ruleClass} onChange={(e) => setRuleClass(e.target.value)}>
              <option value="billing_invoice">billing_invoice</option>
              <option value="export_archive">export_archive</option>
              <option value="clinical_record">clinical_record</option>
              <option value="support_case">support_case</option>
            </Select>
          </Field>
          <Field label={copy.purposeLabel}>
            <input type="text" value={rulePurpose} onChange={(e) => setRulePurpose(e.target.value)} required />
          </Field>
          <Field label={copy.daysLabel}>
            <input type="number" min={1} dir="ltr" value={ruleDays} onChange={(e) => setRuleDays(e.target.value)} required />
          </Field>
          <Field label={copy.dispositionLabel}>
            <Select value={ruleDisposition} onChange={(e) => setRuleDisposition(e.target.value)}>
              <option value="archive_restricted">archive_restricted</option>
              <option value="erase">erase</option>
              <option value="anonymize">anonymize</option>
              <option value="retain_under_hold">retain_under_hold</option>
            </Select>
          </Field>
          <div className="pr-actions">
            <Button type="submit" busy={busyKey === "create-rule"}>{copy.addRuleAction}</Button>
          </div>
        </form>
      </section>

      {/* AUD Privacy Audit Trail */}
      <section className="pr-card" aria-labelledby="a13-audit-h">
        <h2 id="a13-audit-h">
          <History size={20} aria-hidden="true" /> {copy.a13AuditHeading}
        </h2>
        <p className="pr-lead">{copy.a13AuditNote}</p>
        <ul className="pr-list">
          {audit.slice(0, 12).map((row) => (
            <li className="pr-ledger-row" key={row.id}>
              <div className="pr-row-head">
                <strong className="pr-mono">{row.action}</strong>
                <span className="pr-badge" data-tone={row.result === "allow" ? "success" : "error"}>
                  {row.result} · {row.reason_code ?? "—"}
                </span>
              </div>
              <p className="pr-meta">
                {row.resource_type} · {formatCairoDateTime(row.created_at, locale)}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
