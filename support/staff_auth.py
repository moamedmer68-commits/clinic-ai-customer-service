"""Named staff accounts and revocable, role-scoped sessions."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, select, update
from sqlalchemy.orm import Mapped, Session, mapped_column
from security_controls import SecurityBase
from patient_accounts import _hash_password, verify_password
from utils.db import ensure_utc

ROLES = {
    "viewer": frozenset({"handoff:read"}),
    "support": frozenset({"handoff:read", "handoff:write"}),
    "admin": frozenset({"handoff:read", "handoff:write", "patient:manage", "ops:read"}),
}


class StaffAccount(SecurityBase):
    __tablename__ = "staff_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(24))
    password_salt: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(128))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class StaffSession(SecurityBase):
    __tablename__ = "staff_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("staff_accounts.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class StaffAudit(SecurityBase):
    __tablename__ = "staff_identity_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(index=True)
    action: Mapped[str] = mapped_column(String(64))
    request_id: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def now() -> datetime:
    return datetime.now(timezone.utc)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def provision(db: Session, username: str, password: str, role: str) -> StaffAccount:
    username = username.strip().lower()
    if not username or len(username) > 128 or not 12 <= len(password) <= 128 or role not in ROLES:
        raise ValueError("Invalid staff account parameters")
    if db.scalar(select(StaffAccount).where(StaffAccount.username == username)):
        raise ValueError("Staff account already exists")
    salt, hashed = _hash_password(password)
    account = StaffAccount(username=username, role=role, password_salt=salt, password_hash=hashed, active=True)
    db.add(account)
    db.commit()
    return account


def authenticate(db: Session, username: str, password: str) -> tuple[StaffAccount | None, str | None]:
    account = db.scalar(select(StaffAccount).where(StaffAccount.username == username.strip().lower()))
    if account is None or not account.active or not verify_password(password, account.password_salt, account.password_hash):
        return None, None
    if account.role not in ROLES:
        return None, None
    token = secrets.token_urlsafe(32)
    db.add(StaffSession(token_hash=digest(token), account_id=account.id, expires_at=now()+timedelta(hours=8)))
    db.commit()
    return account, token


def identify(db: Session, token: str) -> StaffAccount | None:
    if not token:
        return None
    session = db.get(StaffSession, digest(token))
    if not session or session.revoked:
        return None
    if ensure_utc(session.expires_at) <= now():
        return None
    account = db.get(StaffAccount, session.account_id)
    return account if account and account.active and account.role in ROLES else None


def revoke(db: Session, token: str) -> bool:
    session = db.get(StaffSession, digest(token))
    if not session or session.revoked:
        return False
    session.revoked = True
    db.commit()
    return True


def disable(db: Session, username: str) -> bool:
    account = db.scalar(select(StaffAccount).where(StaffAccount.username == username.strip().lower()))
    if account is None:
        return False
    account.active = False
    db.execute(update(StaffSession).where(StaffSession.account_id == account.id).values(revoked=True))
    db.commit()
    return True


def audit(db: Session, staff_id: int, action: str, request_id: str) -> None:
    db.add(StaffAudit(staff_id=staff_id, action=action[:64], request_id=request_id[:64], created_at=now()))
    db.commit()
