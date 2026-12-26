"""Bearer-only patient chat history."""
from fastapi import APIRouter, Request

from patient_accounts import PatientChatSession, account_for_token
from support.api_common import bearer_token, db_session, error_response
from support.chat_history import owned_chats, purge_chats, summary, transcript

router = APIRouter(prefix="/patients/me/sessions")


@router.get("")
def list_chats(request: Request):
    with db_session(request) as db:
        account = account_for_token(db, bearer_token(request))
        if account is None:
            return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        chats = db.scalars(owned_chats(account.id).order_by(
            PatientChatSession.updated_at.desc(), PatientChatSession.id.desc()))
        return {"sessions": [summary(chat) for chat in chats], "request_id": request.state.request_id}


@router.get("/{session_id}")
def read_chat(request: Request, session_id: str):
    with db_session(request) as db:
        account = account_for_token(db, bearer_token(request))
        if account is None:
            return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        chat = db.scalar(owned_chats(account.id).filter_by(session_id=session_id))
        if chat is None:
            return error_response(request, 404, "chat_not_found", "Conversation not found.")
        return {"session": summary(chat), "messages": transcript(db, chat), "request_id": request.state.request_id}


@router.delete("/{session_id}")
def delete_chat(request: Request, session_id: str):
    with request.app.state.invoke_lock, db_session(request) as db:
        account = account_for_token(db, bearer_token(request), lock=True)
        if account is None:
            return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        if not purge_chats(db, account, session_id):
            return error_response(request, 404, "chat_not_found", "Conversation not found.")
        db.commit()
    return {"status": "deleted", "request_id": request.state.request_id}
