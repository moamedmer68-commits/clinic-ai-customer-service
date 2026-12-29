import { Globe2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider } from "../../ui/locale/LocaleProvider";
import { Live } from "./Live";
import { Notifications } from "./Notifications";
import { Staff } from "./Staff";
import { Waiting } from "./Waiting";
import { queueCopy } from "./messages";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./queue.css";

const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export default function QueueUpdates() {
  const [locale, setLocale] = useState(initialLocale);
  const [params] = useState(() => new URLSearchParams(location.search));
  const [scope] = useState(() => {
    const clinic = params.get("clinic") ?? "";
    const branch = params.get("branch") ?? "";
    return UUID.test(clinic) && UUID.test(branch) ? {clinic, branch} : null;
  });
  const service = params.get("service");
  const copy = queueCopy(locale);
  const path = location.pathname;
  const staff = path === "/work/queue/updates";
  const visit = path.match(/^\/visits\/([A-Za-z0-9_-]+)\/queue$/)?.[1];
  const scopedSearch = scope ? new URLSearchParams({...scope, lang: locale}).toString() : `lang=${locale}`;
  const pageTitle = visit ? copy.live : path === "/me/notifications" ? copy.notifications : staff ? copy.staff : copy.waiting;

  useEffect(() => {
    document.title = `${pageTitle} | ${copy.brand}`;
  }, [pageTitle, copy.brand]);

  return <LocaleProvider locale={locale}>
    <div className="cd-shell qu-shell">
      <a className="cd-skip" href="#queue-main">{copy.skip}</a>
      <header className="qu-header">
        <Brand locale={locale} />
        <Button variant="quiet" onClick={() => {
          const next = locale === "ar-EG" ? "en-EG" : "ar-EG";
          const url = new URL(location.href);
          url.searchParams.set("lang", next);
          history.replaceState(null, "", url);
          setLocale(next);
        }}><Globe2 size={18} aria-hidden="true" /> {copy.language}</Button>
      </header>
      <nav className="qu-nav" aria-label={staff ? copy.staff : copy.profile}>
        {staff ? <>
          <a href={`/work/queue?${scopedSearch}`}>{copy.queueDesk}</a>
          <a aria-current="page" href={`/work/queue/updates?${scopedSearch}`}>{copy.staff}</a>
          <a href={`/work/inbox?${scopedSearch}`}>{copy.supportDesk}</a>
        </> : <>
          <a href={`/me?lang=${locale}`}>{copy.profile}</a>
          <a href={`/search?lang=${locale}`}>{copy.search}</a>
          <a aria-current={path === "/me/notifications" ? "page" : undefined} href={`/me/notifications?lang=${locale}`}>{copy.notifications}</a>
        </>}
      </nav>
      <main id="queue-main" className="qu-main" tabIndex={-1}>
        {visit ? <Live visit={visit} locale={locale} /> : path === "/me/notifications" ? <Notifications locale={locale} /> :
          scope ? (staff ? <Staff scope={scope} locale={locale} /> :
            <Waiting scope={scope} service={service && UUID.test(service) ? service : null} locale={locale} />) :
          <Feedback phase="empty" title={copy.scope} />}
      </main>
    </div>
  </LocaleProvider>;
}
