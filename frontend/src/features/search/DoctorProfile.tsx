import { ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { applyDoctorSeo } from "../../seo/metadata";
import { Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useDirectory, type Doctor } from "./api";
import { BackToResults, CompareButton, label, Loading, OfferingFacts, Title, Unavailable } from "./Details";
import { discoveryCopy } from "./messages";
import { DiscoveryLink, useDiscovery } from "./navigation";

export function DoctorProfile() {
  const { locale, location, navigate, epoch } = useDiscovery();
  const copy = discoveryCopy(locale);
  const [retry, setRetry] = useState(0);
  const doctor = useDirectory<Doctor>("doctors/" + encodeURIComponent(location.path.split("/")[2]), locale, retry + epoch);
  useEffect(() => {
    if (doctor.status !== "ready") return;
    const { id, name, offerings } = doctor.value;
    const specs = [...new Map(offerings.flatMap((item) => item.specialties).map((item) => [item.code, item])).values()]
      .map((item) => label(item, locale))
      .filter(Boolean);
    applyDoctorSeo({
      id,
      name: label(name, locale),
      specialties: specs,
      locale: locale === "ar-EG" ? "ar-EG" : "en",
    });
  }, [doctor, locale]);
  if (doctor.status === "loading") return <Loading />;
  if (doctor.status === "error") return <Unavailable doctor notFound={doctor.code === "not_found"} retry={() => setRetry((value) => value + 1)} />;
  const { name, offerings } = doctor.value;
  const branches = [...new Map(offerings.map((item) => [item.branch_id, item])).values()];
  const branch = branches.find((item) => item.branch_id === location.filters.get("branch")) ?? branches[0];
  const practiceVisits = offerings.filter((item) => item.branch_id === branch?.branch_id);
  const activeVisit = practiceVisits.find((item) => item.id === location.filters.get("visit")) ?? practiceVisits[0];
  const specialties = [...new Map(offerings.flatMap((item) => item.specialties).map((item) => [item.code, item])).values()];
  const qualifications = [...new Map(offerings.flatMap((item) => item.qualifications)
    .filter((qualification) => qualification.title)
    .map((qualification) => [JSON.stringify(qualification), qualification])).values()];

  return <>
    <BackToResults />
    <article className="cat-detail">
      <div className="cat-detail-intro">
        <div className="cat-avatar cat-avatar-large"><ShieldCheck size={38} aria-hidden="true" /></div>
        <div><Title focus><bdi>{label(name, locale)}</bdi></Title>
          <p>{copy.verified}</p>
          <p className="cat-muted"><bdi>{specialties.map((item) => label(item, locale)).join(locale === "ar-EG" ? "، " : ", ")}</bdi></p>
        </div>
      </div>
      <div className="cat-detail-layout">
        <section className="cat-panel" aria-labelledby="cat-visits">
          <h2 id="cat-visits">{copy.services}</h2>
          {branch && activeVisit ? <>
            <div className="cat-detail-fields">
              <Field label={copy.practice}><Select name="branch" value={branch.branch_id} onChange={(event) => {
                const params = new URLSearchParams({ branch: event.currentTarget.value });
                navigate(location.path + "?" + params, { replace: true, preserveFocus: true });
              }}>
                {branches.map((item) => <option key={item.branch_id} value={item.branch_id}>
                  {label(item.branch, locale)} · {label(item.clinic, locale)}</option>)}</Select></Field>
              <Field label={copy.visit}><Select name="visit" value={activeVisit.id} onChange={(event) => {
                const params = new URLSearchParams({ branch: branch.branch_id, visit: event.currentTarget.value });
                navigate(location.path + "?" + params, { replace: true, preserveFocus: true });
              }}>
                {practiceVisits.map((item) => <option key={item.id} value={item.id}>{label(item.service, locale)}</option>)}
              </Select></Field>
            </div>
            <OfferingFacts item={activeVisit} />
            <div className="cat-action-row">
              <CompareButton item={activeVisit} />
              <DiscoveryLink href={"/clinics/" + encodeURIComponent(branch.clinic_id)}><bdi>{label(branch.clinic, locale)}</bdi></DiscoveryLink>
            </div>
          </> : <Feedback phase="empty" title={copy.noVisits} />}
        </section>
        {qualifications.length > 0 && <section className="cat-panel" aria-labelledby="cat-qualifications">
          <h2 id="cat-qualifications">{copy.qualifications}</h2>
          <ul className="cat-credentials">{qualifications.map((item) => <li key={JSON.stringify(item)}>
            <bdi>{item.title}</bdi>{item.institution && <small><bdi>{item.institution}</bdi></small>}
          </li>)}</ul>
        </section>}
      </div>
    </article>
  </>;
}
