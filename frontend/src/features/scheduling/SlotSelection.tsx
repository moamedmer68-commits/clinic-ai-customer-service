import { CalendarDays } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { formatFee } from "../../ui/locale/format";
import { schedulingApi, type Scope, type Slots } from "./api";
import { copyFor, instant, label, today } from "./copy";

export function SlotSelection({ clinic_id, branch_id, service, privateView = false, onDenied }: Scope & {
  service: string; privateView?: boolean; onDenied?: (error: unknown) => void;
}) {
  const { locale } = useLocale();
  const copy = copyFor(locale);
  const initial = new URLSearchParams(location.search).get("date");
  const [date, setDate] = useState(() => initial && /^\d{4}-\d{2}-\d{2}$/.test(initial) ? initial : today());
  const [day, setDay] = useState(date);
  const [selected, setSelected] = useState("");
  const [schedule, setSchedule] = useState<Slots>();
  const [problem, setProblem] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!clinic_id || !branch_id || !service) return;
    const controller = new AbortController();
    setSchedule(undefined);
    setProblem(false);
    schedulingApi.slots({ clinic_id, branch_id }, locale, service, day, day, controller.signal).then(result => {
      setSchedule(result);
      setSelected(current => result.items.some(slot => slot.id === current) ? current : "");
    }).catch(error => {
      if (controller.signal.aborted) return;
      setSelected("");
      setProblem(true);
      onDenied?.(error);
    });
    return () => controller.abort();
  }, [clinic_id, branch_id, service, locale, day, retry, onDenied]);

  function read(event: FormEvent) {
    event.preventDefault();
    setSelected("");
    setDay(date);
    setRetry(count => count + 1);
    if (!privateView) {
      const url = new URL(location.href);
      url.searchParams.set("date", date);
      history.replaceState(null, "", url);
    }
  }

  if (!clinic_id || !branch_id || !service) return <Feedback phase="denied" title={copy.noScope} />;
  return <div className="sch-stack">
    {!privateView && <div className="sch-intro">
      <CalendarDays size={24} aria-hidden="true" />
      <div><h1>{copy.slots}</h1>
        {schedule && <p><bdi>{label(schedule.branch_labels, locale)}</bdi> · <bdi>{label(schedule.service_labels, locale)}</bdi></p>}
      </div>
    </div>}
    <div className="sch-card sch-stack">
      <form className="sch-inline" onSubmit={read}>
        <Field label={copy.date}><input name="date" type="date" value={date} required onChange={event => setDate(event.target.value)} /></Field>
        <Button type="submit" variant="secondary">{copy.load}</Button>
      </form>
      {!schedule && (problem ? <Feedback phase="error" title={copy.unavailable}
        action={<Button variant="secondary" onClick={() => setRetry(value => value + 1)}>{copy.refresh}</Button>} />
        : <Feedback phase="loading" title={copy.loading} />)}
      {schedule?.items.length === 0 && <Feedback phase="empty" title={copy.noSlots} />}
      {!!schedule?.items.length && <fieldset className="sch-slot-list">
        <legend>{new Intl.DateTimeFormat(locale, { dateStyle: "full", timeZone: "UTC" }).format(new Date(day + "T00:00:00Z"))} · {copy.cairo}</legend>
        {schedule.items.map(slot => {
          const doctor = slot.doctor_labels ?? schedule.doctor_labels;
          const fee = formatFee(locale, slot.amount_minor);
          return <label key={slot.id} className="sch-slot">
            <input type="radio" name="slot" value={slot.id} checked={selected === slot.id} onChange={() => setSelected(slot.id)} />
            <span><time dateTime={slot.starts_at}>{instant(slot.starts_at, slot.tz, locale)}</time>
              {doctor && <small><bdi>{label(doctor, locale)}</bdi></small>}</span>
            <bdi className="sch-fee">{fee}</bdi>
          </label>;
        })}
      </fieldset>}
      <Feedback phase={selected ? "success" : "notice"} title={selected ? copy.slotChosen : copy.advisory} />
      {selected && <p className="sch-muted">{copy.advisory}</p>}
    </div>
  </div>;
}
