import type { Locale } from "../../ui/locale/messages";

export type Label = { ar?: string; en?: string };
export type FacetItem = { code: string; ar: string; en: string; governorate?: string };
export type InsurerItem = { code: string; name_ar: string; name_en: string };
export type BranchInsurer = {
  code: string;
  name_ar: string;
  name_en: string;
  effective_from: string;
  effective_until: string | null;
  terms: string;
  coverage_disclaimer: string;
};
export type RatingSummary = { published_count: number; average_stars: number };

export type LocalCard = {
  id: string;
  doctor_id: string;
  doctor: Label;
  clinic_id: string;
  clinic: Label;
  branch_id: string;
  branch: Label;
  area: FacetItem | null;
  governorate: FacetItem | null;
  tz: string;
  phone: string | null;
  address: { street_ar?: string; street_en?: string; district_ar?: string; district_en?: string };
  lat: number | null;
  lon: number | null;
  specialties: Array<{ code: string; ar?: string; en?: string }>;
  gender: string | null;
  service_type: string;
  service: Label;
  minutes: number;
  amount_minor: number | null;
  currency: string | null;
  distance_km: number | null;
  insurers: BranchInsurer[];
  rating: RatingSummary | null;
};

export type LocalDiscoveryResponse = {
  mode: "nearby" | "manual_area";
  location_retained: boolean;
  ratings_available: boolean;
  visit_date: string;
  coverage_disclaimer: string;
  items: LocalCard[];
};

export type NearbyPayload = {
  location_consent: boolean;
  lat?: number;
  lon?: number;
  radius_km?: number;
  governorate?: string;
  area?: string;
  insurance_code?: string;
  visit_date?: string;
  min_rating?: number;
};

export class LocalDiscoveryApiError extends Error {
  code: string;
  status: number;
  constructor(code: string, status: number, message: string) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

export function pickLabel(locale: Locale, label?: Label | null): string {
  if (!label) return "";
  return locale === "ar-EG" ? (label.ar || label.en || "") : (label.en || label.ar || "");
}

async function requestJson<T>(url: string, locale: Locale, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      Accept: "application/json",
      "Accept-Language": locale,
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const code = payload?.error?.code ?? "unavailable";
    const message = payload?.error?.message ?? "Local discovery is unavailable.";
    throw new LocalDiscoveryApiError(code, response.status, message);
  }
  return payload as T;
}

export async function fetchInsurers(locale: Locale, signal?: AbortSignal): Promise<InsurerItem[]> {
  const data = await requestJson<{ items: InsurerItem[] }>("/api/v1/directory/insurers", locale, { signal });
  return data.items ?? [];
}

export async function fetchLocalDoctors(
  params: { governorate?: string; area?: string; insurance_code?: string; visit_date?: string; min_rating?: string },
  locale: Locale,
  signal?: AbortSignal,
): Promise<LocalDiscoveryResponse> {
  const query = new URLSearchParams();
  if (params.governorate) query.set("governorate", params.governorate);
  if (params.area) query.set("area", params.area);
  if (params.insurance_code) query.set("insurance_code", params.insurance_code);
  if (params.visit_date) query.set("visit_date", params.visit_date);
  if (params.min_rating) query.set("min_rating", params.min_rating);
  const qs = query.toString();
  return requestJson<LocalDiscoveryResponse>(
    `/api/v1/directory/local-doctors${qs ? `?${qs}` : ""}`,
    locale,
    { signal },
  );
}

export async function searchNearby(
  body: NearbyPayload,
  locale: Locale,
  signal?: AbortSignal,
): Promise<LocalDiscoveryResponse> {
  return requestJson<LocalDiscoveryResponse>("/api/v1/directory/nearby", locale, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}
