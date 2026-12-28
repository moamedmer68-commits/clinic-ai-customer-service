import { createContext, useContext, useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { direction, messages, type Locale } from "./messages";

const preference = "caredesk.shell.locale";
function parseLocale(value: string | null): Locale | undefined {
  if (value === "ar-EG" || value === "en-EG") return value;
}
export function initialLocale(): Locale {
  return parseLocale(new URLSearchParams(location.search).get("lang")) ??
    parseLocale(localStorage.getItem(preference)) ?? (navigator.language.startsWith("ar") ? "ar-EG" : "en-EG");
}

const Context = createContext<Locale>("en-EG");
export function LocaleProvider({ locale, children }: { locale: Locale; children: ReactNode }) {
  const initial = useRef<{ lang: string; dir: string; title: string } | null>(null);
  useLayoutEffect(() => {
    const root = document.documentElement;
    if (!initial.current) {
      initial.current = { lang: root.lang, dir: root.dir, title: document.title };
    }
    return () => {
      if (initial.current) {
        root.lang = initial.current.lang;
        root.dir = initial.current.dir;
        document.title = initial.current.title;
      }
    };
  }, []);
  useLayoutEffect(() => {
    const root = document.documentElement;
    const nextDir = direction(locale);
    if (root.lang !== locale) root.lang = locale;
    if (root.dir !== nextDir) root.dir = nextDir;
    const nextTitle = messages[locale].title;
    if (document.title !== nextTitle) document.title = nextTitle;
  }, [locale]);
  useEffect(() => {
    localStorage.setItem(preference, locale);
  }, [locale]);
  return <Context.Provider value={locale}>{children}</Context.Provider>;
}
export function useLocale() {
  const locale = useContext(Context);
  return { locale, t: messages[locale], dir: direction(locale) };
}
