import {
  Banknote,
  Building2,
  CalendarPlus,
  Clock3,
  Globe2,
  LayoutList,
  Lock,
  Stethoscope,
  Users,
  UsersRound,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import type { ShiftAgendaResponse } from "./api";
import { CashCollection } from "./CashCollection";
import { DailyClose } from "./DailyClose";
import { DoctorAgenda } from "./DoctorAgenda";
import { formatCairoTime, shiftCopy } from "./messages";
import { PatientDirectory } from "./PatientDirectory";
import { ReceiptDetail } from "./ReceiptDetail";
import { Today } from "./Today";
import { VisitOperations } from "./VisitOperations";
import { WaitingRoom } from "./WaitingRoom";
import { WalkInBook } from "./WalkInBook";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./desk.css";

type ShiftRoute =
  | { kind: "today" }
  | { kind: "book" }
  | { kind: "patients" }
  | { kind: "queue" }
  | { kind: "doctor" }
  | { kind: "visit"; id: string }
  | { kind: "payments"; appointmentId?: string }
  | { kind: "receipt"; id: string }
  | { kind: "close" };

function parseShiftRoute(pathname: string, search: string): ShiftRoute {
  const params = new URLSearchParams(search);
  if (pathname === "/work/book") return { kind: "book" };
  if (pathname === "/work/patients") return { kind: "patients" };
  if (pathname === "/work/queue") return { kind: "queue" };
  if (pathname === "/work/doctor") return { kind: "doctor" };
  if (pathname === "/work/payments") {
    return { kind: "payments", appointmentId: params.get("appointment") ?? undefined };
  }
  if (pathname === "/work/close") return { kind: "close" };
  let match = pathname.match(/^\/work\/visits\/([^/]+)$/);
  if (match) return { kind: "visit", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/work\/receipts\/([^/]+)$/);
  if (match) return { kind: "receipt", id: decodeURIComponent(match[1]) };
  return { kind: "today" };
}

function readScope(): { clinicId: string; branchId: string; csrf: string } {
  const params = new URLSearchParams(location.search);
  const clinicId = params.get("clinic") || sessionStorage.getItem("caredesk_shift_clinic") || "demo-clinic";
  const branchId = params.get("branch") || sessionStorage.getItem("caredesk_shift_branch") || "demo-branch";
  const csrf = sessionStorage.getItem("caredesk_csrf") || "";
  if (params.get("clinic")) sessionStorage.setItem("caredesk_shift_clinic", clinicId);
  if (params.get("branch")) sessionStorage.setItem("caredesk_shift_branch", branchId);
  return { clinicId, branchId, csrf };
}

export default function ClinicShift() {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  function changeLocale(next: Locale) {
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <ShiftShell onChangeLocale={changeLocale} />
    </LocaleProvider>
  );
}

function ShiftShell({ onChangeLocale }: { onChangeLocale: (next: Locale) => void }) {
  const { locale } = useLocale();
  const copy = shiftCopy(locale);
  const [{ clinicId, branchId, csrf }] = useState(readScope);
  const [route, setRoute] = useState<ShiftRoute>(() => parseShiftRoute(location.pathname, location.search));
  const [meta, setMeta] = useState<Pick<
    ShiftAgendaResponse,
    "clinic_labels" | "branch_labels" | "branch_clock_utc" | "roles" | "capabilities"
  > | null>(null);
  const mainRef = useRef<HTMLElement>(null);

  const navigate = useCallback(
    (nextPath: string) => {
      const target = new URL(nextPath, location.origin);
      target.searchParams.set("lang", locale);
      if (clinicId && clinicId !== "demo-clinic") target.searchParams.set("clinic", clinicId);
      if (branchId && branchId !== "demo-branch") target.searchParams.set("branch", branchId);
      history.pushState(null, "", target);
      setRoute(parseShiftRoute(target.pathname, target.search));
      queueMicrotask(() => mainRef.current?.focus());
    },
    [branchId, clinicId, locale],
  );

  useEffect(() => {
    const onPop = () => setRoute(parseShiftRoute(location.pathname, location.search));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const onAgendaLoaded = useCallback((agenda: ShiftAgendaResponse) => {
    setMeta({
      clinic_labels: agenda.clinic_labels,
      branch_labels: agenda.branch_labels,
      branch_clock_utc: agenda.branch_clock_utc,
      roles: agenda.roles,
      capabilities: agenda.capabilities,
    });
  }, []);

  const navItems: Array<{ kind: ShiftRoute["kind"]; path: string; label: string; Icon: typeof LayoutList }> = [
    { kind: "today", path: "/work/today", label: copy.nav.today, Icon: LayoutList },
    { kind: "book", path: "/work/book", label: copy.nav.book, Icon: CalendarPlus },
    { kind: "patients", path: "/work/patients", label: copy.nav.patients, Icon: Users },
    { kind: "queue", path: "/work/queue", label: copy.nav.queue, Icon: UsersRound },
    { kind: "doctor", path: "/work/doctor", label: copy.nav.doctor, Icon: Stethoscope },
    { kind: "payments", path: "/work/payments", label: copy.nav.payments, Icon: Banknote },
    { kind: "close", path: "/work/close", label: copy.nav.close, Icon: Lock },
  ];

  function handleNavClick(event: MouseEvent<HTMLAnchorElement>, path: string) {
    event.preventDefault();
    navigate(path);
  }

  const branchLabel = meta
    ? `${copy.ar ? meta.clinic_labels.ar : meta.clinic_labels.en} · ${copy.ar ? meta.branch_labels.ar : meta.branch_labels.en}`
    : copy.ar
      ? "الفرع النشط"
      : "Active branch";

  const clockDisplay = meta?.branch_clock_utc
    ? formatCairoTime(meta.branch_clock_utc, locale)
    : formatCairoTime(new Date().toISOString(), locale);

  return (
    <div className="cd-shell cs-shell" data-density="compact">
      <a className="cd-skip" href="#shift-main">
        {copy.skipToContent}
      </a>

      <header className="cs-topbar">
        <div className="cs-topbar-inner">
          <div className="cs-context-cluster">
            <Brand locale={locale} />
            <span className="cs-branch-pill">
              <Building2 size={16} aria-hidden="true" />
              <span>{branchLabel}</span>
            </span>
            <span className="cs-clock" title={copy.cairoZone}>
              <Clock3 size={15} aria-hidden="true" />
              <bdi dir="ltr">{clockDisplay}</bdi>
              <span>Africa/Cairo</span>
            </span>
            {(meta?.roles ?? []).map((role) => (
              <span key={role} className="cs-role-chip">
                {copy.roles[role] ?? role}
              </span>
            ))}
          </div>

          <div className="cs-actions">
            <Button
              variant="quiet"
              onClick={() => onChangeLocale(locale === "ar-EG" ? "en-EG" : "ar-EG")}
            >
              <Globe2 size={18} aria-hidden="true" />
              <span>{copy.switchLang}</span>
            </Button>
          </div>
        </div>
      </header>

      <div className="cs-body">
        <nav className="cs-rail" aria-label={copy.nav.today}>
          {navItems.map(({ kind, path, label, Icon }) => {
            const active = route.kind === kind;
            return (
              <a
                key={kind}
                href={path}
                className="cs-nav-link"
                aria-current={active ? "page" : undefined}
                onClick={(e) => handleNavClick(e, path)}
              >
                <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
                <span>{label}</span>
              </a>
            );
          })}
          {import.meta.env.VITE_SANDBOX_PAYMENTS_ENABLED === "1" && (
            <a className="cs-nav-link" href={`/work/settlements?${new URLSearchParams({
              clinic: clinicId, branch: branchId, lang: locale,
            })}`}>
              <Banknote size={18} aria-hidden="true" />
              <span>{copy.ar ? "تسوية الدفع الإلكتروني" : "Online settlement"}</span>
            </a>
          )}
        </nav>

        <main id="shift-main" ref={mainRef} tabIndex={-1} className="cs-main">
          {route.kind === "today" && (
            <Today
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
              onAgendaLoaded={onAgendaLoaded}
              onNavigate={navigate}
            />
          )}
          {route.kind === "book" && (
            <WalkInBook
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
              capabilities={meta?.capabilities ?? null}
              onNavigate={navigate}
            />
          )}
          {route.kind === "patients" && (
            <PatientDirectory
              clinicId={clinicId}
              branchId={branchId}
              locale={locale}
              onNavigate={navigate}
            />
          )}
          {import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1" && route.kind === "queue" && (
            <p><a href={`/work/queue/updates?${new URLSearchParams({clinic: clinicId, branch: branchId, lang: locale})}`}>
              {locale === "ar-EG" ? "تحديثات الانتظار" : "Queue updates"}
            </a></p>
          )}
          {route.kind === "queue" && (
            <WaitingRoom
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
            />
          )}
          {route.kind === "doctor" && (
            <DoctorAgenda
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
              onAgendaLoaded={onAgendaLoaded}
              onNavigate={navigate}
            />
          )}
          {route.kind === "visit" && (
            <VisitOperations
              clinicId={clinicId}
              branchId={branchId}
              appointmentId={route.id}
              csrf={csrf}
              locale={locale}
              onNavigate={navigate}
            />
          )}
          {route.kind === "payments" && (
            <CashCollection
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
              appointmentIdFilter={route.appointmentId}
              onNavigate={navigate}
            />
          )}
          {route.kind === "receipt" && (
            <ReceiptDetail
              clinicId={clinicId}
              branchId={branchId}
              paymentId={route.id}
              csrf={csrf}
              locale={locale}
              onNavigate={navigate}
            />
          )}
          {route.kind === "close" && (
            <DailyClose
              clinicId={clinicId}
              branchId={branchId}
              csrf={csrf}
              locale={locale}
              canCloseRole={meta?.capabilities.can_close ?? true}
            />
          )}
        </main>
      </div>
    </div>
  );
}
