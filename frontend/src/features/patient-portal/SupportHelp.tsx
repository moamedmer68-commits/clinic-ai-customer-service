import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import {
  portalApi,
  PortalApiError,
  type PortalVisitSummary,
  type SupportTicket,
  type TicketKind,
} from "./api";
import { formatCairoDateTime, pickLabel, portalCopy } from "./messages";

export interface SupportHelpProps {
  csrf: string;
  onUnauthorized: () => void;
}

const KINDS: readonly TicketKind[] = [
  "booking_issue",
  "reschedule_help",
  "cancellation_help",
  "account_help",
  "clinic_feedback",
];

export function SupportHelp({ csrf, onUnauthorized }: SupportHelpProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);

  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [visits, setVisits] = useState<PortalVisitSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [kind, setKind] = useState<TicketKind>("booking_issue");
  const [visitId, setVisitId] = useState("");
  const [summary, setSummary] = useState("");
  const [busy, setBusy] = useState(false);
  const [createKey, setCreateKey] = useState(() => crypto.randomUUID());
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});
  const [closingTicket, setClosingTicket] = useState<SupportTicket | null>(null);
  const keepOpenBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      portalApi.tickets(locale, controller.signal),
      portalApi.appointments({ bucket: "all", limit: 20 }, locale, controller.signal).catch(() => ({ items: [] })),
    ])
      .then(([ticketRes, visitRes]) => {
        setTickets(ticketRes.items);
        setVisits(visitRes.items);
      })
      .catch((caught) => {
        if (controller.signal.aborted) return;
        if (caught instanceof PortalApiError && caught.status === 401) {
          onUnauthorized();
          return;
        }
        setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [locale, copy.unavailable, onUnauthorized]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !summary.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const linked = visits.find((v) => v.id === visitId);
      const res = await portalApi.createTicket(
        {
          kind,
          summary: summary.trim(),
          appointment_id: linked?.id,
          clinic_id: linked?.clinic_id,
          branch_id: linked?.branch_id,
        },
        csrf,
        createKey,
        locale,
      );
      setTickets((prev) => [res.ticket, ...prev.filter((item) => item.id !== res.ticket.id)]);
      setSummary("");
      setVisitId("");
      setCreateKey(crypto.randomUUID());
      setNotice(copy.helpAckNotice);
    } catch (caught) {
      // Preserve user's safe draft on failure!
      setError(caught instanceof PortalApiError ? caught.message : copy.helpDraftPreserved);
    } finally {
      setBusy(false);
    }
  }

  async function handleReply(ticket: SupportTicket) {
    const text = (replyDrafts[ticket.id] ?? "").trim();
    if (!text || busy) return;
    setBusy(true);
    setError("");
    try {
      const res = await portalApi.replyTicket(
        ticket.id,
        text,
        ticket.version,
        csrf,
        crypto.randomUUID(),
        locale,
      );
      setTickets((prev) => prev.map((item) => (item.id === res.ticket.id ? res.ticket : item)));
      setReplyDrafts((prev) => ({ ...prev, [ticket.id]: "" }));
    } catch (caught) {
      setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
    } finally {
      setBusy(false);
    }
  }

  async function confirmCloseTicket() {
    if (!closingTicket || busy) return;
    setBusy(true);
    setError("");
    try {
      const res = await portalApi.closeTicket(
        closingTicket.id,
        closingTicket.version,
        csrf,
        crypto.randomUUID(),
        locale,
      );
      setTickets((prev) => prev.map((item) => (item.id === res.ticket.id ? res.ticket : item)));
      setClosingTicket(null);
    } catch (caught) {
      setClosingTicket(null);
      setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="pp-stack">
      <section className="pp-card" aria-labelledby="pp-p13-h1">
        <div className="pp-header">
          <h1 id="pp-p13-h1">{copy.helpTitle}</h1>
          <p className="pp-lead">{copy.helpLead}</p>
        </div>

        {notice && <Feedback phase="notice" title={notice} />}
        {error && <Feedback phase="error" title={error} />}

        <form className="bk-form cd-form" onSubmit={handleCreate}>
          <Field label={copy.helpCategory}>
            <Select name="ticket_kind" value={kind} onChange={(event) => setKind(event.target.value as TicketKind)}>
              {KINDS.map((item) => (
                <option key={item} value={item}>
                  {copy.ticketKinds[item]}
                </option>
              ))}
            </Select>
          </Field>

          <Field label={copy.helpVisitOptional}>
            <Select name="ticket_visit" value={visitId} onChange={(event) => setVisitId(event.target.value)}>
              <option value="">{copy.helpNoVisit}</option>
              {visits.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.public_reference} — {pickLabel(v.doctor_labels, locale)}
                </option>
              ))}
            </Select>
          </Field>

          <Field label={copy.helpSummary} hint={copy.helpSummaryHint}>
            <textarea
              name="ticket_summary"
              className="pp-textarea"
              required
              maxLength={1000}
              value={summary}
              onChange={(event) => setSummary(event.target.value)}
            />
          </Field>

          <div className="pp-actions">
            <Button type="submit" disabled={busy || !summary.trim()}>
              {busy ? copy.helpSending : copy.helpSubmit}
            </Button>
          </div>
        </form>
      </section>

      <section className="pp-card" aria-labelledby="pp-tickets-h2">
        <h2 id="pp-tickets-h2">{copy.helpTicketsHeading}</h2>

        {loading && <Feedback phase="loading" title={copy.loading} />}
        {!loading && tickets.length === 0 && <Feedback phase="empty" title={copy.helpEmpty} />}

        {!loading && tickets.length > 0 && (
          <ul className="pp-ticket-list" role="list">
            {tickets.map((ticket) => (
              <li key={ticket.id} className="pp-ticket-item">
                <div className="pp-row-head">
                  <span className="bk-ref">
                    <bdi dir="ltr">{ticket.public_reference}</bdi>
                  </span>
                  <span className="bk-badge" data-status={ticket.status === "cancelled" ? "cancelled" : "held"}>
                    {copy.ticketStatuses[ticket.status]}
                  </span>
                </div>

                <p className="pp-lead">
                  <strong>{copy.ticketKinds[ticket.kind]}</strong>
                  {ticket.appointment_reference && (
                    <> · <bdi dir="ltr">{ticket.appointment_reference}</bdi></>
                  )}
                </p>
                <p style={{ margin: 0 }}>{ticket.summary}</p>

                <Feedback
                  phase={ticket.awaiting_human_response ? "pending" : "success"}
                  title={ticket.awaiting_human_response ? copy.helpAckNotice : copy.helpHumanNotice}
                  announce={false}
                />

                <ol className="pp-replies" role="list">
                  {ticket.replies.map((reply) => (
                    <li key={reply.id} className="pp-reply" data-role={reply.author_role}>
                      <div className="pp-reply-meta">
                        <span>{copy.authorRoles[reply.author_role]}</span>
                        <span>{formatCairoDateTime(reply.created_at, locale)}</span>
                      </div>
                      <p style={{ margin: 0 }}>{reply.body}</p>
                    </li>
                  ))}
                </ol>

                {ticket.permitted_actions.includes("reply") && (
                  <div className="pp-stack">
                    <Field label={copy.helpReplyLabel}>
                      <input
                        type="text"
                        value={replyDrafts[ticket.id] ?? ""}
                        onChange={(event) =>
                          setReplyDrafts((prev) => ({ ...prev, [ticket.id]: event.target.value }))
                        }
                      />
                    </Field>
                    <div className="pp-actions">
                      <Button
                        type="button"
                        variant="secondary"
                        disabled={busy || !(replyDrafts[ticket.id] ?? "").trim()}
                        onClick={() => void handleReply(ticket)}
                      >
                        {copy.helpSendReply}
                      </Button>
                      {ticket.permitted_actions.includes("close") && (
                        <Button
                          type="button"
                          variant="quiet"
                          disabled={busy}
                          onClick={() => setClosingTicket(ticket)}
                        >
                          {copy.helpCloseBtn}
                        </Button>
                      )}
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <Dialog
        open={Boolean(closingTicket)}
        title={copy.helpCloseDialogTitle}
        description={copy.helpCloseDialogDesc}
        closeLabel={locale === "ar-EG" ? "إغلاق" : "Close"}
        onClose={() => setClosingTicket(null)}
        initialFocus={() => keepOpenBtnRef.current}
      >
        <div className="pp-actions">
          <Button
            ref={keepOpenBtnRef}
            type="button"
            variant="secondary"
            onClick={() => setClosingTicket(null)}
            disabled={busy}
          >
            {copy.helpKeepOpen}
          </Button>
          <Button type="button" variant="danger" onClick={() => void confirmCloseTicket()} disabled={busy}>
            {copy.helpConfirmClose}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
