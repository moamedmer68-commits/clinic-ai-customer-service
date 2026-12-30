import { Compass, ListFilter, Stethoscope } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { formatNumber } from "../../ui/locale/format";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import { ClinicProfile } from "./ClinicProfile";
import { Compare } from "./Compare";
import { DoctorProfile } from "./DoctorProfile";
import { discoveryCopy } from "./messages";
import { browserHref, DiscoveryLink, DiscoveryNavigation, type LocationOptions, type SearchLocation } from "./navigation";
import { Results, Specialties } from "./Results";
import { applyRouteSeo } from "../../seo/metadata";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./discovery.css";

type HistoryData = { discoveryQuery?: string; discoveryFocus?: string };
const searchPaths = new Set(["/", "/search", "/clinics", "/specialties"]);
const filterKeys = ["specialty", "governorate", "area", "gender", "min_fee", "max_fee", "date", "sort"];
const detailKeys = ["branch", "visit"];
const comparisonKey = ["choices"];

function readLocation(): SearchLocation {
  const state = (window.history.state ?? {}) as HistoryData;
  const params = new URLSearchParams(window.location.search);
  const path = window.location.pathname;
  const allowed = searchPaths.has(path) ? filterKeys : path === "/compare" ? comparisonKey : detailKeys;
  const filters = new URLSearchParams();
  for (const name of allowed) {
    const value = params.get(name);
    if (value) filters.set(name, value);
  }
  return { path, filters, query: (params.get("q") ?? state.discoveryQuery ?? "").slice(0, 160), focusId: state.discoveryFocus };
}

function urlWith(path: string, filters: URLSearchParams) {
  const value = filters.toString();
  return value ? path + "?" + value : path;
}

