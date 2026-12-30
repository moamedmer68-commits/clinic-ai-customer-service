export type SeoLocale = "ar-EG" | "en";

const PRIVATE_PREFIXES = [
  "/me",
  "/work",
  "/admin",
  "/api",
  "/auth",
  "/visits",
  "/book",
  "/payments",
  "/webhooks",
  "/patient",
  "/staff",
];

const PUBLIC_COPY: Record<string, { ar: { title: string; description: string }; en: { title: string; description: string } }> = {
  "/": {
    ar: {
      title: "CareDesk | احجز عيادات وأطباء معتمدين في مصر",
      description: "اكتشف العيادات والأطباء المعتمدين في مصر، قارن الأسعار والتخصصات، واحجز موعدك مباشرة عبر CareDesk.",
    },
    en: {
      title: "CareDesk | Verified Clinic & Doctor Booking in Egypt",
      description: "Discover verified clinics and doctors in Egypt, compare transparent fees and specialties, and book directly on CareDesk.",
    },
  },
  "/search": {
    ar: {
      title: "CareDesk | البحث عن طبيب معتمد",
      description: "ابحث بالتخصص والمنطقة وسعر الكشف بين الأطباء والعيادات المعتمدة على CareDesk.",
    },
    en: {
      title: "CareDesk | Search Verified Doctors",
      description: "Filter verified doctors and clinics by specialty, area, and transparent consultation fees on CareDesk.",
    },
  },
  "/clinics": {
    ar: {
      title: "CareDesk | دليل العيادات المعتمدة",
      description: "تصفّح العيادات والفروع المعتمدة ومواعيد العمل المتاحة في مصر عبر CareDesk.",
    },
    en: {
      title: "CareDesk | Verified Clinics Directory",
      description: "Browse officially verified clinics, branches, and public operating hours in Egypt on CareDesk.",
    },
  },
  "/specialties": {
    ar: {
      title: "CareDesk | التخصصات الطبية",
      description: "تصفّح التخصصات الطبية المتاحة والعيادات المعتمدة لكل تخصص على CareDesk.",
    },
    en: {
      title: "CareDesk | Medical Specialties",
      description: "Explore published medical specialties and verified clinics for each specialty on CareDesk.",
    },
  },
  "/nearby": {
    ar: {
      title: "CareDesk | عيادات قريبة منك",
      description: "اكتشف أقرب العيادات المعتمدة بموافقتك فقط وبدون تخزين موقعك الجغرافي.",
    },
    en: {
      title: "CareDesk | Nearby Verified Clinics",
      description: "Find nearby verified clinics with explicit consent and zero location retention.",
    },
  },
};

export function isPrivatePath(pathname: string): boolean {
  const clean = ("/" + pathname.trim().replace(/^\/+/, "")).toLowerCase();
  return PRIVATE_PREFIXES.some((prefix) => clean === prefix || clean.startsWith(prefix + "/"));
}

export function detectSeoLocale(): SeoLocale {
  const params = new URLSearchParams(window.location.search);
  const queryLang = (params.get("lang") ?? "").trim().toLowerCase();
  if (queryLang.startsWith("ar")) return "ar-EG";
  if (queryLang.startsWith("en")) return "en";
  const docLang = (document.documentElement.lang || "").toLowerCase();
  if (docLang.startsWith("ar")) return "ar-EG";
  if (docLang.startsWith("en")) return "en";
  return "en";
}

function upsertMeta(attr: "name" | "property", key: string, content: string): void {
  const selector = `meta[${attr}="${key}"]`;
  let el = document.head.querySelector<HTMLMetaElement>(selector);
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute("content", content);
}

function removeMeta(attr: "name" | "property", key: string): void {
  document.head.querySelector(`meta[${attr}="${key}"]`)?.remove();
}

