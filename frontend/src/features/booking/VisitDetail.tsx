import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { VisitReceipt } from "./api";
import { bookingCopy, formatVisitDateTime, formatVisitFee, pickLabel } from "./messages";

export interface VisitDetailProps {
  visit: VisitReceipt;
  onMove: () => void;
  onCancel: () => void;
}

export function VisitDetail({ visit, onMove, onCancel }: VisitDetailProps) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const status = visit.current_status ?? visit.status;
  const canMove = visit.permitted_actions.includes("reschedule");
  const canCancel = visit.permitted_actions.includes("cancel");

  return (
    <section className="bk-card" aria-labelledby="bk-visit-h1">
      <div className="bk-header">
        <h1 id="bk-visit-h1">{copy.visitTitle}</h1>
        <span className="bk-badge" data-status={status}>
          {copy.statuses[status]}
        </span>
      </div>

      {!canMove && !canCancel && <Feedback phase="notice" title={copy.noActions} announce={false} />}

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

      {import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1" && ["confirmed", "checked_in", "in_service"].includes(status) && (
        <p><a href={`/visits/${encodeURIComponent(visit.public_reference)}/queue?lang=${locale}`}>
          {locale === "ar-EG" ? "تابع دورك" : "Track your turn"}
        </a></p>
      )}

      {(canMove || canCancel) && (
        <div className="bk-actions">
          {canMove && (
            <Button type="button" onClick={onMove}>
              {copy.moveVisit}
            </Button>
          )}
          {canCancel && (
            <Button type="button" variant="secondary" onClick={onCancel}>
              {copy.cancelVisit}
            </Button>
          )}
        </div>
      )}

      {visit.history.length > 0 && (
        <div>
          <h2>{copy.historyHeading}</h2>
          <ol className="bk-history">
            {visit.history.map((item) => (
              <li key={item.sequence}>
                <span>{copy.statuses[item.to_status]}</span>
                <span>{formatVisitDateTime(item.at, locale)}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