const isReference = (value: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
function choices(location: SearchLocation) {
  return [...new Set((location.filters.get("choices") ?? "").split(",").filter(isReference))].slice(0, 3);
}

export default function Discovery() {
  const [locale, setLocale] = useState(initialLocale);
  const [location, setLocation] = useState(readLocation);
  const [compare, setCompare] = useState(() => choices(location));
  const [epoch, setEpoch] = useState(0);
  const [returnTo, setReturnTo] = useState<SearchLocation>({ path: "/search", filters: new URLSearchParams(), query: "" });
  const main = useRef<HTMLElement>(null);
  const copy = discoveryCopy(locale);

  useEffect(() => {
    function pop() {
      const next = readLocation();
      setLocation(next);
      if (next.path === "/compare") setCompare(choices(next));
      setEpoch((value) => value + 1);
      window.requestAnimationFrame(() => { if (!next.focusId) main.current?.focus(); });
    }
    function refresh(event: PageTransitionEvent | Event) {
      if (event.type === "pageshow" && !(event as PageTransitionEvent).persisted) return;
      if (document.visibilityState === "visible") setEpoch((value) => value + 1);
    }
    window.addEventListener("popstate", pop);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener("popstate", pop);
      window.removeEventListener("pageshow", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);

  useEffect(() => {
    const address = browserHref(urlWith(location.path, location.filters), locale);
    if (window.location.pathname + window.location.search !== address) {
      history.replaceState({ ...history.state, discoveryQuery: location.query }, "", address);
    }
    if (!/^\/(?:clinics|doctors)\/[^/]+$/.test(location.path)) {
      applyRouteSeo(location.path, locale === "ar-EG" ? "ar-EG" : "en");
    }
  }, [locale, location]);

  function navigate(href: string, { query = "", preserveFocus, replace }: LocationOptions = {}) {
    const focusId = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.returnFocus : undefined;
    if (searchPaths.has(location.path)) {
      setReturnTo({ ...location, focusId });
    }
    if (focusId) history.replaceState({ ...history.state, discoveryFocus: focusId }, "");
    const nextData: HistoryData = { discoveryQuery: query };
    if (replace) history.replaceState(nextData, "", browserHref(href, locale));
    else history.pushState(nextData, "", browserHref(href, locale));
    const next = readLocation();
    if (next.path === "/compare" && !replace) setCompare(choices(next));
    setLocation(next);
    if (!preserveFocus) {
      window.scrollTo(0, 0);
      window.requestAnimationFrame(() => main.current?.focus());
    }
  }

  function toggleCompare(id: string) {
    const next = compare.includes(id) ? compare.filter((item) => item !== id) : [...compare, id].slice(0, 3);
    setCompare(next);
    if (location.path === "/compare") {
      const nextParams = new URLSearchParams();
      if (next.length) nextParams.set("choices", next.join(","));
      navigate(urlWith("/compare", nextParams), { replace: true, preserveFocus: true });
    }
  }

  const compareUrl = urlWith("/compare", new URLSearchParams(compare.length ? { choices: compare.join(",") } : {}));
  const active = location.path.startsWith("/clinics") ? "/clinics" : location.path === "/specialties" ? "/specialties" : "/";
  const context = {
    location, locale, epoch, navigate, compare, toggleCompare,
    searchHref: urlWith(returnTo.path === "/" ? "/search" : returnTo.path, returnTo.filters),
    searchQuery: returnTo.query, searchFocus: returnTo.focusId,
  };

  return <LocaleProvider locale={locale}><DiscoveryNavigation.Provider value={context}>
    <div className="cd-shell cat">
      <a className="cd-skip" href="#catalog-main">{copy.skip}</a>
      <header className="cat-header">
        <div className="cd-container cat-header-inner">
          <DiscoveryLink href="/" className="cat-brand"><Brand locale={locale} /></DiscoveryLink>
          <nav aria-label={copy.navigation}>
            <DiscoveryLink href="/" aria-current={active === "/" ? "page" : undefined}>
              <Stethoscope size={18} aria-hidden="true" />{copy.home}
            </DiscoveryLink>
            <DiscoveryLink href="/specialties" aria-current={active === "/specialties" ? "page" : undefined}>{copy.specialties}</DiscoveryLink>
            <DiscoveryLink href="/clinics" aria-current={active === "/clinics" ? "page" : undefined}>{copy.clinics}</DiscoveryLink>
            {import.meta.env.VITE_LOCAL_DISCOVERY_ENABLED === "1" && (
              <a href={browserHref("/nearby", locale)}>{copy.nearby}</a>
            )}
          </nav>
          <Button className="cat-language" variant="quiet" onClick={() => setLocale(locale === "ar-EG" ? "en-EG" : "ar-EG")}
            lang={locale === "ar-EG" ? "en" : "ar"}>{copy.language}</Button>
        </div>
      </header>
      <main ref={main} className="cd-container cat-main" tabIndex={-1} id="catalog-main">
        {compare.length > 0 && location.path !== "/compare" && <div className="cat-selection">
          <ListFilter size={20} aria-hidden="true" />
          <DiscoveryLink href={compareUrl} aria-disabled={compare.length < 2 || undefined}
            onClick={(event) => { if (compare.length < 2) event.preventDefault(); }}>{copy.compare}</DiscoveryLink>
          <bdi>{formatNumber(locale, compare.length)}</bdi>
          {compare.length < 2 && <span>{copy.compareMin}</span>}
        </div>}
        {location.path === "/compare" ? <Compare /> : location.path === "/specialties" ? <Specialties />
          : location.path.startsWith("/doctors/") ? <DoctorProfile key={location.path} />
          : location.path.startsWith("/clinics/") ? <ClinicProfile key={location.path} />
          : <Results key={location.path} />}
      </main>
      <footer className="cd-container cat-footer">
        <Compass size={16} aria-hidden="true" /><DiscoveryLink href="/specialties">{copy.specialties}</DiscoveryLink>
        <DiscoveryLink href="/clinics">{copy.clinics}</DiscoveryLink>
      </footer>
    </div>
  </DiscoveryNavigation.Provider></LocaleProvider>;
}
