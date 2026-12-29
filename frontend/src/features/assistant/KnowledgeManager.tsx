import { AlertTriangle, CheckCircle2, FilePlus2, ShieldBan } from "lucide-react";
import { useCallback, useEffect, useId, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import {
  assistantApi,
  AssistantApiError,
  type KnowledgeDocument,
  type KnowledgeListResponse,
} from "./api";
import { assistantCopy } from "./messages";

export function KnowledgeManager({ clinicId, csrf }: { clinicId: string; csrf: string }) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const keyId = useId();
  const titleId = useId();
  const docLocaleId = useId();
  const contentId = useId();
  const statusFilterId = useId();

  const [data, setData] = useState<KnowledgeListResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [sourceKey, setSourceKey] = useState("");
  const [title, setTitle] = useState("");
  const [docLocale, setDocLocale] = useState<"ar-EG" | "en-EG">(locale);
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setErrorMsg("");
    try {
      const res = await assistantApi.listKnowledge(clinicId, { status: statusFilter || undefined }, locale);
      setData(res);
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not load clinic knowledge.");
    }
  }, [clinicId, locale, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleDraft(event: FormEvent) {
    event.preventDefault();
    if (!sourceKey.trim() || !title.trim() || !content.trim()) return;
    setBusy(true);
    setErrorMsg("");
    setNotice("");
    try {
      await assistantApi.draftKnowledge(
        clinicId,
        {
          source_key: sourceKey.trim().toLowerCase(),
          title: title.trim(),
          locale: docLocale,
          content: content.trim(),
          audience: "patient",
        },
        { locale, csrf },
      );
      setSourceKey("");
      setTitle("");
      setContent("");
      setNotice(copy.ar ? "تم حفظ المسودة بانتظار مراجعة مستقلة." : "Draft saved awaiting independent review.");
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not save draft.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublish(doc: KnowledgeDocument) {
    setBusy(true);
    setErrorMsg("");
    setNotice("");
    try {
      await assistantApi.publishKnowledge(
        clinicId,
        doc.id,
        copy.ar ? "تمت المراجعة والموافقة الإدارية المستقلة" : "Verified and independently approved",
        { locale, csrf, version: doc.version },
      );
      setNotice(
        copy.ar
          ? `تم نشر "${doc.title}" وتحديث الفهرس بنجاح.`
          : `Published "${doc.title}" and atomically updated active revision.`,
      );
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Publication rejected.");
    } finally {
      setBusy(false);
    }
  }

  async function handleWithdraw(doc: KnowledgeDocument) {
    setBusy(true);
    setErrorMsg("");
    setNotice("");
    try {
      const res = await assistantApi.withdrawKnowledge(
        clinicId,
        doc.id,
        copy.ar ? "سحب فوري من إدارة العيادة" : "Withdrawn immediately by clinic management",
        { locale, csrf, version: doc.version },
      );
      setNotice(
        copy.ar
          ? `تم سحب "${doc.title}" وحذف ${res.purged_chunks} مقطع فوراً.`
          : `Withdrew "${doc.title}" and purged ${res.purged_chunks} derived chunks immediately.`,
      );
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not withdraw document.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="c08-heading" className="gr-list">
      <div className="gr-head">
        <div>
          <h1 id="c08-heading">{copy.c08.title}</h1>
          <p className="gr-subtitle">{copy.c08.subtitle}</p>
        </div>
        <div className="gr-field">
          <label htmlFor={statusFilterId}>{copy.c08.filterStatus}</label>
          <select
            id={statusFilterId}
            className="gr-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">{copy.c08.allStatuses}</option>
            <option value="draft">{copy.c08.statusLabels.draft}</option>
            <option value="published">{copy.c08.statusLabels.published}</option>
            <option value="withdrawn">{copy.c08.statusLabels.withdrawn}</option>
          </select>
        </div>
      </div>

      {data && !data.can_publish && (
        <div className="gr-banner gr-banner--info" role="note">
          {copy.c08.draftOnlyHint}
        </div>
      )}

      {errorMsg && (
        <div className="gr-banner gr-banner--error" role="alert">
          <AlertTriangle size={20} aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}
      {notice && (
        <div className="gr-banner gr-banner--success" role="status" aria-live="polite">
          <CheckCircle2 size={20} aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      <form className="gr-panel" onSubmit={handleDraft}>
        <h2 style={{ margin: 0, fontSize: "1.1rem" }}>{copy.c08.draftSection}</h2>
        <div className="gr-controls-bar">
          <div className="gr-field">
            <label htmlFor={keyId}>{copy.c08.sourceKey}</label>
            <input
              id={keyId}
              className="gr-input"
              dir="ltr"
              placeholder="zamalek-hours-ar"
              value={sourceKey}
              onChange={(e) => setSourceKey(e.target.value)}
            />
          </div>
          <div className="gr-field">
            <label htmlFor={titleId}>{copy.c08.docTitle}</label>
            <input
              id={titleId}
              className="gr-input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="gr-field">
            <label htmlFor={docLocaleId}>{copy.c08.docLocale}</label>
            <select
              id={docLocaleId}
              className="gr-select"
              value={docLocale}
              onChange={(e) => setDocLocale(e.target.value as "ar-EG" | "en-EG")}
            >
              <option value="ar-EG">ar-EG</option>
              <option value="en-EG">en-EG</option>
            </select>
          </div>
        </div>
        <div className="gr-field">
          <label htmlFor={contentId}>{copy.c08.docContent}</label>
          <textarea
            id={contentId}
            className="gr-textarea"
            value={content}
            onChange={(e) => setContent(e.target.value)}
          />
        </div>
        <div>
          <Button type="submit" variant="primary" disabled={busy || !sourceKey.trim() || !title.trim() || !content.trim()}>
            <FilePlus2 size={18} aria-hidden="true" />
            <span>{copy.c08.submitDraft}</span>
          </Button>
        </div>
      </form>

      <div className="gr-list">
        {(data?.documents ?? []).map((doc) => {
          const isSelfDraft = data?.actor_id === doc.drafted_by;
          return (
            <article key={doc.id} className="gr-card-row">
              <div className="gr-card-head">
                <div>
                  <h2 style={{ margin: 0, fontSize: "1.05rem" }}>
                    {doc.title} <span dir="ltr">({doc.source_key} · v{doc.revision})</span>
                  </h2>
                  <div className="gr-subtitle" style={{ marginTop: "0.2rem" }}>
                    {doc.locale}
                    {" · "}
                    {doc.branch_labels
                      ? copy.ar
                        ? doc.branch_labels.ar
                        : doc.branch_labels.en
                      : copy.c08.clinicWide}
                    {" · "}
                    {copy.c08.chunksCount(doc.chunk_count)}
                  </div>
                </div>
                <span className={`gr-status gr-status--${doc.status}`}>
                  {copy.c08.statusLabels[doc.status]}
                </span>
              </div>

              <p style={{ margin: 0, lineHeight: 1.6 }}>{doc.content}</p>

              {doc.scan_findings && doc.scan_findings.length > 0 && (
                <div className="gr-banner gr-banner--error" role="alert">
                  <ShieldBan size={18} aria-hidden="true" />
                  <div>
                    {doc.scan_findings.map((f, idx) => (
                      <div key={idx}>{copy.ar ? f.message_ar || f.code : f.message_en || f.code}</div>
                    ))}
                  </div>
                </div>
              )}

              <div className="gr-actions-row">
                {doc.status === "draft" && data?.can_publish && (
                  isSelfDraft ? (
                    <span className="gr-subtitle">{copy.c08.selfReviewBlocked}</span>
                  ) : (
                    <Button
                      type="button"
                      variant="primary"
                      disabled={busy || doc.scan_findings.length > 0}
                      onClick={() => void handlePublish(doc)}
                    >
                      {copy.c08.publish}
                    </Button>
                  )
                )}
                {doc.status === "published" && data?.can_publish && (
                  <button
                    type="button"
                    className="gr-btn-danger"
                    disabled={busy}
                    onClick={() => void handleWithdraw(doc)}
                  >
                    {copy.c08.withdraw}
                  </button>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
