"""Allowlist discovery fields from the 006 publication authority."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.catalog.search import SearchError


# The locally approved synthetic 006 codes are listed explicitly. Unknown codes
# have no governorate facet until a reviewed taxonomy source assigns their parent.
_AREA_PARENTS = {
    "cairo-nasr": "cairo", "cairo-maadi": "cairo", "giza-dokki": "giza", "alex-smouha": "alexandria",
}
_GOVERNORATES = {
    "cairo": {"code": "cairo", "ar": "القاهرة", "en": "Cairo"},
    "giza": {"code": "giza", "ar": "الجيزة", "en": "Giza"},
    "alexandria": {"code": "alexandria", "ar": "الإسكندرية", "en": "Alexandria"},
}


def approved_aliases(path: str) -> dict[str, tuple[str, ...]]:
    """Load a local, explicitly approved alias set keyed by verified public doctor ID."""
    if not path:
        return {}
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Invalid approved alias file")
    aliases = {}
    for key, items in raw.items():
        identifier = str(UUID(key))
        if not isinstance(items, list) or len(items) > 20 or any(
            not isinstance(item, str) or not item.strip() or len(item) > 160 for item in items
        ):
            raise ValueError("Invalid approved alias file")
        aliases[identifier] = tuple(items)
    return aliases


def _strings(data, fields: tuple[str, ...], maximum: int = 200) -> dict[str, str]:
    if not isinstance(data, dict):
        return {}
    return {key: value for key in fields if isinstance(value := data.get(key), str) and 0 < len(value) <= maximum}


def _label(data) -> dict[str, str]:
    return _strings(data, ("ar", "en"))


def project(previews) -> dict:
    clinics = []
    cards = []
    for preview in previews:
        branches = []
        clinic_id = preview["clinic_id"]
        clinic_names = _label(preview["labels"])
        for branch in preview["branches"]:
            area = _strings(branch.get("area"), ("code", "ar", "en")) or None
            parent_code = _AREA_PARENTS.get(area["code"]) if area and "code" in area else None
            governorate = _GOVERNORATES.get(parent_code) if parent_code else None
            if area:
                area = dict(area, governorate=parent_code)
            branch_data = {
                "id": branch["id"], "name": _label(branch["labels"]), "area": area, "governorate": governorate,
                "tz": branch["tz"], "phone": branch["public_phone"],
                "address": _strings(branch["address"], ("street_ar", "street_en", "district_ar", "district_en")),
            }
            branches.append(branch_data)
            for doctor in branch["doctors"]:
                specialties = [_strings(item, ("code", "ar", "en")) for item in doctor["specializations"]]
                for service in doctor["services"]:
                    price = service.get("price") or {}
                    cards.append({
                        "id": service["service_id"], "doctor_id": doctor["doctor_id"], "doctor": _label(doctor["labels"]),
                        "clinic_id": clinic_id, "clinic": clinic_names, "branch_id": branch["id"],
                        "branch": branch_data["name"], "area": area, "governorate": governorate, "tz": branch["tz"],
                        "specialties": specialties, "gender": doctor.get("gender"),
                        "qualifications": [_strings(item, ("title", "institution")) for item in doctor["qualifications"]],
                        "service_type": service["consultation_type"], "service": _label(service["labels"]),
                        "minutes": service["minutes"], "amount_minor": price.get("amount_minor"),
                        "currency": price.get("currency"),
                    })
        clinics.append({"id": clinic_id, "slug": preview["slug"], "name": clinic_names, "branches": branches})
    return {"cards": cards, "clinics": clinics}


class DirectoryProjection:
    def __init__(self, engine: Engine):
        self.engine = engine

    def __call__(self) -> dict:
        try:
            with self.engine.connect().execution_options(isolation_level="REPEATABLE READ") as db:
                rows = db.scalars(text("SELECT catalog_current_previews()")).all()
                return project(rows)
        except (SQLAlchemyError, ValueError, KeyError, TypeError):
            raise SearchError("unavailable") from None
