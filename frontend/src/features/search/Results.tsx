import { MapPin, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { formatNumber } from "../../ui/locale/format";
import { Drawer } from "../../ui/overlays/Dialog";
import { DiscoveryError, readDirectory, useDirectory, type Clinic, type Facet, type Offering, type Page, type Taxonomy } from "./api";
import { label, Loading, ProviderCard, Title } from "./Details";
import { discoveryCopy } from "./messages";
import { DiscoveryLink, useDiscovery } from "./navigation";

const wideScreen = "(min-width: 900px)";
function subscribeWide(change: () => void) {
  const media = matchMedia(wideScreen);
  media.addEventListener("change", change);
  return () => media.removeEventListener("change", change);
}

const minorToInput = (value: string | null) => value === null || !/^\d+$/.test(value) ? "" : String(Number(value) / 100);
function inputToMinor(raw: string) {
  if (!raw.trim()) return null;
  const standard = raw.trim().replace(/[٠-٩۰-۹]/g, (char) => String(char.charCodeAt(0) & 0x0f))
    .replace("٫", ".").replace(",", ".");
  if (!/^\d{1,7}(\.\d{1,2})?$/.test(standard)) return NaN;
  const value = Math.round(Number(standard) * 100);
  return value <= 100_000_000 ? value : NaN;
}

function options(items: Facet[], locale: "en-EG" | "ar-EG") {
  return [...items].sort((left, right) => label(left, locale).localeCompare(label(right, locale), locale))
    .map((item) => <option key={item.code} value={item.code}>{label(item, locale)}</option>);
}

type SearchFields = {
  query: string; governorate: string; area: string; specialty: string; gender: string;
  min: string; max: string; date: string; sort: string;
};

function initial(fields: URLSearchParams, query: string): SearchFields {
  const get = (key: string) => fields.get(key) ?? "";
  return {
    query, governorate: get("governorate"), area: get("area"), specialty: get("specialty"), gender: get("gender"),
    min: minorToInput(fields.get("min_fee")), max: minorToInput(fields.get("max_fee")), date: get("date"),
    sort: get("sort") || "relevance",
  };
}

function SearchFilters({ dateEnabled, kind, home }: { dateEnabled: boolean; kind: "clinics" | "doctors"; home: boolean }) {
  const { locale, location, navigate, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const [fields, setFields] = useState(() => initial(location.filters, location.query));
  useEffect(() => { setFields(initial(location.filters, location.query)); }, [location.filters, location.query]);
  const [drawer, setDrawer] = useState(false);
  const [validation, setValidation] = useState<{ min?: string; max?: string }>({});
  const [taxRetry, setTaxRetry] = useState(0);
  const minInput = useRef<HTMLInputElement>(null);
  const maxInput = useRef<HTMLInputElement>(null);
  const wide = useSyncExternalStore(subscribeWide, () => matchMedia(wideScreen).matches);
  const specialties = useDirectory<Taxonomy>("specializations", locale, epoch + taxRetry);
  const governorates = useDirectory<Taxonomy>("governorates", locale, epoch + taxRetry);
  const areas = useDirectory<Taxonomy>("areas", locale, epoch + taxRetry);
  const hasTaxonomyError = [specialties, governorates, areas].some((facet) => facet.status === "error");
  const areaOptions = areas.status === "ready" ? areas.value.items.filter((entry) => !fields.governorate || fields.governorate === entry.governorate) : [];
  const updates = <K extends keyof SearchFields>(key: K, value: SearchFields[K]) => setFields((prev) => ({ ...prev, [key]: value }));

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const min = inputToMinor(fields.min);
    const max = inputToMinor(fields.max);
    if (Number.isNaN(min) || Number.isNaN(max) || min !== null && max !== null && min > max) {
      const next = { min: Number.isNaN(min) ? copy.range : undefined,
        max: Number.isNaN(max) ? copy.range : min !== null && max !== null && max < min ? copy.rangeOrder : undefined };
      setValidation(next);
      if (next.min) minInput.current?.focus();
      else maxInput.current?.focus();
      return;
    }
    const params = new URLSearchParams();
    const entries = { governorate: fields.governorate, area: fields.area, specialty: fields.specialty, gender: fields.gender,
      min_fee: min?.toString(), max_fee: max?.toString(), date: fields.date, sort: fields.sort === "relevance" ? "" : fields.sort };
    for (const [key, value] of Object.entries(entries)) if (value) params.set(key, value);
    setValidation({});
    setDrawer(false);
    const next = kind === "clinics" ? "/clinics" : "/search";
    navigate(next + (params.size ? "?" + params : ""), { query: fields.query.trim(), preserveFocus: location.path === next });
  }

  const secondary = <>
    <Field label={copy.specialty}><Select name="specialty" value={fields.specialty} onChange={(event) => updates("specialty", event.currentTarget.value)}>
      <option value="">{copy.all}</option>{specialties.status === "ready" && options(specialties.value.items, locale)}
    </Select></Field>
    <Field label={copy.gender}><Select name="gender" value={fields.gender} onChange={(event) => updates("gender", event.currentTarget.value)}>
      <option value="">{copy.all}</option><option value="female">{copy.female}</option><option value="male">{copy.male}</option>
    </Select></Field>
    <Field label={copy.min} error={validation.min}><input ref={minInput} inputMode="decimal" name="min_fee" autoComplete="off"
      dir="ltr" maxLength={10} value={fields.min} onChange={(event) => updates("min", event.currentTarget.value)} /></Field>
    <Field label={copy.max} error={validation.max}><input ref={maxInput} inputMode="decimal" name="max_fee" autoComplete="off"
      dir="ltr" maxLength={10} value={fields.max} onChange={(event) => updates("max", event.currentTarget.value)} /></Field>
    <Field label={copy.date} hint={!dateEnabled && copy.dateHint}>
      <input name="date" type="date" autoComplete="off" disabled={!dateEnabled}
        value={fields.date} onChange={(event) => updates("date", event.currentTarget.value)} />
    </Field>
  </>;

  return <section className="cat-form-panel">
    <form id="cat-search" className="cat-search-form" onSubmit={submit} aria-label={copy.search} autoComplete="off">
      <div className="cat-search-primary">
        <Field label={copy.query}><input name="q" type="search" autoComplete="off" maxLength={160}
          dir="auto" value={fields.query} onChange={(event) => updates("query", event.currentTarget.value)} /></Field>
        <Field label={copy.governorate}><Select name="governorate" value={fields.governorate} onChange={(event) => {
          const governorate = event.currentTarget.value;
          setFields((prev) => ({ ...prev, governorate, area: "" }));
        }}>
          <option value="">{copy.all}</option>{governorates.status === "ready" && options(governorates.value.items, locale)}
        </Select></Field>
        <Field label={copy.area}><Select name="area" value={fields.area} onChange={(event) => updates("area", event.currentTarget.value)}>
          <option value="">{copy.all}</option>{options(areaOptions, locale)}
        </Select></Field>
        <Button type="submit"><Search size={18} aria-hidden="true" />{copy.search}</Button>
      </div>
      {wide && !home && <fieldset className="cat-extra-filters"><legend>{copy.filters}</legend>{secondary}</fieldset>}
      {!wide && !home && <Button variant="secondary" onClick={() => setDrawer(true)}><SlidersHorizontal size={18} aria-hidden="true" />{copy.filters}</Button>}
      {hasTaxonomyError && <Button variant="quiet" onClick={() => setTaxRetry((value) => value + 1)}>{copy.retry}</Button>}
    </form>
    {!wide && drawer && <Drawer open title={copy.filters} closeLabel={copy.close} onClose={() => setDrawer(false)}>
      <form className="cat-drawer-fields" onSubmit={submit} autoComplete="off">
        {secondary}
        <Button type="submit">{copy.apply}</Button>
      </form>
    </Drawer>}
  </section>;
}

function ClinicCard({ clinic }: { clinic: Clinic }) {
  const { locale } = useDiscovery();
  return <article className="cat-clinic-row">
    <MapPin size={22} aria-hidden="true" />
    <div><h3><DiscoveryLink href={"/clinics/" + encodeURIComponent(clinic.slug || clinic.id)}><bdi>{label(clinic.name, locale)}</bdi></DiscoveryLink></h3>
      <p className="cat-muted"><bdi>{clinic.branches.map((branch) => label(branch.name, locale)).join(locale === "ar-EG" ? "، " : ", ")}</bdi></p></div>
  </article>;
}

export function Results() {
  const { locale, location, navigate, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const home = location.path === "/";
  const kind = location.path === "/clinics" ? "clinics" : "doctors";
  const [retry, setRetry] = useState(0);
  const params = new URLSearchParams(location.filters);
  if (location.query) params.set("q", location.query);
  const endpoint = kind + "?" + params;
  const list = useDirectory<Page<Offering | Clinic>>(endpoint, locale, epoch + retry);
  const dataKey = JSON.stringify([endpoint, locale, epoch, retry]);
  const [extra, setExtra] = useState<{ key: string; cursor: string | null; rows: (Offering | Clinic)[] }>();
  const [loadingPage, setLoadingPage] = useState(false);
  const [pageError, setPageError] = useState<{ code: string; key: string }>();
  const activeRequest = useRef<AbortController>();
  const restoredFocus = useRef<string>();
  const rows = list.status === "ready" && pageError?.key !== dataKey
    ? [...list.value.items, ...(extra?.key === dataKey ? extra.rows : [])] : [];
  const cursor = extra?.key === dataKey ? extra.cursor : list.status === "ready" ? list.value.next_cursor : null;
  const dateEnabled = list.status === "ready" && list.value.date_enabled;

  useEffect(() => {
    setLoadingPage(false);
    return () => activeRequest.current?.abort();
  }, [dataKey]);

  useEffect(() => {
    const id = location.focusId;
    if (id && restoredFocus.current !== id && list.status === "ready") {
      const target = document.getElementById("cat-offering-" + id);
      (target ?? document.getElementById("catalog-main"))?.focus();
      restoredFocus.current = id;
    }
  }, [list.status, location.focusId]);

  function nextPage() {
    if (!cursor || loadingPage) return;
    const query = new URLSearchParams(params);
    query.set("cursor", cursor);
    const abort = new AbortController();
    activeRequest.current = abort;
    setLoadingPage(true);
    readDirectory<Page<Offering | Clinic>>(kind + "?" + query, locale, abort.signal).then((next) => {
      if (abort.signal.aborted) return;
      setExtra((prev) => ({ key: dataKey, cursor: next.next_cursor, rows: [...(prev?.key === dataKey ? prev.rows : []), ...next.items] }));
    }).catch((error: unknown) => {
      if (!abort.signal.aborted) setPageError({ key: dataKey, code: error instanceof DiscoveryError ? error.code : "unavailable" });
    }).finally(() => { if (!abort.signal.aborted) setLoadingPage(false); });
  }

  function useFilters(next: URLSearchParams, query = location.query) {
    navigate((kind === "clinics" ? "/clinics" : "/search") + (next.size ? "?" + next : ""), { query, preserveFocus: true });
  }

  const error = list.status === "error" ? list.code : pageError?.key === dataKey ? pageError.code : undefined;
  const resetAvailability = () => {
    const next = new URLSearchParams(location.filters);
    next.delete("date");
    if (next.get("sort") === "earliest") next.delete("sort");
    useFilters(next);
  };

  return <>
    <section className={home ? "cat-hero" : "cat-page-intro"}>
      <Title>{kind === "clinics" ? copy.clinics : copy.searchHeading}</Title>
      {home && <p>{copy.intro}</p>}
      <SearchFilters dateEnabled={dateEnabled} kind={kind} home={home} />
    </section>
    <section className="cat-results" aria-labelledby="cat-results-title" aria-busy={list.status === "loading" || loadingPage}>
      <div className="cat-results-toolbar">
        <div><h2 id="cat-results-title">{home ? copy.doctors : copy.results}</h2>
          <span className="cat-loaded" role="status">{list.status === "ready" && !error && formatNumber(locale, rows.length)}</span></div>
        {!home && <Field label={copy.sort}><Select name="sort" value={location.filters.get("sort") ?? "relevance"} onChange={(event) => {
          const next = new URLSearchParams(location.filters);
          const sort = event.currentTarget.value;
          if (sort === "relevance") next.delete("sort"); else next.set("sort", sort);
          useFilters(next);
        }}><option value="relevance">{copy.relevance}</option><option value="price">{copy.price}</option>
          <option value="earliest" disabled={!dateEnabled}>{copy.earliest}</option></Select></Field>}
      </div>
      {error === "availability_unavailable" ? <Feedback phase="error" title={copy.dateUnavailable}
        action={<Button onClick={resetAvailability}>{copy.withoutDate}</Button>} />
        : error ? <Feedback phase={error === "stale_cursor" ? "stale" : "error"}
          title={error === "stale_cursor" ? copy.stale : copy.unavailable}
          action={<Button onClick={() => setRetry((value) => value + 1)}>{error === "stale_cursor" ? copy.refresh : copy.retry}</Button>} />
        : list.status === "loading" ? <Loading />
        : rows.length === 0 ? <Feedback phase="empty" title={kind === "clinics" ? copy.emptyClinics : copy.empty}
          action={<Button variant="secondary" onClick={() => useFilters(new URLSearchParams(), "")}>{copy.clear}</Button>} />
        : <div className="cat-result-list">
          {rows.map((item) => "branches" in item ? <ClinicCard key={item.id} clinic={item} /> : <ProviderCard key={item.id} item={item} />)}
        </div>}
      {!error && cursor && <Button className="cat-more" variant="secondary" busy={loadingPage} onClick={nextPage}>{copy.loadMore}</Button>}
      {home && <div className="cat-home-links"><DiscoveryLink href="/specialties">{copy.specialties}</DiscoveryLink><DiscoveryLink href="/clinics">{copy.clinics}</DiscoveryLink></div>}
    </section>
  </>;
}

export function Specialties() {
  const { locale, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const [retry, setRetry] = useState(0);
  const taxonomy = useDirectory<Taxonomy>("specializations", locale, epoch + retry);
  return <section className="cat-page-intro">
    <Title>{copy.specialties}</Title>
    {taxonomy.status === "loading" ? <Loading />
      : taxonomy.status === "error" ? <Feedback phase="error" title={copy.unavailable}
        action={<Button onClick={() => setRetry((value) => value + 1)}>{copy.retry}</Button>} />
      : taxonomy.value.items.length === 0 ? <Feedback phase="empty" title={copy.noSpecialties} />
      : <ul className="cat-specialties">{[...taxonomy.value.items].sort((a, b) => label(a, locale).localeCompare(label(b, locale), locale))
        .map((item) => <li key={item.code}><DiscoveryLink href={"/search?" + new URLSearchParams({ specialty: item.code })}>
          <bdi>{label(item, locale)}</bdi></DiscoveryLink></li>)}</ul>}
    <DiscoveryLink href="/clinics">{copy.clinics}</DiscoveryLink>
  </section>;
}
