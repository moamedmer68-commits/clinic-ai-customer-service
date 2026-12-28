import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { useLocale } from "../locale/LocaleProvider";
import { formatNumber, formatTime } from "../locale/format";

export type WorkRow = { id: string; names: readonly [string, string]; instant: string; status: "waiting" | "arrived" };

export function WorkList({ rows, onOpen }: { rows: WorkRow[]; onOpen: (row: WorkRow) => void }) {
  const { t, locale } = useLocale();
  const [filter, setFilter] = useState<"all" | WorkRow["status"]>("all");
  const [page, setPage] = useState(0);
  const matches = rows.filter((row) => filter === "all" || row.status === filter);
  const activePage = Math.min(page, Math.max(0, Math.ceil(matches.length / 2) - 1));
  const name = (row: WorkRow) => row.names[locale === "ar-EG" ? 1 : 0];
  const action = (row: WorkRow, variant: string) => <button type="button" data-work-row={row.id}
    aria-label={`${t.edit} · ${name(row)}`} onClick={() => onOpen(row)} key={variant}>
    {t.edit}<ArrowUpRight className="cd-direction-icon" size={14} aria-hidden="true" />
  </button>;
  const visible = matches.slice(activePage * 2, activePage * 2 + 2);
  return <>
    <div className="cd-section-top"><h2 id="desk-agenda" tabIndex={-1}>{t.agenda}</h2>
      <div className="cd-mode" role="group" aria-label={t.status}>
        {(["all", "waiting", "arrived"] as const).map((kind) => <button key={kind} type="button" aria-pressed={kind === filter}
          onClick={() => { setFilter(kind); setPage(0); }}>{kind === "all" ? t.agenda : t[kind]}</button>)}
      </div>
    </div>
    {visible.length ? <>
      <table className="cd-table" aria-labelledby="desk-agenda">
        <thead><tr><th scope="col">{t.name}</th><th scope="col">{t.time}</th><th scope="col">{t.status}</th><th scope="col">{t.actions}</th></tr></thead>
        <tbody>{visible.map((row) => <tr key={row.id} data-row={row.id}>
          <th scope="row"><bdi>{name(row)}</bdi></th><td><bdi>{formatTime(locale, row.instant)}</bdi></td>
          <td><span className="cd-work-status">{t[row.status]}</span></td><td>{action(row, "table")}</td>
        </tr>)}</tbody>
      </table>
      <ul className="cd-compact-list" aria-labelledby="desk-agenda">{visible.map((row) => <li key={row.id}>
        <p><strong><bdi>{name(row)}</bdi></strong><span className="cd-work-status">{t[row.status]}</span></p>
        <p><bdi>{formatTime(locale, row.instant)}</bdi>{action(row, "list")}</p>
      </li>)}</ul>
    </> : <p role="status">{t.empty}</p>}
    {matches.length > 2 && <nav className="cd-mode" aria-label={t.agenda}>
      {Array.from({ length: Math.ceil(matches.length / 2) }, (_, index) =>
        <button key={index} type="button" aria-current={activePage === index ? "page" : undefined}
          onClick={() => setPage(index)}>{formatNumber(locale, index + 1)}</button>)}
    </nav>}
  </>;
}
