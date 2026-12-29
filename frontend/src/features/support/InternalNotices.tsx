import { CheckCircle2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import { makeSupportApi, newIdempotencyKey, SupportApiError, type BranchAlertsResponse } from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface InternalNoticesProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
}

export function InternalNotices({ clinicId, branchId, csrf, locale }: InternalNoticesProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [data, setData] = useState<BranchAlertsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listBranchAlerts(locale, signal);
        setData(res);
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof SupportApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function handleAck(alertId: string) {
    setError("");
    setNotice("");
    try {
      const res = await api.ackBranchAlert(locale, alertId, csrf, newIdempotencyKey("ack"));
      setData((prev) =>
        prev
          ? { ...prev, items: prev.items.map((item) => (item.id === alertId ? { ...item, read_at: res.read_at } : item)) }
          : prev,
      );
      setNotice(copy.notices.acked);
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    }
  }

  return (
    <section aria-labelledby="r07-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="r07-heading">{copy.notices.title}</h1>
          <p className="sg-subtitle">{copy.notices.subtitle}</p>
        </div>
        <Button variant="quiet" onClick={() => void load()} disabled={loading}>
          <RefreshCw size={17} aria-hidden="true" />
          <span>{copy.refresh}</span>
        </Button>
      </div>

      {data?.routing && (
        <div className="sg-fallback-strip">
          <span>
            <strong>{copy.handoffs.fallbackHeading}: </strong>
            {copy.ar ? data.routing.fallback_contact_ar : data.routing.fallback_contact_en}
          </span>
        </div>
      )}

      {notice && (
        <div className="sg-banner" data-tone="success" role="status" aria-live="polite">
          {notice}
        </div>
      )}
      {error && (
        <div className="sg-banner" data-tone="error" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <p role="status">{copy.loading}</p>
      ) : !data || data.items.length === 0 ? (
        <div className="sg-panel">
          <p>{copy.notices.empty}</p>
        </div>
      ) : (
        <div className="sg-list">
          {data.items.map((item) => (
            <div key={item.id} className="sg-card">
              <div className="sg-card-head">
                <strong>{item.ticket_reference ?? item.template}</strong>
                <div className="sg-badges">
                  <StatusBadge status={item.status} locale={locale} />
                  {item.read_at && <StatusBadge status="acknowledged" locale={locale} />}
                </div>
              </div>
              <div className="sg-meta-row">
                <span>
                  <code>{item.template}</code> ({item.channel})
                </span>
                <span>
                  <bdi dir="ltr">{formatCairoDateTime(item.deliver_at, locale)}</bdi>
                </span>
                {item.error_code && (
                  <span>
                    <code>{item.error_code}</code>
                  </span>
                )}
              </div>
              {!item.read_at && (
                <div>
                  <Button variant="secondary" onClick={() => void handleAck(item.id)}>
                    <CheckCircle2 size={16} aria-hidden="true" />
                    <span>{copy.notices.ackBtn}</span>
                  </Button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
