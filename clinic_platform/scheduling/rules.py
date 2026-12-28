"""Expand Cairo civil time into unambiguous, half-open offers."""

from datetime import date, datetime, time, timedelta, timezone
from itertools import groupby
from zoneinfo import ZoneInfo


ZONE = "Africa/Cairo"
HORIZON = 60
UTC = timezone.utc


class CivilTimeError(ValueError):
    def __init__(self, reason: str, offsets: tuple[str, ...] = (), field: str | None = None):
        super().__init__(reason)
        self.offsets = offsets
        self.field = field


def resolve_local(local: datetime, offset: str | None) -> datetime:
    if local.tzinfo is not None:
        raise CivilTimeError("invalid_local_time")
    zone = ZoneInfo(ZONE)
    candidates = {}
    for fold in (0, 1):
        instant = local.replace(tzinfo=zone, fold=fold)
        utc = instant.astimezone(UTC)
        if utc.astimezone(zone).replace(tzinfo=None) == local:
            raw = instant.strftime("%z")
            candidates[f"{raw[:3]}:{raw[3:]}"] = utc
    if not candidates:
        raise CivilTimeError("nonexistent_time")
    if offset is None:
        if len(candidates) != 1:
            raise CivilTimeError("ambiguous_time", tuple(sorted(candidates)))
        return next(iter(candidates.values()))
    if offset not in candidates:
        raise CivilTimeError("invalid_offset", tuple(sorted(candidates)))
    return candidates[offset]


def _wall(day: date, hour: time) -> datetime:
    return resolve_local(datetime.combine(day, hour), None)


def expand_windows(rules: list[dict], today: date, active_from: date, active_until: date | None):
    """Return UTC windows; omit dates whose rule endpoints cannot round-trip."""
    windows = []
    unresolved: set[date] = set()
    for offset in range(-1, HORIZON):
        local_day = today + timedelta(days=offset)
        for rule in rules:
            if local_day.isoweekday() != rule["weekday"] or local_day < date.fromisoformat(rule["valid_from"]):
                continue
            if rule.get("valid_until") and local_day >= date.fromisoformat(rule["valid_until"]):
                continue
            opens, closes = (time.fromisoformat(rule[name]) for name in ("opens", "closes"))
            following = local_day + timedelta(days=1)
            pieces = [(local_day, opens, local_day, closes)]
            if opens > closes:
                pieces = [(local_day, opens, following, time.min), (following, time.min, following, closes)]
            for start_day, start, end_day, end in pieces:
                if not today <= start_day < today + timedelta(days=HORIZON):
                    continue
                if start_day < active_from or (active_until and start_day >= active_until):
                    continue
                try:
                    a, b = _wall(start_day, start), _wall(end_day, end)
                except CivilTimeError:
                    unresolved.add(start_day)
                    continue
                if a < b:
                    windows.append((start_day, a, b))
    return sorted(windows), unresolved


def validate_windows(rules: list[dict]) -> None:
    """Reject weekly overlap over effective dates, including split overnight rules."""
    pieces = []
    for rule in rules:
        start_date = date.fromisoformat(rule["valid_from"])
        end_date = date.fromisoformat(rule["valid_until"]) if rule.get("valid_until") else date.max
        opens, closes = (time.fromisoformat(rule[name]) for name in ("opens", "closes"))
        if start_date >= end_date or opens == closes:
            raise CivilTimeError("invalid_hours")
        day = rule["weekday"]
        opening = (opens.hour * 60 + opens.minute) * 60 + opens.second + opens.microsecond / 1_000_000
        closing = (closes.hour * 60 + closes.minute) * 60 + closes.second + closes.microsecond / 1_000_000
        if opening < closing:
            pieces.append((day, start_date, end_date, opening, closing))
        else:
            pieces.append((day, start_date, end_date, opening, 86_400))
            if closing and start_date < date.max:
                shifted_end = end_date + timedelta(days=1) if end_date < date.max else date.max
                pieces.append((day % 7 + 1, start_date + timedelta(days=1), shifted_end, 0, closing))
    for index, (day, valid_from, valid_until, opens, closes) in enumerate(pieces):
        for other, lower, upper, start, end in pieces[index + 1:]:
            if day != other or not (opens < end and start < closes):
                continue
            first = max(valid_from, lower)
            delta = (day - first.isoweekday()) % 7
            if (min(valid_until, upper) - first).days > delta:
                raise CivilTimeError("overlapping_hours")


def available_windows(weekly, exceptions, today: date, unresolved: set[date]):
    """Closures outrank added hours. Unresolved local dates stay withheld."""
    events = []
    for _, start, end in weekly:
        events.extend(((start, 0, 1), (end, 0, -1)))
    for row in exceptions:
        start, end = (datetime.fromisoformat(row[key]) for key in ("starts_at", "ends_at"))
        rank = {"extra_hours": 1, "closure": 2, "emergency": 3}[row["kind"]]
        events.extend(((start, rank, 1), (end, rank, -1)))
    counts = [0, 0, 0, 0]
    opening = None
    for point, changes in groupby(sorted(events), key=lambda event: event[0]):
        for _, rank, count in changes:
            counts[rank] += count
        if sum(counts[:2]) and not sum(counts[2:]):
            if opening is None:
                opening = point
        elif opening is not None:
            if opening < point:
                yield from _split_by_date(opening, point, today, unresolved)
            opening = None


def _split_by_date(start, end, today: date, unresolved: set[date]):
    zone = ZoneInfo(ZONE)
    first = max(today, start.astimezone(zone).date())
    last = min(today + timedelta(days=HORIZON - 1), end.astimezone(zone).date())
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        if day in unresolved:
            continue
        try:
            lower = _wall(day, time.min) if day > start.astimezone(zone).date() else start
            upper = _wall(day + timedelta(days=1), time.min) if day < end.astimezone(zone).date() else end
        except CivilTimeError:
            continue
        if lower < upper:
            yield day, lower, upper


def compile_offers(context: dict, now: datetime) -> list[dict]:
    today = now.astimezone(ZoneInfo(ZONE)).date()
    active_from = date.fromisoformat(context["active_from"])
    active_until = date.fromisoformat(context["active_until"]) if context["active_until"] else None
    weekly, unresolved = expand_windows(context["rules"], today, active_from, active_until)
    windows = list(available_windows(weekly, context["exceptions"], today, unresolved))
    offers = []
    for service in context["services"]:
        before = timedelta(minutes=service["buffer_before"])
        after = timedelta(minutes=service["buffer_after"])
        length = timedelta(minutes=service["minutes"])
        for day, start, end in windows:
            if day < active_from or (active_until and day >= active_until):
                continue
            if service.get("window_start") and service.get("window_end"):
                try:
                    start = max(start, _wall(day, time.fromisoformat(service["window_start"])))
                    end = min(end, _wall(day, time.fromisoformat(service["window_end"])))
                except CivilTimeError:
                    continue
            begin = start + before
            while begin + length + after <= end:
                finish = begin + length
                if begin > now:
                    offers.append({"service_id": service["id"], "starts_at": begin, "ends_at": finish,
                                   "busy_from": begin - before, "busy_until": finish + after})
                begin = finish + after + before
    return offers
