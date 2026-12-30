"""Platform admin commands backed by scoped PostgreSQL functions."""

from dataclasses import dataclass
import json
import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    IdentityError, bind_session_token, resolve_session, verify_csrf_and_origin,
)


logger = logging.getLogger(__name__)
COMMANDS = {
    "read": "platform_admin_read(:target, :request_id)",
    "propose": "platform_admin_propose(:target, CAST(:payload AS jsonb), :request_id)",
    "decide": "platform_admin_decide(:target, CAST(:payload AS jsonb), :request_id)",
    "branding": "platform_admin_branding(:target, CAST(:payload AS jsonb), :request_id)",
    "export_create": "platform_admin_export('export_create', :target, CAST(:payload AS jsonb), :request_id)",
    "export_download": "platform_admin_export('export_download', :target, CAST(:payload AS jsonb), :request_id)",
    "export_revoke": "platform_admin_export('export_revoke', :target, CAST(:payload AS jsonb), :request_id)",
}


@dataclass(frozen=True)
class PlatformAdminService:
    engine: Engine
    origins: frozenset[str]

    def _deny(self, action: str, reason: str, actor: Caller):
        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token, expected_audience="staff" if action == "branding" else "platform")
                db.execute(text("SELECT platform_admin_denial(:action, :reason, :request_id)"), {
                    "action": action, "reason": reason, "request_id": actor.request_id,
                })
        except SQLAlchemyError:
            logger.warning("Platform oversight audit unavailable", extra={"request_id": actor.request_id})
            raise BillingError("unavailable") from None

    def execute(self, action, target, actor: Caller, payload=None):
        try:
            with self.engine.begin() as db:
                audience = "staff" if action == "branding" else "platform"
                session = resolve_session(db, actor.token, expected_audience=audience, touch=False)
                if session is None:
                    raise IdentityError("unauthorized")
                if action != "read":
                    verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
                result = db.scalar(text("SELECT " + COMMANDS[action]), {
                    "target": target, "request_id": actor.request_id, "payload": json.dumps(payload),
                })
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise IdentityError("unauthorized")
                return result
        except IdentityError as exc:
            error = BillingError(exc.code)
        except SQLAlchemyError as exc:
            original = getattr(exc, "orig", None)
            reason = getattr(getattr(original, "diag", None), "message_primary", None)
            if getattr(original, "sqlstate", None) == "P0001" and reason == "self_approval_forbidden":
                error = BillingError("forbidden", reason)
            else:
                error = BillingError(ClinicDirectoryService._safe_database_error(exc))
        self._deny(action, error.code, actor)
        raise error from None
