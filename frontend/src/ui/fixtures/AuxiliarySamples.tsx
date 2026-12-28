import { useState } from "react";
import { Button } from "../controls/Inputs";
import { useLocale } from "../locale/LocaleProvider";
import { formatDate, formatNumber } from "../locale/format";

export function AuxiliarySamples() {
  const { t, locale } = useLocale();
  const [handoff, setHandoff] = useState(false);
  const values = [4, 5, 3];
  const rows = values.map((count, index) => ({
    count: formatNumber(locale, count),
    date: formatDate(locale, `2030-12-${14 + index}T12:00:00+02:00`),
  }));
  return <div className="cd-aux">
    <section className="cd-panel"><h2>{t.reporting}</h2>
      <div className="cd-chart" aria-hidden="true">
        {values.map((value, index) => <div key={index}><span style={{ blockSize: `${value * 16}px` }} />
          <bdi>{rows[index].count}</bdi></div>)}
      </div>
      <details><summary>{t.chartTable}</summary><table className="cd-aux-table">
        <thead><tr><th scope="col">{t.period}</th><th scope="col">{t.demand}</th></tr></thead>
        <tbody>{rows.map((row) => <tr key={row.date}><th scope="row"><bdi>{row.date}</bdi></th><td><bdi>{row.count}</bdi></td></tr>)}</tbody>
      </table></details>
    </section>
    <section className="cd-panel"><h2>{t.chat}</h2><div role="log" aria-label={t.chat}>
      <ul><li>{t.sample}</li>{handoff && <li>{t.handoffSample}</li>}</ul>
    </div>
      <Button variant="secondary" disabled={handoff} onClick={() => setHandoff(true)}>{t.handoff}</Button>
    </section>
    <section className="cd-panel"><h2>{t.notifications}</h2><p>{handoff ? t.handoffSample : t.empty}</p></section>
  </div>;
}
