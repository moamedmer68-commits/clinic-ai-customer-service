import { MessageSquarePlus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { assistantApi, AssistantApiError, type ConversationSummary } from "./api";
import { assistantCopy, formatCairoDateTime } from "./messages";

export function ConversationHistory({
  csrf,
  onOpenThread,
  onStartNew,
}: {
  csrf: string;
  onOpenThread: (clinicId: string, convId: string) => void;
  onStartNew: () => void;
}) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const [items, setItems] = useState<ConversationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErrorMsg("");
    try {
      const res = await assistantApi.listMyConversations(locale);
      setItems(res.items ?? []);
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Unable to load conversations.");
    } finally {
      setLoading(false);
    }
  }, [locale]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleDelete(item: ConversationSummary) {
    setBusyId(item.id);
    setErrorMsg("");
    try {
      await assistantApi.deleteConversation(item.clinic_id, item.id, { locale, csrf });
      setItems((curr) => curr.filter((c) => c.id !== item.id));
      setConfirmDeleteId(null);
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not delete conversation.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section aria-labelledby="p10-heading" className="gr-list">
      <div className="gr-head">
        <div>
          <h1 id="p10-heading">{copy.p10.title}</h1>
          <p className="gr-subtitle">{copy.p10.subtitle}</p>
        </div>
        <Button type="button" variant="primary" onClick={onStartNew}>
          <MessageSquarePlus size={18} aria-hidden="true" />
          <span>{copy.p10.newThread}</span>
        </Button>
      </div>

      {errorMsg && (
        <div className="gr-banner gr-banner--error" role="alert">
          {errorMsg}
        </div>
      )}

      {loading ? (
        <p className="gr-subtitle" role="status">
          {copy.ar ? "جاري تحميل المحادثات..." : "Loading conversations..."}
        </p>
      ) : items.length === 0 ? (
        <div className="gr-panel">
          <p className="gr-subtitle">{copy.p10.empty}</p>
        </div>
      ) : (
        <div className="gr-list">
          {items.map((item) => (
            <article key={item.id} className="gr-card-row">
              <div className="gr-card-head">
                <div>
                  <h2 style={{ margin: 0, fontSize: "1.05rem" }}>{item.title}</h2>
                  <div className="gr-subtitle" style={{ marginTop: "0.2rem" }}>
                    {item.clinic_labels
                      ? copy.ar
                        ? item.clinic_labels.ar
                        : item.clinic_labels.en
                      : item.clinic_id}
                    {" · "}
                    {formatCairoDateTime(item.last_active_at, locale)}
                    {item.message_count !== undefined && ` · ${copy.p10.messagesCount(item.message_count)}`}
                  </div>
                </div>
                {item.has_pending_action && (
                  <span className="gr-status gr-status--draft">{copy.p10.pendingBadge}</span>
                )}
              </div>

              <div className="gr-actions-row">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => onOpenThread(item.clinic_id, item.id)}
                >
                  {copy.p10.open}
                </Button>

                {confirmDeleteId === item.id ? (
                  <>
                    <button
                      type="button"
                      className="gr-btn-danger"
                      disabled={busyId === item.id}
                      onClick={() => void handleDelete(item)}
                    >
                      <Trash2 size={16} aria-hidden="true" /> {copy.p10.confirmDelete}
                    </button>
                    <Button type="button" variant="secondary" onClick={() => setConfirmDeleteId(null)}>
                      {copy.p10.cancel}
                    </Button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="gr-btn-danger"
                    onClick={() => setConfirmDeleteId(item.id)}
                  >
                    <Trash2 size={16} aria-hidden="true" /> {copy.p10.delete}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
