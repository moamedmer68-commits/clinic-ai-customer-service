import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Slot } from "../scheduling/api";
import { termsBodyFromSlot, type TermsSnapshot, type VisitReceipt } from "../booking/api";
import { bookingApi, BookingApiError, type PatientProfile } from "./api";
import { formatCairoDateTime, formatCairoFee, pickLabel, portalCopy } from "./messages";
import {
  clearGuestSelection,
  clearPendingOp,
  savePendingOp,
  type GuestSelection,
} from "./state";

export interface PatientReviewProps {
  profile: PatientProfile;
  csrf: string;
  selection: GuestSelection | null;
  onConfirmed: (receipt: VisitReceipt) => void;
  onChooseAnother: (clinicId: string, branchId: string, serviceId: string, day: string) => void;
  onOpenVisits: () => void;
  onOpenHelp: () => void;
}

type ChangeNotice = {
  oldFeeMinor: number;
  newFeeMinor: number;
  oldPolicy: number;
  newPolicy: number;
};

export function PatientReview({
  profile,
  csrf,
  selection,
  onConfirmed,
  onChooseAnother,
  onOpenVisits,
  onOpenHelp,
}: PatientReviewProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const agreeId = useId();
  const errId = useId();
  const checkboxRef = useRef<HTMLInputElement>(null);
  const changedAlertRef = useRef<HTMLDivElement>(null);

  const [checkingLive, setCheckingLive] = useState(Boolean(selection));
  const [slotUnavailable, setSlotUnavailable] = useState(false);
  const [liveSlot, setLiveSlot] = useState<Slot | null>(selection?.observedSlot ?? null);
  const liveSlotRef = useRef<Slot | null>(selection?.observedSlot ?? null);
  const [branchLabels, setBranchLabels] = useState(selection?.branchLabels);
  const [doctorLabels, setDoctorLabels] = useState(selection?.doctorLabels);
  const [serviceLabels, setServiceLabels] = useState(selection?.serviceLabels);
  const [changeNotice, setChangeNotice] = useState<ChangeNotice | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<"idle" | "error" | "timeout">("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID());
  const [holdKey, setHoldKey] = useState(() => crypto.randomUUID());

  // Always re-fetch live availability & fee for the authenticated subject on mount or locale switch!
  useEffect(() => {
    if (!selection) {
      setCheckingLive(false);
      return;
    }
    const controller = new AbortController();
    setCheckingLive(true);
    setSlotUnavailable(false);
    bookingApi
      .slots(
        selection.clinicId,
        selection.branchId,
        selection.serviceId,
        selection.day,
        selection.day,
        locale,
        controller.signal,
      )
      .then((res) => {
        setBranchLabels(res.branch_labels ?? selection.branchLabels);
        setServiceLabels(res.service_labels ?? selection.serviceLabels);
        const found = res.items.find((item) => item.id === selection.slotId);
        if (!found) {
          setSlotUnavailable(true);
          return;
        }
        setDoctorLabels(found.doctor_labels ?? res.doctor_labels ?? selection.doctorLabels);
        const baseline = liveSlotRef.current ?? selection.observedSlot;
        if (
          baseline.amount_minor !== found.amount_minor ||
          baseline.policy_version !== found.policy_version ||
          baseline.price_version !== found.price_version
        ) {
          setChangeNotice({
            oldFeeMinor: baseline.amount_minor,
            newFeeMinor: found.amount_minor,
            oldPolicy: baseline.policy_version,
            newPolicy: found.policy_version,
          });
          setAgreed(false);
          setTouched(false);
          setIdempotencyKey(crypto.randomUUID());
          setHoldKey(crypto.randomUUID());
          queueMicrotask(() => changedAlertRef.current?.focus());
        }
        liveSlotRef.current = found;
        setLiveSlot(found);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setPhase("error");
          setErrorMsg(copy.unavailable);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setCheckingLive(false);
      });
    return () => controller.abort();
  }, [selection, locale, copy.unavailable]);

  function applyServerTermsUpdate(terms?: TermsSnapshot) {
    if (!terms || !liveSlot) return;
    const updatedFee = terms.amount_minor ?? liveSlot.amount_minor;
    const updatedPol = terms.policy_version ?? liveSlot.policy_version;
    setChangeNotice({
      oldFeeMinor: liveSlot.amount_minor,
      newFeeMinor: updatedFee,
      oldPolicy: liveSlot.policy_version,
      newPolicy: updatedPol,
    });
    const nextSlot: Slot = {
      ...liveSlot,
      id: terms.slot_id ?? liveSlot.id,
      slot_version: terms.slot_version ?? liveSlot.slot_version,
      starts_at: terms.starts_at ?? liveSlot.starts_at,
      ends_at: terms.ends_at ?? liveSlot.ends_at,
      pricing_id: terms.pricing_id ?? liveSlot.pricing_id,
      price_version: terms.price_version ?? liveSlot.price_version,
      amount_minor: updatedFee,
      currency: terms.currency ?? liveSlot.currency,
      policy_version: updatedPol,
    };
    liveSlotRef.current = nextSlot;
    setLiveSlot(nextSlot);
    setAgreed(false);
    setTouched(false);
    setIdempotencyKey(crypto.randomUUID());
    setHoldKey(crypto.randomUUID());
    queueMicrotask(() => changedAlertRef.current?.focus());
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !selection || !liveSlot) return;
    setTouched(true);
    if (!agreed) {
      checkboxRef.current?.focus();
      return;
    }
    setBusy(true);
    setPhase("idle");
    setErrorMsg("");

    const opPayload = {
      ownerUserId: profile.user.id,
      clinicId: selection.clinicId,
      branchId: selection.branchId,
      slotId: liveSlot.id,
      operation: "booking_create" as const,
      idempotencyKey,
      startsAt: liveSlot.starts_at,
      amountMinor: liveSlot.amount_minor,
      clinicLabels: selection.clinicLabels,
      branchLabels,
      doctorLabels,
      serviceLabels,
      createdAt: new Date().toISOString(),
    };

    try {
      const body = termsBodyFromSlot(liveSlot, selection.serviceId, "online");
      const result = await bookingApi.book(
        selection.clinicId,
        selection.branchId,
        body,
        locale,
        csrf,
        idempotencyKey,
      );
      clearPendingOp();
      clearGuestSelection();
      onConfirmed(result.receipt);
    } catch (caught) {
      if (caught instanceof BookingApiError) {
        if (caught.code === "terms_changed") {
          applyServerTermsUpdate(caught.currentTerms);
        } else if (caught.status >= 500) {
          savePendingOp(opPayload);
          setPhase("timeout");
        } else {
          setErrorMsg(caught.message);
          setPhase("error");
        }
      } else {
        // Network drop or timeout: keep original idempotency key bound to active subject!
        savePendingOp(opPayload);
        setPhase("timeout");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleLookup() {
    if (busy || !selection) return;
    setBusy(true);
    try {
      const found = await bookingApi.lookup(
        selection.clinicId,
        selection.branchId,
        "booking_create",
        idempotencyKey,
        locale,
        csrf,
      );
      clearPendingOp();
      clearGuestSelection();
      onConfirmed(found.receipt);
    } catch (caught) {
      if (caught instanceof BookingApiError && caught.status === 404) {
        setPhase("timeout");
      } else {
        setErrorMsg(caught instanceof BookingApiError ? caught.message : copy.unavailable);
        setPhase("error");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleDeposit() {
    if (!selection || !liveSlot || busy) return;
    setTouched(true);
    if (!agreed) {
      checkboxRef.current?.focus();
      return;
    }
    setBusy(true);
    setPhase("idle");
    setErrorMsg("");
    try {
      const result = await bookingApi.hold(
        selection.clinicId, selection.branchId, termsBodyFromSlot(liveSlot, selection.serviceId, "online"),
        locale, csrf, holdKey,
      );
      location.assign(`/visits/${encodeURIComponent(result.receipt.id)}/pay?lang=${locale}`);
    } catch (caught) {
      if (caught instanceof BookingApiError && caught.code === "terms_changed") {
        applyServerTermsUpdate(caught.currentTerms);
      } else {
        setErrorMsg(caught instanceof BookingApiError ? caught.message : copy.unavailable);
        setPhase("error");
      }
    } finally {
      setBusy(false);
    }
  }

  if (!selection || !liveSlot) {
    return (
      <section className="pp-card" aria-labelledby="pp-empty-review-h1">
        <h1 id="pp-empty-review-h1">{copy.selectAgainTitle}</h1>
        <Feedback
          phase="empty"
          title={copy.selectAgainTitle}
          description={copy.selectAgainDesc}
          action={
            <Button type="button" onClick={onOpenVisits}>
              {copy.openMyVisits}
            </Button>
          }
        />
      </section>
    );
  }

  if (slotUnavailable) {
    return (
      <section className="pp-card" aria-labelledby="pp-expired-slot-h1">
        <h1 id="pp-expired-slot-h1">{copy.slotExpiredTitle}</h1>
        <Feedback
          phase="expired"
          title={copy.slotExpiredTitle}
          description={copy.slotExpiredDesc}
          action={
            <Button
              type="button"
              onClick={() => onChooseAnother(selection.clinicId, selection.branchId, selection.serviceId, selection.day)}
            >
              {copy.chooseAnotherTime}
            </Button>
          }
        />
      </section>
    );
  }

  const showAgreeError = touched && !agreed;

  return (
    <section className="pp-card" aria-labelledby="pp-b02-h1">
      <div className="pp-header">
        <h1 id="pp-b02-h1">{copy.reviewTitle}</h1>
        <p className="pp-lead">{copy.reviewLead}</p>
      </div>

      {checkingLive && <Feedback phase="loading" title={copy.recheckingTerms} />}

      {changeNotice && (
        <div ref={changedAlertRef} tabIndex={-1} className="pp-alert-focus" role="alert">
          <Feedback
            phase="stale"
            title={copy.feeChangedTitle}
            description={copy.feeChangedDesc(
              formatCairoFee(changeNotice.oldFeeMinor, locale),
              formatCairoFee(changeNotice.newFeeMinor, locale),
              changeNotice.oldPolicy,
              changeNotice.newPolicy,
            )}
            announce={false}
          />
        </div>
      )}

      {phase === "error" && <Feedback phase="error" title={errorMsg || copy.unavailable} />}

      {phase === "timeout" && (
        <Feedback
          phase="unknown"
          title={copy.timeoutTitle}
          description={copy.timeoutDesc}
          action={
            <div className="pp-actions">
              <Button type="button" onClick={handleLookup} disabled={busy}>
                {copy.checkStatus}
              </Button>
              <Button type="button" variant="secondary" onClick={onOpenVisits} disabled={busy}>
                {copy.openMyVisits}
              </Button>
              <Button type="button" variant="secondary" onClick={onOpenHelp} disabled={busy}>
                {copy.contactSupport}
              </Button>
            </div>
          }
        />
      )}

      <dl className="bk-facts">
        <div>
          <dt>{copy.beneficiary}</dt>
          <dd>{profile.user.display_name}</dd>
        </div>
        {selection.clinicLabels && (
          <div>
            <dt>{copy.clinic}</dt>
            <dd>{pickLabel(selection.clinicLabels, locale)}</dd>
          </div>
        )}
        <div>
          <dt>{copy.branch}</dt>
          <dd>{pickLabel(branchLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.doctor}</dt>
          <dd>{pickLabel(doctorLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.service}</dt>
          <dd>{pickLabel(serviceLabels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.dateTime}</dt>
          <dd>{formatCairoDateTime(liveSlot.starts_at, locale)}</dd>
        </div>
        <div>
          <dt>{copy.fee}</dt>
          <dd>{formatCairoFee(liveSlot.amount_minor, locale)}</dd>
        </div>
        <div>
          <dt>{copy.policyVersion}</dt>
          <dd>v{liveSlot.policy_version}</dd>
        </div>
      </dl>

      {phase !== "timeout" && (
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
              <span>{copy.agreeTerms}</span>
            </label>
            {showAgreeError && (
              <p id={errId} className="bk-field-error" role="status">
                {copy.agreeRequired}
              </p>
            )}
          </div>

          <div className="pp-actions">
            <Button type="submit" disabled={busy || checkingLive}>
              {busy ? copy.confirming : copy.confirmBooking}
            </Button>
            {import.meta.env.VITE_SANDBOX_PAYMENTS_ENABLED === "1" && liveSlot.amount_minor > 0 && (
              <Button type="button" variant="secondary" disabled={busy || checkingLive} onClick={() => void handleDeposit()}>
                {locale === "ar-EG" ? "ادفع عربون تجريبي" : "Pay a sandbox deposit"}
              </Button>
            )}
            <Button
              type="button"
              variant="secondary"
              disabled={busy}
              onClick={() => onChooseAnother(selection.clinicId, selection.branchId, selection.serviceId, selection.day)}
            >
              {copy.changeTime}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
