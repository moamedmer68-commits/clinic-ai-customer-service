import { useState } from "react";
import { Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Hours, Scope } from "./api";
import { clock, copyFor, label } from "./copy";
import { SlotSelection } from "./SlotSelection";

export function Calendar({ hours, scope, onDenied }: { hours: Hours; scope: Scope; onDenied: (error: unknown) => void }) {
  const { locale } = useLocale();
  const copy = copyFor(locale);
  const services = hours.assignments.flatMap(assignment => assignment.services ?? []);
  const [service, setService] = useState("");
  const selected = services.find(item => item.id === service) ?? services[0];

  return <div className="sch-board">
    <section className="sch-card sch-stack" aria-labelledby="sch-periods">
      <div><h2 id="sch-periods">{copy.hours}</h2><p className="sch-muted">{copy.cairo}</p></div>
      {hours.assignments.length === 0 && <Feedback phase="empty" title={copy.noRules} />}
      {hours.assignments.map(assignment => <article className="sch-lane" key={assignment.id}>
        <h3><bdi>{label(assignment.labels, locale)}</bdi></h3>
        {assignment.rules.length ? <ul className="sch-agenda">
          {assignment.rules.map((rule, index) => <li key={index}>
            <span>{copy.weekdays[rule.weekday - 1]}</span>
            <span>{clock(rule.opens, locale)} – {clock(rule.closes, locale)}</span>
          </li>)}
        </ul> : <p className="sch-muted">{copy.noRules}</p>}
      </article>)}
    </section>
    {selected && <section className="sch-stack" aria-labelledby="sch-open-times">
      <h2 id="sch-open-times">{copy.slots}</h2>
      <Field label={copy.service}><Select name="service" value={selected.id} onChange={event => setService(event.target.value)}>
        {services.map(item => <option value={item.id} key={item.id}>{label(item.labels, locale)}</option>)}
      </Select></Field>
      <SlotSelection key={selected.id} {...scope} service={selected.id} privateView onDenied={onDenied} />
    </section>}
  </div>;
}
