import { Banknote, CreditCard, FileText, Printer, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, newIdempotencyKey, ShiftApiError, type PaymentReceipt, type ShiftInvoice } from "./api";
import { formatEgp, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface CashCollectionProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  appointmentIdFilter?: string;
  onNavigate: (path: string) => void;
}

export function CashCollection({
  clinicId,
  branchId,
  csrf,
  locale,
  appointmentIdFilter,
  onNavigate,
}: CashCollectionProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [invoices, setInvoices] = useState<ShiftInvoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selectedInvoiceId, setSelectedInvoiceId] = useState("");
  const [amountEgp, setAmountEgp] = useState("");
  const [collectorRef, setCollectorRef] = useState("");
  const [lastReceipt, setLastReceipt] = useState<PaymentReceipt | null>(null);
  const [busy, setBusy] = useState(false);
  // Keep stable Idempotency-Key per invoice+reference so user retry returns exact same receipt!
  const submitKeyRef = useRef<{ sig: string; key: string } | null>(null);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listInvoices(locale, { appointment_id: appointmentIdFilter || undefined }, signal);
        setInvoices(res.items);
        if (res.items.length > 0) {
          const pick = res.items.find((i) => i.balance_due_minor > 0) ?? res.items[0];
          setSelectedInvoiceId(pick.id);
          setAmountEgp((pick.balance_due_minor / 100).toFixed(2));
          setCollectorRef(`DESK-${pick.number.slice(-6)}`);
        }
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, appointmentIdFilter, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function handleCollect(event: FormEvent) {
    event.preventDefault();
    if (!selectedInvoiceId || busy) return;
    const minor = Math.round(Number.parseFloat(amountEgp) * 100);
    if (!Number.isFinite(minor) || minor <= 0) return;

    const sig = `${selectedInvoiceId}:${minor}:${collectorRef.trim()}`;
    if (!submitKeyRef.current || submitKeyRef.current.sig !== sig) {
      submitKeyRef.current = { sig, key: newIdempotencyKey("cash") };
    }

    setBusy(true);
    setError("");
    try {
      const res = await api.collectCash(
        locale,
        {
          invoice_id: selectedInvoiceId,
          amount_minor: minor,
          currency: "EGP",
          collector_reference: collectorRef.trim(),
        },
        csrf,
        submitKeyRef.current.key,
      );
      setLastReceipt(res.receipt);
      setNotice(copy.cash.retrySafeNotice(res.receipt.receipt_no ?? res.receipt.id, res.replayed));
      void load();
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  async function handleIssueForAppointment() {
    if (!appointmentIdFilter || busy) return;
    setBusy(true);
    setError("");
    try {
      await api.createInvoice(
        locale,
        { appointment_id: appointmentIdFilter },
        csrf,
        newIdempotencyKey("inv"),
      );
      await load();
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  const activeInvoice = invoices.find((i) => i.id === selectedInvoiceId) ?? null;

  return (
    <section className="cs-main" aria-labelledby="f01-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="f01-heading">{copy.cash.title}</h1>
          <p className="cs-subtitle">{copy.cash.subtitle}</p>
        </div>
        <div className="cs-actions">
          <span className="cs-badge" data-tone="selected">
            <Banknote size={15} aria-hidden="true" />
            <span>{copy.cash.channelCash}</span>
          </span>
          <span className="cs-badge" data-tone="neutral">
            <CreditCard size={15} aria-hidden="true" />
            <span>{copy.cash.channelOnline}</span>
          </span>
          <Button variant="secondary" onClick={() => void load()}>
            <RefreshCw size={18} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </header>

      {notice && (
        <Feedback
          phase="success"
          title={notice}
          action={
            lastReceipt && (
              <Button variant="primary" onClick={() => onNavigate(`/work/receipts/${encodeURIComponent(lastReceipt.id)}`)}>
                <Printer size={16} aria-hidden="true" />
                <span>{copy.cash.openReceipt}</span>
              </Button>
            )
          }
        />
      )}
      {error && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : (
        <div className="cs-split">
          <div className="cs-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
              <h2>
                <FileText size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
                {copy.nav.payments}
              </h2>
              {appointmentIdFilter && invoices.length === 0 && (
                <Button variant="primary" busy={busy} onClick={() => void handleIssueForAppointment()}>
                  {copy.cash.issueInvoice}
                </Button>
              )}
            </div>

            {invoices.length === 0 ? (
              <Feedback phase="empty" title={copy.today.emptyTitle} announce={false} />
            ) : (
              <div className="cs-table-wrap" tabIndex={0} role="region" aria-labelledby="f01-heading">
                <table className="cs-table">
                  <thead>
                    <tr>
                      <th scope="col">{copy.receipt.reference}</th>
                      <th scope="col">{copy.today.colPatient}</th>
                      <th scope="col">{copy.cash.amountPaid}</th>
                      <th scope="col">{copy.cash.amountDue}</th>
                      <th scope="col">{copy.today.colStatus}</th>
                      <th scope="col">{copy.today.colActions}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {invoices.map((inv) => {
                      const capturedPay = inv.payments.find((p) => p.status === "captured");
                      return (
                        <tr
                          key={inv.id}
                          data-selected={inv.id === selectedInvoiceId ? "true" : undefined}
                          onClick={() => {
                            setSelectedInvoiceId(inv.id);
                            setAmountEgp((inv.balance_due_minor / 100).toFixed(2));
                            setCollectorRef(`DESK-${inv.number.slice(-6)}`);
                          }}
                        >
                          <th scope="row" className="cs-mono">
                            <bdi dir="ltr">{inv.number}</bdi>
                          </th>
                          <td data-label={copy.today.colPatient}>{inv.patient_name ?? "—"}</td>
                          <td data-label={copy.cash.amountPaid}>{formatEgp(inv.net_paid_minor, locale, inv.currency)}</td>
                          <td data-label={copy.cash.amountDue}>
                            <strong>{formatEgp(inv.balance_due_minor, locale, inv.currency)}</strong>
                          </td>
                          <td data-label={copy.today.colStatus}>
                            <StatusBadge status={inv.status} locale={locale} />
                          </td>
                          <td data-label={copy.today.colActions}>
                            {capturedPay && (
                              <Button
                                variant="quiet"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  onNavigate(`/work/receipts/${encodeURIComponent(capturedPay.id)}`);
                                }}
                              >
                                <Printer size={15} aria-hidden="true" />
                                <span>{copy.cash.openReceipt}</span>
                              </Button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <form className="cs-panel" onSubmit={handleCollect}>
            <h2>{copy.cash.collectButton}</h2>
            {activeInvoice && (
              <dl className="cs-dl">
                <div>
                  <dt>{copy.receipt.reference}</dt>
                  <dd className="cs-mono"><bdi dir="ltr">{activeInvoice.number}</bdi></dd>
                </div>
                <div>
                  <dt>{copy.cash.amountDue}</dt>
                  <dd>{formatEgp(activeInvoice.balance_due_minor, locale, activeInvoice.currency)}</dd>
                </div>
              </dl>
            )}
            <Field label={copy.cash.collectAmount}>
              <input
                type="number"
                step="0.01"
                min="0.01"
                required
                dir="ltr"
                value={amountEgp}
                onChange={(e) => setAmountEgp(e.target.value)}
              />
            </Field>
            <Field label={copy.cash.collectorRef}>
              <input
                type="text"
                required
                dir="ltr"
                value={collectorRef}
                onChange={(e) => setCollectorRef(e.target.value)}
              />
            </Field>
            <div className="cs-actions">
              <Button type="submit" variant="primary" busy={busy} disabled={!activeInvoice || activeInvoice.balance_due_minor <= 0}>
                <Banknote size={18} aria-hidden="true" />
                <span>{copy.cash.collectButton}</span>
              </Button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
