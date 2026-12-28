from datetime import datetime, timezone

import pytest

from clinic_platform.scheduling.rules import CivilTimeError, resolve_local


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
