import { Banknote, CalendarPlus, RefreshCw, Search, UserCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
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

interface TodayProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  onAgendaLoaded: (agenda: ShiftAgendaResponse) => void;
  onNavigate: (path: string) => void;
}

export function Today({ clinicId, branchId, csrf, locale, onAgendaLoaded, onNavigate }: TodayProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [query, setQuery] = useState("");
  const [agenda, setAgenda] = useState<ShiftAgendaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selectedId, setSelectedId] = useState<string>("");
  const [busyId, setBusyId] = useState<string>("");
  const inFlightRef = useRef<Set<string>>(new Set());
  const rowRefs = useRef<Record<string, HTMLTableRowElement | null>>({});

  const load = useCallback(
    async (searchText: string, signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const data = await api.listAppointments(locale, { q: searchText || undefined }, signal);
        setAgenda(data);
        onAgendaLoaded(data);
        if (data.items.length > 0) {
          setSelectedId((prev) => (data.items.some((i) => i.id === prev) ? prev : data.items[0].id));
        } else {
          setSelectedId("");
        }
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
    void load("", controller.signal);
    return () => controller.abort();
  }, [load]);

  const handleCheckIn = useCallback(
    async (visit: ShiftAppointment) => {
      if (inFlightRef.current.has(visit.id)) return;
      if (!visit.permitted_transitions.includes("checked_in")) return;
      inFlightRef.current.add(visit.id);
      setBusyId(visit.id);
      setError("");
      try {
        const res = await api.transitionAppointment(
          locale,
          visit.id,
          { target_status: "checked_in" },
          visit.version,
          csrf,
          newIdempotencyKey(`checkin_${visit.id.slice(0, 8)}`),
        );
        const updated = res.appointment;
        const token = updated.queue_entry?.display_token ?? "#1";
        setNotice(copy.today.checkedInNotice(updated.patient_name, token));
        setAgenda((prev) =>
          prev ? { ...prev, items: prev.items.map((item) => (item.id === updated.id ? updated : item)) } : prev,
        );
        queueMicrotask(() => rowRefs.current[updated.id]?.focus());
      } catch (caught) {
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      } finally {
        inFlightRef.current.delete(visit.id);
        setBusyId("");
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, csrf, locale],
  );

  const items = agenda?.items ?? [];
  const confirmedCount = items.filter((i) => i.status === "confirmed").length;
  const waitingCount = items.filter((i) => i.status === "checked_in").length;
  const inServiceCount = items.filter((i) => i.status === "in_service").length;
  const completedCount = items.filter((i) => i.status === "completed").length;

  function onRowKeyDown(event: KeyboardEvent<HTMLTableRowElement>, index: number, visit: ShiftAppointment) {
    if (event.key === "ArrowDown" && index + 1 < items.length) {
      event.preventDefault();
      const next = items[index + 1];
      setSelectedId(next.id);
      rowRefs.current[next.id]?.focus();
    } else if (event.key === "ArrowUp" && index > 0) {
      event.preventDefault();
      const prev = items[index - 1];
      setSelectedId(prev.id);
      rowRefs.current[prev.id]?.focus();
    } else if (event.key === "Enter" && event.target === event.currentTarget) {
      event.preventDefault();
      if (visit.permitted_transitions.includes("checked_in")) {
        void handleCheckIn(visit);
      } else {
        onNavigate(`/work/visits/${encodeURIComponent(visit.id)}`);
      }
    }
  }

  return (
    <section className="cs-main" aria-labelledby="r01-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="r01-heading">{copy.today.title}</h1>
          <p className="cs-subtitle">{copy.today.subtitle}</p>
        </div>
        <div className="cs-actions cs-no-print">
          <Button variant="primary" onClick={() => onNavigate("/work/book")}>
            <CalendarPlus size={18} aria-hidden="true" />
            <span>{copy.today.newArrival}</span>
          </Button>
          <Button variant="secondary" onClick={() => void load(query)}>
            <RefreshCw size={18} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </header>

      <div className="cs-kpi-strip" aria-label={copy.today.title}>
        <div className="cs-kpi">
          <span className="cs-kpi-label">{copy.today.kpiConfirmed}</span>
          <span className="cs-kpi-value">{confirmedCount}</span>
        </div>
        <div className="cs-kpi" data-tone="accent">
          <span className="cs-kpi-label">{copy.today.kpiCheckedIn}</span>
          <span className="cs-kpi-value">{waitingCount}</span>
        </div>
        <div className="cs-kpi">
          <span className="cs-kpi-label">{copy.today.kpiInService}</span>
          <span className="cs-kpi-value">{inServiceCount}</span>
        </div>
        <div className="cs-kpi" data-tone="success">
          <span className="cs-kpi-label">{copy.today.kpiCompleted}</span>
          <span className="cs-kpi-value">{completedCount}</span>
        </div>
      </div>

      <form
        className="cs-panel cs-toolbar"
        onSubmit={(event) => {
          event.preventDefault();
          void load(query);
        }}
      >
        <Field label={copy.today.searchLabel}>
          <input
            type="search"
            value={query}
            placeholder={copy.today.searchPlaceholder}
            onChange={(e) => setQuery(e.target.value)}
          />
        </Field>
        <div className="cs-actions">
          <Button type="submit" variant="secondary">
            <Search size={18} aria-hidden="true" />
            <span>{copy.patients.searchButton}</span>
          </Button>
        </div>
      </form>

      <p className="cs-kbd-hint">
        <span className="cs-kbd">↑</span>
        <span className="cs-kbd">↓</span>
        <span className="cs-kbd">Enter</span>
        <span>{copy.today.kbdHint}</span>
      </p>

      {notice && <Feedback phase="success" title={notice} />}
      {error && (
        <Feedback
          phase="error"
          title={error}
          action={
            <Button variant="secondary" onClick={() => void load(query)}>
              {copy.refresh}
            </Button>
          }
        />
      )}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : items.length === 0 ? (
        <Feedback
          phase="empty"
          title={copy.today.emptyTitle}
          description={copy.today.emptyDesc}
          action={
            <Button variant="primary" onClick={() => onNavigate("/work/book")}>
              {copy.today.newArrival}
            </Button>
          }
        />
      ) : (
        <div className="cs-table-wrap" tabIndex={0} role="region" aria-labelledby="r01-heading">
          <table className="cs-table">
            <thead>
              <tr>
                <th scope="col">{copy.today.colTime}</th>
                <th scope="col">{copy.today.colPatient}</th>
                <th scope="col">{copy.today.colDoctor}</th>
                <th scope="col">{copy.today.colSource}</th>
                <th scope="col">{copy.today.colStatus}</th>
                <th scope="col">{copy.today.colQueue}</th>
                <th scope="col">{copy.today.colActions}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((visit, index) => {
                const isSelected = visit.id === selectedId;
                const canCheckIn = visit.permitted_transitions.includes("checked_in");
                const isBusy = busyId === visit.id;
                return (
                  <tr
                    key={visit.id}
                    ref={(el) => {
                      rowRefs.current[visit.id] = el;
                    }}
                    tabIndex={0}
                    data-selected={isSelected ? "true" : undefined}
                    aria-selected={isSelected}
                    onClick={() => setSelectedId(visit.id)}
                    onFocus={() => setSelectedId(visit.id)}
                    onKeyDown={(e) => onRowKeyDown(e, index, visit)}
                  >
                    <th scope="row">
                      <bdi dir="ltr">{formatCairoTime(visit.starts_at, locale)}</bdi>
                    </th>
                    <td data-label={copy.today.colPatient}>
                      <div>
                        <strong>{visit.patient_name}</strong>
                        <div className="cs-mono" style={{ fontSize: "0.8rem", color: "var(--cd-muted)" }}>
                          <bdi dir="ltr">{visit.public_reference}</bdi>
                          {visit.patient_phone && (
                            <>
                              {" · "}
                              <bdi dir="ltr">{visit.patient_phone}</bdi>
                            </>
                          )}
                        </div>
                      </div>
                    </td>
                    <td data-label={copy.today.colDoctor}>
                      {copy.ar ? visit.doctor_labels.ar : visit.doctor_labels.en}
                    </td>
                    <td data-label={copy.today.colSource}>{copy.sources[visit.source] ?? visit.source}</td>
                    <td data-label={copy.today.colStatus}>
                      <StatusBadge status={visit.status} locale={locale} />
                    </td>
                    <td data-label={copy.today.colQueue}>
                      {visit.queue_entry ? (
                        <span className="cs-ticket-circle" aria-label={visit.queue_entry.display_token}>
                          <bdi dir="ltr">{visit.queue_entry.display_token}</bdi>
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td data-label={copy.today.colActions}>
                      <div className="cs-actions">
                        {canCheckIn && (
                          <Button
                            variant="primary"
                            busy={isBusy}
                            busyLabel={copy.today.checkingIn}
                            onClick={(e) => {
                              e.stopPropagation();
                              void handleCheckIn(visit);
                            }}
                          >
                            <UserCheck size={16} aria-hidden="true" />
                            <span>{copy.today.checkIn}</span>
                          </Button>
                        )}
                        <Button
                          variant="secondary"
                          onClick={(e) => {
                            e.stopPropagation();
                            onNavigate(`/work/visits/${encodeURIComponent(visit.id)}`);
                          }}
                        >
                          {copy.today.openVisit}
                        </Button>
                        <Button
                          variant="quiet"
                          onClick={(e) => {
                            e.stopPropagation();
                            onNavigate(`/work/payments?appointment=${encodeURIComponent(visit.id)}`);
                          }}
                        >
                          <Banknote size={16} aria-hidden="true" />
                          <span>{copy.today.collect}</span>
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
