import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Slot } from "../scheduling/api";
import { bookingApi, BookingApiError, type VisitReceipt } from "./api";
import { bookingCopy, formatVisitDateTime, formatVisitFee, pickLabel } from "./messages";

export interface MoveVisitProps {
  visit: VisitReceipt;
  csrf: string;
  onMoved: (successor: VisitReceipt) => void;
  onBack: () => void;
}

export function MoveVisit({ visit, csrf, onMoved, onBack }: MoveVisitProps) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const agreeId = useId();
  const errId = useId();
  const checkboxRef = useRef<HTMLInputElement>(null);

  const visitDay = visit.starts_at.slice(0, 10);
  const [options, setOptions] = useState<Slot[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [preservedNotice, setPreservedNotice] = useState(false);
  const [moveKey, setMoveKey] = useState(() => crypto.randomUUID());

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    bookingApi
      .slots(visit.clinic_id, visit.branch_id, visit.service_id, visitDay, visitDay, locale, controller.signal)
      .then((res) => {
        const alternatives = res.items.filter((s) => s.id !== visit.slot_id);
        setOptions(alternatives);
        setSelectedId((prev) => (alternatives.some((s) => s.id === prev) ? prev : alternatives[0]?.id ?? ""));
      })
      .catch(() => {
        if (!controller.signal.aborted) setOptions([]);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [visit.clinic_id, visit.branch_id, visit.service_id, visit.slot_id, visitDay, locale]);

  const target = options.find((item) => item.id === selectedId);
  const showAgreeError = touched && !agreed;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !target) return;
    setTouched(true);
    if (!agreed) {
      checkboxRef.current?.focus();
      return;
    }
    setBusy(true);
    setError("");
    setPreservedNotice(false);
    try {
      const result = await bookingApi.reschedule(
        visit.clinic_id,
        visit.branch_id,
        visit.id,
        {
          target_slot_id: target.id,
          doctor_id: target.doctor_id,
          service_id: visit.service_id,
          expected_slot_version: target.slot_version,
          expected_starts_at: target.starts_at,
          expected_pricing_id: target.pricing_id,
          expected_price_version: target.price_version,
          expected_amount_minor: target.amount_minor,
          expected_currency: target.currency,
          expected_policy_version: target.policy_version,
          agreed_to_terms: true,
          reason_code: "visit_rescheduled",
        },
        locale,
        csrf,
        visit.version,
        moveKey,
      );
      onMoved(result.receipt);
    } catch (caught) {
      setPreservedNotice(true);
      setMoveKey(crypto.randomUUID());
      setError(caught instanceof BookingApiError ? caught.message : copy.unavailable);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="bk-card" aria-labelledby="bk-move-h1">
      <div className="bk-header">
        <h1 id="bk-move-h1">{copy.moveTitle}</h1>
        <p className="bk-lead">{copy.moveLead}</p>
      </div>

      {error && (
        <Feedback
          phase="error"
          title={error}
          description={preservedNotice ? copy.movePreserved : undefined}
        />
      )}

      <div className="bk-compare">
        <div className="bk-card">
          <h2>{copy.currentVisit}</h2>
          <dl className="bk-facts">
            <div>
              <dt>{copy.dateTime}</dt>
              <dd>{formatVisitDateTime(visit.starts_at, locale)}</dd>
            </div>
            <div>
              <dt>{copy.fee}</dt>
              <dd>{formatVisitFee(visit.amount_minor, locale)}</dd>
            </div>
          </dl>
        </div>

        <div className="bk-card">
          <h2>{copy.newVisit}</h2>
          {target ? (
            <dl className="bk-facts">
              <div>
                <dt>{copy.dateTime}</dt>
                <dd>{formatVisitDateTime(target.starts_at, locale)}</dd>
              </div>
              <div>
                <dt>{copy.fee}</dt>
                <dd>{formatVisitFee(target.amount_minor, locale)}</dd>
              </div>
            </dl>
          ) : (
            <p className="bk-lead">{loading ? copy.loading : copy.noMoveSlots}</p>
          )}
        </div>
      </div>

      <form className="bk-form" onSubmit={handleSubmit} noValidate>
        {options.length > 0 && (
          <fieldset className="bk-fieldset">
            <legend>{copy.chooseNewTime}</legend>
            {options.map((slot) => (
              <label key={slot.id} className="bk-radio">
                <input
                  type="radio"
                  name="target_slot_id"
                  value={slot.id}
                  checked={selectedId === slot.id}
                  onChange={() => setSelectedId(slot.id)}
                />
                <span>
                  {formatVisitDateTime(slot.starts_at, locale)} · {formatVisitFee(slot.amount_minor, locale)} (
                  {pickLabel(visit.branch_labels, locale)})
                </span>
              </label>
            ))}
          </fieldset>
        )}

        <div>
          <label className="bk-check" htmlFor={agreeId}>
            <input
              ref={checkboxRef}
              id={agreeId}
              name="agreed_to_move"
              type="checkbox"
              checked={agreed}
              aria-invalid={showAgreeError ? "true" : "false"}
              aria-describedby={showAgreeError ? errId : undefined}
              onChange={(event) => setAgreed(event.target.checked)}
              onBlur={() => setTouched(true)}
            />
            <span>{copy.agreeLabel}</span>
          </label>
          {showAgreeError && (
            <p id={errId} className="bk-field-error" role="status">
              {copy.agreeRequired}
            </p>
          )}
        </div>

        <div className="bk-actions">
          <Button type="submit" disabled={busy || !target}>
            {busy ? copy.submitting : copy.confirmMove}
          </Button>
          <Button type="button" variant="secondary" onClick={onBack} disabled={busy}>
            {copy.backToVisit}
          </Button>
        </div>
      </form>
    </section>
  );
}
