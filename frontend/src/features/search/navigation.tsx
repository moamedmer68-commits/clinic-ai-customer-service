import { createContext, useContext, type AnchorHTMLAttributes, type MouseEvent } from "react";
import type { Locale } from "../../ui/locale/messages";

export type SearchLocation = { path: string; filters: URLSearchParams; query: string; focusId?: string };
export type LocationOptions = { query?: string; replace?: boolean; preserveFocus?: boolean };
type Navigation = {
  location: SearchLocation;
  locale: Locale;
  epoch: number;
  navigate: (href: string, options?: LocationOptions) => void;
  compare: string[];
  toggleCompare: (id: string) => void;
  searchHref: string;
  searchQuery: string;
  searchFocus?: string;
};

export const DiscoveryNavigation = createContext<Navigation | null>(null);
export function useDiscovery() {
  const value = useContext(DiscoveryNavigation);
  if (!value) throw new Error("Discovery route requires its navigation provider");
  return value;
}

export function browserHref(path: string, locale: Locale) {
  const url = new URL(path, window.location.origin);
  url.searchParams.set("lang", locale);
  return url.pathname + url.search;
}

export function DiscoveryLink({ href, children, onClick, ...props }: AnchorHTMLAttributes<HTMLAnchorElement> & {
  href: string; query?: string;
}) {
  const { locale, navigate } = useDiscovery();
  const { query, ...anchorProps } = props;
  const url = browserHref(href, locale);
  function follow(event: MouseEvent<HTMLAnchorElement>) {
    onClick?.(event);
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey || anchorProps.target) return;
    event.preventDefault();
    navigate(url, { query });
  }
  return <a {...anchorProps} href={url} onClick={follow}>{children}</a>;
}
