import { RefreshCw, Save } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import type { Locale } from "../../ui/locale/messages";
import {
  makeSupportApi,
  newIdempotencyKey,
  SupportApiError,
  type AuditEntry,
  type FeatureFlagItem,
  type MaskedUserItem,
} from "./api";
import { formatCairoDateTime, supportCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface AdminControlsProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  mode: "flags" | "users" | "audit";
}

export function AdminControls({ clinicId, branchId, csrf, locale, mode }: AdminControlsProps) {
  const copy = supportCopy(locale);
  const api = makeSupportApi(clinicId, branchId);
  const [flags, setFlags] = useState<FeatureFlagItem[]>([]);
  const [users, setUsers] = useState<MaskedUserItem[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [flagKey, setFlagKey] = useState("pilot.ai_assistant");
  const [flagEnabled, setFlagEnabled] = useState(false);
  const [flagReason, setFlagReason] = useState("");
  const [ticketFilter, setTicketFilter] = useState("");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        if (mode === "flags") {
          const res = await api.listFlags(locale, signal);
          setFlags(res.items);
        } else if (mode === "users") {
          const res = await api.listAdminUsers(locale, undefined, signal);
          setUsers(res.items);
        } else {
          const res = await api.listAdminAudit(locale, ticketFilter.trim() || undefined, signal);
          setAudit(res.items);
        }
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof SupportApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, locale, mode, ticketFilter],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function handleSaveFlag(event: FormEvent) {
    event.preventDefault();
    if (!flagKey.trim() || flagReason.trim().length < 3) return;
    setError("");
    setNotice("");
    const existing = flags.find((f) => f.key === flagKey.trim() && f.clinic_id === null);
    try {
      const res = await api.upsertFlag(
        locale,
        { key: flagKey.trim(), enabled: flagEnabled, reason: flagReason.trim() },
        csrf,
        newIdempotencyKey("flag"),
        existing?.version,
      );
      setFlags((prev) => [res.flag, ...prev.filter((f) => f.id !== res.flag.id)]);
      setFlagReason("");
      setNotice(copy.ar ? "تم تحديث المفتاح وتسجيله في التدقيق." : "Feature flag updated and audited.");
    } catch (caught) {
      setError(caught instanceof SupportApiError ? caught.message : copy.loading);
    }
  }

  if (mode === "flags") {
    return (
      <section aria-labelledby="a10-heading" className="sg-main">
        <div className="sg-page-head">
          <div>
            <h1 id="a10-heading">{copy.controls.flagsTitle}</h1>
            <p className="sg-subtitle">{copy.controls.flagsSubtitle}</p>
          </div>
          <Button variant="quiet" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={17} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>

        {notice && (
          <div className="sg-banner" data-tone="success" role="status">
            {notice}
          </div>
        )}
        {error && (
          <div className="sg-banner" data-tone="error" role="alert">
            {error}
          </div>
        )}

        <div className="sg-panel">
          <form className="sg-form" onSubmit={(e) => void handleSaveFlag(e)}>
            <div className="sg-form-row">
              <label className="sg-label" style={{ flex: "1 1 12rem" }}>
                <span>{copy.ar ? "مفتاح الإعداد" : "Flag key"}</span>
                <input
                  className="sg-input"
                  value={flagKey}
                  onChange={(e) => setFlagKey(e.target.value)}
                  pattern="^[a-z0-9._-]+$"
                  required
                />
              </label>
              <label className="sg-label" style={{ inlineSize: "10rem" }}>
                <span>{copy.ar ? "الحالة" : "State"}</span>
                <select
                  className="sg-select"
                  value={flagEnabled ? "true" : "false"}
                  onChange={(e) => setFlagEnabled(e.target.value === "true")}
                >
                  <option value="false">{copy.ar ? "معطّل (Kill switch)" : "Disabled (kill switch)"}</option>
                  <option value="true">{copy.ar ? "مفعّل" : "Enabled"}</option>
                </select>
              </label>
            </div>
            <label className="sg-label">
              <span>{copy.ar ? "سبب التغيير" : "Reason"}</span>
              <input
                className="sg-input"
                value={flagReason}
                onChange={(e) => setFlagReason(e.target.value)}
                minLength={3}
                required
              />
            </label>
            <div>
              <Button type="submit">
                <Save size={16} aria-hidden="true" />
                <span>{copy.ar ? "حفظ الإعداد" : "Save flag"}</span>
              </Button>
            </div>
          </form>
        </div>

        <div className="sg-panel">
          {loading ? (
            <p role="status">{copy.loading}</p>
          ) : (
            <div className="sg-table-wrap">
              <table className="sg-table">
                <thead>
                  <tr>
                    <th>{copy.ar ? "المفتاح" : "Key"}</th>
                    <th>{copy.ar ? "النطاق" : "Scope"}</th>
                    <th>{copy.ar ? "الحالة" : "State"}</th>
                    <th>{copy.ar ? "الإصدار" : "Version"}</th>
                  </tr>
                </thead>
                <tbody>
                  {flags.map((f) => (
                    <tr key={f.id}>
                      <td>
                        <code>{f.key}</code>
                      </td>
                      <td>{f.clinic_id ? copy.ar ? "عيادة" : "Clinic" : copy.ar ? "المنصة (عام)" : "Platform (global)"}</td>
                      <td>
                        <StatusBadge status={f.enabled ? "operational" : "degraded"} locale={locale} />
                      </td>
                      <td>v{f.version}</td>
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

  if (mode === "users") {
    return (
      <section aria-labelledby="a04-heading" className="sg-main">
        <div className="sg-page-head">
          <div>
            <h1 id="a04-heading">{copy.controls.usersTitle}</h1>
            <p className="sg-subtitle">{copy.controls.usersSubtitle}</p>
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
          ) : (
            <div className="sg-table-wrap">
              <table className="sg-table">
                <thead>
                  <tr>
                    <th>{copy.ar ? "الاسم المقنّع" : "Masked Name"}</th>
                    <th>{copy.ar ? "البريد المقنّع" : "Masked Email"}</th>
                    <th>{copy.ar ? "الجمهور" : "Audience"}</th>
                    <th>{copy.ar ? "الأدوار" : "Roles"}</th>
                    <th>{copy.ar ? "جلسات / صلاحيات" : "Sessions / Grants"}</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td>{u.masked_name ?? "***"}</td>
                      <td>
                        <bdi dir="ltr">{u.masked_email ?? "—"}</bdi>
                      </td>
                      <td>{u.audience}</td>
                      <td>{u.roles.join(", ") || "—"}</td>
                      <td>
                        {u.active_sessions} / {u.active_grants}
                      </td>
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

  return (
    <section aria-labelledby="a12-heading" className="sg-main">
      <div className="sg-page-head">
        <div>
          <h1 id="a12-heading">{copy.controls.auditTitle}</h1>
          <p className="sg-subtitle">{copy.controls.auditSubtitle}</p>
        </div>
        <div className="sg-actions">
          <input
            aria-label={copy.ar ? "تصفية بمعرّف الحالة" : "Filter by case ID"}
            className="sg-input"
            style={{ inlineSize: "14rem" }}
            value={ticketFilter}
            onChange={(e) => setTicketFilter(e.target.value)}
            placeholder={copy.ar ? "معرّف الحالة (للدعم)" : "Case ID (for support grant)"}
          />
          <Button variant="quiet" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={17} aria-hidden="true" />
            <span>{copy.refresh}</span>
          </Button>
        </div>
      </div>

      {error && (
        <div className="sg-banner" data-tone="error" role="alert">
          {error}
        </div>
      )}

      <div className="sg-panel">
        {loading ? (
          <p role="status">{copy.loading}</p>
        ) : audit.length === 0 ? (
          <p>{copy.activity.empty}</p>
        ) : (
          <div className="sg-table-wrap">
            <table className="sg-table">
              <thead>
                <tr>
                  <th>{copy.ar ? "الوقت" : "Time"}</th>
                  <th>{copy.ar ? "الإجراء" : "Action"}</th>
                  <th>{copy.ar ? "المورد" : "Resource"}</th>
                  <th>{copy.ar ? "النتيجة" : "Result"}</th>
                  <th>{copy.ar ? "السبب" : "Reason"}</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <bdi dir="ltr">{formatCairoDateTime(a.created_at, locale)}</bdi>
                    </td>
                    <td>
                      <code>{a.action}</code>
                    </td>
                    <td>
                      <code>{a.resource_type}</code>
                    </td>
                    <td>{a.result}</td>
                    <td>{a.reason_code ?? "—"}</td>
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
