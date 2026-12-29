import { useRef, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import { bookingApi, BookingApiError, type VisitReceipt } from "./api";
import { bookingCopy, formatVisitDateTime, formatVisitFee, pickLabel } from "./messages";

export interface CancelVisitProps {
  visit: VisitReceipt;
  csrf: string;
  onCancelled: (updated: VisitReceipt) => void;
  onBack: () => void;
}

const REASONS = ["patient_change", "found_earlier", "feeling_better", "other_reason"] as const;

export function CancelVisit({ visit, csrf, onCancelled, onBack }: CancelVisitProps) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const keepBtnRef = useRef<HTMLButtonElement>(null);

  const [reason, setReason] = useState<(typeof REASONS)[number]>("patient_change");
  const [policyVersion, setPolicyVersion] = useState<number>(visit.current_clinic_policy_version ?? visit.policy_version);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<"idle" | "stale" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const [cancelKey, setCancelKey] = useState(() => crypto.randomUUID());

  async function commitCancel() {
    if (busy) return;
    setBusy(true);
    setPhase("idle");
    setErrorMsg("");
    try {
      const result = await bookingApi.cancel(
        visit.clinic_id,
        visit.branch_id,
        visit.id,
        { reason_code: reason, expected_policy_version: policyVersion },
        locale,
        csrf,
        visit.version,
        cancelKey,
      );
      setConfirmOpen(false);
      onCancelled(result.receipt);
    } catch (caught) {
      setConfirmOpen(false);
      if (caught instanceof BookingApiError && caught.code === "terms_changed" && caught.currentTerms) {
        setPolicyVersion(caught.currentTerms.policy_version);
        setCancelKey(crypto.randomUUID());
        setPhase("stale");
      } else {
        setErrorMsg(caught instanceof BookingApiError ? caught.message : copy.unavailable);
        setPhase("error");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="bk-card" aria-labelledby="bk-cancel-h1">
      <div className="bk-header">
        <h1 id="bk-cancel-h1">{copy.cancelTitle}</h1>
        <p className="bk-lead">{copy.cancelLead}</p>
      </div>

      {phase === "stale" && (
        <Feedback phase="stale" title={copy.policyChangedCancel} description={`${copy.policyVersion}: v${policyVersion}`} />
      )}
      {phase === "error" && <Feedback phase="error" title={errorMsg || copy.unavailable} />}

      <dl className="bk-facts">
        <div>
          <dt>{copy.reference}</dt>
          <dd>
            <span className="bk-ref">
              <bdi dir="ltr">{visit.public_reference}</bdi>
            </span>
          </dd>
        </div>
        <div>
          <dt>{copy.doctor}</dt>
          <dd>{pickLabel(visit.doctor_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.dateTime}</dt>
          <dd>{formatVisitDateTime(visit.starts_at, locale)}</dd>
        </div>
        <div>
          <dt>{copy.fee}</dt>
          <dd>{formatVisitFee(visit.amount_minor, locale)}</dd>
        </div>
        <div>
          <dt>{copy.policyVersion}</dt>
          <dd>v{policyVersion}</dd>
        </div>
      </dl>

      <fieldset className="bk-fieldset">
        <legend>{copy.reasonLegend}</legend>
        {REASONS.map((code) => (
          <label key={code} className="bk-radio">
            <input
              type="radio"
              name="cancel_reason"
              value={code}
              checked={reason === code}
              onChange={() => setReason(code)}
            />
            <span>{copy.reasons[code]}</span>
          </label>
        ))}
      </fieldset>

      <div className="bk-actions">
        <Button type="button" onClick={() => setConfirmOpen(true)} disabled={busy}>
          {copy.openCancelDialog}
        </Button>
        <Button type="button" variant="secondary" onClick={onBack} disabled={busy}>
          {copy.backToVisit}
        </Button>
      </div>

      <Dialog
        open={confirmOpen}
        title={copy.cancelDialogTitle}
        description={copy.cancelDialogDesc}
        closeLabel={locale === "ar-EG" ? "إغلاق" : "Close"}
        onClose={() => setConfirmOpen(false)}
        initialFocus={() => keepBtnRef.current}
      >
        <div className="bk-actions">
          <Button
            ref={keepBtnRef}
            type="button"
            variant="secondary"
            onClick={() => setConfirmOpen(false)}
            disabled={busy}
          >
            {copy.keepVisit}
          </Button>
          <Button type="button" variant="danger" onClick={commitCancel} disabled={busy}>
            {busy ? copy.submitting : copy.confirmCancelBtn}
          </Button>
        </div>
      </Dialog>
    </section>
  );
}
