import { BellRing, CheckCircle2, Clock3, LogOut, Stethoscope } from "lucide-react";
import { useCallback } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { queueApi, type TurnStatus } from "./api";
import { cairoTime, queueCopy } from "./messages";
import { useSnapshot } from "./useSnapshot";

const turnBadge: Record<TurnStatus, { tone: "info" | "success" | "warning" | "neutral"; Icon: typeof Clock3 }> = {
  waiting: { tone: "info", Icon: Clock3 },
  called: { tone: "warning", Icon: BellRing },
  serving: { tone: "success", Icon: Stethoscope },
  done: { tone: "success", Icon: CheckCircle2 },
  left: { tone: "neutral", Icon: LogOut },
};

export function Live({ visit, locale }: {visit: string; locale: Locale}) {
  const copy = queueCopy(locale);
  const load = useCallback((signal: AbortSignal) => queueApi.turn(visit, locale, signal), [visit, locale]);
  const {data, state, refresh} = useSnapshot(load, true);
  const format = new Intl.NumberFormat(locale);
  const statusInfo = data?.status ? turnBadge[data.status] : null;
  const StatusIcon = statusInfo?.Icon ?? Clock3;
  const statusLabel = data?.status ? copy[data.status === "waiting" ? "waitingState" : data.status] : "";

  return <>
    <div className="qu-intro">
      <h1>{copy.live}</h1>
      <p className="qu-muted">{copy.opaqueQueueHint}</p>
    </div>
    {state === "loading" && <Feedback phase="loading" title={copy.loading} announce={false} />}
    {state === "denied" && <Feedback phase="denied" title={copy.unavailable} />}
    {state === "stale" && <Feedback phase="stale" title={copy.stale} description={copy.staleDetail}
      action={<Button onClick={refresh}>{copy.refresh}</Button>} />}
    {data?.number == null && state === "ready" && <Feedback phase="empty" title={copy.noTurn} />}
    {data?.number != null && <section className="qu-turn">
      <div role="status" aria-atomic="true">
        <div className="qu-turn-header">
          <p className="qu-muted">{copy.number}</p>
          {statusInfo && <span className="qu-badge" data-tone={statusInfo.tone}>
            <StatusIcon size={15} aria-hidden="true" /> {statusLabel}
          </span>}
        </div>
        <p className="qu-number"><bdi>{format.format(data.number)}</bdi></p>
        <h2>{statusLabel}</h2>
        {data.people_ahead != null && <p>{copy.ahead}: <strong className="cd-numbers"><bdi>{format.format(data.people_ahead)}</bdi></strong></p>}
      </div>
      <div className="qu-meta-strip">
        <p className="qu-muted">{copy.noEstimate}</p>
        <p className="qu-muted">{copy.asOf} <bdi>{cairoTime(data.as_of, locale)}</bdi> · {copy.localTime}</p>
      </div>
    </section>}
    <div className="qu-actions">
      <Button variant="secondary" onClick={refresh}>{copy.refresh}</Button>
      <a href={`/visits/${encodeURIComponent(visit)}?lang=${locale}`}>{copy.visit}</a>
    </div>
  </>;
}
