import { CalendarDays, Globe2, Heart, ShieldCheck, Trash2, UserCheck, Users } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import {
  delegationApi,
  DelegationApiError,
  formatDateTime,
  formatMoney,
  type DelegatedAppointmentsResponse,
  type DelegatedBookingResponse,
  type DelegationAuthority,
  type DelegationGrant,
  type DelegationRight,
  type DelegationsResponse,
  type FavoriteDoctor,
  type ReviewSlotInput,
} from "./api";
import { delegationCopy } from "./messages";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./delegation.css";

function localizedUrl(path: string, locale: Locale): string {
  const url = new URL(path, location.origin);
  url.searchParams.set("lang", locale);
  return url.pathname + url.search;
}

function readReviewSlotFromUrl(): ReviewSlotInput | null {
  const q = new URLSearchParams(location.search);
  const clinic_id = q.get("clinic");
  const branch_id = q.get("branch");
  const slot_id = q.get("slot");
  const service_id = q.get("service");
  const starts_at = q.get("starts_at");
  const ends_at = q.get("ends_at");
  if (!clinic_id || !branch_id || !slot_id || !service_id || !starts_at || !ends_at) return null;
  return {
    clinic_id,
    branch_id,
    slot_id,
    service_id,
    doctor_name_en: q.get("doctor_en") || "Dr. Sara Mansour",
    doctor_name_ar: q.get("doctor_ar") || "د. سارة منصور",
    clinic_name_en: q.get("clinic_en") || "Family Clinic Alpha",
    clinic_name_ar: q.get("clinic_ar") || "عيادة العائلة ألفا",
    starts_at,
    ends_at,
    amount_minor: Number(q.get("amount_minor") || "35000"),
    currency: q.get("currency") || "EGP",
    policy_version: Number(q.get("policy_version") || "1"),
    price_version: Number(q.get("price_version") || "1"),
  };
}

