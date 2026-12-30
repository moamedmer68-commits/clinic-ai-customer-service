"""Ephemeral proximity, manual area fallback, effective branch insurers, and conditional 021 reviews."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import json
import logging
import math
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.catalog.projection import _AREA_PARENTS, _GOVERNORATES, _label, _strings
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)


logger = logging.getLogger(__name__)

_EARTH_RADIUS_KM = 6371.0088

COVERAGE_DISCLAIMER = {
    "en": "Branch insurance acceptance reflects current clinic terms only and does not guarantee individual policy coverage.",
    "ar": "قبول التأمين في الفرع يعكس شروط العيادة الحالية فقط ولا يضمن تغطية وثيقتك الشخصية.",
}


class LocalDiscoveryError(Exception):
    def __init__(self, code: str, detail: str | None = None):
        self.code = detail or code
        self.status = ERRORS[code]
        super().__init__(self.code)


@dataclass(frozen=True)
class Caller:
    token: str | None
    csrf: str | None
    origin: str | None
    request_id: str


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return round(2.0 * _EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a))), 2)


def _translate_db_error(exc: SQLAlchemyError) -> LocalDiscoveryError:
    raw = str(getattr(exc, "orig", exc))
    sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
    if sqlstate in ("23P01", "23505") or "conflict" in raw:
        return LocalDiscoveryError("conflict")
    for code in ("unauthorized", "forbidden", "not_found", "stale_revision", "validation_error"):
        if code in raw:
            return LocalDiscoveryError(code)
    mapped = ClinicDirectoryService._safe_database_error(exc)
    return LocalDiscoveryError(mapped if mapped in ERRORS else "unavailable")


def _project_local_cards(
    snapshot: dict,
    *,
    locale: str,
    governorate: str = "",
    area: str = "",
    insurance_code: str = "",
    min_rating: float | None = None,
    ephemeral_lat: float | None = None,
    ephemeral_lon: float | None = None,
    radius_km: float = 10.0,
) -> tuple[list[dict], bool, str]:
    ratings_available = bool(snapshot.get("ratings_available"))
    if min_rating is not None and not ratings_available:
        raise LocalDiscoveryError("validation_error", "ratings_unavailable")

    visit_date = str(snapshot.get("visit_date") or "")
    branch_insurers = snapshot.get("branch_insurers") or {}
    doctor_ratings = snapshot.get("doctor_ratings") or {}
    disclaimer = COVERAGE_DISCLAIMER["ar" if locale == "ar-EG" else "en"]
    proximity_mode = ephemeral_lat is not None and ephemeral_lon is not None

    cards: list[dict] = []
    for preview in snapshot.get("previews") or []:
        clinic_id = preview["clinic_id"]
        clinic_names = _label(preview.get("labels"))
        for branch in preview.get("branches") or []:
            area_obj = _strings(branch.get("area"), ("code", "ar", "en")) or None
            parent_code = _AREA_PARENTS.get(area_obj["code"]) if area_obj and "code" in area_obj else None
            gov_obj = _GOVERNORATES.get(parent_code) if parent_code else None
            if area_obj:
                area_obj = dict(area_obj, governorate=parent_code)

            if governorate and (not gov_obj or gov_obj["code"] != governorate):
                continue
            if area and (not area_obj or area_obj["code"] != area):
                continue

            raw_insurers = branch_insurers.get(branch["id"]) or []
            insurers = [
                {
                    "code": item["code"],
                    "name_ar": item["name_ar"],
                    "name_en": item["name_en"],
                    "effective_from": item["effective_from"],
                    "effective_until": item["effective_until"],
                    "terms": item["terms"],
                    "coverage_disclaimer": disclaimer,
                }
                for item in raw_insurers
            ]
            if insurance_code and not any(item["code"] == insurance_code for item in insurers):
                continue

            raw_lat = branch.get("lat")
            raw_lon = branch.get("lon")
            branch_lat = float(raw_lat) if raw_lat is not None else None
            branch_lon = float(raw_lon) if raw_lon is not None else None

            distance_km: float | None = None
            if proximity_mode:
                if branch_lat is None or branch_lon is None:
                    continue
                distance_km = haversine_km(ephemeral_lat, ephemeral_lon, branch_lat, branch_lon)
                if distance_km > radius_km:
                    continue

            branch_names = _label(branch.get("labels"))
            branch_address = _strings(
                branch.get("address"), ("street_ar", "street_en", "district_ar", "district_en")
            )
            for doctor in branch.get("doctors") or []:
                doctor_id = doctor["doctor_id"]
                rating = doctor_ratings.get(doctor_id) if ratings_available else None
                if min_rating is not None:
                    if rating is None or float(rating["average_stars"]) < min_rating:
                        continue
                specialties = [_strings(item, ("code", "ar", "en")) for item in doctor.get("specializations") or []]
                for service in doctor.get("services") or []:
                    price = service.get("price") or {}
                    cards.append({
                        "id": service["service_id"],
                        "doctor_id": doctor_id,
                        "doctor": _label(doctor.get("labels")),
                        "clinic_id": clinic_id,
                        "clinic": clinic_names,
                        "branch_id": branch["id"],
                        "branch": branch_names,
                        "area": area_obj,
                        "governorate": gov_obj,
                        "tz": branch["tz"],
                        "phone": branch.get("public_phone"),
                        "address": branch_address,
                        "lat": branch_lat,
                        "lon": branch_lon,
                        "specialties": specialties,
                        "gender": doctor.get("gender"),
                        "service_type": service["consultation_type"],
                        "service": _label(service.get("labels")),
                        "minutes": service["minutes"],
                        "amount_minor": price.get("amount_minor"),
                        "currency": price.get("currency"),
                        "distance_km": distance_km,
                        "insurers": insurers,
                        "rating": rating,
                    })

    if proximity_mode:
        cards.sort(key=lambda item: (item["distance_km"] if item["distance_km"] is not None else float("inf"),
                                     item["doctor"].get("en", ""), item["id"]))
    else:
        cards.sort(key=lambda item: (item["doctor"].get("en", ""), item["branch"].get("en", ""), item["id"]))
    return cards, ratings_available, visit_date


@dataclass(frozen=True)
class LocalDiscoveryService:
    engine: Engine
    origins: frozenset[str]
    outcomes_enabled: bool = False

    def _deny(self, action: str, reason: str, actor: Caller) -> None:
        try:
            with self.engine.begin() as db:
                if actor.token and len(actor.token) <= 256:
                    bind_session_token(db, actor.token)
                db.execute(
                    text("SELECT local_discovery_record_denial(:action, :reason, :req)"),
                    {"action": action, "reason": reason, "req": actor.request_id},
                )
        except SQLAlchemyError:
            logger.warning("Local discovery audit unavailable", extra={"request_id": actor.request_id})

    def _authorize_write(self, db, actor: Caller) -> None:
        session = resolve_session(db, actor.token, touch=False)
        if session is None:
            raise LocalDiscoveryError("unauthorized")
        try:
            verify_csrf_and_origin(session, actor.csrf, actor.origin, self.origins)
        except IdentityError as exc:
            raise LocalDiscoveryError(exc.code) from None

    def list_insurers(self, request_id: str) -> dict:
        try:
            with self.engine.begin() as db:
                return db.scalar(text("SELECT local_discovery_list_insurers(:req)"), {"req": request_id})
        except SQLAlchemyError as exc:
            raise _translate_db_error(exc) from None

    def nearby(
        self,
        *,
        location_consent: bool,
        lat: float | None,
        lon: float | None,
        radius_km: float,
        governorate: str,
        area: str,
        insurance_code: str,
        visit_date: date | None,
        min_rating: float | None,
        request_id: str,
        locale: str,
    ) -> dict:
        actor = Caller(None, None, None, request_id)
        if (lat is None) != (lon is None):
            self._deny("nearby_search", "validation_error", actor)
            raise LocalDiscoveryError("validation_error")

        if not location_consent and (lat is not None or lon is not None):
            # Refuse coordinates when location consent is false without retaining or logging them.
            self._deny("nearby_search", "consent_required", actor)
            raise LocalDiscoveryError("validation_error", "consent_required")

        use_proximity = location_consent and lat is not None and lon is not None
        action = "nearby_search" if use_proximity else "manual_area_search"
        ephemeral_lat = float(lat) if use_proximity else None
        ephemeral_lon = float(lon) if use_proximity else None

        try:
            with self.engine.begin() as db:
                if self.outcomes_enabled:
                    db.execute(text("SET LOCAL caredesk.outcomes = 'on'"))
                snapshot = db.scalar(
                    text("SELECT local_discovery_published_snapshot(:visit_date, :req, :action)"),
                    {"visit_date": visit_date, "req": request_id, "action": action},
                )
            cards, ratings_available, effective_date = _project_local_cards(
                snapshot,
                locale=locale,
                governorate=governorate,
                area=area,
                insurance_code=insurance_code,
                min_rating=min_rating,
                ephemeral_lat=ephemeral_lat,
                ephemeral_lon=ephemeral_lon,
                radius_km=radius_km,
            )
            return {
                "mode": "nearby" if use_proximity else "manual_area",
                "location_retained": False,
                "ratings_available": ratings_available,
                "visit_date": effective_date,
                "coverage_disclaimer": COVERAGE_DISCLAIMER["ar" if locale == "ar-EG" else "en"],
                "items": cards,
            }
        except LocalDiscoveryError as exc:
            self._deny(action, exc.code, actor)
            raise
        except SQLAlchemyError as exc:
            err = _translate_db_error(exc)
            self._deny(action, err.code, actor)
            raise err from None
        finally:
            # Explicitly clear ephemeral local references.
            ephemeral_lat = None
            ephemeral_lon = None

    def local_doctors(
        self,
        *,
        governorate: str,
        area: str,
        insurance_code: str,
        visit_date: date | None,
        min_rating: float | None,
        request_id: str,
        locale: str,
    ) -> dict:
        actor = Caller(None, None, None, request_id)
        try:
            with self.engine.begin() as db:
                if self.outcomes_enabled:
                    db.execute(text("SET LOCAL caredesk.outcomes = 'on'"))
                snapshot = db.scalar(
                    text("SELECT local_discovery_published_snapshot(:visit_date, :req, 'local_doctors_search')"),
                    {"visit_date": visit_date, "req": request_id},
                )
            cards, ratings_available, effective_date = _project_local_cards(
                snapshot,
                locale=locale,
                governorate=governorate,
                area=area,
                insurance_code=insurance_code,
                min_rating=min_rating,
            )
            return {
                "mode": "manual_area",
                "location_retained": False,
                "ratings_available": ratings_available,
                "visit_date": effective_date,
                "coverage_disclaimer": COVERAGE_DISCLAIMER["ar" if locale == "ar-EG" else "en"],
                "items": cards,
            }
        except LocalDiscoveryError as exc:
            self._deny("local_doctors_search", exc.code, actor)
            raise
        except SQLAlchemyError as exc:
            err = _translate_db_error(exc)
            self._deny("local_doctors_search", err.code, actor)
            raise err from None

    def doctor_reviews(self, doctor_id: UUID, request_id: str) -> dict:
        actor = Caller(None, None, None, request_id)
        try:
            with self.engine.begin() as db:
                if self.outcomes_enabled:
                    db.execute(text("SET LOCAL caredesk.outcomes = 'on'"))
                return db.scalar(
                    text("SELECT local_discovery_doctor_reviews(:doctor_id, :req)"),
                    {"doctor_id": doctor_id, "req": request_id},
                )
        except SQLAlchemyError as exc:
            err = _translate_db_error(exc)
            self._deny("doctor_reviews_read", err.code, actor)
            raise err from None

    def manage_branch_insurance(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        payload: dict,
        expected_version: int | None,
        actor: Caller,
    ) -> dict:
        action = "branch_insurance_end" if payload.get("branch_insurance_id") else "branch_insurance_create"
        try:
            with self.engine.begin() as db:
                self._authorize_write(db, actor)
                result = db.scalar(
                    text("""
                        SELECT local_discovery_upsert_branch_insurance(
                            :clinic, :branch, CAST(:payload AS jsonb), :expected_version, :req
                        )
                    """),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "payload": json.dumps(payload),
                        "expected_version": expected_version,
                        "req": actor.request_id,
                    },
                )
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise LocalDiscoveryError("unauthorized")
                return result
        except LocalDiscoveryError as exc:
            self._deny(action, exc.code, actor)
            raise
        except SQLAlchemyError as exc:
            err = _translate_db_error(exc)
            self._deny(action, err.code, actor)
            raise err from None

    def update_branch_coordinates(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        lat: Decimal | None,
        lon: Decimal | None,
        expected_version: int,
        actor: Caller,
    ) -> dict:
        try:
            with self.engine.begin() as db:
                self._authorize_write(db, actor)
                result = db.scalar(
                    text("""
                        SELECT local_discovery_update_branch_coordinates(
                            :clinic, :branch, :lat, :lon, :expected_version, :req
                        )
                    """),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "lat": lat,
                        "lon": lon,
                        "expected_version": expected_version,
                        "req": actor.request_id,
                    },
                )
                if not db.scalar(text("SELECT identity_touch_session()")):
                    raise LocalDiscoveryError("unauthorized")
                return result
        except LocalDiscoveryError as exc:
            self._deny("branch_coordinates_update", exc.code, actor)
            raise
        except SQLAlchemyError as exc:
            err = _translate_db_error(exc)
            self._deny("branch_coordinates_update", err.code, actor)
            raise err from None
