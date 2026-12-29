"""Approved synthetic input for exercising the read-only SCH port on fixtures."""

from datetime import date, datetime
from pathlib import Path
import json
from zoneinfo import ZoneInfo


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
