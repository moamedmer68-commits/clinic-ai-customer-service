import { MapPin, Printer } from "lucide-react";
import qrcode from "qrcode-generator";
import { useEffect, useMemo, useState } from "react";
import { applyClinicSeo } from "../../seo/metadata";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useDirectory, type Branch, type ClinicDetail } from "./api";
import { BackToResults, label, Loading, ProviderCard, Title, Unavailable } from "./Details";
import { discoveryCopy } from "./messages";
import { useDiscovery } from "./navigation";

function BranchDetails({ branch }: { branch: Branch }) {
  const { locale } = useDiscovery();
  const copy = discoveryCopy(locale);
  const ar = locale === "ar-EG";
  const street = ar ? branch.address.street_ar || branch.address.street_en : branch.address.street_en || branch.address.street_ar;
  const district = ar ? branch.address.district_ar || branch.address.district_en : branch.address.district_en || branch.address.district_ar;
  const address = [street, district, label(branch.area, locale)].filter(Boolean).join(ar ? "، " : ", ");
  const phone = branch.phone && /^\+?[0-9 ()-]{3,32}$/.test(branch.phone) ? branch.phone : null;
  return <dl className="cat-branch-facts">
    {address && <div><dt><MapPin size={17} aria-hidden="true" />{copy.address}</dt><dd><bdi>{address}</bdi></dd></div>}
    {phone && <div><dt>{copy.phone}</dt><dd><a href={"tel:" + phone.replace(/[^+0-9]/g, "")}><bdi dir="ltr">{phone}</bdi></a></dd></div>}
    <div><dt>{copy.zone}</dt><dd><bdi dir="ltr">{branch.tz}</bdi></dd></div>
  </dl>;
}

function ClinicCode({ clinic }: { clinic: ClinicDetail }) {
  const { locale } = useDiscovery();
  const copy = discoveryCopy(locale);
  const canonical = new URL("/clinics/" + encodeURIComponent(clinic.slug || clinic.id), window.location.origin).href;
  const image = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(canonical, "Byte");
    code.make();
    return { src: code.createDataURL(5, 20), size: code.getModuleCount() * 5 + 40 };
  }, [canonical]);
  function printCurrent() { window.print(); }
  return <section className="cat-panel cat-print" aria-labelledby="cat-share-clinic">
    <h2 id="cat-share-clinic">{copy.share}</h2>
    <div className="cat-share-card">
      <img src={image.src} alt={copy.qr} width={image.size} height={image.size} />
      <div><p>{copy.clinicLink}</p><a href={canonical} dir="ltr" translate="no">{canonical}</a>
        <Button variant="secondary" onClick={printCurrent}><Printer size={18} aria-hidden="true" />{copy.print}</Button></div>
    </div>
  </section>;
}

export function ClinicProfile() {
  const { locale, location, navigate, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const [retry, setRetry] = useState(0);
  const data = useDirectory<ClinicDetail>("clinics/" + encodeURIComponent(location.path.split("/")[2]), locale, epoch + retry);
  useEffect(() => {
    if (data.status !== "ready") return;
    const clinic = data.value;
    const branch = clinic.branches.find((item) => item.id === location.filters.get("branch")) ?? clinic.branches[0];
    const ar = locale === "ar-EG";
    const street = branch
      ? (ar ? branch.address.street_ar || branch.address.street_en : branch.address.street_en || branch.address.street_ar)
      : undefined;
    applyClinicSeo({
      slugOrId: clinic.slug || clinic.id,
      name: label(clinic.name, locale),
      area: branch?.area ? label(branch.area, locale) : undefined,
      phone: branch?.phone,
      street,
      locale: ar ? "ar-EG" : "en",
    });
  }, [data, locale, location.filters]);
  if (data.status === "loading") return <Loading />;
  if (data.status === "error") return <Unavailable notFound={data.code === "not_found"} retry={() => setRetry((value) => value + 1)} />;
  const clinic = data.value;
  const branch = clinic.branches.find((item) => item.id === location.filters.get("branch")) ?? clinic.branches[0];
  const visits = clinic.offerings.filter((item) => item.branch_id === branch?.id);
  return <div className="cat-clinic-detail">
    <BackToResults />
    <Title focus><bdi>{label(clinic.name, locale)}</bdi></Title>
    <div className="cat-detail-layout">
      <section className="cat-panel" aria-labelledby="cat-clinic-branches">
        <h2 id="cat-clinic-branches">{copy.branches}</h2>
        {branch && <>
          <Field label={copy.branch}><Select name="branch" value={branch.id} onChange={(event) => {
            navigate(location.path + "?" + new URLSearchParams({ branch: event.currentTarget.value }), { replace: true, preserveFocus: true });
          }}>{clinic.branches.map((item) => <option key={item.id} value={item.id}>{label(item.name, locale)}</option>)}</Select></Field>
          <BranchDetails branch={branch} />
        </>}
      </section>
      <ClinicCode clinic={clinic} />
    </div>
    <section className="cat-results cat-clinic-offerings" aria-labelledby="cat-published-visits">
      <h2 id="cat-published-visits">{copy.services}</h2>
      {visits.length ? <div className="cat-result-list">{visits.map((item) => <ProviderCard key={item.id} item={item} />)}</div>
        : <Feedback phase="empty" title={copy.noVisits} />}
    </section>
  </div>;
}
