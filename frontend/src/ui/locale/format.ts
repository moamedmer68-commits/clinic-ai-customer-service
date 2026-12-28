import type { Locale } from "./messages";

const timeZone = "Africa/Cairo";

const timeFormatters: Record<Locale, Intl.DateTimeFormat> = {
  "en-EG": new Intl.DateTimeFormat("en-EG", { hour: "numeric", minute: "2-digit", hour12: true, timeZone }),
  "ar-EG": new Intl.DateTimeFormat("ar-EG", { hour: "numeric", minute: "2-digit", hour12: true, timeZone }),
};

const dateFormatters: Record<Locale, Intl.DateTimeFormat> = {
  "en-EG": new Intl.DateTimeFormat("en-EG", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone }),
  "ar-EG": new Intl.DateTimeFormat("ar-EG", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone }),
};

const feeFormatters: Record<Locale, Intl.NumberFormat> = {
  "en-EG": new Intl.NumberFormat("en-EG", { style: "currency", currency: "EGP", maximumFractionDigits: 2, minimumFractionDigits: 0 }),
  "ar-EG": new Intl.NumberFormat("ar-EG", { style: "currency", currency: "EGP", maximumFractionDigits: 2, minimumFractionDigits: 0 }),
};

const numberFormatters: Record<Locale, Intl.NumberFormat> = {
  "en-EG": new Intl.NumberFormat("en-EG"),
  "ar-EG": new Intl.NumberFormat("ar-EG"),
};

export const formatTime = (locale: Locale, instant: string) =>
  timeFormatters[locale].format(new Date(instant));

export const formatDate = (locale: Locale, instant: string) =>
  dateFormatters[locale].format(new Date(instant));

export const formatFee = (locale: Locale, amountMinor: number) =>
  feeFormatters[locale].format(amountMinor / 100);

export const formatNumber = (locale: Locale, value: number) =>
  numberFormatters[locale].format(value);
