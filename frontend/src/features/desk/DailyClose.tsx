import { AlertTriangle, CheckCircle2, Lock, Receipt, RefreshCw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, newIdempotencyKey, ShiftApiError, type CloseSnapshot } from "./api";
import { formatEgp, formatSignedEgp, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface DailyCloseProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  canCloseRole: boolean;
}

export function DailyClose({ clinicId, branchId, csrf, locale, canCloseRole }: DailyCloseProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [snap, setSnap] = useState<CloseSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [countedEgp, setCountedEgp] = useState("");
  const [varianceReason, setVarianceReason] = useState("");
  const [approvalReason, setApprovalReason] = useState("");
  const [expCategory, setExpCategory] = useState("");
  const [expReason, setExpReason] = useState("");
  const [expAmountEgp, setExpAmountEgp] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const data = await api.getClose(locale, { currency: "EGP" }, signal);
        setSnap(data);
        setCountedEgp((data.expected_minor / 100).toFixed(2));
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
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

  const parsedActualMinor = Number.isFinite(Number.parseFloat(countedEgp))
    ? Math.round(Number.parseFloat(countedEgp) * 100)
    : 0;
  const liveVariance = snap ? parsedActualMinor - snap.expected_minor : 0;

  async function handleSubmitClose(event: FormEvent) {
    event.preventDefault();
    if (!snap || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.submitClose(
        locale,
        {
          local_day: snap.local_day,
          currency: snap.currency,
          actual_minor: parsedActualMinor,
          reason: varianceReason.trim() || undefined,
        },
        csrf,
        newIdempotencyKey("close"),
      );
      setNotice(copy.statuses[res.reconciliation.status] ?? res.reconciliation.status);
      await load();
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove(event: FormEvent) {
    event.preventDefault();
    if (!snap?.reconciliation || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.approveClose(
        locale,
        snap.reconciliation.id,
        { approval_reason: approvalReason.trim() },
        snap.reconciliation.version,
        csrf,
        newIdempotencyKey("approve_close"),
      );
      setNotice(copy.statuses[res.reconciliation.status] ?? res.reconciliation.status);
      setApprovalReason("");
      await load();
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleExpense(event: FormEvent) {
    event.preventDefault();
    if (!snap || busy) return;
    const minor = Math.round(Number.parseFloat(expAmountEgp) * 100);
    if (!Number.isFinite(minor) || minor <= 0) return;
    setBusy(true);
    setError("");
    try {
      await api.recordExpense(
        locale,
        {
          local_day: snap.local_day,
          currency: snap.currency,
          amount_minor: minor,
          category: expCategory.trim(),
          reason: expReason.trim(),
        },
        csrf,
        newIdempotencyKey("expense"),
      );
      setExpReason("");
      setExpAmountEgp("");
      await load();
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  const rec = snap?.reconciliation ?? null;

  return (
    <section className="cs-main" aria-labelledby="f03-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="f03-heading">{copy.close.title}</h1>
          <p className="cs-subtitle">{copy.close.subtitle}</p>
        </div>
        <div className="cs-actions">
          {snap && <StatusBadge status={snap.snapshot_kind} locale={locale} />}
          <Button variant="secondary" onClick={() => void load()}>
            <RefreshCw size={18} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </header>

      {notice && <Feedback phase="success" title={notice} />}
      {error && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : !snap ? null : (
        <>
          <div className="cs-kpi-strip">
            <div className="cs-kpi">
              <span className="cs-kpi-label">{copy.close.captured}</span>
              <span className="cs-kpi-value">{formatEgp(snap.captured_cash_minor, locale, snap.currency)}</span>
            </div>
            <div className="cs-kpi">
              <span className="cs-kpi-label">{copy.close.refunds}</span>
              <span className="cs-kpi-value">{formatEgp(snap.cash_refunds_minor, locale, snap.currency)}</span>
            </div>
            <div className="cs-kpi">
              <span className="cs-kpi-label">{copy.close.expenses}</span>
              <span className="cs-kpi-value">{formatEgp(snap.cash_expenses_minor, locale, snap.currency)}</span>
            </div>
            <div className="cs-kpi" data-tone="success">
              <span className="cs-kpi-label">{copy.close.expected}</span>
              <span className="cs-kpi-value">{formatEgp(snap.expected_minor, locale, snap.currency)}</span>
            </div>
          </div>

          {rec?.locked ? (
            <article className="cs-panel" style={{ borderColor: "var(--cd-success)" }}>
              <Feedback phase="success" title={copy.close.lockedBanner} announce={false} />
              <dl className="cs-dl">
                <div>
                  <dt>{copy.close.expected}</dt>
                  <dd>{formatEgp(rec.expected_minor, locale, rec.currency)}</dd>
                </div>
                <div>
                  <dt>{copy.close.countedLabel}</dt>
                  <dd>{formatEgp(rec.actual_minor, locale, rec.currency)}</dd>
                </div>
                <div>
                  <dt>{copy.close.varianceLabel}</dt>
                  <dd>{formatSignedEgp(rec.variance_minor, locale, rec.currency)}</dd>
                </div>
                <div>
                  <dt>{copy.receipt.collector}</dt>
                  <dd>{rec.closed_by_name ?? rec.closed_by}</dd>
                </div>
                {rec.approved_by_name && (
                  <div>
                    <dt>{copy.close.approvalHeading}</dt>
                    <dd>{rec.approved_by_name}</dd>
                  </div>
                )}
              </dl>
            </article>
          ) : rec?.status === "pending_approval" ? (
            <article className="cs-panel">
              <div className="cs-variance-box" data-balanced="false">
                <strong style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                  <AlertTriangle size={18} aria-hidden="true" />
                  <span>{copy.close.mismatchText(formatSignedEgp(rec.variance_minor, locale, rec.currency), rec.variance_minor)}</span>
                </strong>
                {rec.reason && <p style={{ margin: 0 }}>{rec.reason}</p>}
              </div>

              {!rec.can_approve ? (
                <Feedback phase="denied" title={copy.close.selfApprovalBlocked} announce={false} />
              ) : (
                <form onSubmit={handleApprove} style={{ display: "grid", gap: "0.85rem" }}>
                  <h2>
                    <ShieldCheck size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
                    {copy.close.approvalHeading}
                  </h2>
                  <Field label={copy.close.approvalReason}>
                    <textarea
                      className="cs-textarea"
                      required
                      minLength={3}
                      value={approvalReason}
                      onChange={(e) => setApprovalReason(e.target.value)}
                    />
                  </Field>
                  <div className="cs-actions">
                    <Button type="submit" variant="primary" busy={busy}>
                      <Lock size={16} aria-hidden="true" />
                      <span>{copy.close.approveAction}</span>
                    </Button>
                  </div>
                </form>
              )}
            </article>
          ) : !canCloseRole && !snap.can_close ? (
            <Feedback phase="denied" title={copy.close.receptionBlocked} announce={false} />
          ) : (
            <div className="cs-split">
              <form className="cs-panel" onSubmit={handleSubmitClose}>
                <h2>{copy.close.submitClose}</h2>
                <Field label={copy.close.countedLabel}>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    dir="ltr"
                    value={countedEgp}
                    onChange={(e) => setCountedEgp(e.target.value)}
                  />
                </Field>

                <div className="cs-variance-box" data-balanced={liveVariance === 0 ? "true" : "false"}>
                  <strong style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                    {liveVariance === 0 ? (
                      <CheckCircle2 size={18} aria-hidden="true" />
                    ) : (
                      <AlertTriangle size={18} aria-hidden="true" />
                    )}
                    <span>
                      {liveVariance === 0
                        ? copy.close.balancedText
                        : copy.close.mismatchText(formatSignedEgp(liveVariance, locale, snap.currency), liveVariance)}
                    </span>
                  </strong>
                </div>

                {liveVariance !== 0 && (
                  <Field label={copy.close.reasonLabel}>
                    <textarea
                      className="cs-textarea"
                      required
                      minLength={3}
                      value={varianceReason}
                      onChange={(e) => setVarianceReason(e.target.value)}
                    />
                  </Field>
                )}

                <div className="cs-actions">
                  <Button
                    type="submit"
                    variant="primary"
                    busy={busy}
                    disabled={liveVariance !== 0 && varianceReason.trim().length < 3}
                  >
                    <Lock size={16} aria-hidden="true" />
                    <span>{copy.close.submitClose}</span>
                  </Button>
                </div>
              </form>

              <form className="cs-panel" onSubmit={handleExpense}>
                <h2>
                  <Receipt size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
                  {copy.close.expenseHeading}
                </h2>
                <Field label={copy.close.expenseCategory}>
                  <input
                    type="text"
                    required
                    placeholder={copy.ar ? "مثال: مستلزمات مكتبية" : "e.g. Supplies"}
                    value={expCategory}
                    onChange={(e) => setExpCategory(e.target.value)}
                  />
                </Field>
                <Field label={copy.close.expenseAmount}>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    dir="ltr"
                    value={expAmountEgp}
                    onChange={(e) => setExpAmountEgp(e.target.value)}
                  />
                </Field>
                <Field label={copy.close.expenseReason}>
                  <input type="text" required minLength={3} value={expReason} onChange={(e) => setExpReason(e.target.value)} />
                </Field>
                <div className="cs-actions">
                  <Button type="submit" variant="secondary" busy={busy}>
                    {copy.close.expenseAction}
                  </Button>
                </div>
              </form>
            </div>
          )}
        </>
      )}
    </section>
  );
}
