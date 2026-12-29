import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import { makeSupportApi, SupportApiError, type AuditEntry } from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";

interface BranchActivityProps {
  clinicId: string;
  branchId: string;
  locale: Locale;
}

export function BranchActivity({ clinicId, branchId, locale }: BranchActivityProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [items, setItems] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.listClinicAudit(locale, signal);
        setItems(res.items);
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

  return (
    <section aria-labelledby="r06-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="r06-heading">{copy.activity.title}</h1>
          <p className="sg-subtitle">{copy.activity.subtitle}</p>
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

      <div className="sg-panel">
        {loading ? (
          <p role="status">{copy.loading}</p>
        ) : items.length === 0 ? (
          <p>{copy.activity.empty}</p>
        ) : (
          <div className="sg-table-wrap">
            <table className="sg-table">
              <thead>
                <tr>
                  <th>{copy.ar ? "الوقت" : "Time"}</th>
                  <th>{copy.ar ? "المنفّذ" : "Actor"}</th>
                  <th>{copy.ar ? "الإجراء" : "Action"}</th>
                  <th>{copy.ar ? "المورد" : "Resource"}</th>
                  <th>{copy.ar ? "النتيجة" : "Result"}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => (
                  <tr key={row.id}>
                    <td>
                      <bdi dir="ltr">{formatCairoDateTime(row.created_at, locale)}</bdi>
                    </td>
                    <td>{row.actor_name ?? "—"}</td>
                    <td>
                      <code>{row.action}</code>
                    </td>
                    <td>
                      <code>{row.resource_type}</code>
                    </td>
                    <td>{row.result}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
