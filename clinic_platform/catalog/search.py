"""Public discovery filtering, relevance and revision-bound pagination."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Mapping
from datetime import date as CalendarDate, datetime, timedelta
import hashlib
import json
import re
import secrets
from threading import Lock
from time import monotonic
from typing import Literal, Protocol
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SearchError(Exception):
    pass


class AvailabilitySource(Protocol):
    """Read-only 008 adapter. Keys refer to eligible service IDs passed to the adapter."""

    live: bool

    def next_times(
        self, service_ids: tuple[str, ...], start: CalendarDate | None, end: CalendarDate | None,
    ) -> Mapping[str, str]: ...


_ARABIC_LETTERS = str.maketrans("أإآٱىةـ", "اااايه ")
_PRICE_FIELDS = ("min_fee", "max_fee")


def normalized(value: str) -> str:
    folded = unicodedata.normalize("NFKC", value).casefold().translate(_ARABIC_LETTERS)
    parts = []
    for char in folded:
        if unicodedata.category(char).startswith("M"):
            continue
        digit = unicodedata.decimal(char, None)
        parts.append(str(digit) if digit is not None else char if char.isalnum() else " ")
    return " ".join("".join(parts).split())


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str = Field(default="", max_length=160)
    specialty: str = Field(default="", max_length=64, pattern=r"^[a-z0-9_-]*$")
    governorate: str = Field(default="", max_length=64, pattern=r"^[a-z0-9_-]*$")
    area: str = Field(default="", max_length=64, pattern=r"^[a-z0-9_-]*$")
    gender: Literal["", "female", "male"] = ""
    min_fee: int | None = Field(default=None, ge=0, le=100_000_000)
    max_fee: int | None = Field(default=None, ge=0, le=100_000_000)
    date: CalendarDate | None = None
    date_from: CalendarDate | None = None
    date_until: CalendarDate | None = None
    sort: Literal["relevance", "price", "earliest"] = "relevance"
    limit: int = Field(default=20, ge=1, le=50)
    cursor: str | None = Field(default=None, max_length=100)

    @field_validator(*_PRICE_FIELDS, mode="before")
    @classmethod
    def decimal_digits(cls, value):
        if isinstance(value, str) and re.fullmatch(r"\d{1,9}", value.strip()):
            return int(value.strip())
        return value

    @model_validator(mode="after")
    def ranges(self):
        if self.min_fee is not None and self.max_fee is not None and self.min_fee > self.max_fee:
            raise ValueError("Invalid fee bounds")
        interval = self.date_from is not None or self.date_until is not None
        if interval:
            if self.date is not None or self.date_from is None or self.date_until is None:
                raise ValueError("Provide a date or both interval bounds")
            if not timedelta(0) < self.date_until - self.date_from <= timedelta(days=60):
                raise ValueError("Invalid date interval")
        if self.date == CalendarDate.max:
            raise ValueError("Invalid date")
        return self

    def interval(self) -> tuple[CalendarDate | None, CalendarDate | None]:
        if self.date is not None:
            return self.date, self.date + timedelta(days=1)
        return self.date_from, self.date_until


class Cursors:
    def __init__(self):
        self._rows: OrderedDict[str, tuple[float, str, str]] = OrderedDict()
        self._lock = Lock()

    def issue(self, binding: str, after: str) -> str:
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._rows[token] = monotonic() + 60, binding, after
            while len(self._rows) > 1024:
                self._rows.popitem(last=False)
        return token

    def read(self, token: str, binding: str) -> str:
        with self._lock:
            row = self._rows.get(token)
        if row is None or row[0] < monotonic() or row[1] != binding:
            raise SearchError("stale_cursor")
        return row[2]


def _matches_location(row: dict, query: Query) -> bool:
    return all(not value or (row.get(field) or {}).get("code") == value for field, value in (
        ("governorate", query.governorate), ("area", query.area),
    ))


def _words(labels: dict) -> set[str]:
    return {normalized(value) for key, value in labels.items() if key in ("ar", "en") and value}


def _relevance(row: dict, q: str, aliases: tuple[str, ...]) -> int | None:
    if not q:
        return 0
    names = _words(row["doctor"]) | _words(row["clinic"])
    specialty = set().union(*(_words(label) | {normalized(label["code"])} for label in row["specialties"]))
    localities = _words(row.get("area") or {}) | _words(row.get("governorate") or {}) | _words(row["branch"])
    for rank, candidates in enumerate((names, {normalized(alias) for alias in aliases}, specialty, localities)):
        if q in candidates:
            return rank
    words = set(q.split())
    for rank, candidates in enumerate((names, specialty, localities), start=4):
        if any(words <= set(candidate.split()) for candidate in candidates):
            return rank
    return None


def _instant(value: str | None) -> float:
    if not value:
        return float("inf")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Time zone is required")
    return parsed.timestamp()


class Catalog:
    def __init__(
        self,
        source: Callable[[], dict],
        *,
        approved_aliases: Mapping[str, tuple[str, ...]] | None = None,
        availability: AvailabilitySource | None = None,
    ):
        self.source = source
        self.approved_aliases = approved_aliases or {}
        self.availability = availability
        self.cursors = Cursors()

    @property
    def date_enabled(self) -> bool:
        return self.availability is not None and self.availability.live

    def _availability(self, cards: list[dict], query: Query) -> Mapping[str, str]:
        start, end = query.interval()
        requested = start is not None or query.sort == "earliest"
        if self.availability is None or not self.availability.live:
            if requested:
                raise SearchError("availability_unavailable")
            return {}
        try:
            times = self.availability.next_times(tuple(row["id"] for row in cards), start, end)
            for time in times.values():
                _instant(time)
            return times
        except (RuntimeError, ValueError, OSError):
            if requested:
                raise SearchError("availability_unavailable") from None
            return {}

    def _doctor_matches(self, cards: list[dict], query: Query) -> list[dict]:
        q = normalized(query.q)
        matches = []
        for row in cards:
            if not _matches_location(row, query):
                continue
            if query.specialty and all(label["code"] != query.specialty for label in row["specialties"]):
                continue
            if query.gender and row["gender"] != query.gender:
                continue
            fee = row["amount_minor"]
            if query.min_fee is not None and (fee is None or fee < query.min_fee):
                continue
            if query.max_fee is not None and (fee is None or fee > query.max_fee):
                continue
            score = _relevance(row, q, self.approved_aliases.get(row["doctor_id"], ()))
            if score is not None:
                matches.append((score, row))
        times = self._availability([row for _, row in matches], query)
        date_filtered = query.interval()[0] is not None

        def sort_key(item):
            score, row = item
            available = _instant(times.get(row["id"]))
            fee = row["amount_minor"] if row["amount_minor"] is not None else float("inf")
            if query.sort == "price":
                return fee, score, row["id"]
            if query.sort == "earliest":
                return available, score, row["id"]
            return score, available, row["id"]

        return [dict(row, next_time=times.get(row["id"])) for _, row in sorted(matches, key=sort_key)
                if not date_filtered or row["id"] in times]

    def _page(self, rows: list[dict], query: Query, locale: str, kind: str) -> dict:
        binding = hashlib.sha256(json.dumps(
            [kind, locale, query.model_dump(mode="json", exclude={"cursor"}), rows],
            sort_keys=True, separators=(",", ":"),
        ).encode()).hexdigest()
        start = 0
        if query.cursor:
            after = self.cursors.read(query.cursor, binding)
            start = next(index + 1 for index, row in enumerate(rows) if row["id"] == after)
        items = rows[start:start + query.limit]
        cursor = self.cursors.issue(binding, items[-1]["id"]) if len(rows) > start + len(items) else None
        return {"items": items, "next_cursor": cursor, "date_enabled": self.date_enabled}

    def list_doctors(self, query: Query, locale: str) -> dict:
        return self._page(self._doctor_matches(self.source()["cards"], query), query, locale, "doctors")

    def list_clinics(self, query: Query, locale: str) -> dict:
        data = self.source()
        matches = self._doctor_matches(data["cards"], query)
        rank = {}
        for index, row in enumerate(matches):
            rank.setdefault(row["clinic_id"], index)
        q = normalized(query.q)
        clinic_only = not any((query.specialty, query.gender, query.min_fee is not None,
                               query.max_fee is not None, query.interval()[0], query.sort != "relevance"))
        rows = [row for row in data["clinics"] if row["id"] in rank or (
            clinic_only and (not q or q in _words(row["name"])) and any(
                _matches_location(branch, query) for branch in row["branches"]
            )
        )]
        rows.sort(key=lambda row: (rank.get(row["id"], len(rank)), row["id"]))
        return self._page(rows, query, locale, "clinics")

    def detail(self, kind: Literal["doctors", "clinics"], ref: str) -> dict:
        data = self.source()
        if kind == "doctors":
            rows = [row for row in data["cards"] if row["doctor_id"] == ref]
            if rows:
                return {"id": ref, "name": rows[0]["doctor"], "offerings": self._doctor_matches(rows, Query())}
        else:
            clinic = next((item for item in data["clinics"] if item["id"] == ref or item["slug"] == ref), None)
            if clinic is not None:
                rows = [row for row in data["cards"] if row["clinic_id"] == clinic["id"]]
                return {**clinic, "offerings": self._doctor_matches(rows, Query())}
        raise SearchError("not_found")

    def comparison(self, refs: list[str]) -> dict:
        current = {row["id"]: row for row in self.source()["cards"]}
        rows = [current[ref] for ref in refs if ref in current]
        types = {(row["service_type"], row["currency"]) for row in rows}
        times = self._availability(rows, Query())
        return {"items": [dict(row, next_time=times.get(row["id"])) for row in rows], "omitted": len(refs) - len(rows),
                "comparable": len(rows) > 1 and len(types) == 1 and all(row["amount_minor"] is not None for row in rows)}

    def facets(self, kind: Literal["specializations", "areas", "governorates"]) -> list[dict]:
        data = self.source()
        if kind == "specializations":
            labels = [label for row in data["cards"] for label in row["specialties"]]
        else:
            field = "area" if kind == "areas" else "governorate"
            labels = [branch[field] for clinic in data["clinics"] for branch in clinic["branches"] if branch[field]]
        return list({label["code"]: label for label in labels}.values())
