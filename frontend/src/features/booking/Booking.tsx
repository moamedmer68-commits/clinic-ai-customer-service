import { Globe2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import type { Labels } from "../workplace-grants/api";
import type { Slot } from "../scheduling/api";
import { bookingApi, BookingApiError, type VisitReceipt } from "./api";
import { CancelVisit } from "./CancelVisit";
import { bookingCopy } from "./messages";
import { MoveVisit } from "./MoveVisit";
import { Receipt } from "./Receipt";
import { ReviewVisit } from "./ReviewVisit";
import { VisitDetail } from "./VisitDetail";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./booking.css";

type Route =
  | { kind: "review" }
  | { kind: "receipt"; id: string }
  | { kind: "move"; id: string }
  | { kind: "cancel"; id: string }
  | { kind: "visit"; id: string };

function parseRoute(pathname: string): Route {
  if (pathname === "/book/review") return { kind: "review" };
  let match = pathname.match(/^\/visits\/([^/]+)\/receipt$/);
  if (match) return { kind: "receipt", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)\/move$/);
  if (match) return { kind: "move", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)\/cancel$/);
  if (match) return { kind: "cancel", id: decodeURIComponent(match[1]) };
  match = pathname.match(/^\/visits\/([^/]+)$/);
  if (match) return { kind: "visit", id: decodeURIComponent(match[1]) };
  return { kind: "review" };
}

type ReviewContext = {
  clinicId: string;
  branchId: string;
  serviceId: string;
  csrf: string;
  slot: Slot;
  clinicLabels?: Labels;
  branchLabels?: Labels;
  doctorLabels?: Labels;
  serviceLabels?: Labels;
  heldVisit?: VisitReceipt;
};

function loadReviewContext(): ReviewContext | null {
  try {
    const raw = sessionStorage.getItem("caredesk_booking_review");
    if (raw) return JSON.parse(raw) as ReviewContext;
  } catch {
    // Ignore storage read errors.
  }
  return null;
}

export default function Booking() {
  const [locale, setLocale] = useState(initialLocale);
  function toggleLocale() {
    const next = locale === "en-EG" ? "ar-EG" : "en-EG";
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    history.replaceState(null, "", url);
    setLocale(next);
  }
  return (
    <LocaleProvider locale={locale}>
      <BookingWorkspace onToggleLocale={toggleLocale} />
    </LocaleProvider>
  );
}

function BookingWorkspace({ onToggleLocale }: { onToggleLocale: () => void }) {
  const { locale } = useLocale();
  const copy = bookingCopy(locale);
  const [route, setRoute] = useState<Route>(() => parseRoute(location.pathname));
  const [visit, setVisit] = useState<VisitReceipt | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [reviewCtx] = useState<ReviewContext | null>(loadReviewContext);
  const csrf = reviewCtx?.csrf || sessionStorage.getItem("caredesk_csrf") || "";

  function navigate(nextPath: string, nextVisit?: VisitReceipt) {
    const url = new URL(nextPath, location.origin);
    url.searchParams.set("lang", locale);
    history.pushState(null, "", url);
    if (nextVisit) setVisit(nextVisit);
    setRoute(parseRoute(nextPath));
    setError("");
  }

  useEffect(() => {
    const onPop = () => setRoute(parseRoute(location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (route.kind === "review") return;
    if (visit && visit.id === route.id) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    bookingApi
      .visit(route.id, locale, controller.signal)
      .then(setVisit)
      .catch((caught) => {
        if (!controller.signal.aborted) {
          setError(caught instanceof BookingApiError ? caught.message : copy.unavailable);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [route, locale, visit, copy.unavailable]);

  return (
    <div className="cd-shell bk-shell">
      <a className="cd-skip" href="#booking-main">
        {copy.skip}
      </a>
      <header className="bk-topbar">
        <div className="bk-topbar-inner">
          <Brand locale={locale} />
          <Button type="button" variant="quiet" onClick={onToggleLocale}>
            <Globe2 size={18} aria-hidden="true" />
            <span>{copy.switchLang}</span>
          </Button>
        </div>
      </header>

      <main id="booking-main" className="bk-main" tabIndex={-1}>
        {route.kind === "review" && reviewCtx && (
          <ReviewVisit
            clinicId={reviewCtx.clinicId}
            branchId={reviewCtx.branchId}
            serviceId={reviewCtx.serviceId}
            csrf={reviewCtx.csrf}
            slot={reviewCtx.slot}
            clinicLabels={reviewCtx.clinicLabels}
            branchLabels={reviewCtx.branchLabels}
            doctorLabels={reviewCtx.doctorLabels}
            serviceLabels={reviewCtx.serviceLabels}
            heldVisit={reviewCtx.heldVisit}
            onConfirmed={(receipt) => navigate(`/visits/${receipt.id}/receipt`, receipt)}
          />
        )}

        {route.kind === "review" && !reviewCtx && (
          <Feedback phase="empty" title={copy.unavailable} />
        )}

        {route.kind !== "review" && loading && <Feedback phase="loading" title={copy.loading} />}
        {route.kind !== "review" && !loading && error && <Feedback phase="error" title={error} />}

        {route.kind === "receipt" && !loading && visit && (
          <Receipt
            visit={visit}
            onManage={() => navigate(`/visits/${visit.id}`, visit)}
            onMove={() => navigate(`/visits/${visit.id}/move`, visit)}
            onCancel={() => navigate(`/visits/${visit.id}/cancel`, visit)}
          />
        )}

        {route.kind === "visit" && !loading && visit && (
          <VisitDetail
            visit={visit}
            onMove={() => navigate(`/visits/${visit.id}/move`, visit)}
            onCancel={() => navigate(`/visits/${visit.id}/cancel`, visit)}
          />
        )}

        {route.kind === "move" && !loading && visit && (
          <MoveVisit
            visit={visit}
            csrf={csrf}
            onMoved={(successor) => navigate(`/visits/${successor.id}/receipt`, successor)}
            onBack={() => navigate(`/visits/${visit.id}`, visit)}
          />
        )}

        {route.kind === "cancel" && !loading && visit && (
          <CancelVisit
            visit={visit}
            csrf={csrf}
            onCancelled={(updated) => navigate(`/visits/${updated.id}`, updated)}
            onBack={() => navigate(`/visits/${visit.id}`, visit)}
          />
        )}
      </main>
    </div>
  );
}
