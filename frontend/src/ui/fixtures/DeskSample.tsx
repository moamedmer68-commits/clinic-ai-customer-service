import { useRef, useState } from "react";
import { Button, Field } from "../controls/Inputs";
import { formatFee, formatNumber } from "../locale/format";
import { useLocale } from "../locale/LocaleProvider";
import { visitCount } from "../locale/messages";
import { Dialog } from "../overlays/Dialog";
import { WorkList, type WorkRow } from "../work/WorkList";
import type { Branch } from "./state";

const samples: Record<Branch, WorkRow[]> = {
  a: [
    { id: "garden-01", names: ["Salma Adel", "سلمى عادل"], instant: "2030-12-14T09:30:00+02:00", status: "waiting" },
    { id: "garden-02", names: ["Khaled Mostafa", "خالد مصطفى"], instant: "2030-12-14T10:00:00+02:00", status: "arrived" },
    { id: "garden-03", names: ["Dina Samir", "دينا سمير"], instant: "2030-12-14T10:30:00+02:00", status: "waiting" },
  ],
  b: [
    { id: "river-01", names: ["Omar Hassan", "عمر حسن"], instant: "2030-12-14T09:30:00+02:00", status: "waiting" },
    { id: "river-02", names: ["Lina Mahmoud", "لينا محمود"], instant: "2030-12-14T10:00:00+02:00", status: "arrived" },
  ],
};

export function DeskSample({ branch }: { branch: Branch }) {
  const { t, locale } = useLocale();
  const [rows, setRows] = useState(samples[branch]);
  const [row, setRow] = useState<WorkRow>();
  const [draft, setDraft] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [discard, setDiscard] = useState(false);
  const [notice, setNotice] = useState(false);
  const trigger = useRef<string>();
  const errorRef = useRef<HTMLAnchorElement>(null);
  const count = useRef(0);
  function dismiss() {
    setRow(undefined);
    setDraft("");
    setDiscard(false);
    setInvalid(false);
  }
  function close() {
    if (discard) setDiscard(false);
    else if (draft.trim()) setDiscard(true);
    else dismiss();
  }
  function restore() {
    const actions = Array.from(document.querySelectorAll<HTMLElement>("[data-work-row]"))
      .filter((button) => button.getClientRects().length > 0);
    return actions.find((button) => button.dataset.workRow === trigger.current) ?? actions[count.current] ??
      document.getElementById("desk-agenda");
  }
  return <>
    <section className="cd-panel cd-work-list" aria-labelledby="desk-agenda" data-density="compact">
      <p className="cd-work-count">{visitCount(locale, rows.length)}</p>
      <WorkList rows={rows} onOpen={(selected) => {
        trigger.current = selected.id;
        count.current = Array.from(document.querySelectorAll<HTMLElement>("[data-work-row]"))
          .filter((button) => button.getClientRects().length > 0).findIndex((button) => button.dataset.workRow === selected.id);
        setRow(selected);
      }} />
      {notice && <p role="status">{t.saved}</p>}
    </section>
    <div className="cd-desk-aside">
      <section className="cd-panel"><h2>{t.queue}</h2><p><bdi>{formatNumber(locale, branch === "a" ? 41 : 12)}</bdi> · {t.next}</p></section>
      <details className="cd-panel"><summary>{t.evidence}</summary><p><bdi translate="no">{branch === "a" ? "CD-EV-081" : "CD-EV-082"}</bdi></p></details>
      <details className="cd-panel"><summary>{t.balance}</summary><p><bdi>{formatFee(locale, 0)}</bdi></p></details>
    </div>
    <Dialog open={row !== undefined} title={t.details} closeLabel={t.close} onClose={close} returnFocus={restore}>
      {row && <p><bdi>{row.names[locale === "ar-EG" ? 1 : 0]}</bdi></p>}
      {discard ? <div><p role="status">{t.discardQuestion}</p>
        <Button onClick={() => setDiscard(false)}>{t.keep}</Button> <Button variant="danger" onClick={dismiss}>{t.discard}</Button>
      </div> : <form className="cd-form" noValidate onSubmit={(event) => {
        event.preventDefault();
        if (!draft.trim()) {
          setInvalid(true);
          requestAnimationFrame(() => errorRef.current?.focus());
          return;
        }
        setDraft(""); setNotice(true); setRow(undefined); setInvalid(false);
      }}>
        {invalid && <a className="cd-error-summary" ref={errorRef} href="#shell-note" onClick={(event) => {
          event.preventDefault();
          document.getElementById("shell-note")?.focus();
        }}>{t.formError} · {t.noteError}</a>}
        <Field label={t.notes} error={invalid ? t.noteError : undefined} hint={t.fieldHelp}>
          <textarea id="shell-note" name="visit-note" autoComplete="off" value={draft} onChange={(event) => setDraft(event.target.value)} />
        </Field>
        <div className="cd-review-actions">
          <Button type="submit">{t.save}</Button>
          <Button type="button" variant="quiet" onClick={() => { setRows(rows.filter((entry) => entry.id !== row?.id)); setDraft(""); setRow(undefined); setInvalid(false); }}>{t.remove}</Button>
        </div>
      </form>}
    </Dialog>
  </>;
}
