import { CheckCircle2, Clock3, Lock, RefreshCw, Stethoscope } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import {
  makeShiftApi,
  newIdempotencyKey,
  ShiftApiError,
  type ShiftAgendaResponse,
  type ShiftAppointment,
} from "./api";
import { formatCairoTime, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface DoctorAgendaProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  onAgendaLoaded: (agenda: ShiftAgendaResponse) => void;
  onNavigate: (path: string) => void;
}

export function DoctorAgenda({ clinicId, branchId, csrf, locale, onAgendaLoaded, onNavigate }: DoctorAgendaProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [agenda, setAgenda] = useState<ShiftAgendaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const data = await api.listAppointments(locale, {}, signal);
        setAgenda(data);
        onAgendaLoaded(data);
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

  async function advance(visit: ShiftAppointment, target: "in_service" | "completed") {
    setBusyId(visit.id);
    setError("");
    setNotice("");
    try {
      const res = await api.transitionAppointment(
        locale,
        visit.id,
        { target_status: target },
        visit.version,
        csrf,
        newIdempotencyKey(`doc_${target}`),
      );
      const updated = res.appointment;
      setAgenda((prev) =>
        prev ? { ...prev, items: prev.items.map((it) => (it.id === updated.id ? updated : it)) } : prev,
      );
      setNotice(`${updated.patient_name} — ${copy.statuses[updated.status] ?? updated.status}`);
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusyId("");
    }
  }

  const items = agenda?.items ?? [];
  const nextPatient =
    items.find((v) => v.status === "in_service") ||
    items.find((v) => v.status === "checked_in") ||
    items.find((v) => v.status === "confirmed") ||
    null;

  return (
    <section className="cs-main" aria-labelledby="d01-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="d01-heading">{copy.doctor.title}</h1>
          <p className="cs-subtitle">{copy.doctor.subtitle}</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw size={18} aria-hidden="true" />
          <span>{copy.refresh}</span>
        </Button>
      </header>

      {notice && <Feedback phase="success" title={notice} />}
      {error && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : (
        <div className="cs-split">
          <div style={{ display: "grid", gap: "1rem" }}>
            {nextPatient && (
              <article className="cs-panel" style={{ borderColor: "var(--cd-action)", background: "var(--cd-selected)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                  <h2>{copy.doctor.nextPatient}</h2>
                  <StatusBadge status={nextPatient.status} locale={locale} />
                </div>
                <p style={{ margin: 0, fontSize: "1.1rem", fontWeight: 700 }}>
                  {nextPatient.patient_name}{" "}
                  {nextPatient.queue_entry && (
                    <span className="cs-mono" style={{ marginInlineStart: "0.4rem" }}>
                      <bdi dir="ltr">{nextPatient.queue_entry.display_token}</bdi>
                    </span>
                  )}
                </p>
                <p style={{ margin: 0, color: "var(--cd-muted)" }}>
                  <bdi dir="ltr">{formatCairoTime(nextPatient.starts_at, locale)}</bdi>
                  {" · "}
                  <bdi dir="ltr" className="cs-mono">{nextPatient.public_reference}</bdi>
                </p>
                <div className="cs-actions">
                  {nextPatient.permitted_transitions.includes("in_service") && (
                    <Button variant="primary" busy={busyId === nextPatient.id} onClick={() => void advance(nextPatient, "in_service")}>
                      <Stethoscope size={16} aria-hidden="true" />
                      <span>{copy.doctor.startVisit}</span>
                    </Button>
                  )}
                  {nextPatient.permitted_transitions.includes("completed") && (
                    <Button variant="primary" busy={busyId === nextPatient.id} onClick={() => void advance(nextPatient, "completed")}>
                      <CheckCircle2 size={16} aria-hidden="true" />
                      <span>{copy.doctor.completeVisit}</span>
                    </Button>
                  )}
                  <Button variant="secondary" onClick={() => onNavigate(`/work/visits/${encodeURIComponent(nextPatient.id)}`)}>
                    {copy.today.openVisit}
                  </Button>
                </div>
              </article>
            )}

            <div className="cs-panel">
              <h2>{copy.doctor.assignedList}</h2>
              {items.length === 0 ? (
                <Feedback phase="empty" title={copy.today.emptyTitle} announce={false} />
              ) : (
                <div className="cs-table-wrap" tabIndex={0} role="region" aria-label={copy.doctor.assignedList}>
                  <table className="cs-table">
                    <thead>
                      <tr>
                        <th scope="col">{copy.today.colTime}</th>
                        <th scope="col">{copy.today.colPatient}</th>
                        <th scope="col">{copy.today.colStatus}</th>
                        <th scope="col">{copy.today.colActions}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((visit) => (
                        <tr key={visit.id}>
                          <th scope="row">
                            <bdi dir="ltr">{formatCairoTime(visit.starts_at, locale)}</bdi>
                          </th>
                          <td data-label={copy.today.colPatient}>
                            <strong>{visit.patient_name}</strong>
                            {visit.queue_entry && (
                              <span style={{ marginInlineStart: "0.4rem" }} className="cs-mono">
                                <bdi dir="ltr">{visit.queue_entry.display_token}</bdi>
                              </span>
                            )}
                          </td>
                          <td data-label={copy.today.colStatus}>
                            <StatusBadge status={visit.status} locale={locale} />
                          </td>
                          <td data-label={copy.today.colActions}>
                            <div className="cs-actions">
                              {visit.permitted_transitions.includes("in_service") && (
                                <Button variant="primary" busy={busyId === visit.id} onClick={() => void advance(visit, "in_service")}>
                                  <Stethoscope size={15} aria-hidden="true" />
                                  <span>{copy.doctor.startVisit}</span>
                                </Button>
                              )}
                              {visit.permitted_transitions.includes("completed") && (
                                <Button variant="primary" busy={busyId === visit.id} onClick={() => void advance(visit, "completed")}>
                                  <CheckCircle2 size={15} aria-hidden="true" />
                                  <span>{copy.doctor.completeVisit}</span>
                                </Button>
                              )}
                              <Button variant="quiet" onClick={() => onNavigate(`/work/visits/${encodeURIComponent(visit.id)}`)}>
                                {copy.today.openVisit}
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <aside className="cs-panel" aria-labelledby="busy-heading">
            <h2 id="busy-heading">
              <Lock size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
              {copy.doctor.busyTitle}
            </h2>
            <p className="cs-subtitle" style={{ marginTop: 0 }}>{copy.doctor.busyDesc}</p>
            {(agenda?.busy_intervals ?? []).length === 0 ? (
              <p style={{ margin: 0, color: "var(--cd-muted)" }}>{copy.doctor.busyEmpty}</p>
            ) : (
              <div style={{ display: "grid", gap: "0.5rem" }}>
                {(agenda?.busy_intervals ?? []).map((b, i) => (
                  <div key={`${b.busy_from}-${i}`} className="cs-busy-block">
                    <span>
                      <Clock3 size={15} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.35rem" }} />
                      {copy.doctor.busyLabel}
                    </span>
                    <strong className="cs-mono">
                      <bdi dir="ltr">
                        {formatCairoTime(b.busy_from, locale)} – {formatCairoTime(b.busy_until, locale)}
                      </bdi>
                    </strong>
                  </div>
                ))}
              </div>
            )}
          </aside>
        </div>
      )}
    </section>
  );
}
