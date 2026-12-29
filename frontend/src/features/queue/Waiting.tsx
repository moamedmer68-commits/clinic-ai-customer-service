import { AlertCircle, BellRing, CheckCircle2, Clock3, XCircle } from "lucide-react";
import { useCallback, useRef, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { saveGuestSelection } from "../patient-portal/state";
import { queueApi, type Entry, type Scope } from "./api";
import { cairoTime, queueCopy } from "./messages";
import { useSnapshot } from "./useSnapshot";

const cairoClock = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
});
function cairoInstant(value: string) {
  const wallClock = new Date(value + "Z").valueOf();
  if (!Number.isFinite(wallClock)) return null;
  const matches = [2, 3].map((offset) => new Date(wallClock - offset * 3600000))
    .filter((instant) => cairoClock.format(instant).replace(" ", "T") === value);
  return matches.length === 1 ? matches[0].toISOString() : null;
}

const entryBadge = {
  queued: { tone: "info", Icon: Clock3 },
  offered: { tone: "success", Icon: BellRing },
  accepted: { tone: "success", Icon: CheckCircle2 },
  expired: { tone: "warning", Icon: AlertCircle },
  declined: { tone: "neutral", Icon: XCircle },
  left: { tone: "neutral", Icon: XCircle },
} as const;

export function Waiting({ scope, service, locale }: {scope: Scope; service: string | null; locale: Locale}) {
  const copy = queueCopy(locale);
  const load = useCallback((signal: AbortSignal) => queueApi.waiting(scope, locale, signal), [scope, locale]);
  const snapshot = useSnapshot(load, true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const retry = useRef<{request: string; key: string}>();
  const heading = useRef<HTMLHeadingElement>(null);

  async function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!service || busy) return;
    const form = new FormData(event.currentTarget);
    const earliest = cairoInstant(String(form.get("earliest")));
    const latest = cairoInstant(String(form.get("latest")));
    if (!earliest || !latest || earliest >= latest) {
      setError(copy.invalidTime);
      heading.current?.focus();
      return;
    }
    const body = {service_id: service, earliest, latest};
    const request = JSON.stringify(body);
    if (retry.current?.request !== request) retry.current = {request, key: crypto.randomUUID()};
    setBusy(true);
    setError("");
    try {
      await queueApi.join(scope, locale, body, retry.current.key);
      retry.current = undefined;
      snapshot.refresh();
    } catch (failure) {
      setError(failure instanceof Error && failure.message ? failure.message : copy.unavailable);
      heading.current?.focus();
    } finally {
      setBusy(false);
    }
  }

  async function decide(entry: Entry, decision: "accept" | "decline" | "leave") {
    setBusy(true);
    setError("");
    try {
      const outcome = await queueApi.decide(scope, locale, entry, decision);
      if (outcome.review) {
        const terms = outcome.review;
        saveGuestSelection({
          clinicId: scope.clinic, branchId: scope.branch, serviceId: terms.service_id, slotId: terms.slot_id,
          day: new Intl.DateTimeFormat("sv-SE", {
            timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit",
          }).format(new Date(terms.starts_at)),
          observedSlot: {...terms, id: terms.slot_id}, clinicLabels: terms.clinic_labels,
          branchLabels: terms.branch_labels, doctorLabels: terms.doctor_labels, serviceLabels: terms.service_labels,
        });
        location.assign(`/book/review?lang=${locale}`);
      } else {
        snapshot.refresh();
        heading.current?.focus();
      }
    } catch (failure) {
      setError(failure instanceof Error && failure.message ? failure.message : copy.unavailable);
      snapshot.refresh();
      heading.current?.focus();
    } finally {
      setBusy(false);
    }
  }

  return <>
    <div className="qu-intro">
      <h1 tabIndex={-1} ref={heading}>{copy.waiting}</h1>
      <p className="qu-muted">{copy.reviewOnlyHint}</p>
    </div>
    {error && <Feedback phase="error" title={error} />}
    {snapshot.state === "loading" && <Feedback phase="loading" title={copy.loading} announce={false} />}
    {snapshot.state === "denied" && <Feedback phase="denied" title={copy.unavailable} />}
    {snapshot.state === "stale" && <Feedback phase="stale" title={copy.stale} description={copy.staleDetail}
      action={<Button onClick={snapshot.refresh}>{copy.refresh}</Button>} />}

    <div className={service && snapshot.data ? "qu-grid" : ""}>
      <section className="qu-card">
        <div className="qu-card-head">
          <h2>{copy.waitingEntries}</h2>
          <Button variant="quiet" onClick={snapshot.refresh}>{copy.refresh}</Button>
        </div>
        {snapshot.data?.items.length === 0 && <Feedback phase="empty" title={copy.emptyWaiting} />}
        <ul className="qu-list" role="list">
          {snapshot.data?.items.map((entry) => {
            const { tone, Icon } = entryBadge[entry.status];
            return <li key={entry.id} className="qu-row">
              <div className="qu-row-body">
                <div className="qu-row-meta">
                  <span className="qu-badge" data-tone={tone}>
                    <Icon size={15} aria-hidden="true" /> {copy[entry.status]}
                  </span>
                </div>
                <p><bdi>{cairoTime(entry.earliest, locale)}</bdi> – <bdi>{cairoTime(entry.latest, locale)}</bdi> · {copy.localTime}</p>
                {entry.offer_until && ["offered", "accepted"].includes(entry.status) &&
                  <p className="qu-muted">{copy.offerBy} <bdi>{cairoTime(entry.offer_until, locale)}</bdi> · {copy.localTime}</p>}
              </div>
              <div className="qu-actions">
                {["offered", "accepted"].includes(entry.status) &&
                  <Button busy={busy} onClick={() => void decide(entry, "accept")}>{copy.review}</Button>}
                {entry.status === "offered" &&
                  <Button variant="secondary" busy={busy} onClick={() => void decide(entry, "decline")}>{copy.decline}</Button>}
                {["offered", "accepted", "queued"].includes(entry.status) &&
                  <Button variant="quiet" busy={busy} onClick={() => void decide(entry, "leave")}>{copy.leave}</Button>}
              </div>
            </li>;
          })}
        </ul>
      </section>

      {service && snapshot.data && <form className="qu-card qu-form" onSubmit={join}>
        <h2>{copy.join}</h2>
        <Field label={copy.earliest}><input type="datetime-local" name="earliest" required /></Field>
        <Field label={copy.latest}><input type="datetime-local" name="latest" required /></Field>
        <div className="qu-actions">
          <Button type="submit" busy={busy}>{copy.join}</Button>
        </div>
      </form>}
    </div>
  </>;
}
