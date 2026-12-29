import { Compass, LocateFixed, Map as MapIcon, MapPin, ShieldCheck, Star } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { formatFee, formatNumber } from "../../ui/locale/format";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import {
  fetchInsurers,
  fetchLocalDoctors,
  LocalDiscoveryApiError,
  pickLabel,
  searchNearby,
  type InsurerItem,
  type LocalCard,
} from "./api";
import { localDiscoveryCopy } from "./messages";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./local-discovery.css";

type LocationState = "idle" | "requesting" | "active" | "denied" | "unsupported";

function initialMapUnavailable(): boolean {
  const params = new URLSearchParams(window.location.search);
  return params.get("map") === "unavailable";
}

function cleanNearbyUrl(locale: Locale) {
  const params = new URLSearchParams(window.location.search);
  // Never allow precise coordinates in browser URL or history.
  params.delete("lat");
  params.delete("lon");
  params.set("lang", locale);
  const next = `/nearby?${params.toString()}`;
  if (window.location.pathname + window.location.search !== next) {
    window.history.replaceState({}, "", next);
  }
}

export default function LocalDiscovery() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  const [governorate, setGovernorate] = useState("");
  const [area, setArea] = useState("");
  const [insuranceCode, setInsuranceCode] = useState("");
  const [visitDate, setVisitDate] = useState("");
  const [radiusKm, setRadiusKm] = useState("10");
  const [minRating, setMinRating] = useState("");

  const [insurers, setInsurers] = useState<InsurerItem[]>([]);
  const [cards, setCards] = useState<LocalCard[]>([]);
  const [mode, setMode] = useState<"nearby" | "manual_area">("manual_area");
  const [ratingsAvailable, setRatingsAvailable] = useState(false);
  const [disclaimer, setDisclaimer] = useState("");
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [locationState, setLocationState] = useState<LocationState>("idle");
  const [mapUnavailable, setMapUnavailable] = useState<boolean>(initialMapUnavailable);
  const [mapForcedOff, setMapForcedOff] = useState<boolean>(initialMapUnavailable);
  const [selectedId, setSelectedId] = useState<string>("");

  const rowRefs = useRef<Map<string, HTMLLIElement>>(new Map());
  const requestRef = useRef<AbortController | null>(null);
  const copy = localDiscoveryCopy(locale);

  useEffect(() => {
    cleanNearbyUrl(locale);
  }, [locale]);

  useEffect(() => {
    const controller = new AbortController();
    fetchInsurers(locale, controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) setInsurers(items);
      })
      .catch(() => {
        // Keep manual browsing working even if insurers endpoint is unavailable.
      });
    return () => controller.abort();
  }, [locale]);

  const loadManual = useCallback(async (opts?: {
    governorate?: string;
    area?: string;
    insuranceCode?: string;
    visitDate?: string;
    minRating?: string;
    viaNearbyFallback?: boolean;
  }) => {
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setLoading(true);
    setErrorMsg("");

    const gov = opts?.governorate ?? governorate;
    const ar = opts?.area ?? area;
    const ins = opts?.insuranceCode ?? insuranceCode;
    const dt = opts?.visitDate ?? visitDate;
    const rating = opts?.minRating ?? minRating;

    try {
      const response = opts?.viaNearbyFallback
        ? await searchNearby(
            {
              location_consent: false,
              governorate: gov,
              area: ar,
              insurance_code: ins,
              ...(dt ? { visit_date: dt } : {}),
              ...(rating && ratingsAvailable ? { min_rating: Number(rating) } : {}),
            },
            locale,
            controller.signal,
          )
        : await fetchLocalDoctors(
            {
              governorate: gov,
              area: ar,
              insurance_code: ins,
              visit_date: dt,
              min_rating: rating && ratingsAvailable ? rating : "",
            },
            locale,
            controller.signal,
          );
      if (controller.signal.aborted) return;
      setCards(response.items);
      setMode(response.mode);
      setRatingsAvailable(Boolean(response.ratings_available));
      if (!response.ratings_available) setMinRating("");
      setDisclaimer(response.coverage_disclaimer || copy.noCoveragePromise);
    } catch (caught) {
      if (controller.signal.aborted) return;
      setErrorMsg(caught instanceof LocalDiscoveryApiError ? caught.message : copy.errorTitle);
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setLoading(false);
      }
    }
  }, [governorate, area, insuranceCode, visitDate, minRating, ratingsAvailable, locale, copy.noCoveragePromise, copy.errorTitle]);

  useEffect(() => {
    void loadManual();
    return () => requestRef.current?.abort();
  }, [locale]); // eslint-disable-line react-hooks/exhaustive-deps

  function requestCurrentLocation() {
    if (!navigator.geolocation) {
      setLocationState("unsupported");
      void loadManual({ viaNearbyFallback: true });
      return;
    }
    setLocationState("requesting");
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        // Use coordinates ephemerally for this single POST request, never persist.
        const lat = position.coords.latitude;
        const lon = position.coords.longitude;
        requestRef.current?.abort();
        const controller = new AbortController();
        requestRef.current = controller;
        setLoading(true);
        setErrorMsg("");
        try {
          const response = await searchNearby(
            {
              location_consent: true,
              lat,
              lon,
              radius_km: Number(radiusKm) || 10,
              governorate,
              area,
              insurance_code: insuranceCode,
              ...(visitDate ? { visit_date: visitDate } : {}),
              ...(minRating && ratingsAvailable ? { min_rating: Number(minRating) } : {}),
            },
            locale,
            controller.signal,
          );
          if (controller.signal.aborted) return;
          setLocationState("active");
          setCards(response.items);
          setMode(response.mode);
          setRatingsAvailable(Boolean(response.ratings_available));
          if (!response.ratings_available) setMinRating("");
          setDisclaimer(response.coverage_disclaimer || copy.noCoveragePromise);
        } catch (caught) {
          if (controller.signal.aborted) return;
          setErrorMsg(caught instanceof LocalDiscoveryApiError ? caught.message : copy.errorTitle);
        } finally {
          if (requestRef.current === controller) {
            requestRef.current = null;
            setLoading(false);
          }
        }
      },
      () => {
        setLocationState("denied");
        void loadManual({ viaNearbyFallback: true });
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 0 },
    );
  }

  function switchToManual() {
    setLocationState("idle");
    void loadManual({ viaNearbyFallback: true });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void loadManual();
  }

  function handleReset() {
    setGovernorate("");
    setArea("");
    setInsuranceCode("");
    setVisitDate("");
    setMinRating("");
    setLocationState("idle");
    void loadManual({ governorate: "", area: "", insuranceCode: "", visitDate: "", minRating: "" });
  }

  function focusResultRow(cardId: string) {
    setSelectedId(cardId);
    const node = rowRefs.current.get(cardId);
    if (node) {
      node.focus();
      node.scrollIntoView({ behavior: "instant", block: "nearest" });
    }
  }

  const visibleAreas = useMemo(
    () => (governorate ? copy.areaOptions.filter((item) => item.governorate === governorate) : copy.areaOptions),
    [copy.areaOptions, governorate],
  );

  const pinnedCards = useMemo(
    () => cards.filter((card) => card.lat !== null && card.lon !== null),
    [cards],
  );

  const showMapPanel = !mapUnavailable && !mapForcedOff;

  return (
    <LocaleProvider locale={locale}>
      <div className="cd-shell ld-shell">
        <a className="cd-skip" href="#local-discovery-results">{copy.skip}</a>
        <header className="ld-header">
          <div className="cd-container ld-header-inner">
            <a href={`/search?lang=${locale}`} aria-label={copy.backToSearch}>
              <Brand locale={locale} />
            </a>
            <nav aria-label={copy.navLabel}>
              <a href={`/search?lang=${locale}`}>{copy.backToSearch}</a>
              <a href={`/nearby?lang=${locale}`} aria-current="page">
                <Compass size={18} aria-hidden="true" />
                {copy.nearbyNav}
              </a>
            </nav>
            <Button
              variant="quiet"
              lang={locale === "ar-EG" ? "en" : "ar"}
              onClick={() => setLocale((prev) => (prev === "ar-EG" ? "en-EG" : "ar-EG"))}
            >
              {copy.language}
            </Button>
          </div>
        </header>

        <main className="cd-container ld-main" id="local-discovery-main">
          <section className="ld-hero" aria-labelledby="ld-heading">
            <h1 id="ld-heading">{copy.heading}</h1>
            <p>{copy.subtitle}</p>
            <div className="ld-consent-actions">
              <Button
                variant="primary"
                busy={locationState === "requesting"}
                onClick={requestCurrentLocation}
              >
                <LocateFixed size={18} aria-hidden="true" />
                {copy.useLocation}
              </Button>
              <Button variant="secondary" onClick={switchToManual}>
                <MapPin size={18} aria-hidden="true" />
                {copy.useManual}
              </Button>
              {!mapForcedOff && (
                <Button
                  variant="quiet"
                  onClick={() => setMapUnavailable((prev) => !prev)}
                >
                  <MapIcon size={18} aria-hidden="true" />
                  {showMapPanel ? copy.hideMap : copy.showMap}
                </Button>
              )}
            </div>
            <p className="ld-privacy-note">
              <ShieldCheck size={16} aria-hidden="true" />
              <span>{copy.locationPrivacy}</span>
            </p>
          </section>

          {locationState === "denied" && (
            <Feedback
              phase="denied"
              title={copy.locationRefusedTitle}
              description={copy.locationRefusedDesc}
            />
          )}
          {locationState === "unsupported" && (
            <Feedback
              phase="notice"
              title={copy.locationUnsupportedTitle}
              description={copy.locationUnsupportedDesc}
            />
          )}
          {locationState === "active" && mode === "nearby" && (
            <Feedback
              phase="success"
              title={copy.locationActiveTitle}
              description={copy.locationActiveDesc}
            />
          )}

          <section className="ld-panel" aria-labelledby="ld-filters-heading">
            <h2 id="ld-filters-heading">{copy.filtersHeading}</h2>
            <form onSubmit={handleSubmit}>
              <div className="ld-filter-grid">
                <Field label={copy.governorate}>
                  <Select
                    name="governorate"
                    value={governorate}
                    onChange={(event) => {
                      const nextGov = event.target.value;
                      setGovernorate(nextGov);
                      setArea("");
                    }}
                  >
                    <option value="">{copy.anyGovernorate}</option>
                    {copy.govOptions.map((item) => (
                      <option key={item.code} value={item.code}>{item.label}</option>
                    ))}
                  </Select>
                </Field>

                <Field label={copy.area}>
                  <Select
                    name="area"
                    value={area}
                    onChange={(event) => setArea(event.target.value)}
                  >
                    <option value="">{copy.anyArea}</option>
                    {visibleAreas.map((item) => (
                      <option key={item.code} value={item.code}>{item.label}</option>
                    ))}
                  </Select>
                </Field>

                <Field label={copy.insurance}>
                  <Select
                    name="insurance_code"
                    value={insuranceCode}
                    onChange={(event) => setInsuranceCode(event.target.value)}
                  >
                    <option value="">{copy.anyInsurance}</option>
                    {insurers.map((item) => (
                      <option key={item.code} value={item.code}>
                        {locale === "ar-EG" ? item.name_ar : item.name_en}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field label={copy.visitDate}>
                  <input
                    type="date"
                    name="visit_date"
                    value={visitDate}
                    onChange={(event) => setVisitDate(event.target.value)}
                  />
                </Field>

                <Field label={copy.radius}>
                  <Select
                    name="radius_km"
                    value={radiusKm}
                    onChange={(event) => setRadiusKm(event.target.value)}
                  >
                    {[5, 10, 20, 50].map((km) => (
                      <option key={km} value={String(km)}>{copy.radiusOption(km)}</option>
                    ))}
                  </Select>
                </Field>

                {ratingsAvailable && (
                  <Field label={copy.minRating}>
                    <Select
                      name="min_rating"
                      value={minRating}
                      onChange={(event) => setMinRating(event.target.value)}
                    >
                      <option value="">{copy.anyRating}</option>
                      {[3, 4, 5].map((stars) => (
                        <option key={stars} value={String(stars)}>{copy.ratingOption(stars)}</option>
                      ))}
                    </Select>
                  </Field>
                )}
              </div>

              <div className="ld-filter-actions" style={{ marginBlockStart: "var(--cd-space-4)" }}>
                <Button type="submit" variant="primary">{copy.apply}</Button>
                <Button type="button" variant="quiet" onClick={handleReset}>{copy.reset}</Button>
              </div>
            </form>
          </section>

          {!showMapPanel && (
            <Feedback
              phase="offline"
              title={copy.mapUnavailableTitle}
              description={copy.mapUnavailableDesc}
              action={mapForcedOff ? undefined : (
                <Button variant="secondary" onClick={() => setMapUnavailable(false)}>{copy.showMap}</Button>
              )}
            />
          )}

          <div className="ld-workspace" data-map={showMapPanel ? "visible" : "hidden"}>
            <section id="local-discovery-results" aria-labelledby="ld-results-heading">
              <div className="ld-results-header">
                <h2 id="ld-results-heading">{copy.resultsHeading}</h2>
                <span className="ld-mode-badge">
                  {mode === "nearby" ? copy.nearbyModeBadge : copy.manualModeBadge}
                </span>
              </div>
              <p className="ld-muted" style={{ marginBlock: "var(--cd-space-2) var(--cd-space-3)" }}>
                {copy.resultsCount(cards.length)}
              </p>

              {loading && <Feedback phase="loading" title={copy.loadingTitle} />}

              {!loading && errorMsg && (
                <Feedback
                  phase="error"
                  title={copy.errorTitle}
                  description={errorMsg}
                  action={<Button variant="secondary" onClick={() => void loadManual()}>{copy.retry}</Button>}
                />
              )}

              {!loading && !errorMsg && cards.length === 0 && (
                <Feedback phase="empty" title={copy.emptyTitle} description={copy.emptyDesc} />
              )}

              {!loading && !errorMsg && cards.length > 0 && (
                <ul className="ld-list">
                  {cards.map((card) => {
                    const doctorName = pickLabel(locale, card.doctor);
                    const clinicName = pickLabel(locale, card.clinic);
                    const branchName = pickLabel(locale, card.branch);
                    const areaName = card.area ? (locale === "ar-EG" ? card.area.ar : card.area.en) : "";
                    const serviceName = pickLabel(locale, card.service);
                    return (
                      <li
                        key={card.id}
                        id={`result-row-${card.id}`}
                        tabIndex={-1}
                        data-selected={selectedId === card.id ? "true" : "false"}
                        className="ld-card"
                        ref={(element) => {
                          if (element) rowRefs.current.set(card.id, element);
                          else rowRefs.current.delete(card.id);
                        }}
                      >
                        <div className="ld-card-top">
                          <div>
                            <h3>{doctorName}</h3>
                            <p className="ld-muted">
                              {clinicName} · {branchName}{areaName ? ` · ${areaName}` : ""}
                            </p>
                          </div>
                          {card.distance_km !== null && (
                            <span className="ld-distance">
                              <MapPin size={14} aria-hidden="true" />
                              <bdi>{copy.distanceKm(formatNumber(locale, card.distance_km))}</bdi>
                            </span>
                          )}
                        </div>

                        <dl className="ld-facts">
                          <div>
                            <dt>{copy.feeLabel}</dt>
                            <dd>
                              {card.amount_minor !== null
                                ? formatFee(locale, card.amount_minor)
                                : "—"}
                            </dd>
                          </div>
                          <div>
                            <dt>{copy.durationLabel}</dt>
                            <dd>
                              {serviceName} · <bdi>{formatNumber(locale, card.minutes)}</bdi> {copy.minute}
                            </dd>
                          </div>
                        </dl>

                        {ratingsAvailable && card.rating && (
                          <p className="ld-rating">
                            <Star size={16} aria-hidden="true" />
                            <span>
                              {copy.ratingLabel(
                                formatNumber(locale, card.rating.average_stars),
                                card.rating.published_count,
                              )}
                            </span>
                          </p>
                        )}

                        {card.insurers.length > 0 && (
                          <div className="ld-insurers">
                            <p className="ld-muted">{copy.coverageHeading}</p>
                            {card.insurers.map((ins) => (
                              <div key={`${card.branch_id}-${ins.code}-${ins.effective_from}`} className="ld-insurer-item">
                                <strong>{locale === "ar-EG" ? ins.name_ar : ins.name_en}</strong>
                                <span>{ins.terms}</span>
                                <span className="ld-insurer-dates">
                                  {copy.effectiveDates(ins.effective_from, ins.effective_until)}
                                </span>
                              </div>
                            ))}
                            <p className="ld-disclaimer">
                              {card.insurers[0]?.coverage_disclaimer || disclaimer || copy.noCoveragePromise}
                            </p>
                          </div>
                        )}

                        <a
                          className="ld-card-link"
                          href={`/doctors/${card.doctor_id}?lang=${locale}`}
                        >
                          {copy.viewDoctor}
                        </a>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>

            {showMapPanel && (
              <aside className="ld-panel" aria-labelledby="ld-map-heading">
                <div className="ld-map-header">
                  <h2 id="ld-map-heading">{copy.mapHeading}</h2>
                </div>
                <p className="ld-muted">{copy.mapHint}</p>
                <div
                  className="ld-map-stage"
                  dir="ltr"
                  role="region"
                  aria-label={copy.mapRegionLabel}
                >
                  {pinnedCards.length === 0 ? (
                    <p className="ld-muted">{copy.emptyTitle}</p>
                  ) : (
                    pinnedCards.map((card) => {
                      const doctorName = pickLabel(locale, card.doctor);
                      const branchName = pickLabel(locale, card.branch);
                      return (
                        <button
                          key={`pin-${card.id}`}
                          type="button"
                          className="ld-pin"
                          data-pin-id={card.id}
                          aria-pressed={selectedId === card.id}
                          aria-label={copy.focusPinLabel(doctorName, branchName)}
                          onClick={() => focusResultRow(card.id)}
                        >
                          <MapPin size={16} aria-hidden="true" />
                          <span>{branchName}</span>
                        </button>
                      );
                    })
                  )}
                </div>
              </aside>
            )}
          </div>
        </main>
      </div>
    </LocaleProvider>
  );
}
