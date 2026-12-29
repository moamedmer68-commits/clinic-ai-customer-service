"""Approved synthetic and live Feature 008 read-only SCH availability adapters."""

from datetime import date, datetime
from pathlib import Path
import json
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


CAIRO = ZoneInfo("Africa/Cairo")


class FixtureAvailability:
    """Local review adapter. Its results never enable public availability."""

    live = False

    def __init__(self, fixture: Path):
        data = json.loads(fixture.read_text(encoding="utf-8"))
        if data.get("scope") != "isolated-development-only" or data.get("synthetic") is not True:
            raise ValueError("Expected an approved synthetic schedule fixture")
        self.zone = ZoneInfo(data["zone"])
        self.times = {
            service: tuple(sorted(map(datetime.fromisoformat, instants)))
            for service, instants in data["services"].items()
        }
        if any(instant.tzinfo is None for values in self.times.values() for instant in values):
            raise ValueError("Fixture times require an explicit offset")

    def next_times(self, service_ids: tuple[str, ...], start: date | None, end: date | None) -> dict[str, str]:
        result = {}
        for service in service_ids:
            for instant in self.times.get(service, ()):
                day = instant.astimezone(self.zone).date()
                if (start is None or day >= start) and (end is None or day < end):
                    result[service] = instant.isoformat()
                    break
        return result


class LiveScheduleAvailability:
    """Read-only live Feature 008 adapter using the restricted PostgreSQL 16 SCH function."""

    live = True

    def __init__(self, engine: Engine, zone: ZoneInfo = CAIRO):
        self.engine = engine
        self.zone = zone

    def next_times(self, service_ids: tuple[str, ...], start: date | None, end: date | None) -> dict[str, str]:
        uuids: list[str] = []
        for raw in service_ids:
            try:
                uuids.append(str(UUID(str(raw))))
            except ValueError:
                continue
        if not uuids:
            return {}
        try:
            with self.engine.begin() as db:
                raw_times = db.scalar(
                    text("SELECT schedule_live_next_times(CAST(:services AS uuid[]), :start, :end)"),
                    {"services": uuids, "start": start, "end": end},
                )
        except SQLAlchemyError:
            raise RuntimeError("Schedule availability unavailable") from None
        if not isinstance(raw_times, dict):
            return {}
        return {
            service: datetime.fromisoformat(instant.replace("Z", "+00:00")).astimezone(self.zone).isoformat()
            for service, instant in raw_times.items()
            if isinstance(instant, str)
        }
