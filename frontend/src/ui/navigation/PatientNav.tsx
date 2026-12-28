import { useRef } from "react";
import { useLocale } from "../locale/LocaleProvider";
import { Clinician } from "../visits/VisitSummary";

export function PatientNav({ filter, setFilter, onChoose }: {
  filter: string; setFilter: (value: string) => void; onChoose: (alternate: boolean) => void;
}) {
  const { t } = useLocale();
  const input = useRef<HTMLInputElement>(null);
  const options = [{ label: t.family, alternate: false }, { label: t.dermatology, alternate: true }];
  const visible = options.filter((option) => option.label.toLowerCase().includes(filter.trim().toLowerCase()));
  return <>
    <div className="cd-page-top"><h1 tabIndex={-1}>{t.discovery}</h1><p>{t.patientIntro}</p></div>
    <form className="cd-search" role="search" onSubmit={(event) => event.preventDefault()}>
      <label htmlFor="shell-specialty">{t.search}</label>
      <input ref={input} id="shell-specialty" name="specialty" type="search" autoComplete="off" list="shell-specialties" value={filter}
        onChange={(event) => setFilter(event.target.value)} />
      <datalist id="shell-specialties">{options.map((option) => <option key={option.label} value={option.label} />)}</datalist>
      <div role="group" aria-label={t.filters} className="cd-mode">
        {options.map((option) => <button key={option.label} type="button" aria-pressed={filter === option.label} onClick={() => setFilter(option.label)}>{option.label}</button>)}
        <button type="button" onClick={() => { setFilter(""); input.current?.focus(); }}>{t.reset}</button>
      </div>
    </form>
    <section className="cd-panel cd-results" aria-label={t.results}>
      {visible.map(({ alternate }) => <div className="cd-result" key={String(alternate)}>
        <Clinician alternate={alternate} />
        <button className="cd-result-action" type="button" onClick={() => onChoose(alternate)}>{t.choose}</button>
      </div>)}
      {visible.length === 0 && <p role="status">{t.noMatch}</p>}
    </section>
  </>;
}
