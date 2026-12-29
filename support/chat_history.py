"""Patient-owned conversation index and visible transcripts."""
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from patient_accounts import PatientAccount, PatientChatMessage, PatientChatSession
from support.checkpointer import purge_checkpoints
from support.pending_actions import purge_chat_actions
from utils.db import ensure_utc
from utils.session import make_thread_id


def owned_chats(account_id: int):
    return select(PatientChatSession).where(PatientChatSession.account_id == account_id)


def summary(chat: PatientChatSession) -> dict:
    return dict(session_id=chat.session_id, title=chat.title,
                created_at=ensure_utc(chat.created_at), updated_at=ensure_utc(chat.updated_at))


def transcript(db: Session, chat: PatientChatSession) -> list[dict]:
    rows = db.scalars(select(PatientChatMessage).filter_by(chat_session_id=chat.id)
                      .order_by(PatientChatMessage.id))
    return [dict(id=row.id, role=row.role, content=row.content,
                 created_at=ensure_utc(row.created_at)) for row in rows]


def save_turn(db: Session, account_id: int, session_id: str, question: str, messages: list[dict]) -> None:
    # A graph result can contain the entire thread, including tool and system messages.
    content = next((m["content"] for m in reversed(messages) if m["type"] == "ai"), "")
    if isinstance(content, list):
        content = "\n".join(b["text"] for b in content if isinstance(b, dict)
                            and b.get("type") == "text" and isinstance(b.get("text"), str))
    if not isinstance(content, str) or not content.strip():
        return
    now = datetime.now(timezone.utc)
    chat = db.scalar(owned_chats(account_id).filter_by(session_id=session_id))
    if chat is None:
        chat = PatientChatSession(account_id=account_id, session_id=session_id,
                                  title=" ".join(question.split())[:80], created_at=now)
        db.add(chat)
    chat.updated_at = now
    db.flush()
    for role, text in (("user", question), ("assistant", content)):
        db.add(PatientChatMessage(chat_session_id=chat.id, role=role, content=text, created_at=now))
    db.commit()


def purge_chats(db: Session, account: PatientAccount, session_id: str | None = None) -> bool:
    query = owned_chats(account.id)
    if session_id is not None:
        query = query.filter_by(session_id=session_id)
    chats = db.scalars(query).all()
    if not chats:
        return False
    threads = [make_thread_id(int(account.patient_id), chat.session_id) for chat in chats]
    # Keep the owned index available for retry until external stores have been cleared.
    purge_checkpoints(threads)
    purge_chat_actions(threads)
    ids = [chat.id for chat in chats]
    db.execute(delete(PatientChatMessage).where(PatientChatMessage.chat_session_id.in_(ids)))
    db.execute(delete(PatientChatSession).where(PatientChatSession.id.in_(ids)))
    return True