export default function Delegation() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <DelegationShell onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function DelegationShell({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = delegationCopy(locale);
  const isFavoritesRoute = location.pathname === "/me/favorites";
  const familyEnabled = import.meta.env.VITE_DELEGATED_ACCESS_ENABLED === "1";

  return (
    <div className="cd-shell del-shell">
      <a className="cd-skip" href="#delegation-main">
        {copy.skip}
      </a>
      <header className="del-topbar">
        <div className="del-topbar-inner">
          <Brand locale={locale} />
          <nav className="del-nav" aria-label={copy.navLabel}>
            <a href={localizedUrl("/me/visits", locale)}>
              <CalendarDays size={17} aria-hidden="true" />
              <span>{copy.navVisits}</span>
            </a>
            {familyEnabled && (
              <a
                href={localizedUrl("/me/family", locale)}
                aria-current={!isFavoritesRoute ? "page" : undefined}
              >
                <Users size={17} aria-hidden="true" />
                <span>{copy.navFamily}</span>
              </a>
            )}
            <a
              href={localizedUrl("/me/favorites", locale)}
              aria-current={isFavoritesRoute ? "page" : undefined}
            >
              <Heart size={17} aria-hidden="true" />
              <span>{copy.navFavorites}</span>
            </a>
          </nav>
          <Button
            type="button"
            variant="quiet"
            lang={locale === "en-EG" ? "ar" : "en"}
            onClick={() => onChangeLocale(locale === "en-EG" ? "ar-EG" : "en-EG")}
          >
            <Globe2 size={17} aria-hidden="true" />
            <span>{copy.switchLang}</span>
          </Button>
        </div>
      </header>

      <main id="delegation-main" className="del-main" tabIndex={-1}>
        {isFavoritesRoute ? <FavoritesScreen /> : <FamilyAccessScreen />}
      </main>
    </div>
  );
}

function FavoritesScreen() {
  const { locale } = useLocale();
  const copy = delegationCopy(locale);
  const [items, setItems] = useState<FavoriteDoctor[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [removingId, setRemovingId] = useState<string | null>(null);

  const loadFavorites = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      const data = await delegationApi.listFavorites(locale, signal);
      setItems(data.items);
    } catch (caught) {
      if (signal?.aborted) return;
      if (caught instanceof DelegationApiError && caught.status === 401) {
        setError(copy.unauthorized);
      } else {
        setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [locale, copy.unauthorized, copy.unavailable]);

  useEffect(() => {
    const controller = new AbortController();
    void loadFavorites(controller.signal);
    return () => controller.abort();
  }, [loadFavorites]);

  async function handleRemove(doctor: FavoriteDoctor) {
    if (removingId) return;
    const previous = items;
    setRemovingId(doctor.doctor_id);
    setError("");
    setNotice("");
    setItems((current) => current.filter((item) => item.doctor_id !== doctor.doctor_id));
    try {
      await delegationApi.deleteFavorite(doctor.doctor_id, locale);
      setNotice(copy.favRemovedNotice);
    } catch {
      // Restore removal on failure so user never sees unverified state.
      setItems(previous);
      setError(copy.favRemoveFailed);
    } finally {
      setRemovingId(null);
    }
  }

  return (
    <>
      <section className="del-header">
        <h1>{copy.favTitle}</h1>
        <p className="del-subtitle">{copy.favSubtitle}</p>
        <p className="del-meta">{copy.favHiddenNote}</p>
      </section>

      {error && (
        <p className="del-alert" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="del-notice" role="status">
          {notice}
        </p>
      )}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : items.length === 0 ? (
        <Feedback
          phase="empty"
          title={copy.favEmptyTitle}
          description={copy.favEmptyDesc}
          action={
            <a className="del-link-btn" href={localizedUrl("/search", locale)}>
              {copy.favBrowseAction}
            </a>
          }
        />
      ) : (
        <ul className="del-list">
          {items.map((fav) => {
            const docName = locale === "ar-EG" ? fav.doctor_labels.ar : fav.doctor_labels.en;
            const isRemoving = removingId === fav.doctor_id;
            return (
              <li key={fav.doctor_id} className="del-item">
                <div className="del-item-header">
                  <h2>{docName}</h2>
                  <Button
                    type="button"
                    variant="danger"
                    busy={isRemoving}
                    busyLabel={copy.favRemoving}
                    onClick={() => void handleRemove(fav)}
                  >
                    <Trash2 size={16} aria-hidden="true" />
                    <span>{copy.favRemove}</span>
                  </Button>
                </div>
                {fav.specializations.length > 0 && (
                  <div className="del-chips">
                    {fav.specializations.map((spec) => (
                      <span key={spec.code} className="del-chip">
                        {locale === "ar-EG" ? spec.ar : spec.en}
                      </span>
                    ))}
                  </div>
                )}
                <div className="del-actions">
                  {fav.availability_links.map((link) => {
                    const clinicLabel = locale === "ar-EG" ? link.clinic_labels.ar : link.clinic_labels.en;
                    const serviceLabel = locale === "ar-EG" ? link.service_labels.ar : link.service_labels.en;
                    const price = formatMoney(link.amount_minor, link.currency, locale);
                    return (
                      <a
                        key={`${link.branch_id}-${link.service_id}`}
                        className="del-link-btn"
                        href={`${link.availability_path}&lang=${locale}`}
                      >
                        <span>
                          {copy.favBookLink}: {clinicLabel} — {serviceLabel}
                          {price ? ` (${price})` : ""}
                        </span>
                      </a>
                    );
                  })}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}

function FamilyAccessScreen() {
  const { locale } = useLocale();
  const copy = delegationCopy(locale);

  const [data, setData] = useState<DelegationsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Selected active delegation for review/confirm
  const [selected, setSelected] = useState<DelegationGrant | null>(null);
  const [reviewSlot] = useState<ReviewSlotInput | null>(readReviewSlotFromUrl);
  const [visitsData, setVisitsData] = useState<DelegatedAppointmentsResponse | null>(null);
  const [visitsLoading, setVisitsLoading] = useState(false);
  const [confirmed, setConfirmed] = useState<DelegatedBookingResponse | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [revokeId, setRevokeId] = useState<string | null>(null);
  const [cancelId, setCancelId] = useState<string | null>(null);

  // Request delegation form state
  const [delegateUserId, setDelegateUserId] = useState("");
  const [authority, setAuthority] = useState<DelegationAuthority>("family_member");
  const [evidenceFileId, setEvidenceFileId] = useState("");
  const [expiresAt, setExpiresAt] = useState(() => {
    const dt = new Date(Date.now() + 30 * 24 * 3600 * 1000);
    return dt.toISOString().slice(0, 19) + "Z";
  });
  const [selectedRights, setSelectedRights] = useState<DelegationRight[]>(["view", "book"]);
  const [submitting, setSubmitting] = useState(false);

  const loadDelegations = useCallback(async (signal?: AbortSignal, opts?: { preserveError?: boolean }) => {
    setLoading(true);
    if (!opts?.preserveError) setError("");
    try {
      const resp = await delegationApi.listDelegations(locale, signal);
      setData(resp);
    } catch (caught) {
      if (signal?.aborted) return;
      if (caught instanceof DelegationApiError && caught.status === 401) {
        setError(copy.unauthorized);
      } else {
        setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [locale, copy.unauthorized, copy.unavailable]);

  useEffect(() => {
    const controller = new AbortController();
    void loadDelegations(controller.signal);
    return () => controller.abort();
  }, [loadDelegations]);

  async function loadBeneficiaryVisits(grant: DelegationGrant) {
    setVisitsLoading(true);
    setError("");
    try {
      const resp = await delegationApi.listDelegatedAppointments(grant.id, locale);
      setVisitsData(resp);
    } catch (caught) {
      setVisitsData(null);
      if (caught instanceof DelegationApiError && (caught.status === 404 || caught.status === 403)) {
        setSelected(null);
        setConfirmed(null);
        setError(copy.revokedDuringReview);
        void loadDelegations(undefined, { preserveError: true });
      } else {
        setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
      }
    } finally {
      setVisitsLoading(false);
    }
  }

  function handleSelectBeneficiary(grant: DelegationGrant) {
    if (!grant.can_book_now) return;
    setSelected(grant);
    setConfirmed(null);
    setNotice("");
    setError("");
    void loadBeneficiaryVisits(grant);
  }

  async function handleConfirmDelegatedVisit() {
    if (!selected || !reviewSlot || confirmBusy) return;
    setConfirmBusy(true);
    setError("");
    setNotice("");
    try {
      const resp = await delegationApi.bookDelegatedAppointment(
        reviewSlot.clinic_id,
        reviewSlot.branch_id,
        {
          delegation_id: selected.id,
          beneficiary_patient_id: selected.patient_id,
          slot_id: reviewSlot.slot_id,
          service_id: reviewSlot.service_id,
          expected_amount_minor: reviewSlot.amount_minor,
          expected_policy_version: reviewSlot.policy_version,
          expected_starts_at: reviewSlot.starts_at,
          expected_ends_at: reviewSlot.ends_at,
          expected_price_version: reviewSlot.price_version,
          source: "online",
        },
        locale,
      );
      setConfirmed(resp);
      setNotice(copy.confirmedTitle);
      void loadBeneficiaryVisits(selected);
    } catch (caught) {
      if (caught instanceof DelegationApiError && (caught.status === 404 || caught.status === 403)) {
        setSelected(null);
        setVisitsData(null);
        setConfirmed(null);
        setError(copy.revokedDuringReview);
        void loadDelegations(undefined, { preserveError: true });
      } else {
        setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
      }
    } finally {
      setConfirmBusy(false);
    }
  }

  async function handleRevoke(grant: DelegationGrant) {
    if (revokeId) return;
    setRevokeId(grant.id);
    setError("");
    setNotice("");
    try {
      await delegationApi.revokeDelegation(grant.id, locale);
      setNotice(copy.revokedNotice);
      await loadDelegations();
    } catch (caught) {
      setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
    } finally {
      setRevokeId(null);
    }
  }

  async function handleCancelDelegatedVisit(grant: DelegationGrant, visitId: string, version: number) {
    if (cancelId) return;
    setCancelId(visitId);
    setError("");
    setNotice("");
    try {
      await delegationApi.cancelDelegatedAppointment(grant.id, visitId, version, locale);
      setNotice(copy.visitCancelledNotice);
      await loadBeneficiaryVisits(grant);
    } catch (caught) {
      if (caught instanceof DelegationApiError && caught.status === 404) {
        setSelected(null);
        setVisitsData(null);
        setConfirmed(null);
        setError(copy.revokedDuringReview);
      } else {
        setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
      }
    } finally {
      setCancelId(null);
    }
  }

  function toggleRight(right: DelegationRight) {
    setSelectedRights((current) =>
      current.includes(right) ? current.filter((item) => item !== right) : [...current, right],
    );
  }

  async function handleCreateRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || selectedRights.length === 0) return;
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      await delegationApi.createDelegation(
        {
          delegate_user_id: delegateUserId.trim(),
          authority,
          rights: selectedRights,
          evidence_file_id: evidenceFileId.trim(),
          valid_from: new Date().toISOString(),
          expires_at: expiresAt.trim(),
        },
        locale,
      );
      setNotice(copy.requestSubmitted);
      setDelegateUserId("");
      setEvidenceFileId("");
      await loadDelegations();
    } catch (caught) {
      setError(caught instanceof DelegationApiError && caught.message ? caught.message : copy.unavailable);
    } finally {
      setSubmitting(false);
    }
  }

  const activeBannerGrant = selected;

  return (
    <>
      <section className="del-header">
        <h1>{copy.familyTitle}</h1>
        <p className="del-subtitle">{copy.familySubtitle}</p>
      </section>

      {error && (
        <p className="del-alert" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="del-notice" role="status">
          {notice}
        </p>
      )}

      {activeBannerGrant && (
        <section className="del-subject-banner" aria-label={copy.actingBannerRegion}>
          <div className="del-item-header">
            <h2>
              <UserCheck size={18} aria-hidden="true" />{" "}
              {copy.bookingForLabel}: {activeBannerGrant.beneficiary_name}
            </h2>
            <Button
              type="button"
              variant="quiet"
              onClick={() => {
                setSelected(null);
                setVisitsData(null);
                setConfirmed(null);
              }}
            >
              {copy.clearSubject}
            </Button>
          </div>
          <dl className="del-subject-grid">
            <div>
              <dt>{copy.actingAsLabel}</dt>
              <dd>{data?.acting_user.display_name ?? activeBannerGrant.acting_user.display_name}</dd>
            </div>
            <div>
              <dt>{copy.bookingForLabel}</dt>
              <dd>{activeBannerGrant.beneficiary_name}</dd>
            </div>
            <div>
              <dt>{copy.permittedActionsLabel}</dt>
              <dd>{activeBannerGrant.permitted_actions.map((r) => copy.rights[r]).join(" · ")}</dd>
            </div>
            <div>
              <dt>{copy.expiresLabel}</dt>
              <dd>{formatDateTime(activeBannerGrant.expires_at, locale)}</dd>
            </div>
          </dl>
        </section>
      )}

      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : (
        <>
          {activeBannerGrant && reviewSlot && !confirmed && (
            <section className="del-card" aria-labelledby="delegated-review-heading">
              <h2 id="delegated-review-heading">{copy.reviewHeading}</h2>
              <p className="del-meta">
                {copy.reviewSlotLabel}:{" "}
                <strong>{locale === "ar-EG" ? reviewSlot.doctor_name_ar : reviewSlot.doctor_name_en}</strong> —{" "}
                {locale === "ar-EG" ? reviewSlot.clinic_name_ar : reviewSlot.clinic_name_en} (
                {formatDateTime(reviewSlot.starts_at, locale)} ·{" "}
                {formatMoney(reviewSlot.amount_minor, reviewSlot.currency, locale)})
              </p>
              <div className="del-actions">
                <Button
                  type="button"
                  variant="primary"
                  busy={confirmBusy}
                  busyLabel={copy.confirmingDelegated}
                  onClick={() => void handleConfirmDelegatedVisit()}
                >
                  <ShieldCheck size={17} aria-hidden="true" />
                  <span>{copy.confirmDelegated}</span>
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => void loadBeneficiaryVisits(activeBannerGrant)}
                >
                  {copy.reloadVisits}
                </Button>
              </div>
            </section>
          )}

          {confirmed && (
            <section className="del-receipt" aria-live="polite">
              <h2>{copy.confirmedTitle}</h2>
              <p className="del-meta">
                <strong>{copy.referenceLabel}:</strong> {confirmed.receipt.public_reference}
              </p>
              <p className="del-meta">
                <strong>{copy.actingAsLabel}:</strong> {confirmed.acting_user.display_name} ·{" "}
                <strong>{copy.bookingForLabel}:</strong> {confirmed.beneficiary_name}
              </p>
              <p className="del-meta">
                <strong>{copy.permittedActionsLabel}:</strong>{" "}
                {confirmed.delegation_rights.map((r) => copy.rights[r]).join(" · ")}
              </p>
              <div className="del-actions">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => activeBannerGrant && void loadBeneficiaryVisits(activeBannerGrant)}
                >
                  {copy.reloadVisits}
                </Button>
              </div>
            </section>
          )}

          {activeBannerGrant && (
            <section className="del-card" aria-labelledby="beneficiary-visits-heading">
              <div className="del-item-header">
                <h2 id="beneficiary-visits-heading">{copy.beneficiaryVisitsHeading}</h2>
                <Button
                  type="button"
                  variant="quiet"
                  onClick={() => void loadBeneficiaryVisits(activeBannerGrant)}
                >
                  {copy.reloadVisits}
                </Button>
              </div>
              {visitsLoading ? (
                <Feedback phase="loading" title={copy.loading} />
              ) : !visitsData || visitsData.items.length === 0 ? (
                <p className="del-meta">{copy.beneficiaryVisitsEmpty}</p>
              ) : (
                <ul className="del-list">
                  {visitsData.items.map((visit) => {
                    const canCancel = visit.permitted_actions.includes("cancel");
                    return (
                      <li key={visit.id} className="del-item">
                        <div className="del-item-header">
                          <strong>{visit.public_reference}</strong>
                          <span className="del-badge">{visit.status}</span>
                        </div>
                        <p className="del-meta">
                          {locale === "ar-EG" ? visit.doctor_labels.ar : visit.doctor_labels.en} —{" "}
                          {formatDateTime(visit.starts_at, locale)}
                        </p>
                        {canCancel ? (
                          <div className="del-actions">
                            <Button
                              type="button"
                              variant="danger"
                              busy={cancelId === visit.id}
                              busyLabel={copy.cancellingVisit}
                              onClick={() =>
                                void handleCancelDelegatedVisit(activeBannerGrant, visit.id, visit.version)
                              }
                            >
                              {copy.cancelVisit}
                            </Button>
                          </div>
                        ) : (
                          <p className="del-meta">{copy.cancelNotPermitted}</p>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          )}

          <section className="del-card" aria-labelledby="received-delegations-heading">
            <h2 id="received-delegations-heading">{copy.receivedHeading}</h2>
            <p className="del-meta">{copy.cannotBookNotice}</p>
            {!data || data.received.length === 0 ? (
              <p className="del-meta">{copy.receivedEmpty}</p>
            ) : (
              <ul className="del-list">
                {data.received.map((grant) => {
                  const isSelected = selected?.id === grant.id;
                  return (
                    <li key={grant.id} className="del-item">
                      <div className="del-item-header">
                        <strong>
                          {grant.beneficiary_name || copy.statuses[grant.status]} (
                          {copy.authorities[grant.authority]})
                        </strong>
                        <span className="del-badge" data-status={grant.status}>
                          {copy.statuses[grant.status]}
                        </span>
                      </div>
                      <div className="del-chips">
                        {grant.rights.map((r) => (
                          <span key={r} className="del-chip">
                            {copy.rights[r]}
                          </span>
                        ))}
                      </div>
                      <p className="del-meta">
                        {copy.expiresLabel}: {formatDateTime(grant.expires_at, locale)}
                      </p>
                      {grant.can_book_now && (
                        <div className="del-actions">
                          <Button
                            type="button"
                            variant={isSelected ? "secondary" : "primary"}
                            onClick={() => handleSelectBeneficiary(grant)}
                          >
                            {isSelected ? copy.selectedBeneficiary : copy.selectBeneficiary}
                          </Button>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="del-card" aria-labelledby="granted-delegations-heading">
            <h2 id="granted-delegations-heading">{copy.grantedHeading}</h2>
            {!data || data.granted.length === 0 ? (
              <p className="del-meta">{copy.grantedEmpty}</p>
            ) : (
              <ul className="del-list">
                {data.granted.map((grant) => (
                  <li key={grant.id} className="del-item">
                    <div className="del-item-header">
                      <strong>
                        {grant.delegate_name} ({copy.authorities[grant.authority]})
                      </strong>
                      <span className="del-badge" data-status={grant.status}>
                        {copy.statuses[grant.status]}
                      </span>
                    </div>
                    <div className="del-chips">
                      {grant.rights.map((r) => (
                        <span key={r} className="del-chip">
                          {copy.rights[r]}
                        </span>
                      ))}
                    </div>
                    <p className="del-meta">
                      {copy.expiresLabel}: {formatDateTime(grant.expires_at, locale)}
                    </p>
                    {(grant.status === "active" || grant.status === "pending_review") && (
                      <div className="del-actions">
                        <Button
                          type="button"
                          variant="danger"
                          busy={revokeId === grant.id}
                          busyLabel={copy.revokingBtn}
                          onClick={() => void handleRevoke(grant)}
                        >
                          {copy.revokeBtn}
                        </Button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="del-card" aria-labelledby="request-delegation-heading">
            <h2 id="request-delegation-heading">{copy.requestHeading}</h2>
            <p className="del-meta">{copy.requestHint}</p>
            <form className="del-form" onSubmit={(event) => void handleCreateRequest(event)}>
              <Field label={copy.delegateIdLabel}>
                <input
                  type="text"
                  required
                  value={delegateUserId}
                  onChange={(e) => setDelegateUserId(e.target.value)}
                />
              </Field>
              <Field label={copy.authorityLabel}>
                <select
                  value={authority}
                  onChange={(e) => setAuthority(e.target.value as DelegationAuthority)}
                >
                  {(["family_member", "caregiver", "parent_guardian", "power_of_attorney"] as DelegationAuthority[]).map(
                    (auth) => (
                      <option key={auth} value={auth}>
                        {copy.authorities[auth]}
                      </option>
                    ),
                  )}
                </select>
              </Field>
              <fieldset className="del-checkbox-group">
                <legend>{copy.rightsLabel}</legend>
                {(["view", "book", "reschedule", "cancel"] as DelegationRight[]).map((right) => (
                  <label key={right} className="del-checkbox-label">
                    <input
                      type="checkbox"
                      checked={selectedRights.includes(right)}
                      onChange={() => toggleRight(right)}
                    />
                    <span>{copy.rights[right]}</span>
                  </label>
                ))}
              </fieldset>
              <Field label={copy.evidenceIdLabel}>
                <input
                  type="text"
                  required
                  value={evidenceFileId}
                  onChange={(e) => setEvidenceFileId(e.target.value)}
                />
              </Field>
              <Field label={copy.expiresAtLabel}>
                <input
                  type="text"
                  required
                  value={expiresAt}
                  onChange={(e) => setExpiresAt(e.target.value)}
                />
              </Field>
              <div className="del-actions">
                <Button
                  type="submit"
                  variant="primary"
                  busy={submitting}
                  busyLabel={copy.submittingRequest}
                >
                  {copy.submitRequest}
                </Button>
              </div>
            </form>
          </section>
        </>
      )}
    </>
  );
}
