import { ArrowUpRight, CalendarClock, CircleCheck } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { Button, Field, Password, Phone } from "../controls/Inputs";
import { Feedback } from "../feedback/States";
import { useLocale } from "../locale/LocaleProvider";
import { Clinician, VisitSummary } from "../visits/VisitSummary";
import { TimeChoice } from "../visits/TimeChoice";
import { fixedNow, type Intent, type Outcome, type Review } from "./state";

type Mode = "normal" | "timeout" | "wrong" | "newTerms" | "none";
type Attempt = { review: Review; selection: string; outcome: Outcome; note?: "changed" | "noEffect" };

export function PatientSample({ alternate, onReturn, event }: {
  alternate: boolean; onReturn: () => void; event: (intent: Intent) => void;
}) {
  const { t, locale } = useLocale();
  const [response, setResponse] = useState<Mode>("normal");
  const [unknownFee, setUnknownFee] = useState(false);
  const [attempt, setAttempt] = useState<Attempt>();
  const current = useRef<Attempt>();
  const generation = useRef(0);
  const sequence = useRef(0);
  const timer = useRef<number>();
  const checking = useRef(false);
  const [confirmCount, setConfirmCount] = useState(0);
  const [checkingStatus, setCheckingStatus] = useState(false);

  function update(next?: Attempt) {
    current.current = next;
    setAttempt(next);
  }
  function abort() {
    window.clearTimeout(timer.current);
    checking.current = false;
    generation.current++;
  }
  useLayoutEffect(() => {
    if (current.current?.outcome === "pending") update({ ...current.current, outcome: "unknown" });
    setCheckingStatus(false);
    return abort;
  }, [locale]);

  function select(value: string) {
    if (current.current?.outcome === "pending" || current.current?.outcome === "unknown") return;
    abort();
    const selection = `time-${value}`;
    const review: Review = { instant: value, zone: "Africa/Cairo", currency: "EGP", amountMinor: unknownFee ? undefined : 45000,
      termsRevision: "terms-1", expiresAt: "2030-12-14T08:12:00+02:00", reference: `CD-${++sequence.current + 2400}` };
    update({ review, selection, outcome: "none" });
    event({ kind: "select", generation: generation.current, selection });
  }
  function settle(reference: string, expected: Attempt, key: number) {
    if (generation.current !== key || current.current?.review.reference !== expected.review.reference) return;
    update({ ...expected, outcome: reference === expected.review.reference ? "success" : "unknown" });
  }
  function confirm() {
    const selected = current.current;
    if (!selected || selected.outcome !== "none" || selected.review.amountMinor === undefined ||
        Date.parse(selected.review.expiresAt) <= Date.parse(fixedNow)) return;
    const key = generation.current;
    setConfirmCount((count) => count + 1);
    event({ kind: "confirm", generation: key, selection: selected.selection, termsRevision: selected.review.termsRevision });
    update({ ...selected, outcome: "pending", note: undefined });
    timer.current = window.setTimeout(() => {
      if (key !== generation.current) return;
      if (response === "newTerms") {
        update({ ...selected, outcome: "none", note: "changed", review: { ...selected.review, amountMinor: 47500,
          termsRevision: "terms-2", reference: `CD-${++sequence.current + 2400}` } });
        setResponse("normal");
      } else if (response === "none") {
        update({ ...selected, outcome: "none", note: "noEffect", review: { ...selected.review, reference: `CD-${++sequence.current + 2400}` } });
      } else {
        settle(response === "normal" ? selected.review.reference : "", selected, key);
      }
    }, 400);
  }
  function checkStatus() {
    const selected = current.current;
    if (!selected || selected.outcome !== "unknown" || checking.current) return;
    const key = generation.current;
    checking.current = true;
    setCheckingStatus(true);
    event({ kind: "checkStatus", generation: key });
    timer.current = window.setTimeout(() => {
      if (key !== generation.current) return;
      checking.current = false;
      setCheckingStatus(false);
      settle(selected.review.reference, selected, key);
    }, 250);
  }
  function cancel() {
    if (current.current?.outcome === "pending" || current.current?.outcome === "unknown") return;
    abort();
    update(undefined);
    event({ kind: "cancel", generation: generation.current });
  }
  const unresolved = attempt?.outcome === "pending" || attempt?.outcome === "unknown";
  return <>
    <div className="cd-page-top cd-headline">
      <div><h1 tabIndex={-1}>{t.titlePatient}</h1><p>{t.patientIntro}</p></div>
      <button className="cd-text-action" type="button" onClick={onReturn}>{t.discovery}<ArrowUpRight className="cd-direction-icon" size={16} aria-hidden="true" /></button>
    </div>
    <div className="cd-appointment">
      <section className="cd-panel cd-booking">
        <Clinician alternate={alternate} />
        <TimeChoice selection={attempt?.review.instant} onSelect={select} />
        <details className="cd-demo" onToggle={(event) => { if (event.currentTarget.open) event.currentTarget.scrollIntoView({ block: "nearest" }); }}>
          <summary>{t.demoControls}</summary>
          <div className="cd-demo-fields">
            <label>{t.response}<select aria-label={t.response} value={response} disabled={unresolved}
              onChange={(event) => setResponse(event.target.value as Mode)}>
              <option value="normal">{t.normal}</option><option value="timeout">{t.timeout}</option>
              <option value="wrong">{t.wrong}</option><option value="newTerms">{t.newTerms}</option><option value="none">{t.none}</option>
            </select></label>
            <label className="cd-checkbox"><input type="checkbox" checked={unknownFee} disabled={unresolved}
              onChange={(event) => {
                const missing = event.target.checked;
                setUnknownFee(missing);
                if (attempt?.outcome === "none") update({ ...attempt, review: { ...attempt.review, amountMinor: missing ? undefined : 45000 } });
              }} />{t.noCharge}</label>
            <span>{t.noSubmit} <output data-testid="intent-count">{confirmCount}</output></span>
            <Field label={t.phone} hint={t.fieldHelp}><Phone name="sample-phone" autoComplete="off" /></Field>
            <Field label={t.password} hint={t.fieldHelp}>
              <Password name="sample-password" showLabel={t.show} hideLabel={t.hide} autoComplete="off" />
            </Field>
          </div>
        </details>
      </section>
      <section aria-labelledby="shell-review" className="cd-panel cd-review">
        {attempt?.outcome === "success" ? <CircleCheck className="cd-review-icon" aria-hidden="true" /> : <CalendarClock className="cd-review-icon" aria-hidden="true" />}
        <h2 id="shell-review">{attempt?.outcome === "success" ? t.receipt : t.review}</h2>
        <p>{t.reviewIntro}</p>
        {attempt ? <>
          <VisitSummary review={attempt.review} receipt={attempt.outcome === "success"}/>
          {attempt.note && <p role="status" className="cd-notice">{t[attempt.note]}</p>}
          {attempt.outcome === "pending" && <Feedback phase="pending" title={t.pending} />}
          {attempt.outcome === "unknown" && <Feedback phase="unknown" title={t.unknown}
            action={<Button busy={checkingStatus} variant="secondary" onClick={checkStatus}>{t.check}</Button>} />}
          {attempt.outcome === "none" && <div className="cd-review-actions">
            <Button onClick={confirm} disabled={attempt.review.amountMinor === undefined}>{t.confirm}</Button>
            <Button variant="quiet" onClick={cancel}>{t.cancel}</Button>
          </div>}
          {attempt.outcome === "success" && <p role="status" className="cd-sr-only">{t.receipt}</p>}
        </> : <p className="cd-review-empty">{t.choose}</p>}
      </section>
    </div>
  </>;
}
