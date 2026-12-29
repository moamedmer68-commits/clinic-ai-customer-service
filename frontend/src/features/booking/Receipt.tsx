import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { VisitReceipt } from "./api";
import { bookingCopy, formatVisitDateTime, formatVisitFee, pickLabel } from "./messages";

export interface ReceiptProps {
  visit: VisitReceipt;
  onManage: () => void;
  onMove: () => void;
  onCancel: () => void;
}

export function Receipt({ visit, onManage, onMove, onCancel }: ReceiptProps) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const effectiveStatus = visit.current_status ?? visit.status;

  return (
    <section className="bk-card" aria-labelledby="bk-receipt-h1">
      <div className="bk-header">
        <h1 id="bk-receipt-h1">{copy.receiptTitle}</h1>
        <p className="bk-lead">{copy.receiptLead}</p>
      </div>

      <Feedback
        phase={effectiveStatus === "confirmed" ? "success" : "notice"}
        title={copy.statuses[effectiveStatus]}
      />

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
          <dt>{copy.status}</dt>
          <dd>
            <span className="bk-badge" data-status={effectiveStatus}>
              {copy.statuses[effectiveStatus]}
            </span>
          </dd>
        </div>
        <div>
          <dt>{copy.clinic}</dt>
          <dd>{pickLabel(visit.clinic_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.branch}</dt>
          <dd>{pickLabel(visit.branch_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.doctor}</dt>
          <dd>{pickLabel(visit.doctor_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.service}</dt>
          <dd>{pickLabel(visit.service_labels, locale)}</dd>
        </div>
        <div>
          <dt>{copy.dateTime}</dt>
          <dd>{formatVisitDateTime(visit.starts_at, locale)}</dd>
        </div>
        <div>
          <dt>{copy.fee}</dt>
          <dd>{formatVisitFee(visit.amount_minor, locale)}</dd>
        </div>
      </dl>

      <div className="bk-actions">
        <Button type="button" onClick={onManage}>
          {copy.manageVisit}
        </Button>
        {visit.permitted_actions.includes("reschedule") && (
          <Button type="button" variant="secondary" onClick={onMove}>
            {copy.moveVisit}
          </Button>
        )}
        {visit.permitted_actions.includes("cancel") && (
          <Button type="button" variant="secondary" onClick={onCancel}>
            {copy.cancelVisit}
          </Button>
        )}
      </div>
    </section>
  );
}
