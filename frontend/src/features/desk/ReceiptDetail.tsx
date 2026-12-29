import { Printer, RotateCcw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, newIdempotencyKey, ShiftApiError, type PaymentReceipt } from "./api";
import { formatCairoDateTime, formatEgp, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface ReceiptDetailProps {
  clinicId: string;
  branchId: string;
  paymentId: string;
  csrf: string;
  locale: Locale;
  onNavigate: (path: string) => void;
}

export function ReceiptDetail({ clinicId, branchId, paymentId, csrf, locale, onNavigate }: ReceiptDetailProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [receipt, setReceipt] = useState<PaymentReceipt | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [refundEgp, setRefundEgp] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const data = await api.getReceipt(locale, paymentId, signal);
        setReceipt(data);
        setRefundEgp((data.refundable_minor / 100).toFixed(2));
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, paymentId, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function handleRefund(event: FormEvent) {
    event.preventDefault();
    if (!receipt || busy) return;
    const minor = Math.round(Number.parseFloat(refundEgp) * 100);
    if (!Number.isFinite(minor) || minor <= 0) return;
    if (minor > receipt.refundable_minor) {
      setError(copy.receipt.overRefundGuard);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.refundCash(
        locale,
        receipt.id,
        { amount_minor: minor, reason: refundReason.trim() },
        csrf,
        newIdempotencyKey("refund"),
      );
      setReceipt(res.receipt);
      setRefundReason("");
      setRefundEgp((res.receipt.refundable_minor / 100).toFixed(2));
      setNotice(`${copy.receipt.refunded}: ${formatEgp(minor, locale, res.receipt.currency)}`);
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="cs-main" aria-labelledby="f02-heading">
      <header className="cs-page-head cs-no-print">
        <div>
          <h1 id="f02-heading">{copy.receipt.title}</h1>
          <p className="cs-subtitle">{copy.receipt.reprintSafe}</p>
        </div>
        <div className="cs-actions">
          <Button variant="primary" onClick={() => window.print()}>
            <Printer size={18} aria-hidden="true" />
            <span>{copy.receipt.print}</span>
          </Button>
          <Button variant="secondary" onClick={() => onNavigate("/work/payments")}>
            {copy.nav.payments}
          </Button>
        </div>
      </header>

      {notice && <Feedback phase="success" title={notice} />}
      {error && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : !receipt ? (
        <Feedback phase="denied" title={copy.today.emptyTitle} />
      ) : (
        <div className="cs-split">
          <article className="cs-receipt-sheet" aria-label={copy.receipt.title}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.75rem", flexWrap: "wrap" }}>
              <div>
                <h2 style={{ margin: 0 }}>{copy.ar ? receipt.clinic_labels.ar : receipt.clinic_labels.en}</h2>
                <p style={{ margin: "0.2rem 0 0", color: "var(--cd-muted)" }}>
                  {copy.ar ? receipt.branch_labels.ar : receipt.branch_labels.en}
                </p>
              </div>
              <StatusBadge status={receipt.status} locale={locale} />
            </div>

            <dl className="cs-dl">
              <div>
                <dt>{copy.receipt.reference}</dt>
                <dd className="cs-mono"><bdi dir="ltr">{receipt.receipt_no ?? receipt.reference}</bdi></dd>
              </div>
              <div>
                <dt>{copy.today.colPatient}</dt>
                <dd>{receipt.patient_name ?? "—"}</dd>
              </div>
              <div>
                <dt>{copy.receipt.collector}</dt>
                <dd>{receipt.collector_name ?? "—"}</dd>
              </div>
              <div>
                <dt>{copy.receipt.method}</dt>
                <dd>
                  {receipt.settlement_channel === "branch_cash_drawer" ? copy.cash.channelCash : copy.cash.channelOnline}
                  {" · "}
                  <bdi dir="ltr" className="cs-mono">{receipt.reference}</bdi>
                </dd>
              </div>
              <div>
                <dt>{copy.receipt.totalPaid}</dt>
                <dd>{formatEgp(receipt.amount_minor, locale, receipt.currency)}</dd>
              </div>
              <div>
                <dt>{copy.receipt.refunded}</dt>
                <dd>{formatEgp(receipt.refunded_minor, locale, receipt.currency)}</dd>
              </div>
              <div>
                <dt>{copy.receipt.refundable}</dt>
                <dd>{formatEgp(receipt.refundable_minor, locale, receipt.currency)}</dd>
              </div>
              <div>
                <dt>{copy.today.colTime}</dt>
                <dd>{formatCairoDateTime(receipt.captured_at, locale)}</dd>
              </div>
            </dl>

            <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--cd-success)", display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <ShieldCheck size={16} aria-hidden="true" />
              <span>{copy.receipt.reprintSafe}</span>
            </p>
          </article>

          <form className="cs-panel cs-no-print" onSubmit={handleRefund}>
            <h2>
              <RotateCcw size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
              {copy.receipt.refundHeading}
            </h2>
            <Field label={copy.receipt.refundAmount}>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                dir="ltr"
                value={refundEgp}
                onChange={(e) => setRefundEgp(e.target.value)}
              />
            </Field>
            <Field label={copy.receipt.refundReason}>
              <textarea
                className="cs-textarea"
                required
                minLength={3}
                value={refundReason}
                onChange={(e) => setRefundReason(e.target.value)}
              />
            </Field>
            <div className="cs-actions">
              <Button type="submit" variant="danger" busy={busy} disabled={receipt.refundable_minor <= 0}>
                {copy.receipt.refundAction}
              </Button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
