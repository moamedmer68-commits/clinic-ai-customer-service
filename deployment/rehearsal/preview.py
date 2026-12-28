"""Produce scoped, sanitized preview evidence without mutating the target."""

from collections import Counter
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.import_batch import BatchError, authorize_result, check_plan


REASONS = {
    "attendance_unproven": ("Attendance unproven", "الحضور غير مؤكد"),
    "invalid_contact": ("Invalid contact", "بيانات الاتصال غير صالحة"),
    "invalid_account_state": ("Invalid account state", "حالة الحساب غير صالحة"),
    "duplicate_account": ("Conflicting account records", "تعارض في سجلات الحساب"),
    "invalid_date": ("Invalid date", "تاريخ غير صالح"),
    "invalid_offset": ("Invalid time offset", "فرق التوقيت غير صالح"),
    "ambiguous_local_time": ("Local time needs an offset", "الوقت المحلي يحتاج إلى فرق توقيت محدد"),
    "nonexistent_local_time": ("Local time does not exist", "الوقت المحلي غير موجود"),
    "invalid_patient_number": ("Invalid patient number", "رقم المريض غير صالح"),
    "invalid_occupancy": ("Inconsistent slot occupancy", "تعارض في حالة إشغال الموعد"),
    "outside_source_period": ("Outside the agreed source window", "خارج فترة المصدر المعتمدة"),
    "invalid_service": ("Service needs review", "الخدمة تحتاج إلى مراجعة"),
    "unproven_doctor": ("Doctor assignment needs proof", "تكليف الطبيب يحتاج إلى إثبات"),
    "unproven_owner": ("Patient ownership needs proof", "ارتباط الموعد بالمريض يحتاج إلى إثبات"),
    "invalid_price": ("Invalid price evidence", "دليل السعر غير صالح"),
    "unverified_alias": ("Duplicate alias needs review", "ربط السجل المكرر يحتاج إلى مراجعة"),
    "verified_alias": ("Reviewed duplicate alias", "تمت مراجعة ربط السجل المكرر"),
    "doctor_interval_overlap": ("Doctor schedule overlaps", "تداخل في جدول الطبيب"),
    "legacy_intent_invalidated": ("Legacy action cannot be replayed", "لا يمكن إعادة تنفيذ الإجراء السابق"),
    "unverified_legacy_claim": ("Previous action outcome needs review", "نتيجة الإجراء السابق تحتاج إلى مراجعة"),
}
GENERIC = ("Review required", "المراجعة مطلوبة")


def preview_batch(engine, audit_engine, plan, *, locale: str = "en", request_id: UUID | None = None) -> dict:
    if locale not in {"en", "ar"}:
        raise ValueError("invalid_locale")
    correlation = request_id or uuid4()
    try:
        scopes = check_plan(engine, plan)
        authorize_result(audit_engine, plan, scopes, "preview", correlation)
    except (ValueError, PermissionError, SQLAlchemyError) as error:
        reason = "invalid_manifest" if isinstance(error, BatchError) and str(error) == "invalid_manifest" else "scope_unavailable"
        record_decision(audit_engine, actor=plan.manifest.actor, request_id=correlation,
                        action="preview", result="deny", reason=reason)
        raise BatchError(reason) from error
    results = []
    locale_index = 1 if locale == "ar" else 0
    for scope in scopes:
        candidates = [entry for entry in plan.outcomes if (entry.row.source.clinic, entry.row.source.branch) == scope]
        reasons = Counter(entry.reason for entry in candidates if entry.reason)
        blocking = sum(1 for entry in candidates if entry.blocks_handover)
        rejected = any(entry.disposition == "rejected" for entry in candidates)
        results.append({
            "clinic": str(scope[0]), "branch": str(scope[1]),
            "dispositions": dict(Counter(entry.disposition for entry in candidates)),
            "blocking_exceptions": blocking,
            "exception_owner": plan.manifest.reviewer if rejected else None,
            "issues": [{"code": reason, "text": REASONS.get(reason, GENERIC)[locale_index], "count": count}
                       for reason, count in sorted(reasons.items())],
        })
    return {"request_id": str(correlation), "review_digest": plan.review_digest, "handover_ready": not plan.blocked, "scopes": results}
