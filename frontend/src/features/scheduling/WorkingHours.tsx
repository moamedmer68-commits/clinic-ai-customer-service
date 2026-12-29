import { Plus } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { schedulingApi, SchedulingError, type Hours, type Rule, type Scope } from "./api";
import { copyFor, label, today } from "./copy";
import { Closures } from "./Closures";

export type StaffScheduleProps = {
  hours: Hours; scope: Scope; csrf: string; onDenied: (error: unknown) => void; assignmentOnly?: boolean;
};
type Row = { key: string; rule: Rule };
const draftRows = (rules: Rule[]): Row[] => rules.map(rule => ({ key: crypto.randomUUID(), rule }));

export function WorkingHours({ hours, scope, csrf, onDenied, assignmentOnly }: StaffScheduleProps) {
  const { locale } = useLocale();
  const copy = copyFor(locale);
  const [assignmentId, setAssignmentId] = useState(hours.assignments[0]?.id ?? "");
  const [rows, setRows] = useState(() => draftRows(hours.assignments[0]?.rules ?? []));
  const [revision, setRevision] = useState(hours.revision);
  const [assignments, setAssignments] = useState(hours.assignments);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<"saved" | "stale" | "conflict" | "invalid" | "unknown">();
  const [invalid, setInvalid] = useState("");
  const firstError = useRef<HTMLDivElement>(null);
  const command = useRef(false);

  function switchAssignment(id: string) {
    setAssignmentId(id);
    setRows(draftRows(assignments.find(item => item.id === id)?.rules ?? []));
    setFeedback(undefined);
    setInvalid("");
  }
  function update(key: string, changes: Partial<Rule>) {
    setRows(items => items.map(row => row.key === key ? { ...row, rule: { ...row.rule, ...changes } } : row));
    setInvalid("");
  }
  async function reload() {
    try {
      const fresh = await schedulingApi.hours(scope, locale, new AbortController().signal);
      setRevision(fresh.revision);
      setAssignments(fresh.assignments);
      const chosen = fresh.assignments.find(item => item.id === assignmentId) ?? fresh.assignments[0];
      setAssignmentId(chosen?.id ?? "");
      setRows(draftRows(chosen?.rules ?? []));
      setFeedback(undefined);
    } catch (error) { onDenied(error); }
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    if (command.current || feedback === "stale" || feedback === "unknown") return;
    const invalidRow = rows.find(({ rule }) => rule.opens === rule.closes
      || (rule.valid_until && rule.valid_from >= rule.valid_until));
    if (invalidRow) {
      setInvalid(invalidRow.key);
      setFeedback("invalid");
      requestAnimationFrame(() => firstError.current?.focus());
      return;
    }
    command.current = true;
    setBusy(true);
    const rules = rows.map(({ rule }) => rule);
    try {
      const result = await schedulingApi.saveHours(scope, locale, csrf, revision, {
        assignment_id: assignmentId, zone: hours.zone, rules,
      });
      setRevision(result.revision);
      setAssignments(items => items.map(item => item.id === assignmentId ? { ...item, rules } : item));
      setFeedback("saved");
    } catch (error) {
      onDenied(error);
      setFeedback(error instanceof SchedulingError && error.status === 412 ? "stale" :
        error instanceof SchedulingError && error.status === 409 ? "conflict" :
          error instanceof SchedulingError && error.status === 422 ? "invalid" : "unknown");
      requestAnimationFrame(() => firstError.current?.focus());
    } finally {
      command.current = false;
      setBusy(false);
    }
  }

  return <div className="sch-stack">
    <section className="sch-card sch-stack" aria-labelledby="sch-edit-hours">
      <div><h2 id="sch-edit-hours">{copy.hours}</h2><p className="sch-muted">{copy.zone} · <bdi dir="ltr">{hours.zone}</bdi></p></div>
      {assignments.length ? <form className="sch-stack" onSubmit={event => void save(event)}>
        <Field label={copy.doctor}><Select name="doctor" value={assignmentId} disabled={busy}
          onChange={event => switchAssignment(event.target.value)}>
          {assignments.map(item => <option key={item.id} value={item.id}>{label(item.labels, locale)}</option>)}
        </Select></Field>
        {feedback && <div tabIndex={-1} ref={firstError}>
          <Feedback phase={feedback === "saved" ? "success" : feedback === "stale" ? "stale" : "error"} title={copy[feedback]}
            action={["stale", "unknown"].includes(feedback) &&
              <Button variant="secondary" onClick={() => void reload()}>{copy.refresh}</Button>} />
        </div>}
        {rows.map(({ key, rule }, index) => <fieldset key={key} className="sch-period" disabled={busy}>
          <legend>{new Intl.NumberFormat(locale).format(index + 1)} · {copy.hours}</legend>
          <div className="sch-fields">
            <Field label={copy.day}><Select name={"day-" + index} value={rule.weekday}
              onChange={event => update(key, { weekday: Number(event.target.value) })}>
              {copy.weekdays.map((day, number) => <option key={day} value={number + 1}>{day}</option>)}
            </Select></Field>
            <Field label={copy.opens}><input name={"opens-" + index} type="time" value={rule.opens.slice(0, 5)} required
              onChange={event => update(key, { opens: event.target.value })} /></Field>
            <Field label={copy.closes} error={invalid === key ? copy.invalid : undefined}>
              <input name={"closes-" + index} type="time" value={rule.closes.slice(0, 5)} required
                onChange={event => update(key, { closes: event.target.value })} /></Field>
            <Field label={copy.startDate}><input name={"valid-from-" + index} type="date" value={rule.valid_from} required
              onChange={event => update(key, { valid_from: event.target.value })} /></Field>
            <Field label={copy.endDate}><input name={"valid-until-" + index} type="date" value={rule.valid_until ?? ""}
              onChange={event => update(key, { valid_until: event.target.value || null })} /></Field>
          </div>
          <Button variant="quiet" onClick={() => setRows(items => items.filter(item => item.key !== key))}>{copy.removeRule}</Button>
        </fieldset>)}
        <div className="sch-inline">
          <Button variant="secondary" disabled={busy} onClick={() => setRows(items => [...items, ...draftRows([
            { weekday: 1, opens: "09:00", closes: "17:00", valid_from: today(), valid_until: null },
          ])])}><Plus size={17} aria-hidden="true" />{copy.addRule}</Button>
          <Button type="submit" busy={busy} busyLabel={copy.working} disabled={feedback === "stale" || feedback === "unknown"}>{copy.saveHours}</Button>
        </div>
      </form> : <Feedback phase="empty" title={copy.noRules} />}
    </section>
    <Closures hours={hours} scope={scope} csrf={csrf} onDenied={onDenied} assignmentOnly={assignmentOnly} ordinary />
  </div>;
}
