import { CalendarDays, ClipboardList, Search, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Brand } from "../brand/Brand";
import type { Audience } from "../fixtures/state";
import { useLocale } from "../locale/LocaleProvider";

const routes = { public: Search, patient: CalendarDays, staff: ClipboardList, admin: ShieldCheck };
export function Shell({ audience, onAudience, onLanguage, children }: {
  audience: Audience; onAudience: (view: Audience) => void; onLanguage: () => void; children: ReactNode;
}) {
  const { locale, t } = useLocale();
  return <div className="cd-shell">
    <a className="cd-skip" href="#shell-main">{t.skip}</a>
    <header className="cd-header">
      <div className="cd-container cd-header-content">
        <Brand locale={locale} />
        <nav className="cd-navigation" aria-label={t.navigation}>
          {(Object.entries(routes) as [Audience, typeof CalendarDays][]).map(([id, Icon]) =>
            <button key={id} type="button" aria-current={id === audience ? "page" : undefined} onClick={() => onAudience(id)}>
              <Icon size={18} aria-hidden="true" />
              {id === "patient" ? <><span className="cd-nav-wide">{t.patient}</span><span className="cd-nav-narrow">{t.visits}</span></>
                : <span>{t[id]}</span>}
            </button>
          )}
        </nav>
        <button className="cd-language" type="button" data-testid="shell-language" onClick={onLanguage}
          lang={locale === "en-EG" ? "ar" : "en"}>{t.language}</button>
      </div>
    </header>
    <main id="shell-main" className="cd-container cd-main" tabIndex={-1}>{children}</main>
    <footer className="cd-container cd-footer">{t.sample}</footer>
  </div>;
}
