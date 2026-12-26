"""Patient authentication, account recovery, and data-lifecycle routes."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from patient_accounts import (
    account_for_token,
    approve_account,
    authenticate_and_create_session,
    confirm_password_reset,
    create_password_reset_token,
    create_pending_account,
    revoke_token,
)
from security_controls import (
    check_and_record_rate_limit,
    clear_login_failures,
    login_is_locked,
    record_login_failure,
    write_audit_event,
)
from support.api_common import (
    PasswordResetConfirm,
    PasswordResetRequest,
    PatientLogin,
    PatientRegistration,
    bearer_token,
    db_session,
    error_response,
    safe_account,
)
from support.data_lifecycle import delete_patient_data, export_patient_data

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/patients/register", status_code=201)
def register_patient(payload: PatientRegistration, request: Request):
    with db_session(request) as db:
        try:
            account = create_pending_account(
                db, full_name=payload.full_name, email=payload.email, phone=payload.phone, password=payload.password
            )
            # Product decision: self-registration does not require identity verification or staff approval.
            account = approve_account(db, account.id)
            account, token = authenticate_and_create_session(db, email=payload.email, password=payload.password)
            if account is None or token is None:
                raise RuntimeError("Newly registered account could not establish a session")
            logger.info("Patient self-registration completed", extra={"request_id": request.state.request_id})
        except ValueError:
            return error_response(request, 409, "registration_conflict", "An account with this email already exists.")
    return {
        "status": "approved",
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 43200,
        "patient": safe_account(account),
        "request_id": request.state.request_id,
    }


@router.post("/patients/login")
def login_patient(payload: PatientLogin, request: Request):
    security_factory = request.app.state.security_session_factory
    if security_factory is None:
        return error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
    with security_factory() as security_db:
        if login_is_locked(security_db, payload.email):
            write_audit_event(security_db, event_type="login_throttled", request_id=request.state.request_id)
            return error_response(request, 429, "login_temporarily_locked", "Too many failed attempts. Try again in 15 minutes.")
    with db_session(request) as db:
        account, token = authenticate_and_create_session(db, email=payload.email, password=payload.password)
    with security_factory() as security_db:
        if account is None:
            record_login_failure(security_db, payload.email)
            write_audit_event(security_db, event_type="login_failed", request_id=request.state.request_id)
        elif account.status == "approved" and token:
            clear_login_failures(security_db, payload.email)
            write_audit_event(security_db, event_type="login_succeeded", request_id=request.state.request_id, target_account_id=account.id)
        else:
            write_audit_event(security_db, event_type="login_not_approved", request_id=request.state.request_id, target_account_id=account.id)
    if account is None:
        return error_response(request, 401, "invalid_credentials", "Email or password is incorrect.")
    if account.status != "approved" or token is None:
        return error_response(request, 403, "account_not_approved", "Your account is awaiting clinic staff approval.")
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 43200,
        "patient": safe_account(account),
        "request_id": request.state.request_id,
    }


@router.get("/patients/me")
def patient_me(request: Request):
    token = bearer_token(request)
    with db_session(request) as db:
        account = account_for_token(db, token)
    if account is None:
        return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
    return {"patient": safe_account(account), "request_id": request.state.request_id}


@router.get("/patients/me/export")
def export_my_data(request: Request):
    token = bearer_token(request)
    with db_session(request) as db:
        account = account_for_token(db, token)
        if account is None:
            return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        data = export_patient_data(db, account)
    security_factory = request.app.state.security_session_factory
    if security_factory is not None:
        with security_factory() as security_db:
            write_audit_event(
                security_db,
                event_type="patient_data_exported",
                request_id=request.state.request_id,
                target_account_id=account.id,
            )
    return {**data, "request_id": request.state.request_id}


@router.delete("/patients/me")
def delete_my_account(request: Request):
    token = bearer_token(request)
    with request.app.state.invoke_lock, db_session(request) as db:
        account = account_for_token(db, token, lock=True)
        if account is None:
            return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
        deleted = delete_patient_data(db, account.id)
    security_factory = request.app.state.security_session_factory
    if security_factory is not None and deleted is not None:
        with security_factory() as security_db:
            write_audit_event(
                security_db,
                event_type="patient_data_deleted",
                request_id=request.state.request_id,
                target_account_id=deleted.id,
            )
    return {"status": "deleted", "request_id": request.state.request_id}


@router.post("/patients/logout")
def logout_patient(request: Request):
    token = bearer_token(request)
    with db_session(request) as db:
        revoked = revoke_token(db, token)
    if not revoked:
        return error_response(request, 401, "unauthorized_patient", "A valid patient login is required.")
    return {"status": "logged_out", "request_id": request.state.request_id}


@router.post("/patients/password-reset/request", status_code=202)
def request_password_reset(payload: PasswordResetRequest, request: Request):
    security_factory = request.app.state.security_session_factory
    if security_factory is None:
        return error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
    notifier = getattr(request.app.state, "password_reset_notifier", None)
    if notifier is None:
        return error_response(
            request, 503, "recovery_delivery_not_configured",
            "Account recovery delivery is not configured.",
        )
    throttle_key = f"pwdreset:req:{payload.email}"
    with security_factory() as security_db:
        if not check_and_record_rate_limit(security_db, throttle_key, max_attempts=3, window_minutes=15, lock_minutes=15):
            write_audit_event(security_db, event_type="password_reset_throttled", request_id=request.state.request_id)
            return error_response(
                request, 429, "password_reset_temporarily_locked",
                "Too many recovery requests. Try again in 15 minutes.",
            )
    with db_session(request) as db:
        account, raw_token, expires_in = create_password_reset_token(db, email=payload.email)
    if account is not None and raw_token is not None:
        try:
            notifier(account.email, raw_token, expires_in)
            with security_factory() as security_db:
                write_audit_event(
                    security_db,
                    event_type="password_reset_requested",
                    request_id=request.state.request_id,
                    target_account_id=account.id,
                )
        except Exception:
            # Never expose delivery failures for an existing account (prevents account enumeration).
            logger.error("Password reset delivery failed", extra={"request_id": request.state.request_id})
            with security_factory() as security_db:
                write_audit_event(
                    security_db,
                    event_type="password_reset_delivery_failed",
                    request_id=request.state.request_id,
                    target_account_id=account.id,
                )
    else:
        with security_factory() as security_db:
            write_audit_event(
                security_db,
                event_type="password_reset_requested_unknown",
                request_id=request.state.request_id,
            )
    return {
        "status": "accepted",
        "message": "If an eligible account exists for this email, recovery instructions have been queued for delivery.",
        "request_id": request.state.request_id,
    }


@router.post("/patients/password-reset/confirm")
def confirm_password_reset_route(payload: PasswordResetConfirm, request: Request):
    security_factory = request.app.state.security_session_factory
    if security_factory is None:
        return error_response(request, 503, "security_store_unavailable", "Authentication security controls are unavailable.")
    throttle_key = f"pwdreset:confirm:{payload.token[:24]}"
    with security_factory() as security_db:
        if login_is_locked(security_db, throttle_key):
            write_audit_event(security_db, event_type="password_reset_confirm_throttled", request_id=request.state.request_id)
            return error_response(
                request, 429, "password_reset_temporarily_locked",
                "Too many failed recovery attempts. Try again in 15 minutes.",
            )
    with db_session(request) as db:
        account = confirm_password_reset(db, raw_token=payload.token, new_password=payload.new_password)
    with security_factory() as security_db:
        if account is None:
            record_login_failure(security_db, throttle_key, max_attempts=5, window_minutes=15, lock_minutes=15)
            write_audit_event(security_db, event_type="password_reset_confirm_failed", request_id=request.state.request_id)
            return error_response(request, 400, "invalid_reset_token", "The recovery token is invalid or has expired.")
        clear_login_failures(security_db, throttle_key)
        clear_login_failures(security_db, account.email)
        write_audit_event(
            security_db,
            event_type="password_reset_completed",
            request_id=request.state.request_id,
            target_account_id=account.id,
        )
    return {"status": "password_reset", "request_id": request.state.request_id}
