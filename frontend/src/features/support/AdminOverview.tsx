import { Activity, ExternalLink, RefreshCw, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import {
  makeSupportApi,
  SupportApiError,
  type AdminHealthResponse,
  type AdminOverviewResponse,
} from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface AdminOverviewProps {
  clinicId: string;
  branchId: string;
  locale: Locale;
  mode: "overview" | "health";
  onNavigate: (path: string) => void;
}

export function AdminOverview({ clinicId, branchId, locale, mode, onNavigate }: AdminOverviewProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [health, setHealth] = useState<AdminHealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        if (mode === "overview") {
          const [ov, hl] = await Promise.all([
            api.getAdminOverview(locale, signal),
            api.getAdminHealth(locale, signal).catch(() => null),
          ]);
          setOverview(ov);
          setHealth(hl);
        } else {
          const hl = await api.getAdminHealth(locale, signal);
          setHealth(hl);
        }
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof SupportApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, locale, mode],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const surfaceLabels: Record<string, string> = {
    A02: copy.ar ? "A02 اعتماد العيادات" : "A02 Clinics",
    A03: copy.ar ? "A03 توثيق الأطباء" : "A03 Doctors",
    A13: copy.ar ? "A13 الخصوصية والاحتفاظ" : "A13 Privacy & Retention",
    S01: copy.ar ? "S01 الدعم والشكاوى" : "S01 Support & Complaints",
  };

  if (mode === "health") {
    return (
      <section aria-labelledby="a11-heading" className="sg-main">
        <div className="sg-page-head">
          <div>
            <h1 id="a11-heading">{copy.health.title}</h1>
            <p className="sg-subtitle">{copy.health.subtitle}</p>
          </div>
          <Button variant="quiet" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={17} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>

        {error && (
          <div className="sg-banner" data-tone="error" role="alert">
            {error}
          </div>
        )}

        {loading || !health ? (
          <p role="status">{copy.loading}</p>
        ) : (
          <>
            {health.components.ai_assistant.status !== "operational" &&
              health.components.booking_authority.status === "operational" && (
                <div className="sg-banner" data-tone="warning" role="status">
                  <strong>
                    <ShieldAlert size={16} aria-hidden="true" /> {copy.health.aiOfflineNotice}
                  </strong>
                </div>
              )}

            <div className="sg-kpi-strip">
              <div className="sg-kpi" data-tone={health.components.booking_authority.status === "operational" ? "success" : "error"}>
                <span className="sg-kpi-label">{copy.ar ? "محرك الحجز الأساسي" : "Booking Authority"}</span>
                <div>
                  <StatusBadge status={health.components.booking_authority.status} locale={locale} />
                </div>
              </div>
              <div className="sg-kpi" data-tone={health.components.ai_assistant.status === "operational" ? "success" : "warning"}>
                <span className="sg-kpi-label">{copy.ar ? "المساعد الآلي (اختياري)" : "AI Assistant (optional)"}</span>
                <div>
                  <StatusBadge status={health.components.ai_assistant.status} locale={locale} />
                </div>
              </div>
              <div className="sg-kpi">
                <span className="sg-kpi-label">{copy.ar ? "قاعدة البيانات" : "PostgreSQL Database"}</span>
                <div>
                  <StatusBadge status={health.components.database.status} locale={locale} />
                </div>
              </div>
              <div className="sg-kpi" data-tone={health.components.notification_worker.exhausted > 0 ? "error" : "success"}>
                <span className="sg-kpi-label">{copy.ar ? "طابور الإشعارات" : "Notification Worker"}</span>
                <div>
                  <StatusBadge status={health.components.notification_worker.status} locale={locale} />
                </div>
                <span className="sg-meta-row">
                  {copy.ar ? "فشل" : "Failed"}: {health.components.notification_worker.failed} ·{" "}
                  {copy.ar ? "متوقف" : "Exhausted"}: {health.components.notification_worker.exhausted}
                </span>
              </div>
            </div>

            <div className="sg-panel">
              <h2>
                <Activity size={18} aria-hidden="true" /> {copy.ar ? "التنبيهات النشطة" : "Active Incidents"}
              </h2>
              {health.incidents.length === 0 ? (
                <p>{copy.ar ? "لا توجد حوادث نشطة." : "No active incidents."}</p>
              ) : (
                <div className="sg-list">
                  {health.incidents.map((inc) => (
                    <div key={inc.code} className="sg-card">
                      <div className="sg-card-head">
                        <code>{inc.code}</code>
                        <StatusBadge status={inc.severity === "critical" ? "degraded" : "warning"} locale={locale} />
                      </div>
                      <div className="sg-meta-row">
                        <span>{inc.component}</span>
                        {inc.booking_impacted === false && (
                          <span>{copy.ar ? "الحجز غير متأثر" : "Booking unaffected"}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="sg-meta-row">
                {copy.ar ? "آخر فحص: " : "Last checked: "}
                <bdi dir="ltr">{formatCairoDateTime(health.generated_at, locale)}</bdi>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  return (
    <section aria-labelledby="a01-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="a01-heading">{copy.overview.title}</h1>
          <p className="sg-subtitle">{copy.overview.subtitle}</p>
        </div>
        <Button variant="quiet" onClick={() => void load()} disabled={loading}>
          <RefreshCw size={17} aria-hidden="true" />
          <span>{copy.refresh}</span>
        </Button>
      </div>

      {error && (
        <div className="sg-banner" data-tone="error" role="alert">
          {error}
        </div>
      )}

      {loading || !overview ? (
        <p role="status">{copy.loading}</p>
      ) : (
        <>
          <div className="sg-kpi-strip">
            <div className="sg-kpi">
              <span className="sg-kpi-label">{copy.overview.pendingVerifications}</span>
              <span className="sg-kpi-value">{overview.aggregates.pending_verifications}</span>
            </div>
            <div className="sg-kpi" data-tone="success">
              <span className="sg-kpi-label">{copy.overview.activeClinics}</span>
              <span className="sg-kpi-value">{overview.aggregates.active_clinics}</span>
            </div>
            <div className="sg-kpi">
              <span className="sg-kpi-label">{copy.overview.openCases}</span>
              <span className="sg-kpi-value">{overview.aggregates.open_support_cases}</span>
            </div>
            <div className="sg-kpi" data-tone={overview.aggregates.overdue_support_cases > 0 ? "error" : "success"}>
              <span className="sg-kpi-label">{copy.overview.overdueCases}</span>
              <span className="sg-kpi-value">{overview.aggregates.overdue_support_cases}</span>
            </div>
            <div className="sg-kpi" data-tone={overview.aggregates.failed_delivery_cases > 0 ? "warning" : "success"}>
              <span className="sg-kpi-label">{copy.overview.failedDeliveries}</span>
              <span className="sg-kpi-value">{overview.aggregates.failed_delivery_cases}</span>
            </div>
            <div className="sg-kpi">
              <span className="sg-kpi-label">{copy.overview.activeGrants}</span>
              <span className="sg-kpi-value">{overview.aggregates.active_support_grants}</span>
            </div>
            <div className="sg-kpi">
              <span className="sg-kpi-label">{copy.overview.openPrivacy}</span>
              <span className="sg-kpi-value">{overview.aggregates.open_privacy_requests}</span>
            </div>
          </div>

          {health && (
            <div className="sg-panel">
              <h2>{copy.health.title}</h2>
              <div className="sg-actions">
                <span>
                  {copy.ar ? "الحجز الأساسي:" : "Booking:"}{" "}
                  <StatusBadge status={health.components.booking_authority.status} locale={locale} />
                </span>
                <span>
                  {copy.ar ? "المساعد الآلي:" : "AI Assistant:"}{" "}
                  <StatusBadge status={health.components.ai_assistant.status} locale={locale} />
                </span>
                <Button variant="quiet" onClick={() => onNavigate("/admin/health")}>
                  {copy.nav.health}
                </Button>
              </div>
            </div>
          )}

          <div className="sg-panel">
            <h2>{copy.overview.linkedHeading}</h2>
            <div className="sg-surface-links">
              {overview.linked_surfaces.map((surface) => (
                <a
                  key={surface.code}
                  href={`${surface.path}?lang=${locale}`}
                  className="sg-nav-link"
                  onClick={(e) => {
                    if (surface.path === "/admin/support") {
                      e.preventDefault();
                      onNavigate("/admin/support");
                    }
                  }}
                >
                  <ExternalLink size={16} aria-hidden="true" />
                  <span>
                    {surfaceLabels[surface.code] ?? surface.code}{" "}
                    <bdi dir="ltr">({surface.path})</bdi>
                  </span>
                </a>
              ))}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
