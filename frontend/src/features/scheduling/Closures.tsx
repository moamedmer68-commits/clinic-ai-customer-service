import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import { schedulingApi, SchedulingError, type Exception, type ExceptionInput, type Impact } from "./api";
import { copyFor, instant, label, statusText } from "./copy";
import type { StaffScheduleProps } from "./WorkingHours";

type Decision = { impact: Impact; key: string; input: ExceptionInput } |
  { item: Exception; key: string; revision: number };

export function Closures({ hours, scope, csrf, onDenied, ordinary = false, assignmentOnly }: StaffScheduleProps & { ordinary?: boolean }) {
  const { locale } = useLocale();
  const copy = copyFor(locale);
  const [input, setInput] = useState<ExceptionInput>({
    kind: ordinary ? "closure" : "emergency", starts_local: "", ends_local: "",
    reason_code: ordinary ? "operational" : "emergency",
  });
  const [revision, setRevision] = useState(hours.revision);
  const [items, setItems] = useState<Exception[]>();
  const [offsets, setOffsets] = useState<{ start?: string[]; end?: string[] }>();
  const [preview, setPreview] = useState<{ impact: Impact; key: string; input: ExceptionInput }>();
  const [reopening, setReopening] = useState<{ item: Exception; key: string }>();
  const [uncertain, setUncertain] = useState<Decision>();
  const [outcomeRead, setOutcomeRead] = useState(false);
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<"committed" | "reopened" | "reviewLatest" | "invalid" | "conflict" | "unknown" | "unavailable">();
  const cancelButton = useRef<HTMLButtonElement>(null);
  const command = useRef(false);
  const destination = preview?.input.assignment_id
    ? hours.assignments.find(item => item.id === preview.input.assignment_id)?.labels : undefined;

  useEffect(() => {
    const controller = new AbortController();
    schedulingApi.exceptions(scope, locale, controller.signal).then(result => {
      setItems(result.items);
      setRevision(result.revision);
    }).catch(error => {
      if (controller.signal.aborted) return;
      onDenied(error);
      setItems(undefined);
      setFeedback("unavailable");
    });
    return () => controller.abort();
  }, [scope, locale, retry, onDenied]);

  function change(patch: Partial<ExceptionInput>) {
    setInput(item => ({ ...item, ...patch }));
    setPreview(undefined);
    if (feedback !== "unknown") setFeedback(undefined);
  }

  async function review(event: FormEvent) {
    event.preventDefault();
    if (command.current || feedback === "unknown") return;
    command.current = true;
    setBusy(true);
    setFeedback(undefined);
    try {
      const impact = await schedulingApi.preview(scope, locale, csrf, input);
      if (impact.unavailable) {
        setFeedback("conflict");
        return;
      }
      setPreview({ impact, key: crypto.randomUUID(), input });
      setOffsets(undefined);
    } catch (error) {
      onDenied(error);
      if (error instanceof SchedulingError && error.code === "ambiguous_time") {
        const detail = error.details;
        const choices = detail?.offsets ?? ["+02:00", "+03:00"];
        setOffsets({
          start: detail?.starts_offsets ?? (detail?.field !== "ends_local" ? choices : undefined),
          end: detail?.ends_offsets ?? (detail?.field !== "starts_local" ? choices : undefined),
        });
      } else setFeedback(error instanceof SchedulingError && error.status === 422 ? "invalid" :
        error instanceof SchedulingError && error.status === 409 ? "conflict" : "unavailable");
    } finally {
      command.current = false;
      setBusy(false);
    }
  }

  async function decide(previous?: Decision) {
    const action = previous ?? preview ?? (reopening && { ...reopening, revision });
    if (!action || command.current) return;
    command.current = true;
    setBusy(true);
    try {
      if ("impact" in action) {
        await schedulingApi.commit(scope, locale, csrf, action.impact.revision, action.key,
          { ...action.input, preview_id: action.impact.preview_id });
        setFeedback("committed");
      } else {
        await schedulingApi.reopen(scope, locale, csrf, action.revision, action.key, action.item);
        setFeedback("reopened");
      }
      setUncertain(undefined);
      setRetry(value => value + 1);
    } catch (error) {
      onDenied(error);
      if (error instanceof SchedulingError && [409, 410, 412].includes(error.status)) {
        setUncertain(undefined);
        setFeedback("reviewLatest");
        setRetry(value => value + 1);
      } else {
        setUncertain(action);
        setOutcomeRead(false);
        setFeedback("unknown");
      }
    } finally {
      setPreview(undefined);
      setReopening(undefined);
      command.current = false;
      setBusy(false);
    }
  }

  async function recover() {
    if (command.current) return;
    command.current = true;
    setBusy(true);
    try {
      const outcome = await schedulingApi.exceptions(scope, locale);
      setItems(outcome.items);
      setRevision(outcome.revision);
      if (uncertain) setOutcomeRead(true);
      else setFeedback(undefined);
    } catch (error) { onDenied(error); }
    finally {
      command.current = false;
      setBusy(false);
    }
  }

  function offsetField(values: string[], field: "starts_offset" | "ends_offset", title: string) {
    return <Field label={title + " · " + copy.offset}>
      <Select name={field} required value={input[field] ?? ""} onChange={event => change({ [field]: event.target.value })}>
        <option value="">{copy.offset}</option>
        {values.map(offset => <option value={offset} key={offset}>{offset}</option>)}
      </Select>
    </Field>;
  }

  return <div className="sch-board">
    <section className="sch-card sch-stack" aria-labelledby="sch-exception-title">
      <div><h2 id="sch-exception-title">{ordinary ? copy.exceptions : copy.emergency}</h2>
        <p className="sch-muted">{copy.zone} · <bdi dir="ltr">{hours.zone}</bdi></p></div>
      <form className="sch-stack" onSubmit={event => void review(event)}>
        <fieldset className="sch-fields" disabled={busy}>
          {ordinary && <><Field label={copy.kind}><Select name="kind" value={input.kind}
            onChange={event => change({ kind: event.target.value as ExceptionInput["kind"] })}>
            <option value="closure">{copy.ordinary}</option><option value="extra_hours">{copy.extra}</option>
          </Select></Field>
            <Field label={copy.reason}><Select name="reason" value={input.reason_code} onChange={event => change({ reason_code: event.target.value })}>
              <option value="operational">{copy.operational}</option><option value="holiday">{copy.holiday}</option>
            </Select></Field></>}
          {(ordinary || assignmentOnly) && <Field label={copy.doctor}><Select name="assignment" required={assignmentOnly} value={input.assignment_id ?? ""}
              onChange={event => change({ assignment_id: event.target.value || undefined })}>
              <option value="">{assignmentOnly ? copy.doctor : label(hours.branch_labels, locale)}</option>
              {hours.assignments.map(item => <option key={item.id} value={item.id}>{label(item.labels, locale)}</option>)}
            </Select></Field>}
          <Field label={copy.starts} error={feedback === "invalid" ? copy.invalid : undefined}>
            <input name="starts_local" type="datetime-local" value={input.starts_local} required
              onChange={event => change({ starts_local: event.target.value, starts_offset: undefined })} />
          </Field>
          <Field label={copy.ends}><input name="ends_local" type="datetime-local" value={input.ends_local} required
            onChange={event => change({ ends_local: event.target.value, ends_offset: undefined })} /></Field>
          {offsets?.start && offsetField(offsets.start, "starts_offset", copy.starts)}
          {offsets?.end && offsetField(offsets.end, "ends_offset", copy.ends)}
        </fieldset>
        {offsets && <Feedback phase="notice" title={copy.fold} />}
        {feedback && <Feedback phase={feedback === "committed" || feedback === "reopened" ? "success" : "stale"}
          title={copy[feedback]} action={(feedback === "unknown" || feedback === "unavailable") &&
            <Button variant="secondary" busy={busy} onClick={() => void recover()}>{copy.refresh}</Button>} />}
        {uncertain && outcomeRead && <div className="sch-inline">
          <Button variant="secondary" busy={busy} onClick={() => void decide(uncertain)}>{copy.retryOriginal}</Button>
          <Button variant="quiet" disabled={busy} onClick={() => { setUncertain(undefined); setFeedback(undefined); }}>{copy.cancel}</Button>
        </div>}
        <div className="sch-inline"><Button type="submit" busy={busy} busyLabel={copy.working} disabled={feedback === "unknown"}>
          {ordinary ? copy.review : copy.reviewClosure}</Button></div>
      </form>
    </section>
    <section className="sch-card sch-stack" aria-labelledby="sch-records">
      <h2 id="sch-records">{copy.records}</h2>
      {items?.length === 0 && <Feedback phase="empty" title={copy.none} />}
      {!items && !feedback && <Feedback phase="loading" title={copy.loading} />}
      {items?.map(item => <article className="sch-lane" key={item.id}>
        <h3>{item.kind === "emergency" ? copy.emergency : item.kind === "closure" ? copy.ordinary : copy.extra}</h3>
        <p><time dateTime={item.starts_at}>{instant(item.starts_at, hours.zone, locale)}</time> – <time dateTime={item.ends_at}>{instant(item.ends_at, hours.zone, locale)}</time></p>
        {item.kind !== "extra_hours" && <p className="sch-muted">{item.reopened_at ? copy.open : copy.closed}</p>}
        {!!item.cases?.length && <div><h4>{copy.cases}</h4><ul className="sch-agenda">
          {item.cases.map(record => <li key={record.id}><div><strong>{statusText(record.visit_status, locale)}</strong>
            <p>{statusText(record.required_action, locale)}</p></div>
            <span>{copy.owner} <bdi dir="ltr">{record.owner_id}</bdi></span></li>)}
        </ul></div>}
        {item.notification_status && <p>{copy.notification} · {statusText(item.notification_status, locale)}</p>}
        {!item.reopened_at && item.kind !== "extra_hours" && <Button variant="secondary" disabled={busy || feedback === "unknown"}
          onClick={() => setReopening({ item, key: crypto.randomUUID() })}>{copy.reopen}</Button>}
      </article>)}
    </section>
    <Dialog open={Boolean(preview || reopening)} title={reopening ? copy.reopening : copy.impact}
      description={reopening ? copy.reopenHint : undefined} closeLabel={copy.close}
      initialFocus={() => cancelButton.current} onClose={() => { if (!busy) { setPreview(undefined); setReopening(undefined); } }}>
      {preview && <div className="sch-stack">
        <div>
          <p><bdi>{label(hours.branch_labels, locale)}</bdi>{destination && <> · <bdi>{label(destination, locale)}</bdi></>}</p>
          <p>{instant(preview.input.starts_local + "Z", "UTC", locale)} – {instant(preview.input.ends_local + "Z", "UTC", locale)} · {copy.cairo}</p>
          {(preview.input.starts_offset || preview.input.ends_offset) && <p dir="ltr">
            {preview.input.starts_offset ?? "—"} / {preview.input.ends_offset ?? "—"}
          </p>}
        </div>
        <strong className="sch-count">{new Intl.NumberFormat(locale).format(preview.impact.affected_count)}</strong>
        {!!Object.keys(preview.impact.counts).length && <ul className="sch-agenda">
          {Object.entries(preview.impact.counts).map(([name, count]) => <li key={name}>
            <span>{statusText(name, locale)}</span><span>{new Intl.NumberFormat(locale).format(count)}</span>
          </li>)}
        </ul>}
      </div>}
      <div className="sch-inline">
        <Button ref={cancelButton} variant="secondary" disabled={busy} onClick={() => { setPreview(undefined); setReopening(undefined); }}>{copy.cancel}</Button>
        <Button variant={ordinary || reopening ? "primary" : "danger"} busy={busy} busyLabel={copy.working}
          onClick={() => void decide()}>{reopening ? copy.confirmReopen : ordinary || assignmentOnly ? copy.confirmChange : copy.confirmClosure}</Button>
      </div>
    </Dialog>
  </div>;
}
