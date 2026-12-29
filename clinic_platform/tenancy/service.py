"""Authorise, read and audit directory pages before disclosing results."""

import hmac
import logging
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.audit.writer import record_decision, record_denial
from clinic_platform.identity.principal import Principal, resolve_principal
from clinic_platform.tenancy import cursors, repository
from clinic_platform.tenancy.policy import Scope, authorize

logger = logging.getLogger(__name__)

ERRORS = {
    "unauthorized": 401,
    "not_found": 404,
    "scope_changed": 409,
    "validation_error": 422,
    "unavailable": 503,
}


class DirectoryError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
        self.status = ERRORS[code]


@dataclass(frozen=True)
class ReadQuery:
    clinic_id: UUID | None
    branch_id: UUID | None
    limit: int
    cursor: str | None


@dataclass
class DirectoryService:
    engine: Engine
    legacy_sessions: Callable
    cursor_key: bytes
    staff_cookie_enabled: bool = False

    def read(
        self, token: str, purpose: str, locale: str, request_id: str,
        parse_query: Callable[[], ReadQuery], *, staff_cookie: bool = False,
    ) -> dict:
        actor_id = None
        verify_denied_scope = None
        try:
            with self.engine.begin() as db:
                if staff_cookie and not self.staff_cookie_enabled:
                    raise DirectoryError("unauthorized")
                principal = resolve_principal(db, self.legacy_sessions, token, staff_cookie=staff_cookie)
                if principal is None:
                    raise DirectoryError("unauthorized")
                actor_id = principal.actor_id
                query = parse_query()
                continuation = self._continuation(query.cursor)
                scope = self._scope(db, principal, purpose, query)
                if purpose == "roster":
                    verify_denied_scope = lambda audit_db: authorize(
                        audit_db, principal, purpose, query.clinic_id, query.branch_id,
                    )
                binding = cursors.binding_tag(
                    self.cursor_key, purpose, principal.actor_id, principal.session_id,
                    query.clinic_id, query.branch_id, locale, query.limit, scope.revision,
                )
                if continuation and not hmac.compare_digest(binding, continuation.binding):
                    raise DirectoryError("scope_changed")
                after = continuation.after if continuation else ()
                selection, rows = self._rows(db, purpose, query, after)
                self._recheck(db, principal, token, purpose, query, scope, continuation)
                try:
                    with db.begin_nested():
                        record_decision(db, request_id, purpose, scope)
                except SQLAlchemyError:
                    # If a withdrawal won between the check and the insert policy,
                    # release the failed savepoint and classify the live decision.
                    self._recheck(db, principal, token, purpose, query, scope, continuation)
                    raise
                # Recheck after any wait in the audit insert. A changed decision
                # rolls back the buffered allow before the denial is recorded.
                unchanged = self._rows(db, purpose, query, after) == (selection, rows)
                self._recheck(db, principal, token, purpose, query, scope, continuation)
                if not unchanged:
                    raise DirectoryError("unavailable")
                return self._page(purpose, query, selection, rows, binding, scope.revision)
        except DirectoryError as exc:
            error = exc
        except SQLAlchemyError:
            error = DirectoryError("unavailable")
            logger.warning("Workplace directory transaction unavailable", extra={"request_id": request_id})

        try:
            record_denial(
                self.engine, request_id, purpose, error.code, actor_id,
                verify_denied_scope if error.code != "unauthorized" else None,
            )
        except SQLAlchemyError:
            logger.warning("Workplace directory evidence unavailable", extra={"request_id": request_id})
            raise DirectoryError("unavailable") from None
        raise error from None

    def _recheck(
        self, db: Connection, principal: Principal, token: str, purpose: str, query: ReadQuery,
        previous: Scope, continuation: cursors.Cursor | None,
    ) -> None:
        if resolve_principal(db, self.legacy_sessions, token, staff_cookie=principal.legacy_staff_id is None) != principal:
            raise DirectoryError("unauthorized")
        if self._scope(db, principal, purpose, query).revision != previous.revision:
            raise DirectoryError("scope_changed" if continuation else "unavailable")

    def _continuation(self, value: str | None) -> cursors.Cursor | None:
        if value is None:
            return None
        try:
            return cursors.decode(self.cursor_key, value)
        except (ValueError, TypeError):
            raise DirectoryError("validation_error") from None

    @staticmethod
    def _scope(db: Connection, principal: Principal, purpose: str, query: ReadQuery) -> Scope:
        scope = authorize(db, principal, purpose, query.clinic_id, query.branch_id)
        if scope is None:
            raise DirectoryError("not_found" if purpose == "roster" else "unauthorized")
        return scope

    @staticmethod
    def _rows(db: Connection, purpose: str, query: ReadQuery, after: tuple[UUID, ...]):
        if purpose == "discovery":
            return {}, repository.workplaces(db, query.limit + 1, after)
        result = repository.roster(db, query.clinic_id, query.branch_id, query.limit + 1, after)
        if result is None:
            raise DirectoryError("not_found")
        return result

    def _page(self, purpose: str, query: ReadQuery, selection: dict, rows: list, binding: str, revision: str):
        items = rows[:query.limit]
        next_cursor = None
        if len(rows) > query.limit:
            last = items[-1]
            columns = ("clinic_id", "branch_id") if purpose == "discovery" else ("public_staff_ref",)
            next_cursor = cursors.encode(self.cursor_key, binding, tuple(last[column] for column in columns))
        return {**selection, "items": items, "permission_revision": revision, "next_cursor": next_cursor}
