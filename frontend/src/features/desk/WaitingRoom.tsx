import { BellRing, Clock3, Eye, EyeOff, RefreshCw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, newIdempotencyKey, ShiftApiError, type QueueEntry } from "./api";
import { shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface WaitingRoomProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
}

export function WaitingRoom({ clinicId, branchId, csrf, locale }: WaitingRoomProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [view, setView] = useState<"staff" | "public">("staff");
  const [items, setItems] = useState<QueueEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState("");

  const load = useCallback(
    async (mode: "staff" | "public", signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listQueue(locale, { view: mode }, signal);
        setItems(res.items);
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
    void load(view, controller.signal);
    return () => controller.abort();
  }, [load, view]);

  async function act(entry: QueueEntry, action: "call" | "delay" | "left") {
    setBusyId(entry.id);
    setError("");
    setNotice("");
    try {
      const res = await api.callQueue(
        locale,
        entry.id,
        action === "delay" ? { action: "delay", delay_minutes: entry.delay_minutes + 10 } : { action },
        entry.version,
        csrf,
        newIdempotencyKey(`queue_${action}`),
      );
      const updated = res.entry;
      setItems((prev) => prev.map((it) => (it.id === updated.id ? updated : it)));
      setNotice(`${updated.display_token} — ${copy.statuses[updated.status] ?? updated.status}`);
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      void load(view);
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="cs-main" aria-labelledby="r04-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="r04-heading">{copy.queue.title}</h1>
          <p className="cs-subtitle">{copy.queue.subtitle}</p>
        </div>
        <div className="cs-actions">
          <Button
            variant={view === "staff" ? "primary" : "secondary"}
            aria-pressed={view === "staff"}
            onClick={() => setView("staff")}
          >
            <Eye size={18} aria-hidden="true" />
            <span>{copy.queue.staffView}</span>
          </Button>
          <Button
            variant={view === "public" ? "primary" : "secondary"}
            aria-pressed={view === "public"}
            onClick={() => setView("public")}
          >
            <EyeOff size={18} aria-hidden="true" />
            <span>{copy.queue.publicView}</span>
          </Button>
          <Button variant="quiet" onClick={() => void load(view)}>
            <RefreshCw size={18} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </header>

      {view === "public" && <Feedback phase="notice" title={copy.queue.publicPrivacyNotice} announce={false} />}
      {notice && <Feedback phase="success" title={notice} />}
      {error && <Feedback phase="error" title={error} />}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : items.length === 0 ? (
        <Feedback phase="empty" title={copy.queue.emptyTitle} description={copy.queue.emptyDesc} />
      ) : (
        <div className="cs-queue-grid">
          {items.map((entry) => (
            <article key={entry.id} className="cs-queue-card" data-status={entry.status}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem" }}>
                <span className="cs-ticket-circle" data-large={view === "public" ? "true" : undefined}>
                  <bdi dir="ltr">{entry.display_token}</bdi>
                </span>
                <div style={{ display: "grid", gap: "0.25rem", justifyItems: "end" }}>
                  <StatusBadge status={entry.status} locale={locale} />
                  {entry.delay_minutes > 0 && (
                    <span className="cs-badge" data-tone="warning">
                      <Clock3 size={14} aria-hidden="true" />
                      <span>{copy.queue.delayBadge(entry.delay_minutes)}</span>
                    </span>
                  )}
                </div>
              </div>

              <div>
                <p style={{ margin: 0, fontWeight: 600 }}>
                  {copy.ar ? entry.doctor_labels.ar : entry.doctor_labels.en}
                </p>
                {view === "staff" && entry.patient_name && (
                  <p style={{ margin: "0.2rem 0 0", color: "var(--cd-muted)", fontSize: "0.9rem" }}>
                    {entry.patient_name}{" "}
                    {entry.public_reference && <bdi dir="ltr" className="cs-mono">({entry.public_reference})</bdi>}
                  </p>
                )}
              </div>

              {view === "staff" && (entry.status === "waiting" || entry.status === "called") && (
                <div className="cs-actions">
                  {entry.status === "waiting" && (
                    <Button
                      variant="primary"
                      busy={busyId === entry.id}
                      onClick={() => void act(entry, "call")}
                    >
                      <BellRing size={16} aria-hidden="true" />
                      <span>{copy.queue.callNext}</span>
                    </Button>
                  )}
                  <Button variant="secondary" busy={busyId === entry.id} onClick={() => void act(entry, "delay")}>
                    <Clock3 size={16} aria-hidden="true" />
                    <span>{copy.queue.markDelay}</span>
                  </Button>
                  <Button variant="quiet" busy={busyId === entry.id} onClick={() => void act(entry, "left")}>
                    <XCircle size={16} aria-hidden="true" />
                    <span>{copy.queue.markLeft}</span>
                  </Button>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
