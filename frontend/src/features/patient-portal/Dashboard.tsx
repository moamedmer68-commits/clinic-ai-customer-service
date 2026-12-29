import { useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { bookingCopy } from "../booking/messages";
import { bookingApi, portalApi, PortalApiError, type PatientProfile, type PortalVisitSummary } from "./api";
import { formatCairoDateTime, formatCairoFee, pickLabel, portalCopy } from "./messages";
import { clearPendingOp, loadPendingOp, type PendingBookingOp } from "./state";

export interface DashboardProps {
  profile: PatientProfile;
  csrf: string;
  onOpenVisit: (visit: PortalVisitSummary) => void;
  onOpenVisits: () => void;
  onOpenProfile: () => void;
  onOpenHelp: () => void;
  onUnauthorized: () => void;
}

export function Dashboard({
  profile,
  csrf,
  onOpenVisit,
  onOpenVisits,
  onOpenProfile,
  onOpenHelp,
  onUnauthorized,
}: DashboardProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const bk = bookingCopy(locale);

  const [upcoming, setUpcoming] = useState<PortalVisitSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<PendingBookingOp | null>(() => loadPendingOp(profile.user.id));
  const [reconciled, setReconciled] = useState(false);
  const [checkingOp, setCheckingOp] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    portalApi
      .appointments({ bucket: "upcoming", limit: 5 }, locale, controller.signal)
      .then((res) => {
        setUpcoming(res.items);
        const storedPending = loadPendingOp(profile.user.id);
        if (storedPending) {
          const matched = res.items.find(
            (item) =>
              item.slot_id === storedPending.slotId &&
              item.clinic_id === storedPending.clinicId &&
              item.branch_id === storedPending.branchId &&
              item.status === "confirmed",
          );
          if (matched) {
            clearPendingOp();
            setPending(null);
            setReconciled(true);
          } else {
            setPending(storedPending);
          }
        } else {
          setPending(null);
        }
      })
      .catch((caught) => {
        if (controller.signal.aborted) return;
        if (caught instanceof PortalApiError && caught.status === 401) {
          onUnauthorized();
          return;
        }
        setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [profile.user.id, locale, copy.unavailable, onUnauthorized]);

  async function handleCheckPending() {
    if (!pending || checkingOp) return;
    setCheckingOp(true);
    try {
      const found = await bookingApi.lookup(
        pending.clinicId,
        pending.branchId,
        pending.operation,
        pending.idempotencyKey,
        locale,
        csrf,
      );
      clearPendingOp();
      setPending(null);
      setReconciled(true);
      onOpenVisit({ ...found.receipt, bucket: "upcoming" });
    } catch {
      // Keep unresolved pending state clearly visible until confirmed or reconciled.
    } finally {
      setCheckingOp(false);
    }
  }

  const nextVisit = upcoming[0] ?? null;

  return (
    <div className="pp-stack">
      <section className="pp-card" aria-labelledby="pp-p01-h1">
        <div className="pp-header">
          <h1 id="pp-p01-h1">{copy.dashboardTitle}</h1>
          <p className="pp-lead">
            {profile.user.display_name} — {copy.dashboardLead}
          </p>
        </div>

        {reconciled && (
          <Feedback phase="success" title={copy.reconciledTitle} description={copy.reconciledDesc} />
        )}

        {pending && (
          <Feedback
            phase="unknown"
            title={copy.pendingOpTitle}
            description={`${copy.pendingOpDesc} (${formatCairoDateTime(pending.startsAt, locale)})`}
            action={
              <div className="pp-actions">
                <Button type="button" onClick={handleCheckPending} disabled={checkingOp}>
                  {copy.checkStatus}
                </Button>
                <Button type="button" variant="secondary" onClick={onOpenHelp}>
                  {copy.contactSupport}
                </Button>
              </div>
            }
          />
        )}

        {loading && <Feedback phase="loading" title={copy.loading} />}
        {!loading && error && <Feedback phase="error" title={error} />}

        {/* P01 rule: Next upcoming visit MUST appear before secondary/nav actions */}
        {!loading && !error && nextVisit && (
          <article className="pp-visit-item" aria-labelledby="pp-next-visit-h2">
            <div className="pp-row-head">
              <h2 id="pp-next-visit-h2">{copy.nextVisitHeading}</h2>
              <span className="bk-badge" data-status={nextVisit.current_status ?? nextVisit.status}>
                {bk.statuses[nextVisit.current_status ?? nextVisit.status]}
              </span>
            </div>
            <dl className="bk-facts">
              <div>
                <dt>{copy.reference}</dt>
                <dd>
                  <span className="bk-ref">
                    <bdi dir="ltr">{nextVisit.public_reference}</bdi>
                  </span>
                </dd>
              </div>
              <div>
                <dt>{copy.doctor}</dt>
                <dd>{pickLabel(nextVisit.doctor_labels, locale)}</dd>
              </div>
              <div>
                <dt>{copy.clinic}</dt>
                <dd>
                  {pickLabel(nextVisit.clinic_labels, locale)} · {pickLabel(nextVisit.branch_labels, locale)}
                </dd>
              </div>
              <div>
                <dt>{copy.dateTime}</dt>
                <dd>{formatCairoDateTime(nextVisit.starts_at, locale)}</dd>
              </div>
              <div>
                <dt>{copy.fee}</dt>
                <dd>{formatCairoFee(nextVisit.amount_minor, locale)}</dd>
              </div>
            </dl>
            <div className="pp-actions">
              <Button type="button" onClick={() => onOpenVisit(nextVisit)}>
                {copy.manageVisit}
              </Button>
            </div>
          </article>
        )}

        {!loading && !error && !nextVisit && (
          <Feedback phase="empty" title={copy.noUpcomingTitle} description={copy.noUpcomingDesc} />
        )}

        <div className="pp-actions">
          <Button type="button" variant="secondary" onClick={onOpenVisits}>
            {copy.viewAllVisits}
          </Button>
          <Button type="button" variant="secondary" onClick={onOpenProfile}>
            {copy.editProfile}
          </Button>
          <Button type="button" variant="secondary" onClick={onOpenHelp}>
            {copy.openHelp}
          </Button>
        </div>
      </section>
    </div>
  );
}
