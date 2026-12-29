import { CalendarDays, List } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { useLocale } from "../locale/LocaleProvider";
import { formatDate, formatTime } from "../locale/format";

export const times = ["2030-12-14T09:30:00+02:00", "2030-12-14T10:00:00+02:00", "2030-12-14T10:30:00+02:00", "2030-12-14T11:00:00+02:00"];
export function TimeChoice({ selection, onSelect }: { selection?: string; onSelect: (value: string) => void }) {
  const { t, locale, dir } = useLocale();
  const [layout, setLayout] = useState<"calendar" | "list">("calendar");
  function shift(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = index;
    if (event.key === "ArrowRight") next += dir === "rtl" ? -1 : 1;
    else if (event.key === "ArrowLeft") next += dir === "rtl" ? 1 : -1;
    else if (event.key === "ArrowDown") next++;
    else if (event.key === "ArrowUp") next--;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = times.length - 1;
    else return;
    event.preventDefault();
    const buttons = event.currentTarget.parentElement?.querySelectorAll("button");
    buttons?.[(next + times.length) % times.length]?.focus();
  }
  return <section aria-labelledby="shell-choose">
    <div className="cd-section-top">
      <h2 id="shell-choose">{t.choose}</h2>
      <div className="cd-mode" role="group" aria-label={t.choose}>
        <button type="button" aria-pressed={layout === "calendar"} onClick={() => setLayout("calendar")}><CalendarDays size={17} aria-hidden="true" />{t.calendar}</button>
        <button type="button" aria-pressed={layout === "list"} onClick={() => setLayout("list")}><List size={17} aria-hidden="true" />{t.list}</button>
      </div>
    </div>
    <p className="cd-date"><bdi>{formatDate(locale, times[0])}</bdi> · {t.timezone}</p>
    <div className={layout === "calendar" ? "cd-times" : "cd-times cd-times-list"} role="group" aria-label={t.choose}>
      {times.map((instant, index) => <button type="button" key={instant} aria-pressed={instant === selection}
        onClick={() => onSelect(instant)} onKeyDown={(event) => shift(event, index)}><bdi>{formatTime(locale, instant)}</bdi></button>)}
    </div>
  </section>;
}
