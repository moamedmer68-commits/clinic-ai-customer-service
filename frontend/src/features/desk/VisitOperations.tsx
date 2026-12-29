import { AlertTriangle, Banknote, CheckCircle2, RefreshCw, Stethoscope, UserCheck, XCircle } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, newIdempotencyKey, ShiftApiError, type ShiftAppointment } from "./api";
import { formatCairoDateTime, formatEgp, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface VisitOperationsProps {
  clinicId: string;
  branchId: string;
  appointmentId: string;
  csrf: string;
  locale: Locale;
  onNavigate: (path: string) => void;
}

export function VisitOperations({ clinicId, branchId, appointmentId, csrf, locale, onNavigate }: VisitOperationsProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [visit, setVisit] = useState<ShiftAppointment | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [stale, setStale] = useState(false);
  const [notice, setNotice] = useState("");
  const [cancelReason, setCancelReason] = useState("");
  const [busy, setBusy] = useState(false);
  const staleRef = useRef<HTMLButtonElement>(null);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      setStale(false);
      try {
        const res = await api.listAppointments(locale, { appointment_id: appointmentId }, signal);
        setVisit(res.items[0] ?? null);
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, appointmentId, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function runTransition(target: "checked_in" | "in_service" | "completed" | "no_show" | "cancelled") {
    if (!visit || busy) return;
    setBusy(true);
    setError("");
    setStale(false);
    setNotice("");
    try {
      const res = await api.transitionAppointment(
        locale,
        visit.id,
        target === "cancelled"
          ? { target_status: target, reason_code: cancelReason.trim() || "desk_exceptional_cancel" }
          : { target_status: target },
        visit.version,
        csrf,
        newIdempotencyKey(`trans_${target}`),
      );
      setVisit(res.appointment);
      setNotice(`${res.appointment.patient_name} — ${copy.statuses[res.appointment.status] ?? res.appointment.status}`);
    } catch (caught) {
      if (caught instanceof ShiftApiError && caught.status === 412) {
        setStale(true);
        setError(caught.message);
        queueMicrotask(() => staleRef.current?.focus());
      } else {
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="cs-main" aria-labelledby="r03-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="r03-heading">{copy.visit.title}</h1>
          <p className="cs-subtitle">{copy.visit.subtitle}</p>
        </div>
        <Button variant="secondary" onClick={() => onNavigate("/work/today")}>
          {copy.backToDesk}
        </Button>
      </header>

      <Feedback phase="notice" title={copy.visit.separationNotice} announce={false} />
      {notice && <Feedback phase="success" title={notice} />}
      {stale && (
        <Feedback
          phase="stale"
          title={copy.visit.staleTitle}
          description={error}
          action={
            <Button ref={staleRef} variant="primary" onClick={() => void load()}>
              <RefreshCw size={16} aria-hidden="true" />
              <span>{copy.visit.staleReload}</span>
            </Button>
          }
        />
      )}
      {error && !stale && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : !visit ? (
        <Feedback phase="denied" title={copy.today.emptyTitle} />
      ) : (
        <div className="cs-split">
          <div className="cs-panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
              <h2>{visit.patient_name}</h2>
              <StatusBadge status={visit.status} locale={locale} />
            </div>

            <dl className="cs-dl">
              <div>
                <dt>{copy.today.colTime}</dt>
                <dd>{formatCairoDateTime(visit.starts_at, locale)}</dd>
              </div>
              <div>
                <dt>{copy.receipt.reference}</dt>
                <dd className="cs-mono"><bdi dir="ltr">{visit.public_reference}</bdi></dd>
              </div>
              <div>
                <dt>{copy.today.colDoctor}</dt>
                <dd>{copy.ar ? visit.doctor_labels.ar : visit.doctor_labels.en}</dd>
              </div>
              <div>
                <dt>{copy.today.colQueue}</dt>
                <dd className="cs-mono"><bdi dir="ltr">{visit.queue_entry?.display_token ?? "—"}</bdi></dd>
              </div>
              <div>
                <dt>{copy.cash.amountDue}</dt>
                <dd>{visit.amount_minor != null ? formatEgp(visit.amount_minor, locale, visit.currency) : "—"}</dd>
              </div>
              <div>
                <dt>ETag</dt>
                <dd className="cs-mono">v{visit.version}</dd>
              </div>
            </dl>

            {/* STRICTLY render ONLY role-permitted transitions */}
            <div className="cs-actions" style={{ borderBlockStart: "1px solid var(--cd-rule)", paddingBlockStart: "0.75rem" }}>
              {visit.permitted_transitions.includes("checked_in") && (
                <Button variant="primary" busy={busy} onClick={() => void runTransition("checked_in")}>
                  <UserCheck size={16} aria-hidden="true" />
                  <span>{copy.visit.checkIn}</span>
                </Button>
              )}
              {visit.permitted_transitions.includes("in_service") && (
                <Button variant="primary" busy={busy} onClick={() => void runTransition("in_service")}>
                  <Stethoscope size={16} aria-hidden="true" />
                  <span>{copy.visit.startVisit}</span>
                </Button>
              )}
              {visit.permitted_transitions.includes("completed") && (
                <Button variant="primary" busy={busy} onClick={() => void runTransition("completed")}>
                  <CheckCircle2 size={16} aria-hidden="true" />
                  <span>{copy.visit.completeVisit}</span>
                </Button>
              )}
              {visit.permitted_transitions.includes("no_show") && (
                <Button variant="danger" busy={busy} onClick={() => void runTransition("no_show")}>
                  <AlertTriangle size={16} aria-hidden="true" />
                  <span>{copy.visit.markNoShow}</span>
                </Button>
              )}
              <Button variant="secondary" onClick={() => onNavigate(`/work/payments?appointment=${encodeURIComponent(visit.id)}`)}>
                <Banknote size={16} aria-hidden="true" />
                <span>{copy.visit.collectAction}</span>
              </Button>
            </div>

            {visit.permitted_transitions.includes("cancelled") && (
              <div style={{ display: "grid", gap: "0.6rem", borderBlockStart: "1px solid var(--cd-rule)", paddingBlockStart: "0.75rem" }}>
                <Field label={copy.visit.cancelLabel}>
                  <input
                    type="text"
                    value={cancelReason}
                    placeholder={copy.visit.cancelPlaceholder}
                    onChange={(e) => setCancelReason(e.target.value)}
                  />
                </Field>
                <div className="cs-actions">
                  <Button
                    variant="danger"
                    busy={busy}
                    disabled={cancelReason.trim().length < 2}
                    onClick={() => void runTransition("cancelled")}
                  >
                    <XCircle size={16} aria-hidden="true" />
                    <span>{copy.visit.cancelAction}</span>
                  </Button>
                </div>
              </div>
            )}
          </div>

          <aside className="cs-panel">
            <h2>{copy.visit.timeline}</h2>
            <ol className="cs-timeline">
              {visit.history.map((h) => (
                <li key={h.sequence}>
                  <div>
                    <strong>
                      {h.from_status ? `${copy.statuses[h.from_status] ?? h.from_status} → ` : ""}
                      {copy.statuses[h.to_status] ?? h.to_status}
                    </strong>
                    <div className="cs-mono" style={{ fontSize: "0.8rem", color: "var(--cd-muted)" }}>
                      {h.reason_code}
                    </div>
                  </div>
                  <span style={{ fontSize: "0.8125rem", color: "var(--cd-muted)" }}>
                    {formatCairoDateTime(h.at, locale)}
                  </span>
                </li>
              ))}
            </ol>
          </aside>
        </div>
      )}
    </section>
  );
}
