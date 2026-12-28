from datetime import date, datetime, timezone

import pytest

from clinic_platform.scheduling.rules import CivilTimeError, available_windows, resolve_local, validate_windows


def test_gap_and_invalid_offset_are_rejected():
    with pytest.raises(CivilTimeError, match="nonexistent_time"):
        resolve_local(datetime(2026, 4, 24, 0, 30), None)
    with pytest.raises(CivilTimeError, match="invalid_offset"):
        resolve_local(datetime(2026, 9, 15, 10), "+02:00")


def test_cairo_fold_requires_a_deliberate_offset():
    local = datetime(2026, 10, 29, 23, 30)
    with pytest.raises(CivilTimeError, match="ambiguous_time") as caught:
        resolve_local(local, None)
    assert caught.value.offsets == ("+02:00", "+03:00")
    assert resolve_local(local, "+02:00") == datetime(2026, 10, 29, 21, 30, tzinfo=timezone.utc)
    assert resolve_local(local, "+03:00") == datetime(2026, 10, 29, 20, 30, tzinfo=timezone.utc)


def test_ordinary_cairo_time_round_trips():
    assert resolve_local(datetime(2026, 9, 15, 10), None) == datetime(2026, 9, 15, 7, tzinfo=timezone.utc)


def test_closures_outrank_extra_and_ordinary_hours():
    day = date(2026, 9, 15)

    def instant(hour):
        return datetime(2026, 9, 15, hour, tzinfo=timezone.utc)

    def exception(kind, start, end):
        return {"kind": kind, "starts_at": instant(start).isoformat(), "ends_at": instant(end).isoformat()}

    weekly = [(day, instant(6), instant(9))]
    exceptions = [exception("extra_hours", 9, 12), exception("closure", 7, 11), exception("emergency", 6, 8)]
    assert list(available_windows(weekly, exceptions, day, set())) == [(day, instant(11), instant(12))]
    assert list(available_windows(weekly, exceptions, day, {day})) == []


def test_overnight_rule_cannot_overlap_following_local_day():
    rules = [dict(weekday=1, opens="23:00", closes="01:00", valid_from="2026-01-01"),
             dict(weekday=2, opens="00:30", closes="02:00", valid_from="2026-01-01")]
    with pytest.raises(CivilTimeError, match="overlapping_hours"):
        validate_windows(rules)
    rules[1]["opens"] = "01:00"
    validate_windows(rules)
