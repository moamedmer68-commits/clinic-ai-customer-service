import { ChevronDown, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import type { ChatSummary } from "../api";
import type { Copy, Language } from "../i18n";

export type HistoryProps = {
  sessions: ChatSummary[];
  activeId: string;
  busy: boolean;
  failed: boolean;
  onNew: () => void;
  onRead: (id: string) => void;
  onDelete: (id: string) => void;
  onRetry: () => void;
};

export function ChatHistory({
  sessions, activeId, busy, failed, onNew, onRead, onDelete, onRetry, t, language, sending,
}: HistoryProps & { t: Copy; language: Language; sending: boolean }) {
  const [expanded, setExpanded] = useState(!window.matchMedia("(max-width: 760px)").matches);
  const date = new Intl.DateTimeFormat(language, { month: "short", day: "numeric", year: "numeric" });

  return (
    <section className="chat-history" aria-label={t.recentChats}>
      <button className="new-chat" disabled={busy} onClick={onNew}>
        <Plus size={17} /> {t.newChat}
      </button>
      <button className="history-toggle" aria-expanded={expanded} aria-controls="history-list"
        onClick={() => setExpanded(!expanded)}>
        {t.recentChats} <ChevronDown size={15} />
      </button>
      {failed && <p role="alert">{t.historyError} <button onClick={onRetry}>{t.retryHistory}</button></p>}
      <div id="history-list" hidden={!expanded} aria-busy={busy}>
        {busy && <p role="status">{t.historyLoading}</p>}
        {!busy && !failed && !sessions.length && <p>{t.noChats}</p>}
        {sessions.map(chat => (
          <div className="history-row" key={chat.session_id}>
            <button className="history-open" disabled={busy} title={chat.title}
              aria-current={chat.session_id === activeId ? "true" : undefined}
              onClick={() => onRead(chat.session_id)}>
              <bdi>{chat.title}</bdi>
              <time dateTime={chat.updated_at}>{date.format(new Date(chat.updated_at))}</time>
            </button>
            <button className="history-delete" aria-label={t.deleteChat + " — " + chat.title}
              disabled={busy || sending}
              onClick={() => {
                if (window.confirm(t.deleteChatPrompt + "\n" + chat.title)) onDelete(chat.session_id);
              }}>
              <Trash2 size={15} />
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
