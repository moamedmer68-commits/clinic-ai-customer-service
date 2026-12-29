import { BookOpen, CheckCircle2, Info, Play } from "lucide-react";
import { useCallback, useEffect, useId, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { assistantApi, AssistantApiError, type ConfigResponse } from "./api";
import { assistantCopy } from "./messages";

export function ReceptionistSettings({
  clinicId,
  csrf,
  onOpenKnowledge,
}: {
  clinicId: string;
  csrf: string;
  onOpenKnowledge: () => void;
}) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const hoursId = useId();
  const phoneId = useId();
  const targetId = useId();
  const toneId = useId();
  const spendId = useId();
  const previewInputId = useId();

  const [configData, setConfigData] = useState<ConfigResponse | null>(null);
  const [enabled, setEnabled] = useState(true);
  const [proposalsEnabled, setProposalsEnabled] = useState(true);
  const [langAr, setLangAr] = useState(true);
  const [langEn, setLangEn] = useState(true);
  const [supportHours, setSupportHours] = useState("09:00-21:00 Africa/Cairo");
  const [fallbackPhone, setFallbackPhone] = useState("+20227350014");
  const [handoffTarget, setHandoffTarget] = useState("clinic_reception_desk");
  const [tone, setTone] = useState<"warm_formal" | "concise_neutral">("warm_formal");
  const [spendCeiling, setSpendCeiling] = useState("500000");

  const [previewQuery, setPreviewQuery] = useState("");
  const [previewReply, setPreviewReply] = useState("");
  const [previewCitations, setPreviewCitations] = useState<Array<{ title: string; revision: number }>>([]);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [savedNotice, setSavedNotice] = useState("");

  const load = useCallback(async () => {
    setErrorMsg("");
    try {
      const res = await assistantApi.getConfig(clinicId, locale);
      setConfigData(res);
      if (res.active) {
        setEnabled(res.active.enabled);
        setProposalsEnabled(res.active.policy.proposals_enabled ?? true);
        setLangAr(res.active.languages.includes("ar-EG"));
        setLangEn(res.active.languages.includes("en-EG"));
        setSupportHours(res.active.policy.support_hours || "09:00-21:00 Africa/Cairo");
        setFallbackPhone(res.active.policy.fallback_phone || "");
        setHandoffTarget(res.active.handoff_target || "clinic_reception_desk");
        setTone(res.active.policy.tone || "warm_formal");
        setSpendCeiling(String(res.active.policy.spend_ceiling_micros ?? 500000));
      }
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not load receptionist settings.");
    }
  }, [clinicId, locale]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    const languages: Array<"ar-EG" | "en-EG"> = [];
    if (langAr) languages.push("ar-EG");
    if (langEn) languages.push("en-EG");
    if (languages.length === 0) {
      setErrorMsg(copy.ar ? "اختر لغة واحدة على الأقل." : "Select at least one language.");
      return;
    }
    setBusy(true);
    setErrorMsg("");
    setSavedNotice("");
    try {
      await assistantApi.updateConfig(
        clinicId,
        {
          languages,
          policy: {
            support_hours: supportHours.trim(),
            fallback_phone: fallbackPhone.trim(),
            tone,
            proposals_enabled: proposalsEnabled,
            spend_ceiling_micros: Number(spendCeiling) || 0,
          },
          model_key: "deterministic-only",
          handoff_target: handoffTarget.trim(),
          enabled,
        },
        { locale, csrf, ifMatch: configData?.active?.revision },
      );
      setSavedNotice(copy.c07.saved);
      await load();
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Could not save configuration.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePreview(event: FormEvent) {
    event.preventDefault();
    if (!previewQuery.trim()) return;
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await assistantApi.previewReply(
        clinicId,
        { query: previewQuery.trim(), locale },
        { locale, csrf },
      );
      setPreviewReply(res.reply);
      setPreviewCitations(res.citations.map((c) => ({ title: c.title, revision: c.revision })));
    } catch (err) {
      setErrorMsg(err instanceof AssistantApiError ? err.message : "Preview failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="c07-heading" className="gr-list">
      <div className="gr-head">
        <div>
          <h1 id="c07-heading">{copy.c07.title}</h1>
          <p className="gr-subtitle">{copy.c07.subtitle}</p>
        </div>
        <Button type="button" variant="secondary" onClick={onOpenKnowledge}>
          <BookOpen size={18} aria-hidden="true" />
          <span>{copy.c07.openKnowledge}</span>
        </Button>
      </div>

      <div className="gr-banner gr-banner--info" role="note">
        <Info size={20} aria-hidden="true" />
        <div>{copy.c07.manualNotice}</div>
      </div>

      {errorMsg && (
        <div className="gr-banner gr-banner--error" role="alert">
          {errorMsg}
        </div>
      )}
      {savedNotice && (
        <div className="gr-banner gr-banner--success" role="status" aria-live="polite">
          <CheckCircle2 size={20} aria-hidden="true" />
          <span>{savedNotice}</span>
        </div>
      )}

      <form className="gr-panel" onSubmit={handleSave}>
        <label className="gr-checkbox-row">
          <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
          <span>{copy.c07.enabledLabel}</span>
        </label>

        <label className="gr-checkbox-row">
          <input
            type="checkbox"
            checked={proposalsEnabled}
            onChange={(e) => setProposalsEnabled(e.target.checked)}
          />
          <span>{copy.c07.proposalsLabel}</span>
        </label>

        <fieldset style={{ border: "1px solid var(--cd-rule)", borderRadius: "var(--cd-radius-control)", padding: "0.75rem" }}>
          <legend style={{ fontWeight: 600, fontSize: "0.875rem", paddingInline: "0.35rem" }}>
            {copy.c07.languagesLabel}
          </legend>
          <div className="gr-actions-row">
            <label className="gr-checkbox-row">
              <input type="checkbox" checked={langAr} onChange={(e) => setLangAr(e.target.checked)} />
              <span>العربية (ar-EG)</span>
            </label>
            <label className="gr-checkbox-row">
              <input type="checkbox" checked={langEn} onChange={(e) => setLangEn(e.target.checked)} />
              <span>English (en-EG)</span>
            </label>
          </div>
        </fieldset>

        <div className="gr-controls-bar">
          <div className="gr-field">
            <label htmlFor={hoursId}>{copy.c07.hoursLabel}</label>
            <input
              id={hoursId}
              className="gr-input"
              value={supportHours}
              onChange={(e) => setSupportHours(e.target.value)}
            />
          </div>
          <div className="gr-field">
            <label htmlFor={phoneId}>{copy.c07.phoneLabel}</label>
            <input
              id={phoneId}
              className="gr-input"
              dir="ltr"
              value={fallbackPhone}
              onChange={(e) => setFallbackPhone(e.target.value)}
            />
          </div>
          <div className="gr-field">
            <label htmlFor={targetId}>{copy.c07.handoffTargetLabel}</label>
            <input
              id={targetId}
              className="gr-input"
              value={handoffTarget}
              onChange={(e) => setHandoffTarget(e.target.value)}
            />
          </div>
          <div className="gr-field">
            <label htmlFor={toneId}>{copy.c07.toneLabel}</label>
            <select
              id={toneId}
              className="gr-select"
              value={tone}
              onChange={(e) => setTone(e.target.value as "warm_formal" | "concise_neutral")}
            >
              <option value="warm_formal">{copy.c07.toneWarm}</option>
              <option value="concise_neutral">{copy.c07.toneConcise}</option>
            </select>
          </div>
          <div className="gr-field">
            <label htmlFor={spendId}>{copy.c07.spendLabel}</label>
            <input
              id={spendId}
              type="number"
              min={0}
              className="gr-input"
              dir="ltr"
              value={spendCeiling}
              onChange={(e) => setSpendCeiling(e.target.value)}
            />
          </div>
        </div>

        <div className="gr-actions-row">
          <Button type="submit" variant="primary" disabled={busy}>
            {busy ? copy.c07.saving : copy.c07.save}
          </Button>
          {configData?.active && (
            <span className="gr-chip">
              v{configData.active.revision} · {copy.c07.todayCost}: {configData.today_cost_micros} µUSD
            </span>
          )}
        </div>
      </form>

      {/* Private staff test preview */}
      <form className="gr-panel" onSubmit={handlePreview}>
        <h2 style={{ margin: 0, fontSize: "1.1rem" }}>{copy.c07.previewTitle}</h2>
        <div className="gr-composer-row">
          <label htmlFor={previewInputId} className="cd-sr-only">
            {copy.c07.previewTitle}
          </label>
          <input
            id={previewInputId}
            className="gr-input"
            value={previewQuery}
            onChange={(e) => setPreviewQuery(e.target.value)}
            placeholder={copy.c07.previewPlaceholder}
          />
          <Button type="submit" variant="secondary" disabled={busy || !previewQuery.trim()}>
            <Play size={16} aria-hidden="true" />
            <span>{copy.c07.runPreview}</span>
          </Button>
        </div>
        {previewReply && (
          <div className="gr-msg gr-msg--assistant" role="status" aria-live="polite">
            <div>{previewReply}</div>
            {previewCitations.length > 0 && (
              <div className="gr-citations">
                {previewCitations.map((c, idx) => (
                  <span key={idx} className="gr-chip">
                    {c.title} (v{c.revision})
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </form>
    </section>
  );
}