function upsertLink(rel: string, href: string, hreflang?: string): void {
  const selector = hreflang
    ? `link[rel="${rel}"][hreflang="${hreflang}"]`
    : `link[rel="${rel}"]:not([hreflang])`;
  let el = document.head.querySelector<HTMLLinkElement>(selector);
  if (!el) {
    el = document.createElement("link");
    el.setAttribute("rel", rel);
    if (hreflang) el.setAttribute("hreflang", hreflang);
    document.head.appendChild(el);
  }
  el.setAttribute("href", href);
}

function clearPublicLinks(): void {
  document.head.querySelectorAll('link[rel="canonical"], link[rel="alternate"][hreflang]').forEach((node) => node.remove());
  for (const prop of ["og:type", "og:site_name", "og:title", "og:description", "og:url", "og:locale"]) {
    removeMeta("property", prop);
  }
}

function setJsonLd(graph: unknown[] | null): void {
  const existing = document.head.querySelector<HTMLScriptElement>('script[type="application/ld+json"]#caredesk-jsonld');
  if (!graph || graph.length === 0) {
    existing?.remove();
    return;
  }
  const el = existing ?? document.createElement("script");
  el.id = "caredesk-jsonld";
  el.type = "application/ld+json";
  el.textContent = JSON.stringify(graph.length === 1 ? graph[0] : { "@context": "https://schema.org", "@graph": graph })
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026");
  if (!existing) document.head.appendChild(el);
}

export function buildOrganizationGraph(origin: string, locale: SeoLocale): unknown[] {
  const isAr = locale === "ar-EG";
  return [
    {
      "@type": "MedicalOrganization",
      name: "CareDesk",
      url: origin,
      description: isAr ? PUBLIC_COPY["/"].ar.description : PUBLIC_COPY["/"].en.description,
      areaServed: { "@type": "Country", name: "Egypt" },
      availableLanguage: ["ar-EG", "en"],
    },
    {
      "@type": "FAQPage",
      mainEntity: [
        {
          "@type": "Question",
          name: isAr ? "كيف أحجز موعد عيادة موثق عبر CareDesk؟" : "How do I book a verified clinic appointment on CareDesk?",
          acceptedAnswer: {
            "@type": "Answer",
            text: isAr
              ? "ابحث بالتخصص أو المنطقة أو اسم الطبيب المعتمد، اختر الفرع والوقت المتاح، وراجع السعر وسياسة الإلغاء قبل تأكيد الحجز."
              : "Search by specialty, area, or verified doctor name, choose an available branch and time, and review the fee and cancellation policy before confirming.",
          },
        },
        {
          "@type": "Question",
          name: isAr ? "هل العيادات والأطباء المعروضون معتمدون؟" : "Are listed clinics and doctors verified?",
          acceptedAnswer: {
            "@type": "Answer",
            text: isAr
              ? "نعم، لا تظهر في الدليل العام إلا العيادات والأطباء المعتمدون والمنشورون رسميًا."
              : "Yes. Only independently verified and published clinics and doctors appear in the public directory.",
          },
        },
      ],
    },
  ];
}

export function applyPublicHead(options: {
  pathname: string;
  locale: SeoLocale;
  title: string;
  description: string;
  jsonLd: unknown[];
}): void {
  const origin = window.location.origin;
  const cleanPath = options.pathname === "/" ? "/" : "/" + options.pathname.replace(/^\/+|\/+$/g, "");
  const canonical = origin + cleanPath;
  document.title = options.title;
  upsertMeta("name", "description", options.description);
  upsertMeta("name", "robots", "index, follow");
  upsertMeta("property", "og:type", "website");
  upsertMeta("property", "og:site_name", "CareDesk");
  upsertMeta("property", "og:title", options.title);
  upsertMeta("property", "og:description", options.description);
  upsertMeta("property", "og:url", canonical);
  upsertMeta("property", "og:locale", options.locale === "ar-EG" ? "ar_EG" : "en_US");
  upsertLink("canonical", canonical);
  upsertLink("alternate", canonical + "?lang=ar-EG", "ar-EG");
  upsertLink("alternate", canonical + "?lang=en", "en");
  upsertLink("alternate", canonical, "x-default");
  setJsonLd(options.jsonLd);
}

