import { useEffect, useState } from "react";
import type { Locale } from "../../ui/locale/messages";

export type Names = { ar?: string; en?: string };
export type Facet = Names & { code: string; governorate?: string | null };
export type Offering = {
  id: string;
  doctor_id: string;
  doctor: Names;
  clinic_id: string;
  clinic: Names;
  branch_id: string;
  branch: Names;
  area: Facet | null;
  governorate: Facet | null;
  tz: string;
  specialties: Facet[];
  qualifications: { title?: string; institution?: string }[];
  service_type: string;
  service: Names;
  minutes: number;
  amount_minor: number | null;
  currency: string | null;
  next_time: string | null;
};
export type Branch = {
  id: string;
  name: Names;
  area: Facet | null;
  governorate: Facet | null;
  tz: string;
  phone: string | null;
  address: { street_ar?: string; street_en?: string; district_ar?: string; district_en?: string };
};
export type Clinic = { id: string; slug?: string; name: Names; branches: Branch[] };
export type Doctor = { id: string; name: Names; offerings: Offering[] };
export type ClinicDetail = Clinic & { offerings: Offering[] };
export type Page<T> = { items: T[]; next_cursor: string | null; date_enabled: boolean };
export type Comparison = { items: Offering[]; omitted: number; comparable: boolean };
export type Taxonomy = { items: Facet[] };

export class DiscoveryError extends Error {
  constructor(readonly code: string) { super(code); }
}

export async function readDirectory<T>(path: string, locale: Locale, signal: AbortSignal): Promise<T> {
  const response = await fetch("/api/v1/directory/" + path, {
    headers: { Accept: "application/json", "Accept-Language": locale },
    signal,
    cache: "no-store",
    credentials: "omit",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { error?: { code?: string } } | null;
    throw new DiscoveryError(body?.error?.code ?? (response.status === 404 ? "not_found" : "unavailable"));
  }
  return await response.json() as T;
}

type Resource<T> =
  | { status: "loading" }
  | { status: "ready"; value: T }
  | { status: "error"; code: string };

export function useDirectory<T>(path: string, locale: Locale, retry = 0): Resource<T> {
  const key = JSON.stringify([path, locale, retry]);
  const [response, setResponse] = useState<{ key: string; result: Resource<T> }>();
  useEffect(() => {
    const abort = new AbortController();
    readDirectory<T>(path, locale, abort.signal).then(
      (value) => { if (!abort.signal.aborted) setResponse({ key, result: { status: "ready", value } }); },
      (error: unknown) => {
        if (!abort.signal.aborted) setResponse({
          key, result: { status: "error", code: error instanceof DiscoveryError ? error.code : "unavailable" },
        });
      },
    );
    return () => abort.abort();
  }, [key, path, locale]);
  return response?.key === key ? response.result : { status: "loading" };
}
