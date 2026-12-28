"""Restore privacy gate: tombstones, withdrawals, consents, holds, context and intents."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import re
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, select, text, update
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.database import check_connection, check_url, set_scope
from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.manifest import checked_digest, digest_document, token
from deployment.rehearsal.people import stable_id
from deployment.rehearsal.restore import RestoreScope
from deployment.rehearsal.schema import (
    batch,
    consent,
    context_quarantine,
    conversation,
    erasure_tombstone,
    legal_hold,
    patient,
    pending_action,
    restore_privacy_gate,
    restored_derivative,
    support_ticket,
    verify_scope,
    visit,
    withdrawn_authority,
)


EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"(?:\+?\d[\d\s\-]{6,}\d)")
CONVERSATION_IDLE_EXPIRY = timedelta(hours=24)


class PrivacyBlocked(ValueError):
    def __init__(self, reason: str = "privacy_fenced") -> None:
        super().__init__(reason)


@dataclass(frozen=True)
class ConsentInput:
    patient_id: UUID
    actor_id: UUID
    purpose: str
    policy_version: str
    decision: str
    effective_at: datetime
    proof_digest: str
    clinic_id: UUID | None = None
    branch_id: UUID | None = None


@dataclass(frozen=True)
class LegalHoldInput:
    clinic_id: UUID
    branch_id: UUID
    resource_type: str
    resource_id: UUID
    resource_ref: str
    authority_ref: str
    authorized_by: UUID
    review_at: datetime
    released_at: datetime | None = None


@dataclass(frozen=True)
class ConversationInput:
    source_ref: str
    user_id: UUID
    locale: str
    title: str
    status: str
    last_active_at: datetime
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    patient_id: UUID | None = None
    closed_at: datetime | None = None
    draft: dict | None = None
    draft_expires_at: datetime | None = None


@dataclass(frozen=True)
class SupportTicketInput:
    source_ref: str
    kind: str
    summary: str
    status: str
    due_at: datetime
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    conversation_ref: str | None = None
    opened_by: UUID | None = None
    assigned_to: UUID | None = None
    closed_at: datetime | None = None


@dataclass(frozen=True)
class PendingActionInput:
    source_ref: str
    clinic_id: UUID
    branch_id: UUID
    session_id: UUID
    actor_id: UUID
    patient_id: UUID
    operation: str
    expected_version: int
    expires_at: datetime
    status: str
    policy_version: int
    conversation_version: int
    conversation_id: UUID | None = None
    appointment_id: UUID | None = None
    slot_id: UUID | None = None
    payload_digest: str | None = None
    outcome_ref: str | None = None
    pricing_id: UUID | None = None
    price_version: int | None = None
    quote: dict | None = None


@dataclass(frozen=True)
class DerivativeInput:
    clinic_id: UUID
    branch_id: UUID
    kind: str
    source_ref: str
    content_digest: str
    patient_id: UUID | None = None


@dataclass(frozen=True)
class CredentialArtifact:
    kind: str  # 'session' | 'password_reset' | 'credential'
    source_ref: str
    clinic_id: UUID | None = None
    branch_id: UUID | None = None


@dataclass(frozen=True)
class OutboundEventInput:
    source_ref: str
    clinic_id: UUID | None = None
    branch_id: UUID | None = None


@dataclass(frozen=True)
class RecoveryEvent:
    revision: int
    kind: str  # 'patient_erasure' | 'staff_withdrawal' | 'restrict_legal_hold' | 'suppress_pending_intent'
    ref: str
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    patient_id: UUID | None = None
    actor_id: UUID | None = None
    resource_type: str | None = None
    resource_id: UUID | None = None
    authority_ref: str | None = None
    authorized_by: UUID | None = None
    review_at: datetime | None = None
    derivatives: tuple[str, ...] = ()


@dataclass(frozen=True)
class RestorePrivacyBundle:
    consents: tuple[ConsentInput, ...] = ()
    legal_holds: tuple[LegalHoldInput, ...] = ()
    conversations: tuple[ConversationInput, ...] = ()
    support_tickets: tuple[SupportTicketInput, ...] = ()
    pending_actions: tuple[PendingActionInput, ...] = ()
    derivatives: tuple[DerivativeInput, ...] = ()
    credentials: tuple[CredentialArtifact, ...] = ()
    outbound_events: tuple[OutboundEventInput, ...] = ()
    confirmed_outcomes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PrivacyRestoreReport:
    request_id: str
    batch_id: str
    snapshot_revision: int
    applied_journal_revision: int
    tombstones_applied: int
    staff_withdrawals_applied: int
    active_legal_holds: int
    quarantined_artifacts: int
    detached_tickets: int
    unresolved_handoffs: int
    reconciled_intents: int
    replayable_intents: int
    outbound_deliveries: int
    digest: str


def redact_synopsis(raw: str, *, max_length: int) -> str:
    cleaned = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", raw.strip())
    cleaned = PHONE_PATTERN.sub("[REDACTED_PHONE]", cleaned)
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        cleaned = "[REDACTED]"
    return cleaned[:max_length]


def dispatch_outbound(*_args, **_kwargs) -> None:
    """External delivery is permanently disconnected during offline synthetic rehearsal."""
    raise PrivacyBlocked("outbound_disabled")


def effective_consent(connection: Connection, batch_id: UUID, patient_id: UUID, purpose: str) -> str | None:
    """Evaluate latest applicable consent decision by effective_at, hiding tombstoned subjects."""
    if connection.scalar(
        text("SELECT is_tombstoned_patient(:batch, :patient)"),
        {"batch": batch_id, "patient": patient_id},
    ):
        return None
    row = connection.execute(
        select(consent.c.decision)
        .where(
            consent.c.batch_id == batch_id,
            consent.c.patient_id == patient_id,
            consent.c.purpose == purpose,
        )
        .order_by(consent.c.effective_at.desc())
        .limit(1)
    ).first()
    return row[0] if row is not None else None


def can_purge_resource(connection: Connection, batch_id: UUID, resource_type: str, resource_id: UUID) -> bool:
    """Suspend purge only while an active (unreleased) scoped legal hold covers the resource."""
    return not bool(
        connection.scalar(
            text("SELECT is_held(:batch, :rtype, :rid)"),
            {"batch": batch_id, "rtype": resource_type, "rid": resource_id},
        )
    )


def release_legal_hold(
    importer: Engine,
    audit: Engine,
    schema: str,
    batch_id: UUID,
    scope: RestoreScope,
    *,
    resource_type: str,
    resource_id: UUID,
    released_at: datetime | None = None,
) -> None:
    """Release an active legal hold with scoped authority and independent audit logging."""
    request_id = uuid4()
    timestamp = (released_at or datetime.now(UTC)).astimezone(UTC)
    try:
        check_url(importer, schema, "import")
        check_url(audit, schema, "audit")
        with importer.begin() as connection:
            check_connection(connection, schema, "import")
            set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
            verify_scope(connection, "import")
            record_decision(
                audit,
                actor=scope.actor,
                request_id=request_id,
                action="restore",
                result="allow",
                reason="verified",
                clinic=scope.clinic,
                branch=scope.branch,
                revision=scope.revision,
                batch_id=batch_id,
            )
            updated = connection.execute(
                update(legal_hold)
                .where(
                    legal_hold.c.batch_id == batch_id,
                    legal_hold.c.clinic_id == scope.clinic,
                    legal_hold.c.branch_id == scope.branch,
                    legal_hold.c.resource_type == resource_type,
                    legal_hold.c.resource_id == resource_id,
                    legal_hold.c.released_at.is_(None),
                )
                .values(released_at=timestamp)
            )
            if updated.rowcount != 1:
                raise PrivacyBlocked("hold_unavailable")
    except (PermissionError, PrivacyBlocked, RuntimeError, SQLAlchemyError, ValueError) as error:
        if isinstance(error, RuntimeError) and str(error) == "audit_unavailable":
            raise
        try:
            record_decision(
                audit, actor=scope.actor, request_id=request_id, action="restore", result="deny", reason="not_ready",
            )
        except RuntimeError:
            pass
        raise PrivacyBlocked("hold_unavailable") from error


def _validate_target_exists(connection: Connection, batch_id: UUID, clinic_id: UUID, branch_id: UUID, rtype: str, rid: UUID) -> bool:
    table_map = {
        "patient": patient,
        "visit": visit,
        "conversation": conversation,
        "support_ticket": support_ticket,
        "derivative": restored_derivative,
        "artifact": restored_derivative,
    }
    table = table_map.get(rtype)
    if table is None:
        return False
    return (
        connection.execute(
            select(table.c.id).where(
                table.c.batch_id == batch_id,
                table.c.clinic_id == clinic_id,
                table.c.branch_id == branch_id,
                table.c.id == rid,
            )
        ).first()
        is not None
    )


def apply_restore_privacy(
    migration: Engine,
    importer: Engine,
    audit: Engine,
    schema: str,
    batch_id: UUID,
    scopes: tuple[RestoreScope, ...],
    *,
    snapshot_revision: int,
    reference_time: datetime,
    bundle: RestorePrivacyBundle,
    events: tuple[RecoveryEvent, ...],
) -> PrivacyRestoreReport:
    """Apply tombstones, withdrawals, holds, quarantine, and intent reconciliation before reads."""
    request_id = uuid4()
    if not scopes or len({scope.actor for scope in scopes}) != 1 or snapshot_revision < 1:
        raise PrivacyBlocked()
    if reference_time.tzinfo is None:
        raise PrivacyBlocked()
    ref_utc = reference_time.astimezone(UTC)
    scope_map = {(scope.clinic, scope.branch): scope for scope in scopes}
    anchor = scopes[0]

    try:
        check_url(migration, schema, "migrate")
        check_url(importer, schema, "import")
        check_url(audit, schema, "audit")

        ordered_events = sorted(events, key=lambda event: (event.revision, event.kind, event.ref))
        if any(event.revision <= snapshot_revision for event in ordered_events):
            raise PrivacyBlocked("stale_journal_revision")
        applied_revision = max((event.revision for event in ordered_events), default=snapshot_revision)

        # Collect suppressed intent refs from recovery events
        suppressed_intent_refs = {
            event.ref for event in ordered_events if event.kind == "suppress_pending_intent"
        }

        # Step 1: Apply staff withdrawals atomically via migration role BEFORE any restored read or write.
        withdrawals_applied = 0
        withdrawal_events = [event for event in ordered_events if event.kind == "staff_withdrawal"]
        with migration.begin() as owner:
            check_connection(owner, schema, "migrate")
            if owner.execute(select(batch.c.id).where(batch.c.id == batch_id)).first() is None:
                raise PrivacyBlocked("batch_missing")
            for event in withdrawal_events:
                if event.actor_id is None or not token(event.ref):
                    raise PrivacyBlocked("invalid_withdrawal")
                if event.actor_id == anchor.actor:
                    raise PrivacyBlocked("recovery_actor_withdrawn")
                if (event.clinic_id is None) != (event.branch_id is None):
                    raise PrivacyBlocked("invalid_withdrawal_scope")
                owner.execute(
                    withdrawn_authority.insert().values(
                        id=stable_id("withdrawn_authority", batch_id, event.actor_id, event.ref),
                        batch_id=batch_id,
                        clinic_id=event.clinic_id,
                        branch_id=event.branch_id,
                        actor_id=event.actor_id,
                        grant_ref=event.ref,
                        journal_revision=event.revision,
                        withdrawn_at=ref_utc,
                    )
                )
                if event.clinic_id is None:
                    owner.execute(
                        text("UPDATE scope_grant SET active = false WHERE actor_id = :actor"),
                        {"actor": event.actor_id},
                    )
                else:
                    owner.execute(
                        text("""
                            UPDATE scope_grant SET active = false
                            WHERE actor_id = :actor AND clinic_id = :clinic AND branch_id = :branch
                        """),
                        {"actor": event.actor_id, "clinic": event.clinic_id, "branch": event.branch_id},
                    )
                withdrawals_applied += 1

        quarantined_count = 0
        detached_tickets = 0
        unresolved_handoffs = 0
        reconciled_intents = 0
        tombstones_applied = 0
        active_holds = 0

        # Step 2: Stage context, apply tombstones/holds/consents, reconcile intents, clear gate.
        with importer.begin() as connection:
            check_connection(connection, schema, "import")
            for (clinic_id, branch_id), scope in scope_map.items():
                set_scope(connection, scope.actor, clinic_id, branch_id, scope.revision)
                verify_scope(connection, "import")

            # 2a. Derivatives (stage before tombstones & legal holds)
            derivative_ids: dict[tuple[UUID, UUID, str], UUID] = {}
            for item in bundle.derivatives:
                scope = scope_map.get((item.clinic_id, item.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                deriv_id = stable_id("restored_derivative", batch_id, item.clinic_id, item.branch_id, item.source_ref)
                connection.execute(
                    restored_derivative.insert().values(
                        id=deriv_id,
                        batch_id=batch_id,
                        clinic_id=item.clinic_id,
                        branch_id=item.branch_id,
                        kind=item.kind,
                        source_ref=token(item.source_ref),
                        patient_id=item.patient_id,
                        content_digest=checked_digest(item.content_digest),
                        suppressed=False,
                    )
                )
                derivative_ids[item.clinic_id, item.branch_id, item.source_ref] = deriv_id

            # 2b. Conversations (quarantine unscoped; expire old / clear drafts on restore)
            conversation_state: dict[tuple[UUID, UUID, str], tuple[UUID, str]] = {}
            for item in bundle.conversations:
                if item.clinic_id is None or item.branch_id is None:
                    set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
                    connection.execute(
                        context_quarantine.insert().values(
                            id=stable_id("context_quarantine", batch_id, "unscoped_thread", item.source_ref),
                            batch_id=batch_id,
                            clinic_id=None,
                            branch_id=None,
                            artifact_kind="unscoped_thread",
                            source_ref=token(item.source_ref),
                            disposition="quarantined",
                            reason_code="missing_scope",
                            reconciled=False,
                        )
                    )
                    quarantined_count += 1
                    continue
                scope = scope_map.get((item.clinic_id, item.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                last_active = item.last_active_at.astimezone(UTC)
                expired = item.status == "expired" or (ref_utc - last_active) >= CONVERSATION_IDLE_EXPIRY
                final_status = "expired" if expired else item.status
                final_closed = item.closed_at.astimezone(UTC) if item.closed_at else (ref_utc if final_status in {"closed", "expired"} else None)
                conv_id = stable_id("conversation_projection", batch_id, item.clinic_id, item.branch_id, item.source_ref)
                connection.execute(
                    conversation.insert().values(
                        id=conv_id,
                        batch_id=batch_id,
                        clinic_id=item.clinic_id,
                        branch_id=item.branch_id,
                        user_id=item.user_id,
                        patient_id=item.patient_id,
                        source_ref=token(item.source_ref),
                        locale=item.locale,
                        title=redact_synopsis(item.title, max_length=120),
                        status=final_status,
                        last_active_at=last_active,
                        closed_at=final_closed,
                        draft=None,
                        draft_expires_at=None,
                        tombstoned=False,
                    )
                )
                conversation_state[item.clinic_id, item.branch_id, item.source_ref] = (conv_id, final_status)

            # 2c. Support tickets (require clinic context; redact summary; detach expired conversation)
            for item in bundle.support_tickets:
                if item.clinic_id is None or item.branch_id is None:
                    set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
                    connection.execute(
                        context_quarantine.insert().values(
                            id=stable_id("context_quarantine", batch_id, "unscoped_ticket", item.source_ref),
                            batch_id=batch_id,
                            clinic_id=None,
                            branch_id=None,
                            artifact_kind="unscoped_ticket",
                            source_ref=token(item.source_ref),
                            disposition="quarantined",
                            reason_code="missing_scope",
                            reconciled=False,
                        )
                    )
                    quarantined_count += 1
                    continue
                scope = scope_map.get((item.clinic_id, item.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                linked_conv_id = None
                if item.conversation_ref is not None:
                    found = conversation_state.get((item.clinic_id, item.branch_id, item.conversation_ref))
                    if found is not None and found[1] not in {"expired", "closed"}:
                        linked_conv_id = found[0]
                    else:
                        detached_tickets += 1
                ticket_id = stable_id("support_ticket_projection", batch_id, item.clinic_id, item.branch_id, item.source_ref)
                connection.execute(
                    support_ticket.insert().values(
                        id=ticket_id,
                        batch_id=batch_id,
                        clinic_id=item.clinic_id,
                        branch_id=item.branch_id,
                        conversation_id=linked_conv_id,
                        opened_by=item.opened_by,
                        assigned_to=item.assigned_to,
                        kind=item.kind,
                        summary=redact_synopsis(item.summary, max_length=240),
                        status=item.status,
                        due_at=item.due_at.astimezone(UTC),
                        closed_at=item.closed_at.astimezone(UTC) if item.closed_at else None,
                    )
                )
                if item.kind == "handoff" and item.status in {"pending", "acknowledged"}:
                    unresolved_handoffs += 1

            # 2d. Consents (append-only, platform scope only for platform purpose)
            for item in bundle.consents:
                if (item.purpose == "platform") != (item.clinic_id is None and item.branch_id is None):
                    raise PrivacyBlocked("invalid_consent_scope")
                if item.clinic_id is None:
                    set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
                else:
                    scope = scope_map.get((item.clinic_id, item.branch_id))
                    if scope is None:
                        raise PrivacyBlocked("unknown_scope")
                    set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                connection.execute(
                    consent.insert().values(
                        id=stable_id("consent_projection", batch_id, item.patient_id, item.purpose, item.effective_at.astimezone(UTC).isoformat()),
                        batch_id=batch_id,
                        clinic_id=item.clinic_id,
                        branch_id=item.branch_id,
                        patient_id=item.patient_id,
                        actor_id=item.actor_id,
                        purpose=item.purpose,
                        policy_version=token(item.policy_version),
                        decision=item.decision,
                        effective_at=item.effective_at.astimezone(UTC),
                        proof_digest=checked_digest(item.proof_digest),
                    )
                )

            # 2e. Apply patient erasure tombstones BEFORE any restored read
            for event in ordered_events:
                if event.kind != "patient_erasure":
                    continue
                if event.clinic_id is None or event.branch_id is None:
                    raise PrivacyBlocked("invalid_tombstone_scope")
                scope = scope_map.get((event.clinic_id, event.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                deriv_list = [token(ref) for ref in event.derivatives]
                connection.execute(
                    erasure_tombstone.insert().values(
                        id=stable_id("erasure_tombstone", batch_id, event.clinic_id, event.branch_id, event.ref),
                        batch_id=batch_id,
                        clinic_id=event.clinic_id,
                        branch_id=event.branch_id,
                        subject_ref=token(event.ref),
                        patient_id=event.patient_id,
                        derivative_refs=deriv_list,
                        journal_revision=event.revision,
                        applied_at=ref_utc,
                    )
                )
                # Suppress matching derivatives and conversations & detach any tickets pointing to them
                if deriv_list:
                    connection.execute(
                        update(restored_derivative)
                        .where(
                            restored_derivative.c.batch_id == batch_id,
                            restored_derivative.c.clinic_id == event.clinic_id,
                            restored_derivative.c.branch_id == event.branch_id,
                            restored_derivative.c.source_ref.in_(deriv_list),
                        )
                        .values(suppressed=True)
                    )
                if event.patient_id is not None:
                    connection.execute(
                        update(restored_derivative)
                        .where(
                            restored_derivative.c.batch_id == batch_id,
                            restored_derivative.c.clinic_id == event.clinic_id,
                            restored_derivative.c.branch_id == event.branch_id,
                            restored_derivative.c.patient_id == event.patient_id,
                        )
                        .values(suppressed=True)
                    )
                tombstoned_convs = []
                if deriv_list:
                    tombstoned_convs.extend(
                        connection.scalars(
                            select(conversation.c.id).where(
                                conversation.c.batch_id == batch_id,
                                conversation.c.clinic_id == event.clinic_id,
                                conversation.c.branch_id == event.branch_id,
                                conversation.c.source_ref.in_(deriv_list),
                            )
                        )
                    )
                if event.patient_id is not None:
                    tombstoned_convs.extend(
                        connection.scalars(
                            select(conversation.c.id).where(
                                conversation.c.batch_id == batch_id,
                                conversation.c.clinic_id == event.clinic_id,
                                conversation.c.branch_id == event.branch_id,
                                conversation.c.patient_id == event.patient_id,
                            )
                        )
                    )
                if tombstoned_convs:
                    connection.execute(
                        update(support_ticket)
                        .where(
                            support_ticket.c.batch_id == batch_id,
                            support_ticket.c.clinic_id == event.clinic_id,
                            support_ticket.c.branch_id == event.branch_id,
                            support_ticket.c.conversation_id.in_(tombstoned_convs),
                        )
                        .values(conversation_id=None)
                    )
                    connection.execute(
                        update(conversation)
                        .where(
                            conversation.c.batch_id == batch_id,
                            conversation.c.clinic_id == event.clinic_id,
                            conversation.c.branch_id == event.branch_id,
                            conversation.c.id.in_(tombstoned_convs),
                        )
                        .values(tombstoned=True, status="expired", closed_at=ref_utc, draft=None, draft_expires_at=None)
                    )
                connection.execute(
                    context_quarantine.insert().values(
                        id=stable_id("context_quarantine", batch_id, "tombstoned_subject", event.ref),
                        batch_id=batch_id,
                        clinic_id=event.clinic_id,
                        branch_id=event.branch_id,
                        artifact_kind="tombstoned_subject",
                        source_ref=event.ref,
                        disposition="tombstoned",
                        reason_code="erasure_reapplied",
                        reconciled=True,
                    )
                )
                tombstones_applied += 1

            # 2f. Apply explicit & recovery-journal legal holds (validate live scoped target)
            all_holds: list[LegalHoldInput] = list(bundle.legal_holds)
            for event in ordered_events:
                if event.kind != "restrict_legal_hold":
                    continue
                if event.clinic_id is None or event.branch_id is None:
                    raise PrivacyBlocked("invalid_hold_scope")
                rid = event.resource_id or derivative_ids.get((event.clinic_id, event.branch_id, event.ref))
                if rid is None:
                    raise PrivacyBlocked("hold_target_missing")
                all_holds.append(
                    LegalHoldInput(
                        clinic_id=event.clinic_id,
                        branch_id=event.branch_id,
                        resource_type=event.resource_type or "artifact",
                        resource_id=rid,
                        resource_ref=event.ref,
                        authority_ref=event.authority_ref or f"journal-rev-{event.revision}",
                        authorized_by=event.authorized_by or anchor.actor,
                        review_at=event.review_at or (ref_utc + timedelta(days=30)),
                        released_at=None,
                    )
                )
            for hold in all_holds:
                scope = scope_map.get((hold.clinic_id, hold.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                if not _validate_target_exists(connection, batch_id, hold.clinic_id, hold.branch_id, hold.resource_type, hold.resource_id):
                    raise PrivacyBlocked("hold_target_missing")
                connection.execute(
                    legal_hold.insert().values(
                        id=stable_id("legal_hold_projection", batch_id, hold.clinic_id, hold.branch_id, hold.resource_type, hold.resource_id),
                        batch_id=batch_id,
                        clinic_id=hold.clinic_id,
                        branch_id=hold.branch_id,
                        resource_type=hold.resource_type,
                        resource_id=hold.resource_id,
                        resource_ref=token(hold.resource_ref),
                        authority_ref=token(hold.authority_ref),
                        authorized_by=hold.authorized_by,
                        review_at=hold.review_at.astimezone(UTC),
                        released_at=hold.released_at.astimezone(UTC) if hold.released_at else None,
                    )
                )
                if hold.released_at is None:
                    active_holds += 1

            # 2g. Invalidate all sessions, password resets, and legacy credential artifacts
            for cred in bundle.credentials:
                if cred.kind not in {"session", "password_reset", "credential"}:
                    raise PrivacyBlocked("invalid_credential_kind")
                if cred.clinic_id is not None and cred.branch_id is not None:
                    scope = scope_map.get((cred.clinic_id, cred.branch_id))
                    if scope is None:
                        raise PrivacyBlocked("unknown_scope")
                    set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                else:
                    set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
                connection.execute(
                    context_quarantine.insert().values(
                        id=stable_id("context_quarantine", batch_id, cred.kind, cred.source_ref),
                        batch_id=batch_id,
                        clinic_id=cred.clinic_id,
                        branch_id=cred.branch_id,
                        artifact_kind=cred.kind,
                        source_ref=token(cred.source_ref),
                        disposition="invalidated",
                        reason_code="restore_invalidates_auth",
                        reconciled=True,
                    )
                )
                quarantined_count += 1

            # 2h. Reconcile pending actions (zero replayable intents survive)
            for item in bundle.pending_actions:
                scope = scope_map.get((item.clinic_id, item.branch_id))
                if scope is None:
                    raise PrivacyBlocked("unknown_scope")
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                exp_utc = item.expires_at.astimezone(UTC)
                final_outcome = item.outcome_ref
                if item.source_ref in suppressed_intent_refs:
                    final_status = "cancelled"
                    final_outcome = None
                    connection.execute(
                        context_quarantine.insert().values(
                            id=stable_id("context_quarantine", batch_id, "uncertain_intent", item.source_ref),
                            batch_id=batch_id,
                            clinic_id=item.clinic_id,
                            branch_id=item.branch_id,
                            artifact_kind="uncertain_intent",
                            source_ref=item.source_ref,
                            disposition="suppressed",
                            reason_code="journal_suppressed_intent",
                            reconciled=True,
                        )
                    )
                    quarantined_count += 1
                elif item.status == "pending":
                    final_status = "expired" if exp_utc <= ref_utc else "cancelled"
                    final_outcome = None
                elif item.status == "processing":
                    confirmed = bundle.confirmed_outcomes.get(item.source_ref)
                    if confirmed:
                        final_status = "executed"
                        final_outcome = token(confirmed)
                    else:
                        final_status = "failed"
                        final_outcome = None
                        connection.execute(
                            context_quarantine.insert().values(
                                id=stable_id("context_quarantine", batch_id, "uncertain_intent", item.source_ref),
                                batch_id=batch_id,
                                clinic_id=item.clinic_id,
                                branch_id=item.branch_id,
                                artifact_kind="uncertain_intent",
                                source_ref=item.source_ref,
                                disposition="suppressed",
                                reason_code="unconfirmed_in_flight_intent",
                                reconciled=True,
                            )
                        )
                        quarantined_count += 1
                elif item.status in {"executed", "failed", "expired", "cancelled"}:
                    final_status = item.status
                else:
                    raise PrivacyBlocked("invalid_pending_status")

                connection.execute(
                    pending_action.insert().values(
                        id=stable_id("pending_action_projection", batch_id, item.clinic_id, item.branch_id, item.source_ref),
                        batch_id=batch_id,
                        clinic_id=item.clinic_id,
                        branch_id=item.branch_id,
                        source_ref=token(item.source_ref),
                        conversation_id=item.conversation_id,
                        session_id=item.session_id,
                        actor_id=item.actor_id,
                        patient_id=item.patient_id,
                        operation=item.operation,
                        appointment_id=item.appointment_id,
                        slot_id=item.slot_id,
                        payload_digest=checked_digest(item.payload_digest) if item.payload_digest else None,
                        expected_version=item.expected_version,
                        expires_at=exp_utc,
                        status=final_status,
                        outcome_ref=final_outcome,
                        pricing_id=item.pricing_id,
                        price_version=item.price_version,
                        policy_version=item.policy_version,
                        quote=item.quote,
                        conversation_version=item.conversation_version,
                    )
                )
                reconciled_intents += 1

            # 2i. Suppress any queued outbound delivery artifacts (zero outbound sends)
            for outbound in bundle.outbound_events:
                if outbound.clinic_id is not None and outbound.branch_id is not None:
                    scope = scope_map.get((outbound.clinic_id, outbound.branch_id))
                    if scope is None:
                        raise PrivacyBlocked("unknown_scope")
                    set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                else:
                    set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
                connection.execute(
                    context_quarantine.insert().values(
                        id=stable_id("context_quarantine", batch_id, "outbound_delivery", outbound.source_ref),
                        batch_id=batch_id,
                        clinic_id=outbound.clinic_id,
                        branch_id=outbound.branch_id,
                        artifact_kind="outbound_delivery",
                        source_ref=token(outbound.source_ref),
                        disposition="suppressed",
                        reason_code="outbound_disabled",
                        reconciled=True,
                    )
                )
                quarantined_count += 1

            # 2j. Clear privacy gate and commit independent audit decision before returning
            set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
            connection.execute(
                restore_privacy_gate.insert().values(
                    batch_id=batch_id,
                    snapshot_revision=snapshot_revision,
                    applied_journal_revision=applied_revision,
                    tombstones_applied=True,
                    withdrawals_applied=True,
                    holds_applied=True,
                    intents_reconciled=True,
                    outbound_deliveries=0,
                    replayable_intents=0,
                )
            )
            for scope in scopes:
                record_decision(
                    audit,
                    actor=scope.actor,
                    request_id=request_id,
                    action="restore",
                    result="allow",
                    reason="verified",
                    clinic=scope.clinic,
                    branch=scope.branch,
                    revision=scope.revision,
                    batch_id=batch_id,
                )

        summary = {
            "batch_id": str(batch_id),
            "snapshot_revision": snapshot_revision,
            "applied_journal_revision": applied_revision,
            "tombstones_applied": tombstones_applied,
            "staff_withdrawals_applied": withdrawals_applied,
            "active_legal_holds": active_holds,
            "quarantined_artifacts": quarantined_count,
            "detached_tickets": detached_tickets,
            "unresolved_handoffs": unresolved_handoffs,
            "reconciled_intents": reconciled_intents,
            "replayable_intents": 0,
            "outbound_deliveries": 0,
        }
        return PrivacyRestoreReport(
            request_id=str(request_id),
            digest=digest_document(summary),
            **summary,
        )
    except (PermissionError, PrivacyBlocked, RuntimeError, SQLAlchemyError, TypeError, ValueError) as error:
        if isinstance(error, RuntimeError) and str(error) == "audit_unavailable":
            raise
        try:
            record_decision(
                audit, actor=anchor.actor, request_id=request_id, action="restore", result="deny", reason="not_ready",
            )
        except RuntimeError:
            pass
        if isinstance(error, PrivacyBlocked):
            raise
        raise PrivacyBlocked("privacy_fenced") from error


def release_restored_reads(
    importer: Engine,
    audit: Engine,
    schema: str,
    batch_id: UUID,
    scopes: tuple[RestoreScope, ...],
    *,
    required_journal_revision: int,
) -> None:
    """Open verified restricted reads ONLY after the restore privacy gate is cleared."""
    request_id = uuid4()
    if not scopes or len({scope.actor for scope in scopes}) != 1:
        raise PrivacyBlocked()
    anchor = scopes[0]
    try:
        check_url(importer, schema, "import")
        check_url(audit, schema, "audit")
        with importer.begin() as connection:
            check_connection(connection, schema, "import")
            for scope in scopes:
                set_scope(connection, scope.actor, scope.clinic, scope.branch, scope.revision)
                verify_scope(connection, "import")
            set_scope(connection, anchor.actor, anchor.clinic, anchor.branch, anchor.revision)
            gate = connection.execute(
                text("""
                    SELECT cleared, applied_journal_revision, outbound_deliveries, replayable_intents
                    FROM restore_privacy_gate WHERE batch_id = :batch
                """),
                {"batch": batch_id},
            ).mappings().one_or_none()
            if (
                gate is None
                or not gate["cleared"]
                or gate["applied_journal_revision"] < required_journal_revision
                or gate["outbound_deliveries"] != 0
                or gate["replayable_intents"] != 0
            ):
                raise PrivacyBlocked("privacy_gate_open")
            for scope in scopes:
                record_decision(
                    audit,
                    actor=scope.actor,
                    request_id=request_id,
                    action="restore",
                    result="allow",
                    reason="verified",
                    clinic=scope.clinic,
                    branch=scope.branch,
                    revision=scope.revision,
                    batch_id=batch_id,
                )
            connection.execute(batch.update().where(batch.c.id == batch_id).values(verified=True))
    except (PermissionError, PrivacyBlocked, RuntimeError, SQLAlchemyError, ValueError) as error:
        if isinstance(error, RuntimeError) and str(error) == "audit_unavailable":
            raise
        try:
            record_decision(
                audit, actor=anchor.actor, request_id=request_id, action="restore", result="deny", reason="not_ready",
            )
        except RuntimeError:
            pass
        if isinstance(error, PrivacyBlocked):
            raise
        raise PrivacyBlocked("privacy_fenced") from error
