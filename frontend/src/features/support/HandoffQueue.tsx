import { AlertTriangle, CheckCircle2, Lock, PhoneCall, RefreshCw, Send, ShieldAlert, UserCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import {
  makeSupportApi,
  newIdempotencyKey,
  SupportApiError,
  type StaffedHours,
  type SupportCase,
} from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface HandoffQueueProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
}

export function HandoffQueue({ clinicId, branchId, csrf, locale }: HandoffQueueProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [cases, setCases] = useState<SupportCase[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [fallbackOutage, setFallbackOutage] = useState<{
    message: string;
    contact: string;
    hours?: StaffedHours;
  } | null>(null);
  const [notice, setNotice] = useState("");
  const [summary, setSummary] = useState("");
  const [priority, setPriority] = useState<"urgent" | "routine">("urgent");
  const [replyBody, setReplyBody] = useState("");
  const [replyAudience, setReplyAudience] = useState<"requester" | "internal">("requester");
  const [reassignId, setReassignId] = useState("");
  const [busy, setBusy] = useState(false);
  const intakeKeyRef = useRef<string>("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listCases(locale, { clinic_id: clinicId, branch_id: branchId }, signal);
        setCases(res.items);
        if (res.items.length > 0) {
          setSelectedId((prev) => (res.items.some((c) => c.id === prev) ? prev : res.items[0].id));
        } else {
          setSelectedId("");
        }
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof SupportApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const selected = cases.find((c) => c.id === selectedId) ?? cases[0] ?? null;

  async function handleIntake(event: FormEvent) {
    event.preventDefault();
    const clean = summary.trim();
    if (!clean || busy) return;
    setBusy(true);
    setError("");
    setFallbackOutage(null);
    setNotice("");
    const key = intakeKeyRef.current || newIdempotencyKey("handoff");
    intakeKeyRef.current = key;
    try {
      const res = await api.createBranchHandoff(
        locale,
        { kind: "handoff", priority, summary: clean, locale },
        csrf,
        key,
      );
      intakeKeyRef.current = "";
      setSummary("");
      setCases((prev) => [res.case, ...prev.filter((c) => c.id !== res.case.id)]);
      setSelectedId(res.case.id);
      setNotice(
        copy.ar
          ? `تم حفظ الحالة برقم ${res.case.public_reference} وتعيين ${res.case.assigned_owner_name ?? "المسؤول"} — لا يوجد ادعاء بتواصل مع المريض بعد.`
          : `Saved case ${res.case.public_reference} assigned to ${res.case.assigned_owner_name ?? "owner"} — no patient contact claimed.`,
      );
    } catch (caught) {
      if (caught instanceof SupportApiError && caught.status === 503) {
        const contact = copy.ar
          ? caught.fallbackContactAr || caught.fallbackContactEn || ""
          : caught.fallbackContactEn || caught.fallbackContactAr || "";
        setFallbackOutage({ message: caught.message, contact, hours: caught.staffedHours });
      } else {
        setError(caught instanceof SupportApiError ? caught.message : copy.loading);
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleEscalate() {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.escalateOverdue(locale, csrf, newIdempotencyKey("escalate"));
      setNotice(
        copy.ar
          ? `تم فحص المواعيد المتأخرة وتصعيد ${res.escalated_count} حالة لمدير الشيفت.`
          : `Overdue scan completed — escalated ${res.escalated_count} case(s) to the shift manager.`,
      );
      await load();
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleUpdate(payload: Parameters<typeof api.updateCase>[2]) {
    if (!selected || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.updateCase(locale, selected.id, payload, selected.version, csrf, newIdempotencyKey("upd"));
      setCases((prev) => prev.map((c) => (c.id === res.case.id ? res.case : c)));
      setReassignId("");
      setNotice(
        copy.ar
          ? `تم تحديث الحالة ${res.case.public_reference}.`
          : `Updated case ${res.case.public_reference}.`,
      );
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleReply(event: FormEvent) {
    event.preventDefault();
    if (!selected || !replyBody.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.addReply(
        locale,
        selected.id,
        { audience: replyAudience, body: replyBody.trim() },
        selected.version,
        csrf,
        newIdempotencyKey("reply"),
      );
      setCases((prev) => prev.map((c) => (c.id === res.case.id ? res.case : c)));
      setReplyBody("");
      setNotice(
        replyAudience === "internal"
          ? copy.ar
            ? "تم حفظ الملاحظة الداخلية للفريق فقط — مخفية عن المريض."
            : "Private internal staff note saved — hidden from the patient."
          : copy.ar
            ? "تم حفظ الرد المرئي للمريض."
            : "Patient-visible reply saved.",
      );
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  const fallbackText =
    (copy.ar ? selected?.fallback_contacts?.ar : selected?.fallback_contacts?.en) ||
    selected?.fallback_contact ||
    (copy.ar
      ? "استقبال الفرع المباشر: +20227351111 · السبت–الخميس 09:00–21:00 بتوقيت القاهرة"
      : "Direct branch reception: +20227351111 · Sat–Thu 09:00–21:00 Africa/Cairo");

  return (
    <section aria-labelledby="r05-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="r05-heading">{copy.handoffs.title}</h1>
          <p className="sg-subtitle">{copy.handoffs.subtitle}</p>
        </div>
        <div className="sg-actions">
          <Button variant="secondary" onClick={() => void handleEscalate()} disabled={busy}>
            <AlertTriangle size={17} aria-hidden="true" />
            <span>{copy.handoffs.escalateBtn}</span>
          </Button>
          <Button variant="quiet" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={17} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </div>

      <div className="sg-fallback-strip" role="region" aria-label={copy.handoffs.fallbackHeading}>
        <div>
          <strong>{copy.handoffs.fallbackHeading}: </strong>
          <span>{fallbackText}</span>
        </div>
      </div>

      {notice && (
        <div className="sg-banner" data-tone="success" role="status" aria-live="polite">
          {notice}
        </div>
      )}
      {error && (
        <div className="sg-banner" data-tone="error" role="alert">
          {error}
        </div>
      )}
      {fallbackOutage && (
        <div className="sg-banner" data-tone="error" role="alert">
          <strong>{fallbackOutage.message}</strong>
          {fallbackOutage.contact && (
            <span>
              <PhoneCall size={15} aria-hidden="true" /> {fallbackOutage.contact}
            </span>
          )}
        </div>
      )}

      <div className="sg-panel">
        <h2>{copy.handoffs.intakeTitle}</h2>
        <form className="sg-form" onSubmit={(e) => void handleIntake(e)}>
          <label className="sg-label">
            <span>{copy.handoffs.summaryLabel}</span>
            <textarea
              className="sg-textarea"
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder={copy.handoffs.summaryPlaceholder}
              maxLength={1000}
              required
            />
          </label>
          <div className="sg-form-row">
            <label className="sg-label" style={{ minInlineSize: "12rem" }}>
              <span>{copy.handoffs.priorityLabel}</span>
              <select
                className="sg-select"
                value={priority}
                onChange={(e) => setPriority(e.target.value === "routine" ? "routine" : "urgent")}
              >
                <option value="urgent">{copy.statuses.urgent}</option>
                <option value="routine">{copy.statuses.routine}</option>
              </select>
            </label>
            <Button type="submit" disabled={busy || !summary.trim()}>
              <Send size={16} aria-hidden="true" />
              <span>{copy.handoffs.submitBtn}</span>
            </Button>
          </div>
        </form>
      </div>

      {loading ? (
        <p role="status">{copy.loading}</p>
      ) : cases.length === 0 ? (
        <div className="sg-panel">
          <p>{copy.handoffs.empty}</p>
        </div>
      ) : (
        <div className="sg-split">
          <div className="sg-list" role="region" aria-label={copy.handoffs.title}>
            {cases.map((item) => (
              <button
                key={item.id}
                type="button"
                className="sg-card"
                data-selected={selected?.id === item.id ? "true" : "false"}
                aria-pressed={selected?.id === item.id}
                onClick={() => setSelectedId(item.id)}
              >
                <div className="sg-card-head">
                  <span className="sg-ref">
                    <bdi dir="ltr">{item.public_reference}</bdi>
                  </span>
                  <div className="sg-badges">
                    <StatusBadge status={item.priority} locale={locale} />
                    <StatusBadge status={item.status} locale={locale} />
                    <StatusBadge status={item.delivery_status} locale={locale} />
                    {item.is_overdue && <StatusBadge status="overdue" locale={locale} />}
                  </div>
                </div>
                <p style={{ margin: 0 }}>{item.summary}</p>
                <div className="sg-meta-row">
                  <span>
                    {copy.handoffs.ownerLabel}: <strong>{item.assigned_owner_name ?? "—"}</strong>
                  </span>
                  <span>
                    {copy.handoffs.dueLabel}: <bdi dir="ltr">{formatCairoDateTime(item.due_at, locale)}</bdi>
                  </span>
                  {item.escalated_to_name && (
                    <span>
                      {copy.handoffs.escalatedLabel}: <strong>{item.escalated_to_name}</strong>
                    </span>
                  )}
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <article className="sg-panel" aria-labelledby="selected-case-heading">
              <div className="sg-card-head">
                <h2 id="selected-case-heading">
                  <bdi dir="ltr">{selected.public_reference}</bdi>
                </h2>
                <div className="sg-badges">
                  <StatusBadge status={selected.status} locale={locale} />
                  <StatusBadge status={selected.delivery_status} locale={locale} />
                </div>
              </div>

              <p style={{ margin: 0 }}>{selected.summary}</p>

              <div className="sg-banner" data-tone={selected.contact_claimed ? "success" : "warning"}>
                {selected.contact_claimed ? (
                  <span>
                    <CheckCircle2 size={16} aria-hidden="true" /> {copy.handoffs.contactVerified}
                    {selected.contact_evidence?.provider_ref ? ` (${selected.contact_evidence.provider_ref})` : ""}
                  </span>
                ) : (
                  <span>
                    <ShieldAlert size={16} aria-hidden="true" /> {copy.handoffs.noContactClaim}
                  </span>
                )}
              </div>

              <div className="sg-meta-row">
                <span>
                  {copy.handoffs.ownerLabel}: <strong>{selected.assigned_owner_name ?? "—"}</strong>
                </span>
                <span>
                  {copy.handoffs.dueLabel}: <bdi dir="ltr">{formatCairoDateTime(selected.due_at, locale)}</bdi>
                </span>
                {selected.escalated_to_name && (
                  <span>
                    {copy.handoffs.escalatedLabel}: <strong>{selected.escalated_to_name}</strong>
                  </span>
                )}
              </div>

              {selected.status !== "resolved" && selected.status !== "cancelled" && (
                <>
                  <div className="sg-actions">
                    {selected.status === "pending" && (
                      <Button
                        variant="secondary"
                        disabled={busy}
                        onClick={() => void handleUpdate({ status: "acknowledged" })}
                      >
                        <UserCheck size={16} aria-hidden="true" />
                        <span>{copy.handoffs.ackBtn}</span>
                      </Button>
                    )}
                    {!selected.contact_claimed && (
                      <Button
                        variant="secondary"
                        disabled={busy}
                        onClick={() =>
                          void handleUpdate({
                            contact_evidence: {
                              channel: "phone",
                              provider_ref: `CALL-${selected.public_reference}`,
                              contacted_at: new Date().toISOString(),
                            },
                          })
                        }
                      >
                        <PhoneCall size={16} aria-hidden="true" />
                        <span>{copy.handoffs.recordContactBtn}</span>
                      </Button>
                    )}
                    <Button disabled={busy} onClick={() => void handleUpdate({ status: "resolved" })}>
                      <CheckCircle2 size={16} aria-hidden="true" />
                      <span>{copy.handoffs.resolveBtn}</span>
                    </Button>
                  </div>

                  <div className="sg-form-row">
                    <label className="sg-label" style={{ flex: "1 1 12rem" }}>
                      <span>{copy.handoffs.reassignLabel}</span>
                      <input
                        className="sg-input"
                        value={reassignId}
                        onChange={(e) => setReassignId(e.target.value)}
                        placeholder="staff UUID"
                      />
                    </label>
                    <Button
                      variant="quiet"
                      disabled={busy || !reassignId.trim()}
                      onClick={() => void handleUpdate({ assigned_to: reassignId.trim() })}
                    >
                      {copy.handoffs.reassignLabel}
                    </Button>
                  </div>
                </>
              )}

              <div>
                <h3>{copy.handoffs.repliesHeading}</h3>
                <ul className="sg-reply-list" style={{ marginBlockStart: "0.5rem" }}>
                  {selected.replies.map((reply) => (
                    <li key={reply.id} className="sg-reply" data-audience={reply.audience}>
                      <div className="sg-card-head">
                        <span className="sg-badge" data-tone={reply.audience === "internal" ? "warning" : "info"}>
                          {reply.audience === "internal" && <Lock size={14} aria-hidden="true" />}
                          <span>
                            {reply.audience === "internal"
                              ? copy.handoffs.internalBadge
                              : `${copy.handoffs.requesterBadge} #${reply.visible_sequence ?? reply.sequence}`}
                          </span>
                        </span>
                        <span className="sg-meta-row">
                          <bdi dir="ltr">{formatCairoDateTime(reply.created_at, locale)}</bdi>
                        </span>
                      </div>
                      <p style={{ margin: 0 }}>{reply.body}</p>
                    </li>
                  ))}
                </ul>
              </div>

              {selected.status !== "resolved" && selected.status !== "cancelled" && (
                <form className="sg-form" onSubmit={(e) => void handleReply(e)}>
                  <label className="sg-label">
                    <span>{copy.handoffs.audienceLabel}</span>
                    <select
                      className="sg-select"
                      value={replyAudience}
                      onChange={(e) => setReplyAudience(e.target.value === "internal" ? "internal" : "requester")}
                    >
                      <option value="requester">{copy.handoffs.audienceRequester}</option>
                      <option value="internal">{copy.handoffs.audienceInternal}</option>
                    </select>
                  </label>
                  <label className="sg-label">
                    <span>{copy.handoffs.replyInputLabel}</span>
                    <textarea
                      className="sg-textarea"
                      value={replyBody}
                      onChange={(e) => setReplyBody(e.target.value)}
                      required
                    />
                  </label>
                  <div>
                    <Button type="submit" disabled={busy || !replyBody.trim()}>
                      <Send size={16} aria-hidden="true" />
                      <span>{copy.handoffs.sendReplyBtn}</span>
                    </Button>
                  </div>
                </form>
              )}
            </article>
          )}
        </div>
      )}
    </section>
  );
}
