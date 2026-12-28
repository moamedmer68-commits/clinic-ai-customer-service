import { MailPlus, UsersRound } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { Dialog } from "../../ui/overlays/Dialog";
import { workplaceApi, WorkplaceError, type Grant, type Invitation, type Login, type Member, type Role, type Workplace } from "./api";
import { useCommand, WorkplaceProblem } from "./controls";
import { InvitationDetails } from "./InvitationReview";
import { labelFor, roleFor, stateFor, workplaceCopy, type Copy } from "./messages";

const branchRoles: Role[] = ["doctor", "receptionist", "accountant"];
const managerRoles: Role[] = ["receptionist"];
type OfferAction = { invitation: Invitation; action: "approve" | "revoke" };
type MemberAction = { member: Member; grant: Grant };
type TeamData = { members: Member[]; invitations: Invitation[] };

export function canManage(scope: Workplace) {
  return scope.role_codes.includes("clinic_owner") || scope.role_codes.includes("clinic_manager");
}

function RoleOptions({ roles, copy }: { roles: Role[]; copy: Copy }) {
  return <>
    <option value="">{copy.rolePlaceholder}</option>
    {roles.map((role) => <option value={role} key={role}>{roleFor(copy, role)}</option>)}
  </>;
}

export function TeamPanel({ session, scope, onUnauthorized, onAccessChanged }: {
  session: Login; scope: Workplace; onUnauthorized: () => void; onAccessChanged: () => void;
}) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  const auth = { locale, csrf: session.csrf_token };
  const owner = scope.role_codes.includes("clinic_owner");
  const assignable: Role[] = owner ? ["clinic_owner", "clinic_manager", ...branchRoles] : managerRoles;
  const [data, setData] = useState<TeamData>();
  const [loadError, setLoadError] = useState<unknown>(null);
  const [notice, setNotice] = useState<"inviteDone" | "decisionDone" | "memberDone">();
  const [generation, setGeneration] = useState(0);
  const [offerAction, setOfferAction] = useState<OfferAction>();
  const [memberAction, setMemberAction] = useState<MemberAction>();
  const [action, setAction] = useState<"suspend" | "revoke" | "replace">("suspend");
  const cancel = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const command = useCommand(onUnauthorized);
  const scopeLabels = { clinic: labelFor(scope.clinic_label, locale), branch: labelFor(scope.branch_label, locale) };

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    setData(undefined);
    Promise.all([
      workplaceApi.members(scope, locale, controller.signal),
      workplaceApi.invitations(scope, locale, controller.signal, owner),
    ]).then(([members, invitations]) => {
      if (!controller.signal.aborted) {
        setData({ members: members.items, invitations: invitations.items.filter((item) =>
          item.branch_id === null || item.branch_id === scope.branch_id,
        ) });
      }
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      if (error instanceof WorkplaceError && error.status === 401) onUnauthorized();
      else setLoadError(error);
    });
    return () => controller.abort();
  }, [scope, locale, generation, onUnauthorized, owner]);

  function refresh() {
    command.reset();
    setData(undefined);
    setOfferAction(undefined);
    setMemberAction(undefined);
    setGeneration((prior) => prior + 1);
  }

  function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const role = fields.get("role") as Role;
    if (!assignable.includes(role)) return;
    setNotice(undefined);
    void command.run(async () => {
      await workplaceApi.create(scope, auth, crypto.randomUUID(), {
        recipient_email: String(fields.get("recipient_email")).trim(), role, resend: fields.has("resend"),
      });
      form.reset();
      setNotice("inviteDone");
      refresh();
    });
  }

  function changeOffer() {
    if (!offerAction) return;
    setNotice(undefined);
    void command.run(async () => {
      await workplaceApi.decide(offerAction.invitation, auth, crypto.randomUUID(), offerAction.action);
      setNotice("decisionDone");
      refresh();
    });
  }

  function changeMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!memberAction) return;
    const role = new FormData(event.currentTarget).get("role") as Role | null;
    if (action === "replace" && (!role || !branchRoles.includes(role))) return;
    setNotice(undefined);
    void command.run(async () => {
      await workplaceApi.update(scope, memberAction.member, auth, crypto.randomUUID(), {
        grant_id: memberAction.grant.id, action,
        ...(role && action === "replace" ? { role, branch_id: scope.branch_id } : {}),
      });
      setNotice("memberDone");
      refresh();
      onAccessChanged();
    });
  }

  const close = () => {
    if (command.busy) return;
    command.reset();
    setOfferAction(undefined);
    setMemberAction(undefined);
  };

  return <div className="cd-grant-team">
    <div className="cd-grant-team-heading">
      <div>
        <h1 ref={heading} tabIndex={-1}>{copy.team}</h1>
        <p className="cd-grant-path"><bdi>{scopeLabels.clinic}</bdi><span aria-hidden="true">/</span><bdi>{scopeLabels.branch}</bdi></p>
      </div>
      <Button variant="secondary" disabled={command.busy} onClick={onAccessChanged}>{copy.refresh}</Button>
    </div>
    {loadError ? <WorkplaceProblem error={loadError} retry={onAccessChanged} signIn={onUnauthorized} />
      : !data ? <Feedback phase="loading" title={copy.loading} /> : <>
        <div className="cd-grant-feedback">
          {notice && <Feedback phase="success" title={copy[notice]} />}
          {!memberAction && !offerAction && <WorkplaceProblem error={command.error} retry={refresh} signIn={onUnauthorized} />}
        </div>
        <div className="cd-grant-team-grid">
          <section className="cd-grant-card cd-grant-form" aria-labelledby="send-invitation">
            <div>
              <h2 className="cd-grant-heading" id="send-invitation"><MailPlus size={23} aria-hidden="true" />{copy.inviteHeading}</h2>
              <p className="cd-prose cd-grant-muted">{copy.inviteHint}</p>
            </div>
            <form className="cd-grant-form" onSubmit={invite} autoComplete="off">
              <fieldset disabled={command.busy}>
                <Field label={copy.email}>
                  <input name="recipient_email" type="email" autoComplete="off" required maxLength={254} dir="ltr" spellCheck={false} />
                </Field>
                <Field label={copy.role}>
                  <Select name="role" required defaultValue=""><RoleOptions roles={assignable} copy={copy} /></Select>
                </Field>
                <label className="cd-grant-check"><input name="resend" type="checkbox" />{copy.resend}</label>
                <p className="cd-meta cd-grant-muted">{copy.resendHint}</p>
              </fieldset>
              <Button type="submit" busy={command.busy} busyLabel={copy.working}>{copy.invite}</Button>
            </form>
          </section>
          <section className="cd-grant-card cd-grant-form" aria-labelledby="team-members">
            <h2 className="cd-grant-heading" id="team-members"><UsersRound size={23} aria-hidden="true" />{copy.members}</h2>
            {data.members.length ? <ul className="cd-grant-list">
              {data.members.map((member) => <li key={member.id}>
                <div className="cd-grant-offer-head">
                  <h3><bdi>{member.display_name}</bdi></h3>
                  {member.status === "suspended" && <span className="cd-grant-status">{copy.state.suspended}</span>}
                </div>
                <ul className="cd-grant-sublist">{member.grants.map((grant) => <li key={grant.id}>
                  <p>{roleFor(copy, grant.role)}{grant.status && <span className="cd-grant-status">{stateFor(copy, grant.status)}</span>}</p>
                  {member.status !== "suspended" && (owner || grant.role === "receptionist") && <Button variant="quiet" disabled={command.busy}
                    aria-label={copy.manage + " · " + member.display_name + " · " + roleFor(copy, grant.role)}
                    onClick={() => {
                      command.reset();
                      setAction(owner ? "suspend" : "revoke");
                      setMemberAction({ member, grant });
                    }}>{copy.manage}</Button>}
                </li>)}</ul>
              </li>)}
            </ul> : <Feedback phase="empty" title={copy.noMembers} />}
          </section>
        </div>
        <section className="cd-grant-card cd-grant-form" aria-labelledby="team-invitations">
          <h2 id="team-invitations">{copy.offers}</h2>
          {data.invitations.length ? <ul className="cd-grant-list">
            {data.invitations.map((invitation) => {
              const waiting = ["awaiting_approval", "pending_approval"].includes(invitation.status);
              const live = waiting || ["pending", "approved", "active"].includes(invitation.status);
              return <li key={invitation.id} className="cd-grant-offer">
                <div className="cd-grant-offer-head">
                  <h3><bdi>{invitation.recipient_masked || roleFor(copy, invitation.role)}</bdi></h3>
                  <span className="cd-grant-status">{stateFor(copy, invitation.status)}</span>
                </div>
                <InvitationDetails invitation={invitation} scopeLabels={scopeLabels} />
                <div className="cd-grant-actions">
                  {live && (invitation.can_revoke ?? true) && <Button variant="secondary" disabled={command.busy}
                    onClick={() => { command.reset(); setOfferAction({ invitation, action: "revoke" }); }}>
                    {copy.revokeOffer}
                  </Button>}
                  {waiting && (invitation.can_approve ?? owner) && <Button disabled={command.busy}
                    onClick={() => { command.reset(); setOfferAction({ invitation, action: "approve" }); }}>
                    {copy.approve}
                  </Button>}
                </div>
              </li>;
            })}
          </ul> : <Feedback phase="empty" title={copy.noOffers} />}
        </section>
      </>}
    <Dialog open={Boolean(offerAction)} title={offerAction?.action === "approve" ? copy.approve : copy.revokeOffer}
      description={offerAction?.action === "approve" ? copy.approvalHint : copy.revokeOfferHint} closeLabel={copy.close}
      onClose={close} initialFocus={() => cancel.current} returnFocus={() => heading.current}>
      {offerAction && <InvitationDetails invitation={offerAction.invitation} scopeLabels={scopeLabels} />}
      {offerAction && <WorkplaceProblem error={command.error} retry={refresh} signIn={onUnauthorized} />}
      <div className="cd-grant-actions">
        <Button ref={cancel} variant="secondary" onClick={close} disabled={command.busy}>{copy.cancel}</Button>
        <Button variant={offerAction?.action === "revoke" ? "danger" : "primary"} onClick={changeOffer} busy={command.busy}>
          {copy.confirm}
        </Button>
      </div>
    </Dialog>
    <Dialog open={Boolean(memberAction)} title={copy.edit} description={copy.changeHint} closeLabel={copy.close}
      onClose={close} returnFocus={() => heading.current}>
      {memberAction && <form className="cd-grant-form" onSubmit={changeMember}>
        <p><strong><bdi>{memberAction.member.display_name}</bdi></strong> · {roleFor(copy, memberAction.grant.role)}</p>
        <p className="cd-grant-path"><bdi>{scopeLabels.clinic}</bdi><span aria-hidden="true">/</span><bdi>{scopeLabels.branch}</bdi></p>
        <fieldset disabled={command.busy}>
          <Field label={copy.actions}>
            <Select value={action} onChange={(event) => setAction(event.target.value as typeof action)}>
              {owner && <option value="suspend">{copy.suspend}</option>}
              <option value="revoke">{copy.revoke}</option>
              {owner && branchRoles.includes(memberAction.grant.role) && <option value="replace">{copy.replace}</option>}
            </Select>
          </Field>
          {action === "replace" && <Field label={copy.role}>
            <Select name="role" required defaultValue=""><RoleOptions roles={branchRoles} copy={copy} /></Select>
          </Field>}
        </fieldset>
        <WorkplaceProblem error={command.error} retry={refresh} signIn={onUnauthorized} />
        <div className="cd-grant-actions">
          <Button variant="secondary" onClick={close} disabled={command.busy}>{copy.cancel}</Button>
          <Button type="submit" variant={action === "replace" ? "primary" : "danger"} busy={command.busy}>{copy.confirm}</Button>
        </div>
      </form>}
    </Dialog>
  </div>;
}
