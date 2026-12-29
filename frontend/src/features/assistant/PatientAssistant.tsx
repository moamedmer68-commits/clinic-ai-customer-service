import {
  AlertTriangle,
  BookOpenCheck,
  CalendarCheck2,
  Headphones,
  Send,
  ShieldAlert,
} from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Clinic } from "../search/api";
import {
  assistantApi,
  AssistantApiError,
  makeKey,
  type BranchOption,
  type CandidateItem,
  type ConversationMessage,
  type ConversationSummary,
  type FallbackContact,
  type PendingAction,
} from "./api";
import { assistantCopy, formatCairoDateTime, formatEgp } from "./messages";

export function PatientAssistant({
  clinics,
  clinicStatus,
  initialClinicId,
  initialConversationId,
  csrf,
}: {
  clinics: Clinic[];
  clinicStatus: "loading" | "ready" | "error";
  initialClinicId: string;
  initialConversationId?: string;
  csrf: string;
}) {
  const { locale } = useLocale();
  const copy = assistantCopy(locale);
  const clinicSelectId = useId();
  const branchSelectId = useId();
  const sortSelectId = useId();
  const composerId = useId();

  const [selectedClinicId, setSelectedClinicId] = useState(initialClinicId);
  const [conversation, setConversation] = useState<ConversationSummary | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [candidates, setCandidates] = useState<CandidateItem[]>([]);
  const [branches, setBranches] = useState<BranchOption[]>([]);
  const [selectedBranchId, setSelectedBranchId] = useState<string>("");
  const [sortPreference, setSortPreference] = useState<"relevance" | "price" | "earliest">("relevance");
  const [fallbackContact, setFallbackContact] = useState<FallbackContact | null>(null);
  const [handoffCaseRef, setHandoffCaseRef] = useState<string>("");
  const [switchedBanner, setSwitchedBanner] = useState(false);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const errorRef = useRef<HTMLDivElement>(null);
  const currentLocale = useRef(locale);
  currentLocale.current = locale;

  const openOrCreateThread = useCallback(
    async (clinicId: string, existingConvId?: string, switched = false) => {
      const locale = currentLocale.current;
      setBusy(true);
      setErrorMsg("");
      setStatusMsg("");
      setHandoffCaseRef("");
      if (switched) {
        // Immediately wipe prior clinic thread, proposals and candidates from UI state (E04 / US3)
        setMessages([]);
        setConversation(null);
        setPendingAction(null);
        setCandidates([]);
        setBranches([]);
        setSelectedBranchId("");
        setFallbackContact(null);
        setDraft("");
      }
      try {
        const res = existingConvId
          ? await assistantApi.getConversation(clinicId, existingConvId, locale)
          : await assistantApi.createConversation(clinicId, { locale }, { locale, csrf });
        setConversation(res.conversation);
        setMessages(res.messages ?? []);
        setPendingAction(res.pending_action ?? null);
        setBranches(res.branches ?? []);
        setFallbackContact(res.fallback_contact ?? null);
        if (res.conversation.branch_id) setSelectedBranchId(res.conversation.branch_id);
        setSwitchedBanner(switched || (res.invalidated_prior_proposals ?? 0) > 0);
      } catch (err) {
        const e = err instanceof AssistantApiError ? err : null;
        setErrorMsg(e?.message || (locale === "ar-EG" ? "تعذر تحميل المحادثة." : "Could not load conversation."));
        if (e?.fallbackContact) setFallbackContact(e.fallbackContact);
        queueMicrotask(() => errorRef.current?.focus());
      } finally {
        setBusy(false);
      }
    },
    [csrf],
  );

  useEffect(() => {
    if (initialClinicId) void openOrCreateThread(initialClinicId, initialConversationId, false);
  }, [initialClinicId, initialConversationId, openOrCreateThread]);

  async function handleClinicSwitch(nextClinicId: string) {
    if (!nextClinicId || nextClinicId === selectedClinicId) return;
    setSelectedClinicId(nextClinicId);
    await openOrCreateThread(nextClinicId, undefined, Boolean(selectedClinicId));
  }

  async function sendTurn(
    text: string,
    extras: {
      selected_slot_id?: string | null;
      selected_doctor_id?: string | null;
      selected_appointment_id?: string | null;
      branch_id?: string | null;
    } = {},
  ) {
    const clean = text.trim();
    if (!clean || !conversation || busy) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    setDraft("");

    try {
      const res = await assistantApi.sendMessage(
        selectedClinicId,
        conversation.id,
        {
          body: clean,
          client_ref: makeKey("turn"),
          locale,
          branch_id: extras.branch_id !== undefined ? extras.branch_id : (selectedBranchId || null),
          selected_slot_id: extras.selected_slot_id ?? null,
          selected_doctor_id: extras.selected_doctor_id ?? null,
          selected_appointment_id: extras.selected_appointment_id ?? null,
          sort_preference: sortPreference,
          bound_action_id: pendingAction?.id ?? null,
        },
        { locale, csrf, version: conversation.version },
      );

      setConversation((prev) => (prev ? { ...prev, ...res.conversation } : res.conversation));
      const appended: ConversationMessage[] = [];
      if (res.user_message) {
        appended.push(res.user_message);
      } else {
        appended.push({ id: makeKey("u"), sequence: messages.length + 1, role: "user", body: clean });
      }
      if (res.assistant_message) {
        appended.push({
          ...res.assistant_message,
          id: res.assistant_message.id || makeKey("a"),
          sequence: res.assistant_message.sequence || messages.length + 2,
          source_refs: res.citations ?? res.assistant_message.source_refs ?? [],
        });
      }
      setMessages((curr) => [...curr, ...appended]);
      setPendingAction(res.pending_action ?? null);
      setCandidates(res.candidates ?? []);
      if (res.fallback_contact) setFallbackContact(res.fallback_contact);
      if (res.handoff?.case_reference) {
        setHandoffCaseRef(res.handoff.case_reference);
      }
    } catch (err) {
      const e = err instanceof AssistantApiError ? err : null;
      setErrorMsg(e?.message || (copy.ar ? "تعذر إرسال الرسالة." : "Could not send message."));
      if (e?.fallbackContact) setFallbackContact(e.fallbackContact);
      queueMicrotask(() => errorRef.current?.focus());
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    await sendTurn(draft);
  }

  async function handleDecision(decision: "confirm" | "decline") {
    if (!conversation || !pendingAction || busy) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await assistantApi.decideAction(
        selectedClinicId,
        pendingAction.branch_id,
        pendingAction.id,
        {
          decision,
          conversation_version: pendingAction.conversation_version,
        },
        { locale, csrf, expectedVersion: pendingAction.expected_version },
      );
      setConversation((prev) => (prev ? { ...prev, version: res.conversation_version } : prev));
      setPendingAction(null);
      setStatusMsg(res.message);
      setMessages((curr) => [
        ...curr,
        { id: makeKey("dec"), sequence: curr.length + 1, role: "assistant", body: res.message },
      ]);
    } catch (err) {
      const e = err instanceof AssistantApiError ? err : null;
      setErrorMsg(e?.message || (copy.ar ? "تعذر تنفيذ القرار." : "Could not complete decision."));
      queueMicrotask(() => errorRef.current?.focus());
    } finally {
      setBusy(false);
    }
  }

  async function handleDirectHandoff() {
    if (!conversation || busy) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await assistantApi.requestHandoff(
        selectedClinicId,
        conversation.id,
        {
          summary: draft.trim() || (copy.ar ? "طلب تواصل مباشر مع موظف الاستقبال." : "Direct request for clinic reception staff."),
          branch_id: selectedBranchId || null,
          trigger: "human_requested",
        },
        { locale, csrf },
      );
      setPendingAction(null);
      setHandoffCaseRef(res.case_reference);
      setConversation((prev) => (prev ? { ...prev, version: res.conversation_version, status: "handed_off" } : prev));
      setMessages((curr) => [
        ...curr,
        { id: makeKey("hnd"), sequence: curr.length + 1, role: "assistant", body: res.message },
      ]);
      if (res.fallback_contact) setFallbackContact(res.fallback_contact);
    } catch (err) {
      const e = err instanceof AssistantApiError ? err : null;
      setHandoffCaseRef("");
      setErrorMsg(e?.message || (copy.ar ? "تعذر إنشاء حالة الدعم حالياً." : "Could not save support case right now."));
      if (e?.fallbackContact) setFallbackContact(e.fallbackContact);
      queueMicrotask(() => errorRef.current?.focus());
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="p09-heading" className="gr-list">
      <div className="gr-head">
        <div>
          <h1 id="p09-heading">{copy.p09.title}</h1>
          <p className="gr-subtitle">{copy.p09.subtitle}</p>
        </div>
      </div>

      {/* Mandatory non-dismissible administrative boundary notice */}
      <div className="gr-banner gr-banner--info" role="note">
        <ShieldAlert size={20} aria-hidden="true" />
        <div>
          <strong>{copy.p09.boundaryTitle}</strong>
          <div>{copy.p09.boundaryBody}</div>
        </div>
      </div>

      {/* Clinic-switch isolation notice */}
      {switchedBanner && (
        <div className="gr-banner gr-banner--warn" role="status" aria-live="polite">
          <AlertTriangle size={20} aria-hidden="true" />
          <div>{copy.p09.clinicSwitched}</div>
        </div>
      )}

      {/* Focusable error summary */}
      {errorMsg && (
        <div ref={errorRef} tabIndex={-1} className="gr-banner gr-banner--error" role="alert">
          <AlertTriangle size={20} aria-hidden="true" />
          <div>
            <strong>{errorMsg}</strong>
            {fallbackContact?.phone && (
              <div>
                {copy.p09.fallbackPhoneLabel}: <span dir="ltr">{fallbackContact.phone}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {statusMsg && (
        <div className="gr-banner gr-banner--success" role="status" aria-live="polite">
          <CalendarCheck2 size={20} aria-hidden="true" />
          <div>{statusMsg}</div>
        </div>
      )}

      {/* Explicit clinic & branch scope controls + X09 sort preference */}
      <div className="gr-panel">
        <div className="gr-controls-bar">
          <div className="gr-field">
            <label htmlFor={clinicSelectId}>{copy.p09.clinicPicker}</label>
            <select
              id={clinicSelectId}
              className="gr-select"
              value={selectedClinicId}
              onChange={(e) => void handleClinicSwitch(e.target.value)}
              disabled={busy || clinics.length === 0}
            >
              <option value="" disabled>{copy.p09.clinicPicker}</option>
              {selectedClinicId && !clinics.some((c) => c.id === selectedClinicId) && (
                <option value={selectedClinicId}>{copy.p09.currentClinic}</option>
              )}
              {clinics.map((c) => (
                <option key={c.id} value={c.id}>
                  {(copy.ar ? c.name.ar || c.name.en : c.name.en || c.name.ar) ?? c.slug}
                </option>
              ))}
            </select>
          </div>

          <div className="gr-field">
            <label htmlFor={branchSelectId}>{copy.p09.branchPicker}</label>
            <select
              id={branchSelectId}
              className="gr-select"
              value={selectedBranchId}
              onChange={(e) => setSelectedBranchId(e.target.value)}
              disabled={busy}
            >
              <option value="">{copy.p09.allBranches}</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {copy.ar ? b.labels.ar : b.labels.en}
                </option>
              ))}
            </select>
          </div>

          <div className="gr-field">
            <label htmlFor={sortSelectId}>{copy.p09.sortLabel}</label>
            <select
              id={sortSelectId}
              className="gr-select"
              value={sortPreference}
              onChange={(e) => setSortPreference(e.target.value as "relevance" | "price" | "earliest")}
              disabled={busy}
            >
              <option value="relevance">{copy.p09.sortRelevance}</option>
              <option value="price">{copy.p09.sortPrice}</option>
              <option value="earliest">{copy.p09.sortEarliest}</option>
            </select>
          </div>
        </div>
        {clinicStatus === "error" && <p role="status">{copy.p09.clinicsUnavailable}</p>}
        {clinicStatus === "ready" && clinics.length === 0 && <p role="status">{copy.p09.noClinics}</p>}
      </div>

      {/* Always-visible direct manual booking & direct human support fallback */}
      <div className="gr-direct-rail">
        <div className="gr-direct-actions">
          <a href={`/search?lang=${locale}`} className="gr-link-btn">
            <CalendarCheck2 size={18} aria-hidden="true" />
            <span>{copy.p09.manualBook}</span>
          </a>
          <button
            type="button"
            className="gr-link-btn"
            onClick={() => void handleDirectHandoff()}
            disabled={busy || !conversation}
          >
            <Headphones size={18} aria-hidden="true" />
            <span>{copy.p09.requestStaff}</span>
          </button>
          {!conversation && !busy && (
            <a href={`/me/help?lang=${locale}`} className="gr-link-btn">{copy.p09.directSupport}</a>
          )}
        </div>
        {fallbackContact?.phone && (
          <span className="gr-chip">
            {copy.p09.fallbackPhoneLabel}: <b dir="ltr">{fallbackContact.phone}</b>
          </span>
        )}
      </div>

      {/* Durable handoff receipt card (shown ONLY after durable DB persistence!) */}
      {handoffCaseRef && (
        <div className="gr-banner gr-banner--success" role="status" aria-live="polite">
          <Headphones size={20} aria-hidden="true" />
          <div>
            <strong>
              {copy.p09.handoffRefLabel}: <span dir="ltr">{handoffCaseRef}</span>
            </strong>
            <div>{copy.p09.handoffWaiting}</div>
          </div>
        </div>
      )}

      {/* Message transcript */}
      <div className="gr-panel">
        <div className="gr-thread" role="log" aria-live="polite" aria-label={copy.p09.title}>
          {messages.length === 0 ? (
            <p className="gr-subtitle">{copy.p09.emptyThread}</p>
          ) : (
            messages.map((m) => (
              <article
                key={m.id}
                className={`gr-msg ${m.role === "user" ? "gr-msg--user" : "gr-msg--assistant"}`}
              >
                <div dir="auto">{m.body}</div>
                {m.source_refs && m.source_refs.length > 0 && (
                  <div className="gr-citations">
                    {m.source_refs.map((c) => (
                      <span key={`${c.source_key}-${c.revision}`} className="gr-chip">
                        <BookOpenCheck size={14} aria-hidden="true" />
                        <span>
                          {copy.p09.sourcePrefix}: {c.title} (v{c.revision})
                        </span>
                      </span>
                    ))}
                  </div>
                )}
              </article>
            ))
          )}
        </div>

        {/* Interactive candidates (disambiguation or live slots) */}
        {candidates.length > 0 && (
          <div className="gr-candidates">
            {candidates.map((cand, idx) => (
              <div key={`${cand.kind}-${idx}`} className="gr-candidate-row">
                <div>
                  <strong>{cand.label}</strong>
                  {cand.amount_minor !== undefined && (
                    <span className="gr-chip gr-chip--price" style={{ marginInlineStart: "0.5rem" }}>
                      {formatEgp(cand.amount_minor, locale)}
                    </span>
                  )}
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busy}
                  onClick={() =>
                    void sendTurn(
                      copy.ar ? `احجز ${cand.label}` : `Book ${cand.label}`,
                      {
                        branch_id: cand.branch_id ?? null,
                        selected_doctor_id: cand.doctor_id ?? null,
                        selected_slot_id: cand.slot_id ?? null,
                        selected_appointment_id: cand.appointment_id ?? null,
                      },
                    )
                  }
                >
                  {copy.p09.selectCandidate}
                </Button>
              </div>
            ))}
          </div>
        )}

        {/* Structured live Proposal Review Card */}
        {pendingAction && (
          <section className="gr-proposal" aria-labelledby="proposal-heading">
            <h2 id="proposal-heading" style={{ margin: 0, fontSize: "1.15rem" }}>
              {copy.p09.proposalTitle}
            </h2>
            <p className="gr-subtitle" style={{ margin: 0 }}>
              {copy.p09.proposalHint}
            </p>
            <div className="gr-proposal-grid">
              <div className="gr-kv">
                <span className="gr-kv-label">{copy.ar ? "الطبيب" : "Doctor"}</span>
                <span className="gr-kv-value">
                  {copy.ar
                    ? pendingAction.quote.doctor_labels?.ar || ""
                    : pendingAction.quote.doctor_labels?.en || ""}
                </span>
              </div>
              <div className="gr-kv">
                <span className="gr-kv-label">{copy.ar ? "الفرع" : "Branch"}</span>
                <span className="gr-kv-value">
                  {copy.ar
                    ? pendingAction.quote.branch_labels?.ar || ""
                    : pendingAction.quote.branch_labels?.en || ""}
                </span>
              </div>
              {pendingAction.quote.local_day && (
                <div className="gr-kv">
                  <span className="gr-kv-label">{copy.ar ? "الموعد (توقيت القاهرة)" : "Date & time (Cairo)"}</span>
                  <span className="gr-kv-value gr-kv-value--accent" dir="ltr">
                    {pendingAction.quote.local_day} {pendingAction.quote.local_time} Africa/Cairo
                  </span>
                </div>
              )}
              {pendingAction.quote.amount_minor !== undefined && (
                <div className="gr-kv">
                  <span className="gr-kv-label">{copy.ar ? "سعر الكشف الحالي" : "Current live fee"}</span>
                  <span className="gr-kv-value gr-kv-value--accent">
                    {formatEgp(pendingAction.quote.amount_minor, locale)}
                  </span>
                </div>
              )}
              <div className="gr-kv">
                <span className="gr-kv-label">{copy.ar ? "ينتهي المقترح في" : "Proposal expires"}</span>
                <span className="gr-kv-value">{formatCairoDateTime(pendingAction.expires_at, locale)}</span>
              </div>
            </div>
            <div className="gr-actions-row">
              <Button type="button" variant="primary" disabled={busy} onClick={() => void handleDecision("confirm")}>
                {copy.p09.confirmAction}
              </Button>
              <Button type="button" variant="secondary" disabled={busy} onClick={() => void handleDecision("decline")}>
                {copy.p09.declineAction}
              </Button>
              <button
                type="button"
                className="gr-quick-btn"
                disabled={busy}
                onClick={() =>
                  void sendTurn(copy.ar ? "أيوه بس غير الفرع" : "Yes, but change branch instead")
                }
              >
                {copy.p09.editAction}
              </button>
            </div>
          </section>
        )}

        {/* Composer */}
        <form className="gr-composer" onSubmit={handleSubmit}>
          <div className="gr-quick-prompts">
            <button
              type="button"
              className="gr-quick-btn"
              disabled={busy || !conversation}
              onClick={() => void sendTurn(copy.p09.quickFee)}
            >
              {copy.p09.quickFee}
            </button>
            <button
              type="button"
              className="gr-quick-btn"
              disabled={busy || !conversation}
              onClick={() => void sendTurn(copy.p09.quickEarliest)}
            >
              {copy.p09.quickEarliest}
            </button>
            <button
              type="button"
              className="gr-quick-btn"
              disabled={busy || !conversation}
              onClick={() => void sendTurn(copy.p09.quickHours)}
            >
              {copy.p09.quickHours}
            </button>
          </div>
          <div className="gr-field">
            <label htmlFor={composerId}>{copy.p09.composerLabel}</label>
            <div className="gr-composer-row">
              <input
                id={composerId}
                type="text"
                className="gr-input"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={copy.p09.composerPlaceholder}
                disabled={busy || !conversation}
              />
              <Button type="submit" variant="primary" disabled={busy || !draft.trim() || !conversation}>
                <Send size={16} aria-hidden="true" />
                <span>{busy ? copy.p09.sending : copy.p09.send}</span>
              </Button>
            </div>
          </div>
        </form>
      </div>
    </section>
  );
}
