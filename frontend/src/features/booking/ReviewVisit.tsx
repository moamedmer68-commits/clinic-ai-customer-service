import { useId, useRef, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Slot } from "../scheduling/api";
import { bookingApi, BookingApiError, termsBodyFromSlot, type TermsSnapshot, type VisitReceipt } from "./api";
import { bookingCopy, formatVisitDateTime, formatVisitFee, pickLabel } from "./messages";
import type { Labels } from "../workplace-grants/api";

export interface ReviewProps {
  clinicId: string;
  branchId: string;
  serviceId: string;
  csrf: string;
  clinicLabels?: Labels;
  branchLabels?: Labels;
  doctorLabels?: Labels;
  serviceLabels?: Labels;
  slot: Slot;
  heldVisit?: VisitReceipt;
  onConfirmed: (receipt: VisitReceipt) => void;
}

export function ReviewVisit({
  clinicId,
  branchId,
  serviceId,
  csrf,
  clinicLabels,
  branchLabels,
  doctorLabels,
  serviceLabels,
  slot,
  heldVisit,
  onConfirmed,
}: ReviewProps) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const agreeId = useId();
  const errId = useId();
  const checkboxRef = useRef<HTMLInputElement>(null);

  const [currentSlot, setCurrentSlot] = useState<Slot>(slot);
  const [hold, setHold] = useState<VisitReceipt | undefined>(heldVisit);
  const [agreed, setAgreed] = useState(false);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<"idle" | "expired" | "stale" | "error" | "unknown">("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const [pendingKey, setPendingKey] = useState(() => crypto.randomUUID());

  function applyUpdatedTerms(terms?: TermsSnapshot) {
    if (!terms) return;
    setCurrentSlot((prev) => ({
      ...prev,
      id: terms.slot_id ?? prev.id,
      slot_version: terms.slot_version ?? prev.slot_version,
      starts_at: terms.starts_at ?? prev.starts_at,
      ends_at: terms.ends_at ?? prev.ends_at,
      pricing_id: terms.pricing_id ?? prev.pricing_id,
      price_version: terms.price_version ?? prev.price_version,
      amount_minor: terms.amount_minor ?? prev.amount_minor,
      currency: terms.currency ?? prev.currency,
      policy_version: terms.policy_version ?? prev.policy_version,
    }));
    setPendingKey(crypto.randomUUID());
    setAgreed(false);
    setTouched(false);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setTouched(true);
    if (!agreed) {
      checkboxRef.current?.focus();
      return;
    }
    setBusy(true);
    setPhase("idle");
    setErrorMsg("");
    try {
      const body = termsBodyFromSlot(currentSlot, serviceId, "online");
      const result = hold
        ? await bookingApi.confirmHold(
            clinicId,
            branchId,
            hold.id,
            {
              doctor_id: body.doctor_id,
              service_id: body.service_id,
              expected_slot_version: body.expected_slot_version,
              expected_starts_at: body.expected_starts_at,
              expected_pricing_id: body.expected_pricing_id,
              expected_price_version: body.expected_price_version,
              expected_amount_minor: body.expected_amount_minor,
              expected_currency: body.expected_currency,
              expected_policy_version: body.expected_policy_version,
              agreed_to_terms: true,
            },
            locale,
            csrf,
            hold.version,
            pendingKey,
          )
        : await bookingApi.book(clinicId, branchId, body, locale, csrf, pendingKey);
      onConfirmed(result.receipt);
    } catch (caught) {
      if (caught instanceof BookingApiError) {
        if (caught.status === 410) {
          setHold(undefined);
          applyUpdatedTerms(caught.currentTerms);
          setPhase("expired");
        } else if (caught.code === "terms_changed") {
          applyUpdatedTerms(caught.currentTerms);
          setPhase("stale");
        } else {
          setErrorMsg(caught.message);
          setPhase("error");
        }
      } else {
        setPhase("unknown");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleLookup() {
    if (busy) return;
    setBusy(true);
    try {
      const op = hold ? "booking_confirm" : "booking_create";
      const found = await bookingApi.lookup(clinicId, branchId, op, pendingKey, locale, csrf);
      onConfirmed(found.receipt);
    } catch (caught) {
      setErrorMsg(caught instanceof BookingApiError ? caught.message : copy.unavailable);
      setPhase("error");
    } finally {
      setBusy(false);
    }
  }

  const showAgreeError = touched && !agreed;

  return (
    <section className="bk-card" aria-labelledby="bk-review-h1">
      <div className="bk-header">
        <h1 id="bk-review-h1">{copy.reviewTitle}</h1>
        <p className="bk-lead">{copy.reviewLead}</p>
      </div>

      {hold && (
        <Feedback
          phase="pending"
          title={copy.holdNotice}
          description={
            hold.hold_expires_at
              ? `${copy.holdExpires}: ${formatVisitDateTime(hold.hold_expires_at, locale)}`
              : undefined
          }
        />
      )}

      {phase === "expired" && (
        <Feedback phase="expired" title={copy.holdExpiredTitle} description={copy.holdExpiredDesc} />
      )}
      {phase === "stale" && (
        <Feedback phase="stale" title={copy.termsChangedTitle} description={copy.termsChangedDesc} />
      )}
      {phase === "error" && <Feedback phase="error" title={errorMsg || copy.unavailable} />}
      {phase === "unknown" && (
        <Feedback
          phase="unknown"
          title={copy.lostResponseHint}
          action={
            <Button type="button" variant="secondary" onClick={handleLookup} disabled={busy}>
              {copy.checkStatus}
            </Button>
          }
        />
      )}

      <dl className="bk-facts">
        <div>
          <dt>{copy.clinic}</dt>
          <dd>{pickLabel(clinicLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.branch}</dt>
          <dd>{pickLabel(branchLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.doctor}</dt>
          <dd>{pickLabel(doctorLabels ?? currentSlot.doctor_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.service}</dt>
          <dd>{pickLabel(serviceLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.dateTime}</dt>
          <dd>{formatVisitDateTime(currentSlot.starts_at, locale)}</dd>
        </div>
        <div>
          <dt>{copy.fee}</dt>
          <dd>{formatVisitFee(currentSlot.amount_minor, locale)}</dd>
        </div>
        <div>
          <dt>{copy.policyVersion}</dt>
          <dd>v{currentSlot.policy_version}</dd>
        </div>
      </dl>

      <form className="bk-form" onSubmit={handleSubmit} noValidate>
        <div>
          <label className="bk-check" htmlFor={agreeId}>
            <input
              ref={checkboxRef}
              id={agreeId}
              name="agreed_to_terms"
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
          <Button type="submit" disabled={busy}>
            {busy
              ? copy.submitting
              : phase === "expired" || phase === "stale"
                ? copy.bookFresh
                : hold
                  ? copy.confirmHold
                  : copy.confirmBook}
          </Button>
          <Button type="button" variant="secondary" onClick={handleLookup} disabled={busy}>
            {copy.checkStatus}
          </Button>
        </div>
      </form>
    </section>
  );
}
