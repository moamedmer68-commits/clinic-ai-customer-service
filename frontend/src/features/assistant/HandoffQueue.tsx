import { CheckCircle2, Headphones, Info } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { assistantApi, AssistantApiError, type HandoffTicket } from "./api";
import { assistantCopy, formatCairoDateTime } from "./messages";

export function HandoffQueue({ clinicId, csrf }: { clinicId: string; csrf: string }) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const [items, setItems] = useState<HandoffTicket[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setErrorMsg("");
    try {
      const res = await assistantApi.listHandoffs(clinicId, locale);
      setItems(res.items ?? []);
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not load handoff queue.");
    }
  }, [clinicId, locale]);

  useEffect(() => {
    void load();
  }, [load]);

  async function updateTicket(ticket: HandoffTicket, status: "acknowledged" | "resolved") {
    setBusyId(ticket.id);
    setErrorMsg("");
    setNotice("");
    try {
      await assistantApi.ackHandoff(
        clinicId,
        ticket.id,
        { status },
        { locale, csrf, version: ticket.version },
      );
      setNotice(
        copy.ar
          ? `تم تحديث الحالة ${ticket.public_reference} (${copy.r05.status[status]}).`
          : `Updated case ${ticket.public_reference} (${copy.r05.status[status]}).`,
      );
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Update failed.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section aria-labelledby="r05-heading" className="gr-list">
      <div className="gr-head">
        <div>
          <h1 id="r05-heading">{copy.r05.title}</h1>
          <p className="gr-subtitle">{copy.r05.subtitle}</p>
        </div>
      </div>

      <div className="gr-banner gr-banner--info" role="note">
        <Info size={20} aria-hidden="true" />
        <span>{copy.r05.notNotifiedNote}</span>
      </div>

      {errorMsg && (
        <div className="gr-banner gr-banner--error" role="alert">
          {errorMsg}
        </div>
      )}
      {notice && (
        <div className="gr-banner gr-banner--success" role="status" aria-live="polite">
          <CheckCircle2 size={20} aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {items.length === 0 ? (
        <div className="gr-panel">
          <p className="gr-subtitle">{copy.r05.empty}</p>
        </div>
      ) : (
        <div className="gr-list">
          {items.map((t) => (
            <article key={t.id} className="gr-card-row">
              <div className="gr-card-head">
                <div>
                  <h2 style={{ margin: 0, fontSize: "1.05rem" }}>
                    <Headphones size={16} aria-hidden="true" /> <span dir="ltr">{t.public_reference}</span>
                  </h2>
                  <div className="gr-subtitle" style={{ marginTop: "0.2rem" }}>
                    {formatCairoDateTime(t.created_at, locale)}
                    {t.assigned_to_name && ` · ${t.assigned_to_name}`}
                  </div>
                </div>
                <span className={`gr-status gr-status--${t.status === "resolved" ? "published" : "draft"}`}>
                  {copy.r05.status[t.status]}
                </span>
              </div>
              <p dir="auto" style={{ margin: 0 }}>{t.summary}</p>
              <div className="gr-actions-row">
                {t.status === "pending" && (
                  <Button
                    type="button"
                    variant="primary"
                    disabled={busyId === t.id}
                    onClick={() => void updateTicket(t, "acknowledged")}
                  >
                    {copy.r05.acknowledge}
                  </Button>
                )}
                {t.status !== "resolved" && t.status !== "cancelled" && (
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={busyId === t.id}
                    onClick={() => void updateTicket(t, "resolved")}
                  >
                    {copy.r05.resolve}
                  </Button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
