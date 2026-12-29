import { Printer } from "lucide-react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { VisitReceipt } from "../booking/api";
import { bookingCopy } from "../booking/messages";
import { formatCairoDateTime, formatCairoFee, pickLabel, portalCopy } from "./messages";

export interface PrintableReceiptProps {
  visit: VisitReceipt;
  onManage: () => void;
  onHome: () => void;
  onMove: () => void;
  onCancel: () => void;
}

export function PrintableReceipt({ visit, onManage, onHome, onMove, onCancel }: PrintableReceiptProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const bk = bookingCopy(locale);
  const status = visit.current_status ?? visit.status;

  return (
    <section className="pp-card" aria-labelledby="pp-b03-h1">
      <div className="pp-header">
        <h1 id="pp-b03-h1">{copy.receiptTitle}</h1>
        <p className="pp-lead">{copy.receiptLead}</p>
      </div>

      <Feedback phase={status === "confirmed" ? "success" : "notice"} title={bk.statuses[status]} />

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
          <dt>{copy.beneficiary}</dt>
          <dd>{visit.patient_name}</dd>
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
          <dd>{formatCairoDateTime(visit.starts_at, locale)}</dd>
        </div>
        <div>
          <dt>{copy.timezoneLabel}</dt>
          <dd>
            {copy.cairoZone} · <bdi dir="ltr">{visit.tz}</bdi>
          </dd>
        </div>
        <div>
          <dt>{copy.fee}</dt>
          <dd>{formatCairoFee(visit.amount_minor, locale)}</dd>
        </div>
        <div>
          <dt>{copy.paymentTerms}</dt>
          <dd>{copy.paymentUnpaidNote}</dd>
        </div>
      </dl>

      <div className="pp-actions pp-no-print">
        <Button type="button" onClick={onManage}>
          {copy.manageVisit}
        </Button>
        <Button type="button" variant="secondary" onClick={() => window.print()}>
          <Printer size={17} aria-hidden="true" />
          <span>{copy.printReceipt}</span>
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
        <Button type="button" variant="quiet" onClick={onHome}>
          {copy.goHome}
        </Button>
      </div>
    </section>
  );
}
