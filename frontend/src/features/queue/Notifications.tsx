import { Bell, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { useCallback, useId, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { queueApi, type Channel, type Notice, type Preference, type Purpose } from "./api";
import { cairoTime, queueCopy } from "./messages";
import { useSnapshot } from "./useSnapshot";

export function Notifications({ locale }: {locale: Locale}) {
  const copy = queueCopy(locale);
  const enabledId = useId();
  const [purpose, setPurpose] = useState<Purpose>("reminders");
  const [channel, setChannel] = useState<Channel>("email");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const inbox = useSnapshot(useCallback((signal: AbortSignal) => queueApi.inbox(locale, signal), [locale]), true);
  const prefs = useSnapshot(useCallback((signal: AbortSignal) => queueApi.preferences(locale, signal), [locale]));
  const current = prefs.data?.items.find((pref) => pref.purpose === purpose && pref.channel === channel);
  const unreadCount = inbox.data?.items.filter((notice) => !notice.read_at).length ?? 0;
  const fmt = new Intl.NumberFormat(locale);

  async function markRead(notice: Notice) {
    setBusy(true);
    setFailed(false);
    setMessage("");
    try {
      await queueApi.read(locale, notice);
      inbox.refresh();
    } catch (error) {
      setFailed(true);
      setMessage(error instanceof Error && error.message ? error.message : copy.unavailable);
      inbox.refresh();
    } finally {
      setBusy(false);
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!prefs.data) return;
    const fields = new FormData(event.currentTarget);
    const start = String(fields.get("start"));
    const end = String(fields.get("end"));
    if (Boolean(start) !== Boolean(end) || start && start === end) {
      setFailed(true);
      setMessage(copy.invalidTime);
      return;
    }
    const preference: Preference = {
      purpose, channel, enabled: fields.has("enabled"), locale, verified: current?.verified ?? false,
      quiet_hours: start && end ? {start, end} : null, version: current?.version ?? 0,
    };
    setBusy(true);
    setFailed(false);
    setMessage("");
    try {
      await queueApi.savePreference(locale, preference);
      setMessage(copy.saved);
    } catch (error) {
      setFailed(true);
      setMessage(error instanceof Error && error.message ? error.message : copy.unavailable);
    } finally {
      setBusy(false);
      prefs.refresh();
    }
  }

  return <>
    <div className="qu-intro">
      <h1>{copy.notifications}</h1>
      <p className="qu-muted">{copy.lockScreenNotice}</p>
    </div>
    {message && <Feedback phase={failed ? "error" : "success"} title={message} />}
    {inbox.state === "loading" && <Feedback phase="loading" title={copy.loading} announce={false} />}
    {inbox.state === "denied" && <Feedback phase="denied" title={copy.unavailable} />}
    {inbox.state === "stale" && <Feedback phase="stale" title={copy.stale}
      action={<Button onClick={inbox.refresh}>{copy.refresh}</Button>} />}

    <div className="qu-grid">
      <section className="qu-card">
        <div className="qu-card-head">
          <h2>{copy.notifications}</h2>
          {inbox.data && <span className="qu-badge" data-tone={unreadCount > 0 ? "info" : "neutral"}>
            <Bell size={15} aria-hidden="true" /> {copy.unreadLabel}: <bdi>{fmt.format(unreadCount)}</bdi>
          </span>}
        </div>
        {inbox.data?.items.length === 0 && <Feedback phase="empty" title={copy.emptyInbox} />}
        <ul className="qu-list" role="list">
          {inbox.data?.items.map((notice) => <li className="qu-row" key={notice.id}>
            <div className="qu-row-body">
              <strong>{copy[notice.template]}</strong>
              <p className="qu-muted"><bdi>{cairoTime(notice.deliver_at, locale)}</bdi> · {copy.localTime}</p>
            </div>
            {notice.read_at ? <span className="qu-badge" data-tone="success">
              <CheckCircle2 size={15} aria-hidden="true" /> {copy.readStatus}
            </span> :
              <Button variant="secondary" busy={busy} aria-label={`${copy.read}: ${copy[notice.template]}`}
                onClick={() => void markRead(notice)}>{copy.read}</Button>}
          </li>)}
        </ul>
      </section>

      {prefs.data && <form className="qu-card qu-form" onSubmit={save}>
        <h2>{copy.preferences}</h2>
        <Field label={copy.purpose}><select value={purpose} onChange={(event) => setPurpose(event.target.value as Purpose)}>
          <option value="reminders">{copy.reminders}</option>
          <option value="clinic_updates">{copy.clinic_updates}</option>
        </select></Field>
        <Field label={copy.channel}><select value={channel} onChange={(event) => setChannel(event.target.value as Channel)}>
          <option value="email">{copy.email}</option>
          <option value="sms">{copy.sms}</option>
          <option value="web_push">{copy.web_push}</option>
        </select></Field>
        <fieldset className="qu-fields" key={`${purpose}:${channel}:${current?.version ?? 0}`}>
          <div>
            <span className="qu-badge" data-tone={current?.verified ? "success" : "warning"}>
              {current?.verified ? <ShieldCheck size={15} aria-hidden="true" /> : <ShieldAlert size={15} aria-hidden="true" />}
              {current?.verified ? copy.verified : copy.unverified}
            </span>
          </div>
          <div className="qu-check">
            <input id={enabledId} type="checkbox" name="enabled" defaultChecked={current?.enabled} disabled={!current?.verified} />
            <label htmlFor={enabledId}>{copy.enabled}</label>
          </div>
          <Field label={copy.quietStart}><input type="time" name="start" defaultValue={current?.quiet_hours?.start.slice(0, 5)} /></Field>
          <Field label={copy.quietEnd}><input type="time" name="end" defaultValue={current?.quiet_hours?.end.slice(0, 5)} /></Field>
        </fieldset>
        <div className="qu-actions">
          <Button type="submit" busy={busy}>{copy.save}</Button>
        </div>
      </form>}
    </div>
  </>;
}
