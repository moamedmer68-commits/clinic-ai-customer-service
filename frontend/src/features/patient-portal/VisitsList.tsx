import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { bookingCopy } from "../booking/messages";
import { bookingApi, portalApi, PortalApiError, type PatientProfile, type PortalVisitSummary } from "./api";
import { formatCairoDateTime, formatCairoFee, pickLabel, portalCopy } from "./messages";
import { clearPendingOp, loadPendingOp, type PendingBookingOp } from "./state";

export interface VisitsListProps {
  profile: PatientProfile;
  csrf: string;
  onOpenVisit: (visit: PortalVisitSummary) => void;
  onMoveVisit: (visit: PortalVisitSummary) => void;
  onCancelVisit: (visit: PortalVisitSummary) => void;
  onOpenHelp: () => void;
  onUnauthorized: () => void;
}

export function VisitsList({
  profile,
  csrf,
  onOpenVisit,
  onMoveVisit,
  onCancelVisit,
  onOpenHelp,
  onUnauthorized,
}: VisitsListProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const bk = bookingCopy(locale);
  const upcomingTabId = useId();
  const pastTabId = useId();
  const upcomingTabRef = useRef<HTMLButtonElement>(null);
  const pastTabRef = useRef<HTMLButtonElement>(null);

  const [bucket, setBucket] = useState<"upcoming" | "past">("upcoming");
  const [clinicFilter, setClinicFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [items, setItems] = useState<PortalVisitSummary[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<PendingBookingOp | null>(() => loadPendingOp(profile.user.id));
  const [reconciled, setReconciled] = useState(false);
  const [checkingOp, setCheckingOp] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    portalApi
      .appointments(
        {
          bucket,
          clinic_id: clinicFilter || undefined,
          status: statusFilter || undefined,
          limit: 20,
        },
        locale,
        controller.signal,
      )
      .then((res) => {
        setItems(res.items);
        setNextCursor(res.next_cursor);
        if (bucket === "upcoming") {
          const stored = loadPendingOp(profile.user.id);
          if (stored) {
            const matched = res.items.find(
              (item) =>
                item.slot_id === stored.slotId &&
                item.clinic_id === stored.clinicId &&
                item.branch_id === stored.branchId &&
                item.status === "confirmed",
            );
            if (matched) {
              clearPendingOp();
              setPending(null);
              setReconciled(true);
            } else {
              setPending(stored);
            }
          }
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
  }, [profile.user.id, bucket, clinicFilter, statusFilter, locale, copy.unavailable, onUnauthorized]);

  async function handleLoadMore() {
    if (!nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const res = await portalApi.appointments(
        {
          bucket,
          clinic_id: clinicFilter || undefined,
          status: statusFilter || undefined,
          cursor: nextCursor,
          limit: 20,
        },
        locale,
      );
      setItems((prev) => [...prev, ...res.items]);
      setNextCursor(res.next_cursor);
    } catch (caught) {
      setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
    } finally {
      setLoadingMore(false);
    }
  }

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
      // Remain clearly pending if server still has no committed record.
    } finally {
      setCheckingOp(false);
    }
  }

  function handleTabKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const rtl = locale === "ar-EG";
    const forward = rtl ? "ArrowLeft" : "ArrowRight";
    const backward = rtl ? "ArrowRight" : "ArrowLeft";
    if (event.key === forward || event.key === "End") {
      event.preventDefault();
      setBucket("past");
      pastTabRef.current?.focus();
    } else if (event.key === backward || event.key === "Home") {
      event.preventDefault();
      setBucket("upcoming");
      upcomingTabRef.current?.focus();
    }
  }

  const clinicChoices = Array.from(
    new Map(items.map((item) => [item.clinic_id, pickLabel(item.clinic_labels, locale)])).entries(),
  );

  return (
    <section className="pp-card" aria-labelledby="pp-p02-h1">
      <div className="pp-header">
        <h1 id="pp-p02-h1">{copy.visitsTitle}</h1>
        <p className="pp-lead">{copy.visitsLead}</p>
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

      <div
        className="pp-tablist"
        role="tablist"
        aria-label={copy.tabsLabel}
        onKeyDown={handleTabKeyDown}
      >
        <button
          ref={upcomingTabRef}
          id={upcomingTabId}
          type="button"
          role="tab"
          className="pp-tab"
          aria-selected={bucket === "upcoming"}
          tabIndex={bucket === "upcoming" ? 0 : -1}
          onClick={() => setBucket("upcoming")}
        >
          {copy.tabUpcoming}
        </button>
        <button
          ref={pastTabRef}
          id={pastTabId}
          type="button"
          role="tab"
          className="pp-tab"
          aria-selected={bucket === "past"}
          tabIndex={bucket === "past" ? 0 : -1}
          onClick={() => setBucket("past")}
        >
          {copy.tabPast}
        </button>
      </div>

      <div className="pp-filters">
        <Field label={copy.filterClinic}>
          <Select
            name="clinic_filter"
            value={clinicFilter}
            onChange={(event) => setClinicFilter(event.target.value)}
          >
            <option value="">{copy.filterAllClinics}</option>
            {clinicChoices.map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </Select>
        </Field>

        <Field label={copy.filterStatus}>
          <Select
            name="status_filter"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="">{copy.filterAllStatuses}</option>
            <option value="confirmed">{bk.statuses.confirmed}</option>
            <option value="held">{bk.statuses.held}</option>
            <option value="completed">{bk.statuses.completed}</option>
            <option value="cancelled">{bk.statuses.cancelled}</option>
            <option value="rescheduled">{bk.statuses.rescheduled}</option>
            <option value="expired">{bk.statuses.expired}</option>
          </Select>
        </Field>

        {(clinicFilter || statusFilter) && (
          <Button
            type="button"
            variant="quiet"
            onClick={() => {
              setClinicFilter("");
              setStatusFilter("");
            }}
          >
            {copy.clearFilters}
          </Button>
        )}
      </div>

      <div
        role="tabpanel"
        aria-labelledby={bucket === "upcoming" ? upcomingTabId : pastTabId}
        className="pp-stack"
      >
        {loading && <Feedback phase="loading" title={copy.loading} />}
        {!loading && error && <Feedback phase="error" title={error} />}
        {!loading && !error && items.length === 0 && (
          <Feedback phase="empty" title={bucket === "upcoming" ? copy.emptyUpcoming : copy.emptyPast} />
        )}

        {!loading && !error && items.length > 0 && (
          <ul className="pp-visit-list" role="list">
            {items.map((visit) => {
              const effStatus = visit.current_status ?? visit.status;
              return (
                <li key={visit.id} className="pp-visit-item">
                  <div className="pp-row-head">
                    <span className="bk-ref">
                      <bdi dir="ltr">{visit.public_reference}</bdi>
                    </span>
                    <span className="bk-badge" data-status={effStatus}>
                      {bk.statuses[effStatus]}
                    </span>
                  </div>

                  <dl className="bk-facts">
                    <div>
                      <dt>{copy.clinic}</dt>
                      <dd>
                        {pickLabel(visit.clinic_labels, locale)} · {pickLabel(visit.branch_labels, locale)}
                      </dd>
                    </div>
                    <div>
                      <dt>{copy.doctor}</dt>
                      <dd>{pickLabel(visit.doctor_labels, locale)}</dd>
                    </div>
                    <div>
                      <dt>{copy.dateTime}</dt>
                      <dd>{formatCairoDateTime(visit.starts_at, locale)}</dd>
                    </div>
                    <div>
                      <dt>{copy.fee}</dt>
                      <dd>{formatCairoFee(visit.amount_minor, locale)}</dd>
                    </div>
                  </dl>

                  <div className="pp-actions">
                    <Button type="button" onClick={() => onOpenVisit(visit)}>
                      {copy.openDetail}
                    </Button>
                    {import.meta.env.VITE_OUTCOMES_ENABLED === "1" && visit.status === "completed" && (
                      <a href={"/visits/" + encodeURIComponent(visit.id) + "/review?lang=" + locale}>
                        {locale === "ar-EG" ? "قيّم الزيارة" : "Review visit"}
                      </a>
                    )}
                    {visit.permitted_actions.includes("reschedule") && (
                      <Button type="button" variant="secondary" onClick={() => onMoveVisit(visit)}>
                        {copy.moveVisit}
                      </Button>
                    )}
                    {visit.permitted_actions.includes("cancel") && (
                      <Button type="button" variant="secondary" onClick={() => onCancelVisit(visit)}>
                        {copy.cancelVisit}
                      </Button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        {nextCursor && (
          <div className="pp-actions">
            <Button type="button" variant="secondary" onClick={handleLoadMore} disabled={loadingMore}>
              {copy.loadMore}
            </Button>
          </div>
        )}
      </div>
    </section>
  );
}
