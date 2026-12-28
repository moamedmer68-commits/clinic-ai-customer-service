import { BadgeCheck } from "lucide-react";
import { formatDate, formatFee, formatTime } from "../locale/format";
import { useLocale } from "../locale/LocaleProvider";
import type { Review } from "../fixtures/state";

export function Clinician({ alternate = false }: { alternate?: boolean }) {
  const { t, locale } = useLocale();
  return <div className="cd-clinician">
    <div className="cd-initials" aria-hidden="true">{locale === "ar-EG" ? (alternate ? "ع ن" : "م ن") : (alternate ? "ON" : "MN")}</div>
    <div><h2><bdi>{alternate ? t.alternate : t.doctor}</bdi></h2><p>{alternate ? t.dermatology : t.family}</p>
      <p className="cd-verified"><BadgeCheck size={16} aria-hidden="true" />{t.verified}</p>
    </div>
  </div>;
}

export function VisitSummary({ review, receipt = false }: { review: Review; receipt?: boolean }) {
  const { t, locale } = useLocale();
  return <dl className="cd-summary">
    <div><dt>{t.visitDate}</dt><dd><bdi>{formatDate(locale, review.instant)}</bdi><br/><bdi>{formatTime(locale, review.instant)}</bdi> · {t.timezone}</dd></div>
    <div><dt>{t.location}</dt><dd>{t.clinic} · {t.familyBranch}</dd></div>
    <div><dt>{t.fee}</dt><dd><bdi>{review.amountMinor === undefined ? t.unavailable : formatFee(locale, review.amountMinor)}</bdi></dd></div>
    {receipt ? <div><dt>{t.reference}</dt><dd><bdi translate="no">{review.reference}</bdi></dd></div>
      : <div><dt>{t.expires}</dt><dd><bdi>{formatTime(locale, review.expiresAt)}</bdi></dd></div>}
  </dl>;
}