export function applyPrivateHead(title = "CareDesk"): void {
  document.title = title;
  upsertMeta("name", "robots", "noindex, nofollow");
  clearPublicLinks();
  setJsonLd(null);
}

export function applyRouteSeo(pathname: string, locale: SeoLocale = detectSeoLocale()): void {
  if (isPrivatePath(pathname)) {
    applyPrivateHead();
    return;
  }
  const clean = pathname === "/" ? "/" : "/" + pathname.replace(/^\/+|\/+$/g, "");
  const copy = PUBLIC_COPY[clean] ?? PUBLIC_COPY["/"];
  const localized = locale === "ar-EG" ? copy.ar : copy.en;
  applyPublicHead({
    pathname: clean,
    locale,
    title: localized.title,
    description: localized.description,
    jsonLd: buildOrganizationGraph(window.location.origin, locale),
  });
}

export function applyClinicSeo(params: {
  slugOrId: string;
  name: string;
  area?: string;
  phone?: string | null;
  street?: string;
  locale: SeoLocale;
}): void {
  const isAr = params.locale === "ar-EG";
  const path = "/clinics/" + encodeURIComponent(params.slugOrId);
  const url = window.location.origin + path;
  const description = isAr
    ? `${params.name} — عيادة معتمدة على CareDesk${params.area ? ` (${params.area})` : ""}`
    : `${params.name} — verified clinic on CareDesk${params.area ? ` (${params.area})` : ""}`;
  const clinicNode: Record<string, unknown> = {
    "@type": "MedicalClinic",
    name: params.name,
    url,
  };
  if (params.phone) clinicNode.telephone = params.phone;
  if (params.street || params.area) {
    clinicNode.address = {
      "@type": "PostalAddress",
      ...(params.street ? { streetAddress: params.street } : {}),
      ...(params.area ? { addressLocality: params.area } : {}),
      addressCountry: "EG",
    };
  }
  const breadcrumbs = {
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "CareDesk", item: window.location.origin + "/" },
      { "@type": "ListItem", position: 2, name: isAr ? "العيادات المعتمدة" : "Verified Clinics", item: window.location.origin + "/clinics" },
      { "@type": "ListItem", position: 3, name: params.name, item: url },
    ],
  };
  applyPublicHead({
    pathname: path,
    locale: params.locale,
    title: `${params.name} | CareDesk`,
    description,
    jsonLd: [clinicNode, breadcrumbs],
  });
}

export function applyDoctorSeo(params: {
  id: string;
  name: string;
  specialties: string[];
  locale: SeoLocale;
}): void {
  const isAr = params.locale === "ar-EG";
  const path = "/doctors/" + encodeURIComponent(params.id);
  const url = window.location.origin + path;
  const specText = params.specialties.filter(Boolean).join(isAr ? "، " : ", ");
  const description = isAr
    ? `${params.name}${specText ? ` — ${specText}` : ""} | طبيب معتمد على CareDesk`
    : `${params.name}${specText ? ` — ${specText}` : ""} | Verified doctor on CareDesk`;
  const doctorNode: Record<string, unknown> = {
    "@type": "Physician",
    name: params.name,
    url,
    ...(params.specialties.length > 0 ? { medicalSpecialty: params.specialties } : {}),
  };
  const breadcrumbs = {
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "CareDesk", item: window.location.origin + "/" },
      { "@type": "ListItem", position: 2, name: isAr ? "الأطباء المعتمدون" : "Verified Doctors", item: window.location.origin + "/search" },
      { "@type": "ListItem", position: 3, name: params.name, item: url },
    ],
  };
  applyPublicHead({
    pathname: path,
    locale: params.locale,
    title: `${params.name} | CareDesk`,
    description,
    jsonLd: [doctorNode, breadcrumbs],
  });
}
