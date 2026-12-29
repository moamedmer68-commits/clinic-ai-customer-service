"""Validate legacy occupancy and convert its approved local times."""

from datetime import UTC, datetime, timedelta
import re
from uuid import UUID
from zoneinfo import ZoneInfo

from deployment.rehearsal.people import patient_number, scope_values, stable_id


NAIVE_ISO_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?")


def local_start(row, explicit_offset: int | None) -> tuple[datetime, datetime, int]:
    try:
        if row.source.backend == "csv":
            original = row.values["date_slot"]
            if not isinstance(original, str):
                raise ValueError
            wall = datetime.strptime(original, "%d-%m-%Y %H:%M")
            if wall.strftime("%d-%m-%Y %H:%M") != original:
                raise ValueError
        else:
            raw = row.values["starts_at"]
            if not isinstance(raw, str) or not NAIVE_ISO_TIMESTAMP.fullmatch(raw):
                raise ValueError
            wall = datetime.fromisoformat(raw)
            if wall.tzinfo is not None:
                raise ValueError
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("invalid_date") from error
    zone = ZoneInfo(row.source.zone)
    possible = {}
    for fold in (0, 1):
        local = wall.replace(tzinfo=zone, fold=fold)
        utc = local.astimezone(UTC)
        if utc.astimezone(zone).replace(tzinfo=None) == wall:
            possible[int(local.utcoffset().total_seconds() // 60)] = utc
    if not possible:
        raise ValueError("nonexistent_local_time")
    if explicit_offset is not None:
        if type(explicit_offset) is not int or explicit_offset not in possible:
            raise ValueError("invalid_offset")
        return wall, possible[explicit_offset], explicit_offset
    if len(possible) != 1:
        raise ValueError("ambiguous_local_time")
    offset, utc = next(iter(possible.items()))
    return wall, utc, offset


def occupancy(row) -> int | None:
    if row.source.backend != "csv":
        return patient_number(row.values.get("patient_id"))
    available = row.values.get("is_available")
    number = patient_number(row.values.get("patient_to_attend"))
    if available not in {"True", "False", "true", "false"} or (available.lower() == "true") != (number is None):
        raise ValueError("invalid_occupancy")
    return number


def potentially_occupied(row) -> bool:
    if row.source.backend == "csv":
        return row.values.get("patient_to_attend") not in (None, "") or str(row.values.get("is_available")).lower() != "true"
    return row.values.get("patient_id") is not None


def slot_record(row, rules: dict, assignment: dict, starts_at: datetime, offset: int, batch_id) -> dict:
    duration, before, after = (rules[key] for key in ("duration_minutes", "buffer_before_minutes", "buffer_after_minutes"))
    if any(type(value) is not int or not 0 <= value <= 1440 for value in (duration, before, after)) or not duration:
        raise ValueError("invalid_service")
    ends_at = starts_at + timedelta(minutes=duration)
    return {
        **scope_values(row.source, batch_id), "id": stable_id("slot_projection", row.source.installation, row.source.relation, row.key),
        "doctor_id": assignment["doctor_id"], "assignment_id": assignment["id"], "service_id": UUID(rules["id"]),
        "starts_at": starts_at, "ends_at": ends_at, "busy_from": starts_at - timedelta(minutes=before),
        "busy_until": ends_at + timedelta(minutes=after), "zone": row.source.zone, "offset_minutes": offset,
    }
