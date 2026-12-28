import { useRef, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { formatDate, formatTime } from "../../ui/locale/format";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import { workplaceApi, type Invitation, type Login } from "./api";
import { useCommand, WorkplaceProblem } from "./controls";
import { labelFor, roleFor, stateFor, workplaceCopy } from "./messages";

export function InvitationDetails({ invitation, scopeLabels }: {
  invitation: Invitation; scopeLabels?: { clinic: string; branch: string };
}) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  const clinic = invitation.clinic_label ? labelFor(invitation.clinic_label, locale) : invitation.clinic_name ?? scopeLabels?.clinic;
  const branch = invitation.branch_label ? labelFor(invitation.branch_label, locale) : invitation.branch_name ?? scopeLabels?.branch;
  const time = Date.parse(invitation.expires_at);
  return <dl className="cd-grant-details">
    <div><dt>{copy.clinic}</dt><dd><bdi>{clinic ?? copy.invalidDestination}</bdi></dd></div>
    <div><dt>{copy.branch}</dt><dd><bdi>{branch ?? (invitation.branch_id === null ? copy.allBranches : copy.invalidDestination)}</bdi></dd></div>
    <div><dt>{copy.role}</dt><dd>{roleFor(copy, invitation.role)}</dd></div>
    <div><dt>{copy.expires}</dt><dd>{Number.isFinite(time) ? <time dateTime={invitation.expires_at}>
      <bdi>{formatDate(locale, invitation.expires_at)} · {formatTime(locale, invitation.expires_at)}</bdi>
    </time> : "—"}</dd></div>
  </dl>;
}

export function InvitationReview({ session, onUnauthorized, onAccepted }: {
  session: Login; onUnauthorized: () => void; onAccepted: () => void;
}) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  const auth = { locale, csrf: session.csrf_token };
  const [preview, setPreview] = useState<{ invitation: Invitation; proof: string }>();
  const [decision, setDecision] = useState<"accept" | "decline">();
  const [completed, setCompleted] = useState<"accept" | "decline">();
  const cancel = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const command = useCommand(onUnauthorized);
  const hasDestination = preview && (preview.invitation.clinic_label || preview.invitation.clinic_name)
    && (preview.invitation.branch_label || preview.invitation.branch_name || preview.invitation.branch_id === null);
  const actionable = preview && ["pending", "approved", "active"].includes(preview.invitation.status);

  function inspect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const proof = String(new FormData(form).get("proof")).trim();
    setPreview(undefined);
    setCompleted(undefined);
    void command.run(async () => {
      const invitation = await workplaceApi.invitationProof("preview", auth, proof);
      form.reset();
      setPreview({ invitation, proof });
    });
  }

  function decide() {
    if (!preview || !decision) return;
    // Drop the proof before the HTTP call. An unknown outcome requires a fresh
    // read and a deliberate new decision, even if the locale changes.
    const { proof } = preview;
    setPreview(undefined);
    setDecision(undefined);
    heading.current?.focus();
    void command.run(async () => {
      await workplaceApi.invitationProof(decision, auth, proof, crypto.randomUUID());
      setCompleted(decision);
      if (decision === "accept") onAccepted();
    });
  }

  return <section className="cd-grant-card cd-grant-form" aria-labelledby="review-invitation">
    <div>
      <h2 id="review-invitation" ref={heading} tabIndex={-1}>{copy.requestInvitation}</h2>
      <p className="cd-grant-muted cd-prose">{copy.invitationHint}</p>
    </div>
    <form className="cd-grant-form" onSubmit={inspect}>
      <Field label={copy.invitationCode}>
        <input name="proof" type="password" required autoComplete="off" spellCheck={false}
          minLength={32} maxLength={256} pattern="[A-Za-z0-9_\\-]+" dir="ltr"
          disabled={command.busy} />
      </Field>
      <Button variant="secondary" type="submit" busy={command.busy} busyLabel={copy.working}>{copy.checkOffer}</Button>
    </form>
    <WorkplaceProblem error={command.error} signIn={onUnauthorized} />
    {completed && <Feedback phase="success" title={completed === "accept" ? copy.acceptDone : copy.declineDone} />}
    {preview && <div className="cd-grant-form">
      <InvitationDetails invitation={preview.invitation} />
      <p>{stateFor(copy, preview.invitation.status)}</p>
      {hasDestination && actionable && <div className="cd-grant-actions">
        <Button variant="secondary" onClick={() => setDecision("decline")}>{copy.decline}</Button>
        <Button onClick={() => setDecision("accept")}>{copy.accept}</Button>
      </div>}
      {!hasDestination && <Feedback phase="denied" title={copy.invalidDestination} />}
    </div>}
    <Dialog open={Boolean(decision)} title={decision === "accept" ? copy.accept : copy.decline}
      description={copy.acceptHint} onClose={() => setDecision(undefined)} closeLabel={copy.close}
      initialFocus={() => cancel.current} returnFocus={() => heading.current}>
      {decision && preview && <InvitationDetails invitation={preview.invitation} />}
      <div className="cd-grant-actions">
        <Button ref={cancel} variant="secondary" onClick={() => setDecision(undefined)}>{copy.cancel}</Button>
        <Button variant={decision === "decline" ? "danger" : "primary"} onClick={decide}>
          {decision === "accept" ? copy.accept : copy.decline}
        </Button>
      </div>
    </Dialog>
  </section>;
}
