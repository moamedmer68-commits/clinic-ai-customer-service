import {
  CalendarDays,
  CheckCircle2,
  CircleHelp,
  Download,
  Eye,
  EyeOff,
  HeartPulse,
  Languages,
  LogOut,
  MessageCircle,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  UserRound,
} from "lucide-react";
import type { KeyboardEvent, RefObject } from "react";
import { ChatHistory, type HistoryProps } from "./ChatHistory";
import type { ChatMessage, Patient } from "../api";
import { errors, type Copy, type Language } from "../i18n";

type PortalViewProps = {
  history: HistoryProps;
  language: Language;
  t: Copy;
  patient: Patient;
  showPatientId: boolean;
  messages: ChatMessage[];
  draft: string;
  sending: boolean;
  accountBusy: boolean;
  portalNotice: string;
  confirmingDelete: boolean;
  chatEnd: RefObject<HTMLDivElement>;
  onToggleLanguage: () => void;
  onLogout: () => void;
  onTogglePatientId: () => void;
  onExportData: () => void;
  onToggleConfirmDelete: (value: boolean) => void;
  onDeleteAccount: () => void;
  onDraftChange: (value: string) => void;
  onComposerKey: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  onSendMessage: (message?: string) => void;
};

export function PortalView({
  history,
  language,
  t,
  patient,
  showPatientId,
  messages,
  draft,
  sending,
  accountBusy,
  portalNotice,
  confirmingDelete,
  chatEnd,
  onToggleLanguage,
  onLogout,
  onTogglePatientId,
  onExportData,
  onToggleConfirmDelete,
  onDeleteAccount,
  onDraftChange,
  onComposerKey,
  onSendMessage,
}: PortalViewProps) {
  const isArabic = language === "ar";

  return (
    <div className="portal-page">
      <header className="portal-header">
        <a className="brand" href="/" aria-label="CareDesk">
          <span className="brand-mark"><HeartPulse size={22} /></span>
          <span className="brand-copy"><strong>CareDesk</strong><small>{t.brandSub}</small></span>
        </a>
        <div className="portal-actions">
          <button className="language-button" onClick={onToggleLanguage} aria-label={t.language}>
            <Languages size={16} /> {isArabic ? "English" : "العربية"}
          </button>
          <div className="patient-chip">
            <span className="avatar"><UserRound size={17} /></span>
            <span><strong>{patient.full_name}</strong><small>{t.patientId}: <bdi>{"••••" + patient.patient_id.slice(-4)}</bdi></small></span>
          </div>
          <button className="icon-button" onClick={onLogout} aria-label={t.signOut} title={t.signOut}>
            <LogOut size={18} />
          </button>
        </div>
      </header>

      <main className="portal-layout" dir={isArabic ? "rtl" : "ltr"}>
        <aside className="portal-sidebar">
          <div className="sidebar-caption">{isArabic ? "مساحتك الصحية" : "YOUR SPACE"}</div>
          <div className="sidebar-link active"><MessageCircle size={18} /> {t.assistant}</div>
          <ChatHistory {...history} t={t} language={language} sending={sending} />
          <div className="sidebar-actions">
            <button type="button" className="sidebar-action" disabled={accountBusy} onClick={onExportData}>
              <Download size={15} /> {t.exportData}
            </button>
            <button
              type="button"
              className="sidebar-action danger"
              disabled={accountBusy}
              onClick={() => onToggleConfirmDelete(!confirmingDelete)}
            >
              <Trash2 size={15} /> {t.deleteAccount}
            </button>
          </div>
          {confirmingDelete && (
            <div className="delete-confirm-box" role="alertdialog" aria-label={t.deleteAccount}>
              <span>{t.deletePrompt}</span>
              <div className="delete-confirm-actions">
                <button type="button" className="danger-btn" disabled={accountBusy} onClick={onDeleteAccount}>
                  {t.confirmDelete}
                </button>
                <button type="button" className="cancel-btn" disabled={accountBusy} onClick={() => onToggleConfirmDelete(false)}>
                  {t.cancelAction}
                </button>
              </div>
            </div>
          )}
          <div className="sidebar-security"><ShieldCheck size={17} /><span>{t.sessionNote}</span></div>
        </aside>

        <section className="assistant-section">
          <div className="page-heading">
            <div>
              <span className="eyebrow"><Sparkles size={15} /> {t.signedIn}</span>
              <h1>{isArabic ? "أهلًا " + patient.full_name.split(" ")[0] : "Welcome, " + patient.full_name.split(" ")[0]}</h1>
              <p>{t.assistantSub}</p>
            </div>
            <button
              type="button"
              className="patient-id-badge"
              aria-pressed={showPatientId}
              aria-label={showPatientId ? (isArabic ? "إخفاء رقم المريض" : "Hide patient ID") : (isArabic ? "إظهار رقم المريض" : "Show patient ID")}
              onClick={onTogglePatientId}
            >
              {showPatientId ? <EyeOff size={15} /> : <Eye size={15} />} {t.patientId}: <bdi>{showPatientId ? patient.patient_id : "••••" + patient.patient_id.slice(-4)}</bdi>
            </button>
          </div>

          {portalNotice && (
            <div className="portal-notice" role="status">
              <CheckCircle2 size={16} /> {portalNotice}
            </div>
          )}

          <section className="assistant-card">
            <div className="assistant-card-header">
              <div className="assistant-avatar"><HeartPulse size={23} /></div>
              <div className="assistant-heading-copy">
                <h2>{t.assistant}</h2>
                <p><span className="online-dot" /> {t.online}</p>
              </div>
              <span className="secure-pill"><ShieldCheck size={14} /> {t.secureSession}</span>
            </div>

            <div className="chat-stream" aria-live="polite">
              {messages.length === 0 ? (
                <div className="chat-empty">
                  <div className="chat-empty-icon"><MessageCircle size={28} /></div>
                  <h3>{t.assistantTitle}</h3>
                  <p>{t.assistantSub}</p>
                  <div className="suggestion-row">
                    <button onClick={() => onSendMessage(t.suggestionAppointment)}>
                      <CalendarDays size={16} /> {t.suggestionAppointment}
                    </button>
                    <button onClick={() => onSendMessage(t.suggestionClinic)}>
                      <CircleHelp size={16} /> {t.suggestionClinic}
                    </button>
                  </div>
                </div>
              ) : messages.map((message) => (
                <div key={message.id} className={"message-row " + message.role}>
                  {message.role === "assistant" && <span className="message-avatar"><HeartPulse size={15} /></span>}
                  <div className="message-bubble" dir="auto">{message.error ? errors[language][message.error] : message.content}</div>
                </div>
              ))}
              {sending && <div className="typing-indicator"><span /><span /><span /> {t.sending}</div>}
              <div ref={chatEnd} />
            </div>

            <form className="composer" onSubmit={(event) => { event.preventDefault(); onSendMessage(); }}>
              <textarea
                dir="auto"
                value={draft}
                onChange={(event) => onDraftChange(event.target.value)}
                onKeyDown={onComposerKey}
                placeholder={t.placeholder}
                aria-label={t.placeholder}
                rows={2}
                maxLength={10000}
                disabled={sending || history.busy}
              />
              <button className="send-button" type="submit" disabled={!draft.trim() || sending || history.busy} aria-label={t.send}>
                <Send size={18} />
              </button>
            </form>
            <p className="composer-hint">{t.chatHint}</p>
          </section>
        </section>
      </main>
    </div>
  );
}
