"""Pre-erasure restore privacy gate, tombstones, withdrawals, holds, context and intents (US3)."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.privacy import (
    ConsentInput,
    ConversationInput,
    CredentialArtifact,
    DerivativeInput,
    OutboundEventInput,
    PendingActionInput,
    PrivacyBlocked,
    RecoveryEvent,
    RestorePrivacyBundle,
    SupportTicketInput,
    apply_restore_privacy,
    can_purge_resource,
    dispatch_outbound,
    effective_consent,
    release_legal_hold,
    release_restored_reads,
)
from deployment.rehearsal.restore import RestoreScope, backup_rehearsal, restore_rehearsal
from deployment.rehearsal.schema import (
    account,
    authorize,
    batch,
    consent,
    context_quarantine,
    conversation,
    doctor,
    erasure_tombstone,
    patient,
    pending_action,
    restored_derivative,
    seed_workspace,
    slot,
    support_ticket,
    visit,
)
from deployment.rehearsal.writer import Handover, Member, WriterDenied, WriterFence, initialize_group, sign_handover
from fixtures.reference_snapshots import FIXTURE


KEY = b"Feature 002 privacy restore test key 32+ bytes"
CONFIG_DIGEST = sha256(b"synthetic-002 privacy restore config v1").hexdigest()
SOURCE_DIGESTS = {"sqlite-b": sha256(b"synthetic-002 pre-erasure snapshot").hexdigest()}
REFERENCE_TIME = datetime(2026, 4, 28, 9, 0, tzinfo=UTC)


def _prepare_target(target, recovery_actor, reader_actor, withdrawn_staff, clinic_a, branch_a, clinic_b, branch_b):
    migrate(target.migration, target.schema)
    with target.migration.begin() as owner:
        seed_workspace(owner, clinic_a, branch_a)
        seed_workspace(owner, clinic_b, branch_b)
        for clinic, branch in ((clinic_a, branch_a), (clinic_b, branch_b)):
            authorize(owner, target.import_role, recovery_actor, clinic, branch, "import", "rev-1")
            authorize(owner, target.import_role, recovery_actor, clinic, branch, "handover", "rev-1")
            authorize(owner, target.audit_role, recovery_actor, clinic, branch, "audit", "rev-1")
            authorize(owner, target.result_role, reader_actor, clinic, branch, "read", "rev-1")
        # Pre-erasure backup still had active staff permissions for fixture-grant-restore!
        authorize(owner, target.result_role, withdrawn_staff, clinic_a, branch_a, "read", "rev-1")
        authorize(owner, target.import_role, withdrawn_staff, clinic_a, branch_a, "import", "rev-1")
        authorize(owner, target.import_role, withdrawn_staff, clinic_a, branch_a, "handover", "rev-1")
        authorize(owner, target.audit_role, withdrawn_staff, clinic_a, branch_a, "audit", "rev-1")


def test_pre_erasure_restore_reapplies_tombstones_withdrawals_holds_and_quarantines_context(
    rehearsal_postgres, rehearsal_allocations,
):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]["restore"]
    assert fixture["expected"]["pre_erasure_subject_visible"] is False
    assert fixture["expected"]["withdrawn_staff_authorized"] is False
    assert fixture["expected"]["held_artifact_accessible_to_ordinary_reader"] is False
    assert fixture["expected"]["replayable_intents"] == 0
    assert fixture["expected"]["outbound_deliveries"] == 0

    source = rehearsal_postgres
    recovery_actor, reader_actor, withdrawn_staff = uuid4(), uuid4(), uuid4()
    clinic_a, branch_a = UUID("10000000-0000-4000-8000-000000000001"), UUID("20000000-0000-4000-8000-000000000001")
    clinic_b, branch_b = UUID("10000000-0000-4000-8000-000000000002"), UUID("20000000-0000-4000-8000-000000000002")
    batch_id = uuid4()
    erased_account_id, erased_patient_id = uuid4(), uuid4()
    active_account_id, active_patient_id = uuid4(), uuid4()
    doctor_id, assignment_id, slot_erased_id, slot_active_id, visit_erased_id, visit_active_id = (uuid4() for _ in range(6))

    _prepare_target(source, recovery_actor, reader_actor, withdrawn_staff, clinic_a, branch_a, clinic_b, branch_b)

    # Seed pre-erasure verified backup in source allocation
    with source.importer.begin() as conn:
        set_scope(conn, recovery_actor, clinic_a, branch_a, "rev-1")
        conn.execute(batch.insert().values(
            id=batch_id, digest="a" * 64, mapping_revision="restore-map-v1", stage=3,
            verified=True, reconciliation_digest="b" * 64,
        ))
        conn.execute(account.insert(), [
            {"id": erased_account_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "status": "approved", "legacy_number": 10000011, "email_digest": "1" * 64},
            {"id": active_account_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "status": "approved", "legacy_number": 10000012, "email_digest": "2" * 64},
        ])
        conn.execute(patient.insert(), [
            {"id": erased_patient_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "assigned_number": 10000011, "account_id": erased_account_id},
            {"id": active_patient_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "assigned_number": 10000012, "account_id": active_account_id},
        ])
        conn.execute(doctor.insert().values(
            id=assignment_id, batch_id=batch_id, clinic_id=clinic_a, branch_id=branch_a,
            doctor_id=doctor_id, proof_digest="3" * 64,
        ))
        conn.execute(slot.insert(), [
            {
                "id": slot_erased_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a,
                "doctor_id": doctor_id, "assignment_id": assignment_id, "service_id": uuid4(),
                "starts_at": datetime(2026, 4, 28, 9, 0, tzinfo=UTC), "ends_at": datetime(2026, 4, 28, 9, 30, tzinfo=UTC),
                "busy_from": datetime(2026, 4, 28, 8, 55, tzinfo=UTC), "busy_until": datetime(2026, 4, 28, 9, 35, tzinfo=UTC),
                "zone": "Africa/Cairo", "offset_minutes": 180,
            },
            {
                "id": slot_active_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a,
                "doctor_id": doctor_id, "assignment_id": assignment_id, "service_id": uuid4(),
                "starts_at": datetime(2026, 4, 28, 10, 0, tzinfo=UTC), "ends_at": datetime(2026, 4, 28, 10, 30, tzinfo=UTC),
                "busy_from": datetime(2026, 4, 28, 9, 55, tzinfo=UTC), "busy_until": datetime(2026, 4, 28, 10, 35, tzinfo=UTC),
                "zone": "Africa/Cairo", "offset_minutes": 180,
            },
        ])
        conn.execute(visit.insert(), [
            {"id": visit_erased_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "slot_id": slot_erased_id, "patient_id": erased_patient_id, "amount_minor": 0, "currency": "EGP"},
            {"id": visit_active_id, "batch_id": batch_id, "clinic_id": clinic_a, "branch_id": branch_a, "slot_id": slot_active_id, "patient_id": active_patient_id, "amount_minor": None, "currency": None},
        ])

    scopes = (RestoreScope(recovery_actor, clinic_a, branch_a, "rev-1"),)
    backup = backup_rehearsal(
        source.migration, source.audit, source.schema, batch_id,
        key=KEY, configuration_digest=CONFIG_DIGEST, source_digests=SOURCE_DIGESTS, scopes=scopes,
    )

    with rehearsal_allocations() as restored_target:
        _prepare_target(restored_target, recovery_actor, reader_actor, withdrawn_staff, clinic_a, branch_a, clinic_b, branch_b)
        restore_rehearsal(
            restored_target.migration, restored_target.importer, restored_target.audit, restored_target.schema,
            backup, key=KEY, configuration_digest=CONFIG_DIGEST, source_digests=SOURCE_DIGESTS,
            mapping_revision="restore-map-v1", scopes=scopes,
        )

        # Before privacy journal is applied, reads CANNOT be opened and result sees 0 rows.
        with pytest.raises(PrivacyBlocked, match="privacy_gate_open"):
            release_restored_reads(
                restored_target.importer, restored_target.audit, restored_target.schema,
                batch_id, scopes, required_journal_revision=5,
            )
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_a, branch_a, "rev-1")
            assert conn.execute(select(patient.c.id)).all() == []

        # Outbound delivery is permanently disabled
        with pytest.raises(PrivacyBlocked, match="outbound_disabled"):
            dispatch_outbound("email", "patient@example.invalid")

        # Build pre-erasure privacy context + exact recovery events from rehearsal_cases.json
        events = []
        for entry in fixture["recovery_events"]:
            kind = entry["kind"]
            if kind == "patient_erasure":
                events.append(RecoveryEvent(
                    revision=entry["revision"], kind=kind, ref=entry["ref"],
                    clinic_id=clinic_a, branch_id=branch_a, patient_id=erased_patient_id,
                    derivatives=tuple(entry["derivatives"]),
                ))
            elif kind == "staff_withdrawal":
                events.append(RecoveryEvent(
                    revision=entry["revision"], kind=kind, ref=entry["ref"],
                    actor_id=withdrawn_staff,
                ))
            elif kind == "restrict_legal_hold":
                events.append(RecoveryEvent(
                    revision=entry["revision"], kind=kind, ref=entry["ref"],
                    clinic_id=clinic_a, branch_id=branch_a, resource_type="artifact",
                    authority_ref="legal-order-002", authorized_by=recovery_actor,
                    review_at=REFERENCE_TIME + timedelta(days=30),
                ))
            elif kind == "suppress_pending_intent":
                events.append(RecoveryEvent(
                    revision=entry["revision"], kind=kind, ref=entry["ref"],
                    clinic_id=clinic_a, branch_id=branch_a,
                ))

        bundle = RestorePrivacyBundle(
            consents=(
                ConsentInput(
                    patient_id=active_patient_id, actor_id=recovery_actor, purpose="care",
                    policy_version="policy-v1", decision="grant",
                    effective_at=REFERENCE_TIME - timedelta(days=2), proof_digest="4" * 64,
                    clinic_id=clinic_a, branch_id=branch_a,
                ),
                ConsentInput(
                    patient_id=active_patient_id, actor_id=recovery_actor, purpose="care",
                    policy_version="policy-v2", decision="withdraw",
                    effective_at=REFERENCE_TIME - timedelta(days=1), proof_digest="5" * 64,
                    clinic_id=clinic_a, branch_id=branch_a,
                ),
                ConsentInput(
                    patient_id=active_patient_id, actor_id=recovery_actor, purpose="platform",
                    policy_version="platform-v1", decision="grant",
                    effective_at=REFERENCE_TIME - timedelta(hours=12), proof_digest="6" * 64,
                    clinic_id=None, branch_id=None,
                ),
            ),
            derivatives=(
                DerivativeInput(clinic_a, branch_a, "thread", "fixture-thread", "7" * 64, patient_id=erased_patient_id),
                DerivativeInput(clinic_a, branch_a, "index_entry", "fixture-index-entry", "8" * 64, patient_id=erased_patient_id),
                DerivativeInput(clinic_a, branch_a, "artifact", "fixture-held-artifact", "9" * 64, patient_id=active_patient_id),
                DerivativeInput(clinic_a, branch_a, "attachment", "fixture-normal-attachment", "a" * 64, patient_id=active_patient_id),
            ),
            conversations=(
                ConversationInput(
                    source_ref="fixture-thread", user_id=recovery_actor, locale="en",
                    title="Erased subject thread", status="active",
                    last_active_at=REFERENCE_TIME - timedelta(hours=1),
                    clinic_id=clinic_a, branch_id=branch_a, patient_id=erased_patient_id,
                    draft={"step": "confirm"}, draft_expires_at=REFERENCE_TIME + timedelta(minutes=10),
                ),
                ConversationInput(
                    source_ref="expired-thread", user_id=recovery_actor, locale="ar",
                    title="Old thread reach me at old@example.invalid", status="active",
                    last_active_at=REFERENCE_TIME - timedelta(hours=48),
                    clinic_id=clinic_a, branch_id=branch_a, patient_id=active_patient_id,
                    draft={"stale": True}, draft_expires_at=REFERENCE_TIME - timedelta(hours=47),
                ),
                ConversationInput(
                    source_ref="active-thread", user_id=recovery_actor, locale="en",
                    title="Follow-up visit +201001234567", status="handed_off",
                    last_active_at=REFERENCE_TIME - timedelta(hours=2),
                    clinic_id=clinic_a, branch_id=branch_a, patient_id=active_patient_id,
                    draft={"must_be_cleared": True}, draft_expires_at=REFERENCE_TIME + timedelta(minutes=15),
                ),
                ConversationInput(
                    source_ref="unscoped-thread-1", user_id=recovery_actor, locale="en",
                    title="Thread with no clinic scope", status="active",
                    last_active_at=REFERENCE_TIME - timedelta(hours=1),
                    clinic_id=None, branch_id=None,
                ),
            ),
            support_tickets=(
                SupportTicketInput(
                    source_ref="handoff-expired", kind="handoff",
                    summary="Patient email leak@example.invalid phone +201099988877 needs rescheduling",
                    status="pending", due_at=REFERENCE_TIME + timedelta(hours=4),
                    clinic_id=clinic_a, branch_id=branch_a, conversation_ref="expired-thread",
                    opened_by=recovery_actor,
                ),
                SupportTicketInput(
                    source_ref="handoff-unscoped", kind="handoff",
                    summary="No clinic assigned", status="pending",
                    due_at=REFERENCE_TIME + timedelta(hours=4),
                    clinic_id=None, branch_id=None,
                ),
            ),
            pending_actions=(
                PendingActionInput(
                    source_ref="fixture-in-flight-intent", clinic_id=clinic_a, branch_id=branch_a,
                    session_id=uuid4(), actor_id=recovery_actor, patient_id=active_patient_id,
                    operation="book", slot_id=slot_active_id, expected_version=1,
                    expires_at=REFERENCE_TIME + timedelta(minutes=10), status="processing",
                    policy_version=1, conversation_version=2, payload_digest="b" * 64,
                ),
                PendingActionInput(
                    source_ref="confirmed-processing-intent", clinic_id=clinic_a, branch_id=branch_a,
                    session_id=uuid4(), actor_id=recovery_actor, patient_id=active_patient_id,
                    operation="book", slot_id=slot_active_id, expected_version=1,
                    expires_at=REFERENCE_TIME + timedelta(minutes=10), status="processing",
                    policy_version=1, conversation_version=3, payload_digest="c" * 64,
                ),
                PendingActionInput(
                    source_ref="unclaimed-pending-intent", clinic_id=clinic_a, branch_id=branch_a,
                    session_id=uuid4(), actor_id=recovery_actor, patient_id=active_patient_id,
                    operation="cancel", appointment_id=visit_active_id, expected_version=1,
                    expires_at=REFERENCE_TIME + timedelta(minutes=15), status="pending",
                    policy_version=1, conversation_version=4, payload_digest="d" * 64,
                ),
            ),
            credentials=(
                CredentialArtifact("session", "legacy-session-1", clinic_a, branch_a),
                CredentialArtifact("password_reset", "legacy-reset-token-1", clinic_a, branch_a),
                CredentialArtifact("credential", "legacy-password-hash-1", clinic_a, branch_a),
            ),
            outbound_events=(
                OutboundEventInput("queued-sms-reminder-1", clinic_a, branch_a),
            ),
            confirmed_outcomes={"confirmed-processing-intent": f"visit:{visit_active_id}"},
        )

        report = apply_restore_privacy(
            restored_target.migration, restored_target.importer, restored_target.audit, restored_target.schema,
            batch_id, scopes, snapshot_revision=fixture["snapshot_revision"],
            reference_time=REFERENCE_TIME, bundle=bundle, events=tuple(events),
        )
        assert report.applied_journal_revision == 5
        assert report.tombstones_applied == 1
        assert report.staff_withdrawals_applied == 1
        assert report.active_legal_holds == 1
        assert report.detached_tickets == 1
        assert report.unresolved_handoffs == 1
        assert report.reconciled_intents == 3
        assert report.replayable_intents == 0
        assert report.outbound_deliveries == 0

        # Release reads ONLY after privacy gate cleared
        release_restored_reads(
            restored_target.importer, restored_target.audit, restored_target.schema,
            batch_id, scopes, required_journal_revision=5,
        )

        # 1. Verify under restricted authorized reader: erased patient, account, visit & derivatives are INVISIBLE!
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_a, branch_a, "rev-1")
            visible_patients = list(conn.scalars(select(patient.c.id)))
            assert visible_patients == [active_patient_id]
            visible_accounts = list(conn.scalars(select(account.c.id)))
            assert visible_accounts == [active_account_id]
            visible_visits = list(conn.scalars(select(visit.c.id)))
            assert visible_visits == [visit_active_id]
            # Erased derivatives ('fixture-thread', 'fixture-index-entry') AND held artifact ('fixture-held-artifact') are INVISIBLE!
            visible_derivatives = list(conn.scalars(select(restored_derivative.c.source_ref)))
            assert visible_derivatives == ["fixture-normal-attachment"]
            # Erased conversation hidden; active & expired conversations have drafts cleared and PII redacted
            convs = {row["source_ref"]: row for row in conn.execute(select(conversation)).mappings()}
            assert set(convs) == {"expired-thread", "active-thread"}
            assert convs["expired-thread"]["status"] == "expired"
            assert convs["expired-thread"]["draft"] is None
            assert "[REDACTED_EMAIL]" in convs["expired-thread"]["title"]
            assert convs["active-thread"]["draft"] is None
            assert "[REDACTED_PHONE]" in convs["active-thread"]["title"]
            # Support ticket summary is redacted and expired conversation is detached
            tickets = list(conn.execute(select(support_ticket)).mappings())
            assert len(tickets) == 1
            assert tickets[0]["conversation_id"] is None
            assert "[REDACTED_EMAIL]" in tickets[0]["summary"] and "[REDACTED_PHONE]" in tickets[0]["summary"]
            assert "leak@example.invalid" not in tickets[0]["summary"] and "201099988877" not in tickets[0]["summary"]
            # Pending actions: ZERO pending/processing; confirmed one executed, others terminal
            intents = {row["source_ref"]: (row["status"], row["outcome_ref"]) for row in conn.execute(select(pending_action)).mappings()}
            assert intents == {
                "fixture-in-flight-intent": ("cancelled", None),
                "confirmed-processing-intent": ("executed", f"visit:{visit_active_id}"),
                "unclaimed-pending-intent": ("cancelled", None),
            }
            # Consent evaluation: latest decision is 'withdraw' for 'care'; platform consent invisible to clinic reader!
            assert effective_consent(conn, batch_id, active_patient_id, "care") == "withdraw"
            assert effective_consent(conn, batch_id, erased_patient_id, "care") is None
            assert list(conn.scalars(select(consent.c.purpose))) == ["care", "care"]

        # 2. Verify restricted reader CANNOT access context_quarantine or legal_hold_projection at all
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_a, branch_a, "rev-1")
            with pytest.raises(DBAPIError):
                conn.execute(select(context_quarantine))
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_a, branch_a, "rev-1")
            with pytest.raises(DBAPIError):
                conn.execute(text("SELECT * FROM legal_hold_projection"))

        # 3. Verify wrong clinic reader sees ZERO rows
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_b, branch_b, "rev-1")
            assert conn.execute(select(patient.c.id)).all() == []
            assert conn.execute(select(restored_derivative.c.id)).all() == []

        # 4. Verify withdrawn staff (fixture-grant-restore) is DENIED everywhere (read, import, handover)
        with restored_target.result.begin() as conn:
            set_scope(conn, withdrawn_staff, clinic_a, branch_a, "rev-1")
            assert not conn.scalar(text("SELECT permitted('read')"))
            assert conn.execute(select(patient.c.id)).all() == []
            assert conn.execute(select(restored_derivative.c.id)).all() == []
        group_id = uuid4()
        member_a = Member(clinic_a, branch_a, "rev-1", 0)
        initialize_group(restored_target.migration, group_id, (member_a,))
        clinic_key = uuid4().bytes + uuid4().bytes
        withdrawn_fence = WriterFence(restored_target.importer, restored_target.audit, withdrawn_staff, {clinic_a: clinic_key})
        now = datetime.now(UTC)
        handover = Handover(group_id, batch_id, 0, "b" * 64, now - timedelta(minutes=1), now + timedelta(minutes=1), (member_a,))
        with pytest.raises(WriterDenied):
            withdrawn_fence.transfer(handover, {clinic_a: sign_handover(handover, clinic_key)})

        # 5. Legal hold suspends purge until explicitly released with audit
        with restored_target.migration.connect() as owner:
            held_id = owner.scalar(select(restored_derivative.c.id).where(restored_derivative.c.source_ref == "fixture-held-artifact"))
            assert can_purge_resource(owner, batch_id, "artifact", held_id) is False
            assert owner.scalar(select(context_quarantine.c.id).where(context_quarantine.c.source_ref == "unscoped-thread-1")) is not None
            assert owner.scalar(select(context_quarantine.c.id).where(context_quarantine.c.source_ref == "handoff-unscoped")) is not None
            assert owner.scalar(select(context_quarantine.c.id).where(context_quarantine.c.source_ref == "legacy-session-1")) is not None
            assert owner.scalar(select(context_quarantine.c.id).where(context_quarantine.c.source_ref == "legacy-reset-token-1")) is not None
            assert owner.scalar(select(context_quarantine.c.id).where(context_quarantine.c.source_ref == "queued-sms-reminder-1")) is not None

        release_legal_hold(
            restored_target.importer, restored_target.audit, restored_target.schema,
            batch_id, scopes[0], resource_type="artifact", resource_id=held_id, released_at=REFERENCE_TIME + timedelta(hours=1),
        )
        with restored_target.migration.connect() as owner:
            assert can_purge_resource(owner, batch_id, "artifact", held_id) is True
        with restored_target.result.begin() as conn:
            set_scope(conn, reader_actor, clinic_a, branch_a, "rev-1")
            assert set(conn.scalars(select(restored_derivative.c.source_ref))) == {
                "fixture-normal-attachment", "fixture-held-artifact",
            }

        # 6. DB constraints enforce append-only tombstones/consents & forbid replayable intents / outbound deliveries
        with restored_target.migration.begin() as owner:
            with pytest.raises(DBAPIError, match="immutable rehearsal evidence"):
                owner.execute(text("DELETE FROM erasure_tombstone"))
        with restored_target.migration.begin() as owner:
            with pytest.raises(DBAPIError, match="immutable rehearsal evidence"):
                owner.execute(text("DELETE FROM consent_projection"))
        with restored_target.importer.begin() as conn:
            set_scope(conn, recovery_actor, clinic_a, branch_a, "rev-1")
            with pytest.raises(DBAPIError):
                conn.execute(pending_action.insert().values(
                    id=uuid4(), batch_id=batch_id, clinic_id=clinic_a, branch_id=branch_a,
                    source_ref="illegal-pending", session_id=uuid4(), actor_id=recovery_actor,
                    patient_id=active_patient_id, operation="book", slot_id=slot_active_id,
                    expected_version=1, expires_at=REFERENCE_TIME, status="pending",
                    policy_version=1, conversation_version=1,
                ))


def test_platform_consent_scope_and_invalid_hold_target_are_rejected(rehearsal_postgres):
    target = rehearsal_postgres
    actor = uuid4()
    clinic_a, branch_a = UUID("10000000-0000-4000-8000-000000000001"), UUID("20000000-0000-4000-8000-000000000001")
    batch_id = uuid4()
    migrate(target.migration, target.schema)
    with target.migration.begin() as owner:
        seed_workspace(owner, clinic_a, branch_a)
        authorize(owner, target.import_role, actor, clinic_a, branch_a, "import", "rev-1")
        authorize(owner, target.audit_role, actor, clinic_a, branch_a, "audit", "rev-1")
        owner.execute(batch.insert().values(
            id=batch_id, digest="a" * 64, mapping_revision="map-v1", stage=3,
            verified=False, reconciliation_digest="b" * 64,
        ))
    scopes = (RestoreScope(actor, clinic_a, branch_a, "rev-1"),)

    # Platform consent with clinic scope must be rejected
    bad_consent_bundle = RestorePrivacyBundle(
        consents=(ConsentInput(
            patient_id=uuid4(), actor_id=actor, purpose="platform", policy_version="v1",
            decision="grant", effective_at=REFERENCE_TIME, proof_digest="1" * 64,
            clinic_id=clinic_a, branch_id=branch_a,
        ),),
    )
    with pytest.raises(PrivacyBlocked, match="invalid_consent_scope"):
        apply_restore_privacy(
            target.migration, target.importer, target.audit, target.schema,
            batch_id, scopes, snapshot_revision=1, reference_time=REFERENCE_TIME,
            bundle=bad_consent_bundle, events=(),
        )

    # Legal hold targeting nonexistent resource must be rejected
    missing_hold_event = (RecoveryEvent(
        revision=2, kind="restrict_legal_hold", ref="missing-artifact",
        clinic_id=clinic_a, branch_id=branch_a, resource_type="artifact", resource_id=uuid4(),
    ),)
    with pytest.raises(PrivacyBlocked, match="hold_target_missing"):
        apply_restore_privacy(
            target.migration, target.importer, target.audit, target.schema,
            batch_id, scopes, snapshot_revision=1, reference_time=REFERENCE_TIME,
            bundle=RestorePrivacyBundle(), events=missing_hold_event,
        )
