import { Calendar, Clock3, MapPin, ShieldCheck } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { formatFee, formatNumber } from "../../ui/locale/format";
import type { Locale } from "../../ui/locale/messages";
import type { Names, Offering } from "./api";
import { discoveryCopy } from "./messages";
import { DiscoveryLink, useDiscovery } from "./navigation";

export function label(names: Names | null | undefined, locale: Locale) {
  return locale === "ar-EG" ? names?.ar || names?.en || "" : names?.en || names?.ar || "";
}

export function fee(item: Offering, locale: Locale) {
  return item.amount_minor !== null && item.currency === "EGP"
    ? formatFee(locale, item.amount_minor) : discoveryCopy(locale).feeMissing;
}

export function BackToResults() {
  const { locale, searchHref, searchQuery } = useDiscovery();
  return <DiscoveryLink className="cat-back" href={searchHref} query={searchQuery}>{discoveryCopy(locale).back}</DiscoveryLink>;
}

export function Title({ children, focus = false }: { children: ReactNode; focus?: boolean }) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focus && document.activeElement === document.getElementById("catalog-main")) title.current?.focus();
  }, [focus]);
  return <h1 tabIndex={-1} ref={title}>{children}</h1>;
}

export function Unavailable({ doctor, notFound, retry }: { doctor?: boolean; notFound: boolean; retry: () => void }) {
  const { locale } = useDiscovery();
  const copy = discoveryCopy(locale);
  return <section className="cat-empty-panel">
    <Title>{notFound ? doctor ? copy.unavailableDoctor : copy.unavailableClinic : copy.unavailable}</Title>
    <DiscoveryLink className="cd-button" href="/search">{copy.searchDoctors}</DiscoveryLink>
    {!notFound && <Button variant="secondary" onClick={retry}>{copy.retry}</Button>}
  </section>;
}

function nextTime(item: Offering, locale: Locale) {
  if (!item.next_time) return null;
  const time = new Date(item.next_time);
  if (!Number.isFinite(time.getTime())) return null;
  return new Intl.DateTimeFormat(locale, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: item.tz, timeZoneName: "short",
  }).format(time);
}

export function OfferingFacts({ item }: { item: Offering }) {
  const { locale } = useDiscovery();
  const copy = discoveryCopy(locale);
  const time = nextTime(item, locale);
  return <dl className="cat-facts">
    <div><dt>{copy.visit}</dt><dd><bdi>{label(item.service, locale)}</bdi></dd></div>
    <div><dt>{copy.fee}</dt><dd><bdi className="cat-fee">{fee(item, locale)}</bdi></dd></div>
    <div><dt><Clock3 size={16} aria-hidden="true" />{copy.duration}</dt>
      <dd><bdi>{formatNumber(locale, item.minutes)}</bdi> {copy.minute}</dd></div>
    {time && <div><dt><Calendar size={16} aria-hidden="true" />{copy.earliestVisit}</dt>
      <dd><time dateTime={item.next_time ?? undefined}><bdi>{time}</bdi></time></dd></div>}
  </dl>;
}

export function CompareButton({ item }: { item: Offering }) {
  const { locale, compare, toggleCompare } = useDiscovery();
  const copy = discoveryCopy(locale);
  const selected = compare.includes(item.id);
  const disabled = compare.length >= 3 && !selected;
  return <Button variant="secondary" aria-pressed={selected} aria-disabled={disabled}
    aria-label={`${selected ? copy.selected : copy.add}, ${label(item.doctor, locale)}, ${label(item.branch, locale)}`}
    title={disabled ? copy.compareMax : undefined} onClick={() => toggleCompare(item.id)}>
    {selected ? copy.selected : copy.add}
  </Button>;
}

export function ProviderCard({ item }: { item: Offering }) {
  const { locale } = useDiscovery();
  const copy = discoveryCopy(locale);
  const name = label(item.doctor, locale);
  const profile = "/doctors/" + encodeURIComponent(item.doctor_id) + "?" + new URLSearchParams({ branch: item.branch_id, visit: item.id });
  return <article className="cat-provider">
    <div className="cat-provider-identity">
      <div className="cat-avatar" aria-hidden="true"><ShieldCheck size={23} /></div>
      <div>
        <h3><DiscoveryLink href={profile} data-return-focus={item.id} id={`cat-offering-${item.id}`}><bdi>{name}</bdi></DiscoveryLink></h3>
        <p className="cat-muted"><bdi>{item.specialties.map((entry) => label(entry, locale)).join(locale === "ar-EG" ? "، " : ", ")}</bdi></p>
      </div>
    </div>
    <div className="cat-provider-place">
      <MapPin size={18} aria-hidden="true" />
      <p><DiscoveryLink href={"/clinics/" + encodeURIComponent(item.clinic_id)}><bdi>{label(item.clinic, locale)}</bdi></DiscoveryLink>
        <small><bdi>{label(item.branch, locale)}</bdi>{item.area && <> · <bdi>{label(item.area, locale)}</bdi></>}</small></p>
    </div>
    <div className="cat-provider-visit">
      <OfferingFacts item={item} />
      <CompareButton item={item} />
    </div>
    <span className="cd-sr-only">{copy.verified}</span>
  </article>;
}

export function Loading() {
  const { locale } = useDiscovery();
  return <Feedback phase="loading" title={discoveryCopy(locale).loading} />;
}
