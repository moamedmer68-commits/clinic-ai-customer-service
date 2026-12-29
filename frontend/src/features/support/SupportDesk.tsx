import { EyeOff, KeyRound, Lock, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import { makeSupportApi, newIdempotencyKey, SupportApiError, type SupportCase } from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface SupportDeskProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
}

export function SupportDesk({ clinicId, branchId, csrf, locale }: SupportDeskProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [cases, setCases] = useState<SupportCase[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [selectedDetail, setSelectedDetail] = useState<SupportCase | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [operatorId, setOperatorId] = useState("support-op-1");
  const [ttlMinutes, setTtlMinutes] = useState("15");
  const [grantReason, setGrantReason] = useState("");

  const loadList = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listCases(locale, {}, signal);
        setCases(res.items);
        if (res.items.length > 0) {
          const nextId = res.items.some((c) => c.id === selectedId) ? selectedId : res.items[0].id;
          setSelectedId(nextId);
          const detail = await api.getCase(locale, nextId, signal);
          setSelectedDetail(detail);
        } else {
          setSelectedId("");
          setSelectedDetail(null);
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
    void loadList(controller.signal);
    return () => controller.abort();
  }, [loadList]);

  async function selectCase(caseId: string) {
    setSelectedId(caseId);
    setError("");
    setNotice("");
    try {
      const detail = await api.getCase(locale, caseId);
      setSelectedDetail(detail);
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    }
  }

  async function handleGrant(event: FormEvent) {
    event.preventDefault();
    if (!selectedDetail || busy || !grantReason.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.createGrant(
        locale,
        selectedDetail.id,
        {
          user_id: operatorId.trim(),
          verbs: ["read_case_fields", "read_audit_metadata"],
          fields: ["patient_display_name", "appointment_reference", "delivery_status"],
          reason: grantReason.trim(),
          ttl_minutes: Math.min(30, Math.max(1, Number(ttlMinutes) || 15)),
        },
        csrf,
        newIdempotencyKey("grant"),
      );
      setGrantReason("");
      const refreshed = await api.getCase(locale, selectedDetail.id);
      setSelectedDetail(refreshed);
      setCases((prev) => prev.map((c) => (c.id === refreshed.id ? refreshed : c)));
      setNotice(
        copy.ar
          ? "تم إصدار صلاحية دعم مؤقتة بموافقة مستقلة (حد أقصى 30 دقيقة)."
          : "Independent temporary support grant issued (max 30 min).",
      );
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleRevoke(grantId: string) {
    if (!selectedDetail || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.revokeGrant(locale, grantId, "Revoked from S01 console", csrf, newIdempotencyKey("revoke"));
      const refreshed = await api.getCase(locale, selectedDetail.id);
      setSelectedDetail(refreshed);
      setCases((prev) => prev.map((c) => (c.id === refreshed.id ? refreshed : c)));
      setNotice(
        copy.ar
          ? "تم سحب الصلاحية فوراً — عاد عرض الحالة مقنّعاً بالكامل."
          : "Support grant revoked immediately — the next view is masked.",
      );
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleCloseCase() {
    if (!selectedDetail || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.updateCase(
        locale,
        selectedDetail.id,
        { status: "resolved" },
        selectedDetail.version,
        csrf,
        newIdempotencyKey("close"),
      );
      const refreshed = await api.getCase(locale, selectedDetail.id);
      setSelectedDetail(refreshed);
      setCases((prev) => prev.map((c) => (c.id === refreshed.id ? refreshed : c)));
      setNotice(
        copy.ar
          ? "تم إغلاق الحالة وإلغاء جميع الصلاحيات المؤقتة فوراً."
          : "Case closed and all active temporary grants revoked immediately.",
      );
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="s01-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="s01-heading">{copy.supportDesk.title}</h1>
          <p className="sg-subtitle">{copy.supportDesk.subtitle}</p>
        </div>
        <Button variant="quiet" onClick={() => void loadList()} disabled={loading}>
          <RefreshCw size={17} aria-hidden="true" />
          <span>{copy.refresh}</span>
        </Button>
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

      {loading ? (
        <p role="status">{copy.loading}</p>
      ) : cases.length === 0 ? (
        <div className="sg-panel">
          <p>{copy.supportDesk.noCases}</p>
        </div>
      ) : (
        <div className="sg-split">
          <div className="sg-list">
            {cases.map((item) => (
              <button
                key={item.id}
                type="button"
                className="sg-card"
                data-selected={selectedId === item.id ? "true" : "false"}
                aria-pressed={selectedId === item.id}
                onClick={() => void selectCase(item.id)}
              >
                <div className="sg-card-head">
                  <span className="sg-ref">
                    <bdi dir="ltr">{item.public_reference}</bdi>
                  </span>
                  <div className="sg-badges">
                    <StatusBadge status={item.masked ? "masked" : "granted"} locale={locale} />
                    <StatusBadge status={item.status} locale={locale} />
                    <StatusBadge status={item.delivery_status} locale={locale} />
                  </div>
                </div>
                <p style={{ margin: 0 }}>{item.summary}</p>
                <div className="sg-meta-row">
                  <span>
                    {copy.handoffs.ownerLabel}: {item.assigned_owner_name ?? "—"}
                  </span>
                  <span>
                    {copy.handoffs.dueLabel}: <bdi dir="ltr">{formatCairoDateTime(item.due_at, locale)}</bdi>
                  </span>
                </div>
              </button>
            ))}
          </div>

          {selectedDetail && (
            <article className="sg-panel" aria-labelledby="s01-detail-heading">
              <div className="sg-card-head">
                <h2 id="s01-detail-heading">
                  <bdi dir="ltr">{selectedDetail.public_reference}</bdi>
                </h2>
                <div className="sg-badges">
                  <StatusBadge status={selectedDetail.masked ? "masked" : "granted"} locale={locale} />
                  <StatusBadge status={selectedDetail.status} locale={locale} />
                  <StatusBadge status={selectedDetail.delivery_status} locale={locale} />
                </div>
              </div>

              {selectedDetail.masked ? (
                <div className="sg-banner" data-tone="warning" role="status">
                  <strong>
                    <EyeOff size={16} aria-hidden="true" /> {copy.supportDesk.maskedBanner}
                  </strong>
                  <span>
                    {copy.ar ? "المريض (مقنّع): " : "Patient (masked): "}
                    <strong>{selectedDetail.patient_display_name ?? "***"}</strong>
                  </span>
                </div>
              ) : (
                <div className="sg-banner" data-tone="selected" role="status">
                  <strong>
                    <ShieldCheck size={16} aria-hidden="true" /> {copy.supportDesk.grantActiveBanner}
                  </strong>
                  <div className="sg-meta-row">
                    <span>
                      {copy.ar ? "المريض: " : "Patient: "}
                      <strong>{selectedDetail.patient_display_name ?? "—"}</strong>
                    </span>
                    {selectedDetail.appointment_reference && (
                      <span>
                        {copy.ar ? "مرجع الحجز: " : "Appointment ref: "}
                        <bdi dir="ltr">{selectedDetail.appointment_reference}</bdi>
                      </span>
                    )}
                    {selectedDetail.active_grant && (
                      <span>
                        {copy.ar ? "تنتهي الصلاحية: " : "Grant expires: "}
                        <bdi dir="ltr">{formatCairoDateTime(selectedDetail.active_grant.expires_at, locale)}</bdi>
                      </span>
                    )}
                  </div>
                  <div className="sg-actions">
                    {selectedDetail.active_grant && (
                      <Button
                        variant="secondary"
                        disabled={busy}
                        onClick={() => void handleRevoke(selectedDetail.active_grant!.id)}
                      >
                        <Lock size={16} aria-hidden="true" />
                        <span>{copy.supportDesk.revokeBtn}</span>
                      </Button>
                    )}
                    {selectedDetail.status !== "resolved" && selectedDetail.status !== "cancelled" && (
                      <Button disabled={busy} onClick={() => void handleCloseCase()}>
                        <XCircle size={16} aria-hidden="true" />
                        <span>{copy.supportDesk.closeCaseBtn}</span>
                      </Button>
                    )}
                  </div>
                </div>
              )}

              <p style={{ margin: 0 }}>{selectedDetail.summary}</p>

              {selectedDetail.replies.length > 0 && (
                <div>
                  <h3>{copy.handoffs.repliesHeading}</h3>
                  <ul className="sg-reply-list" style={{ marginBlockStart: "0.5rem" }}>
                    {selectedDetail.replies.map((r) => (
                      <li key={r.id} className="sg-reply" data-audience={r.audience}>
                        <div className="sg-card-head">
                          <span className="sg-badge" data-tone={r.audience === "internal" ? "warning" : "info"}>
                            {r.audience === "internal" && <Lock size={14} aria-hidden="true" />}
                            <span>
                              {r.audience === "internal"
                                ? copy.handoffs.internalBadge
                                : `${copy.handoffs.requesterBadge} #${r.visible_sequence ?? r.sequence}`}
                            </span>
                          </span>
                        </div>
                        <p style={{ margin: 0 }}>{r.body}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {selectedDetail.clinic_id &&
                selectedDetail.status !== "resolved" &&
                selectedDetail.status !== "cancelled" &&
                selectedDetail.masked && (
                  <form className="sg-form" onSubmit={(e) => void handleGrant(e)}>
                    <h3>{copy.supportDesk.grantFormTitle}</h3>
                    <div className="sg-form-row">
                      <label className="sg-label" style={{ flex: "1 1 12rem" }}>
                        <span>{copy.supportDesk.operatorLabel}</span>
                        <input
                          className="sg-input"
                          value={operatorId}
                          onChange={(e) => setOperatorId(e.target.value)}
                          required
                        />
                      </label>
                      <label className="sg-label" style={{ inlineSize: "10rem" }}>
                        <span>{copy.supportDesk.ttlLabel}</span>
                        <input
                          className="sg-input"
                          type="number"
                          min={1}
                          max={30}
                          value={ttlMinutes}
                          onChange={(e) => setTtlMinutes(e.target.value)}
                          required
                        />
                      </label>
                    </div>
                    <label className="sg-label">
                      <span>{copy.supportDesk.reasonLabel}</span>
                      <input
                        className="sg-input"
                        value={grantReason}
                        onChange={(e) => setGrantReason(e.target.value)}
                        minLength={3}
                        required
                      />
                    </label>
                    <div>
                      <Button type="submit" disabled={busy || grantReason.trim().length < 3}>
                        <KeyRound size={16} aria-hidden="true" />
                        <span>{copy.supportDesk.grantBtn}</span>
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
