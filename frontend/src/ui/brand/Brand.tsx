import "./brand.css";

const mark = new URL("./Mark.svg", import.meta.url).href;

interface BrandProps {
  locale: string;
  iconOnly?: boolean;
}

export function Brand({ locale, iconOnly = false }: BrandProps) {
  const arabic = locale.startsWith("ar");
  return (
    <span className="cd-brand">
      <span className="cd-brand-mark" aria-hidden="true">
        <img src={mark} alt="" width="32" height="32" />
      </span>
      <bdi className={iconOnly ? "cd-sr-only" : "cd-brand-word"} lang={arabic ? "ar" : "en"} translate="no">
        {arabic ? "كير دِسك" : "CareDesk"}
      </bdi>
    </span>
  );
}
