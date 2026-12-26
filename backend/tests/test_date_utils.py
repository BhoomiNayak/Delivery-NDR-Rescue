"""Tests for date resolution and validation."""
from datetime import date, timedelta
import pytest
from freezegun import freeze_time
from app.agent.date_utils import (
    resolve_offset, is_valid_date, valid_dates, today_ist, weekday_name,
    date_invalid_reason,
)


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)  # Monday IST
def test_offset_0_is_today():
    d = resolve_offset(0)
    assert d == date(2024, 3, 4)


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_offset_1_is_tomorrow():
    d = resolve_offset(1)
    assert d == date(2024, 3, 5)


@freeze_time("2024-03-09 10:00:00", tz_offset=5.5)  # Saturday
def test_sunday_returns_none():
    # Offset 1 from Saturday = Sunday
    d = resolve_offset(1)
    assert d is None


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_valid_dates_excludes_sunday():
    dates = valid_dates()
    for d in dates:
        assert d.weekday() != 6, f"{d} is a Sunday, should be excluded"


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_valid_dates_max_3_days():
    today = date(2024, 3, 4)
    dates = valid_dates()
    for d in dates:
        assert today <= d <= today + timedelta(days=3)


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_past_date_invalid():
    past = date(2024, 3, 3)
    assert not is_valid_date(past)


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_future_beyond_3_days_invalid():
    far_future = date(2024, 3, 8)
    assert not is_valid_date(far_future)


# ── Fix C + E: date_invalid_reason ───────────────────────────────────────────

@freeze_time("2024-03-09 10:00:00", tz_offset=5.5)  # Saturday
def test_reason_sunday():
    # offset 1 from Saturday = Sunday
    assert date_invalid_reason(1) == "sunday"


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)  # Monday
def test_reason_too_far():
    assert date_invalid_reason(5) == "too_far"
    assert date_invalid_reason(4) == "too_far"


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_reason_none_is_too_far():
    assert date_invalid_reason(None) == "too_far"


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_reason_ok():
    assert date_invalid_reason(0) == "ok"
    assert date_invalid_reason(1) == "ok"
    assert date_invalid_reason(2) == "ok"


@freeze_time("2024-03-04 10:00:00", tz_offset=5.5)
def test_reason_past():
    assert date_invalid_reason(-1) == "past"
