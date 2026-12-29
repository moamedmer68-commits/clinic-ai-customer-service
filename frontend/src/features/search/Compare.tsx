import { useRef, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useDirectory, type Comparison } from "./api";
import { BackToResults, label, Loading, OfferingFacts, Title } from "./Details";
import { discoveryCopy } from "./messages";
import { DiscoveryLink, useDiscovery } from "./navigation";

function Choices() {
  const { locale, compare, toggleCompare, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const [retry, setRetry] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const data = useDirectory<Comparison>("doctors?" + new URLSearchParams({ compare: compare.join(",") }), locale, epoch + retry);
  return <section aria-labelledby="compare-details">
    <h2 id="compare-details" className="cd-sr-only" tabIndex={-1} ref={heading}>{copy.compare}</h2>
    {data.status === "loading" ? <Loading />
      : data.status === "error" ? <Feedback phase="error" title={copy.unavailable}
        action={<Button onClick={() => setRetry((value) => value + 1)}>{copy.retry}</Button>} />
      : <>
        {data.value.omitted > 0 && <Feedback phase="stale" title={copy.omitted} />}
        {data.value.items.length > 1 && !data.value.comparable && <p className="cat-comparison-notice">{copy.comparisonLimit}</p>}
        {data.value.items.length < 2 && <p>{copy.compareMin}</p>}
        <div className="cat-compare-grid">
          {data.value.items.map((item) => <article className="cat-panel cat-comparison" key={item.id}>
            <h3 className="cat-compare-name"><DiscoveryLink href={"/doctors/" + encodeURIComponent(item.doctor_id)
              + "?" + new URLSearchParams({ branch: item.branch_id, visit: item.id })}><bdi>{label(item.doctor, locale)}</bdi></DiscoveryLink></h3>
            <p><bdi>{label(item.clinic, locale)}</bdi></p>
            <p className="cat-muted"><bdi>{label(item.branch, locale)}</bdi></p>
            <p className="cat-muted"><bdi>{label(item.area, locale)}</bdi></p>
            <OfferingFacts item={item} />
            <Button variant="quiet" aria-label={`${copy.remove} ${label(item.doctor, locale)}, ${label(item.branch, locale)}`}
              onClick={() => { toggleCompare(item.id); heading.current?.focus(); }}>{copy.remove}</Button>
          </article>)}
        </div>
      </>}
  </section>;
}

export function Compare() {
  const { locale, compare } = useDiscovery();
  const copy = discoveryCopy(locale);
  return <div className="cat-compare">
    <BackToResults />
    <Title focus>{copy.compareTitle}</Title>
    {compare.length ? <Choices /> : <Feedback phase="empty" title={copy.compareMin}
      action={<DiscoveryLink href="/search">{copy.searchDoctors}</DiscoveryLink>} />}
  </div>;
}
