import { AlertCircle, BellRing, CheckCircle2, Clock3, LogOut, MinusCircle, Stethoscope, TriangleAlert } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { queueApi, type Notice, type Scope, type TurnStatus } from "./api";
import { cairoTime, queueCopy, reasonText } from "./messages";
import { useSnapshot } from "./useSnapshot";

const turnBadge: Record<TurnStatus, { tone: "info" | "success" | "warning" | "neutral"; Icon: typeof Clock3 }> = {
  waiting: { tone: "info", Icon: Clock3 },
  called: { tone: "warning", Icon: BellRing },
  serving: { tone: "success", Icon: Stethoscope },
  done: { tone: "success", Icon: CheckCircle2 },
  left: { tone: "neutral", Icon: LogOut },
};

const noticeBadge: Record<Notice["status"], { tone: "info" | "success" | "warning" | "error" | "neutral"; Icon: typeof Clock3 }> = {
  queued: { tone: "info", Icon: Clock3 },
  delivered: { tone: "success", Icon: CheckCircle2 },
  failed: { tone: "warning", Icon: TriangleAlert },
  exhausted: { tone: "error", Icon: AlertCircle },
  skipped: { tone: "neutral", Icon: MinusCircle },
};

export function Staff({scope, locale}: {scope: Scope; locale: Locale}) {
  const copy = queueCopy(locale);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const queue = useSnapshot(useCallback((signal: AbortSignal) => queueApi.branch(scope, locale, signal), [scope, locale]), true);
  const deliveries = useSnapshot(useCallback((signal: AbortSignal) => queueApi.deliveries(scope, locale, signal), [scope, locale]), true);

  async function act(command: () => Promise<string>) {
    setBusy(true);
    setFailed(false);
    setMessage("");
    try {
      setMessage(await command());
    } catch (error) {
      setFailed(true);
      setMessage(error instanceof Error && error.message ? error.message : copy.unavailable);
    } finally {
      setBusy(false);
      deliveries.refresh();
    }
  }

  function match(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const slot = String(new FormData(event.currentTarget).get("slot"));
    void act(async () => copy[`match_${(await queueApi.match(scope, locale, slot)).outcome}`]);
  }

  const fmt = new Intl.NumberFormat(locale);
  return <>
    <div className="qu-intro">
      <h1>{copy.staff}</h1>
      <p className="qu-muted">{copy.opaqueQueueHint}</p>
    </div>
    {message && <Feedback phase={failed ? "error" : "success"} title={message} />}

    <div className="qu-grid">
      <section className="qu-card">
        <div className="qu-card-head">
          <h2>{copy.queueDesk}</h2>
          <Button variant="quiet" onClick={queue.refresh}>{copy.refresh}</Button>
        </div>
        {queue.state === "loading" && <Feedback phase="loading" title={copy.loading} announce={false} />}
        {queue.state === "stale" && <Feedback phase="stale" title={copy.stale} action={<Button onClick={queue.refresh}>{copy.refresh}</Button>} />}
        {queue.state === "denied" && <Feedback phase="denied" title={copy.unavailable} />}
        {queue.data?.items.length === 0 && <Feedback phase="empty" title={copy.noQueue} />}
        {queue.data && <p className="qu-muted">{copy.asOf} <bdi>{cairoTime(queue.data.as_of, locale)}</bdi> · {copy.localTime}</p>}
        <ul className="qu-list" role="list">
          {queue.data?.items.map((item) => {
            const { tone, Icon } = turnBadge[item.status];
            return <li className="qu-row" key={item.id}>
              <div className="qu-row-body">
                <div className="qu-row-meta">
                  <span className="qu-token"><bdi>#{fmt.format(item.number)}</bdi></span>
                  <span className="qu-badge" data-tone={tone}>
                    <Icon size={15} aria-hidden="true" /> {copy[item.status === "waiting" ? "waitingState" : item.status]}
                  </span>
                  {item.delay_minutes > 0 && <span className="qu-badge" data-tone="warning">
                    {copy.delayLabel}: <bdi>{fmt.format(item.delay_minutes)}</bdi> {copy.minutesUnit}
                  </span>}
                </div>
              </div>
              {deliveries.data && item.delay_minutes > 0 && ["waiting","called"].includes(item.status) &&
                <Button variant="secondary" busy={busy}
                  aria-label={`${copy.submitDelay} #${fmt.format(item.number)}`}
                  onClick={() => void act(async () => {
                    await queueApi.delay(scope, locale, item);
                    return copy.delayQueued;
                  })}>{copy.submitDelay}</Button>}
            </li>;
          })}
        </ul>
      </section>

      {deliveries.data && <form className="qu-card qu-form" onSubmit={match}>
        <h2>{copy.matching}</h2>
        <Field label={copy.slot}><input type="text" name="slot" dir="ltr" pattern="[0-9A-Fa-f\-]{36}" required /></Field>
        <div className="qu-actions">
          <Button type="submit" busy={busy}>{copy.match}</Button>
        </div>
      </form>}
    </div>

    {deliveries.data && <section className="qu-card">
      <div className="qu-card-head">
        <h2>{copy.notices}</h2>
        <Button variant="secondary" busy={busy} onClick={() => void act(async () => {
          await queueApi.reminders(scope, locale);
          return copy.prepared;
        })}>{copy.prepare}</Button>
      </div>
      {deliveries.data.items.length === 0 && <Feedback phase="empty" title={copy.emptyInbox} />}
      <ul className="qu-list" role="list">
        {deliveries.data.items.map((notice) => {
          const { tone, Icon } = noticeBadge[notice.status];
          const detail = reasonText(notice.reason, copy);
          return <li className="qu-row" key={notice.id}>
            <div className="qu-row-body">
              <div className="qu-row-meta">
                <strong>{copy[notice.template]}</strong>
                <span className="qu-badge" data-tone="neutral">{copy[notice.channel]}</span>
                <span className="qu-badge" data-tone={tone}>
                  <Icon size={15} aria-hidden="true" /> {copy[notice.status]}
                </span>
              </div>
              <p className="qu-muted">
                {copy.attempts}: <bdi>{fmt.format(notice.attempts)}</bdi>
                {detail ? ` · ${detail}` : ""}
              </p>
              {notice.status === "exhausted" && <p className="qu-muted">{copy.exhaustedHint}</p>}
            </div>
            {notice.channel !== "in_app" && ["queued","failed"].includes(notice.status) &&
              <Button variant="secondary" busy={busy}
                aria-label={`${copy.simulate}: ${copy[notice.template]} (${copy[notice.channel]})`}
                onClick={() => void act(async () =>
                  copy[(await queueApi.simulate(scope, locale, notice.id)).status])}>{copy.simulate}</Button>}
          </li>;
        })}
      </ul>
    </section>}
  </>;
}
