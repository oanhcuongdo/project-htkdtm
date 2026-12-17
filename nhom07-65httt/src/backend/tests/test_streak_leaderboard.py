"""Unit tests for UTC+7 learning streak calculation and leaderboard metrics."""

from datetime import date, datetime, timezone

from app.api.v1.dashboard import compute_streak_metrics, to_vn_date


def test_to_vn_date_shifts_utc_to_utc_plus_7():
    # 2026-12-15 18:30 UTC == 2026-12-16 01:30 UTC+7
    dt_utc = datetime(2026, 12, 15, 18, 30, 0)
    assert to_vn_date(dt_utc) == date(2026, 12, 16)

    # 2026-12-15 16:59 UTC == 2026-12-15 23:59 UTC+7
    dt_before_midnight_vn = datetime(2026, 12, 15, 16, 59, 0, tzinfo=timezone.utc)
    assert to_vn_date(dt_before_midnight_vn) == date(2026, 12, 15)


def test_compute_streak_consecutive_days_and_milestones():
    today_vn = date(2026, 12, 16)
    # Active for 7 consecutive days (Dec 10..Dec 16 VN time -> 03:00 UTC each day = 10:00 VN)
    timestamps = [datetime(2026, 12, d, 3, 0, 0) for d in range(10, 17)]
    # Add extra activity on Dec 16 so weekly_activities == 8
    timestamps.append(datetime(2026, 12, 16, 5, 0, 0))

    metrics = compute_streak_metrics(timestamps, today_vn=today_vn)

    assert metrics["current_streak"] == 7
    assert metrics["longest_streak"] == 7
    assert metrics["active_today"] is True
    assert metrics["today_count"] == 2
    assert metrics["weekly_activities"] == 8
    assert len(metrics["week_days"]) == 7
    assert all(day.active for day in metrics["week_days"])
    assert metrics["week_days"][-1].is_today is True

    unlocked_days = [m.days for m in metrics["milestones"] if m.unlocked]
    assert unlocked_days == [3, 7]


def test_compute_streak_preserves_streak_when_active_yesterday_only():
    today_vn = date(2026, 12, 16)
    # Active Dec 13, 14, 15 (not yet today Dec 16)
    timestamps = [datetime(2026, 12, d, 4, 0, 0) for d in (13, 14, 15)]

    metrics = compute_streak_metrics(timestamps, today_vn=today_vn)

    assert metrics["current_streak"] == 3
    assert metrics["longest_streak"] == 3
    assert metrics["active_today"] is False
    assert metrics["today_count"] == 0


def test_compute_streak_resets_after_missed_day_but_keeps_longest():
    today_vn = date(2026, 12, 16)
    # 4-day streak Dec 8..11, then gap on Dec 12..16
    timestamps = [datetime(2026, 12, d, 4, 0, 0) for d in (8, 9, 10, 11)]

    metrics = compute_streak_metrics(timestamps, today_vn=today_vn)

    assert metrics["current_streak"] == 0
    assert metrics["longest_streak"] == 4
    assert metrics["active_today"] is False
    assert metrics["weekly_activities"] == 2  # Dec 10 and Dec 11 fall within [Dec 10..Dec 16]
    assert metrics["milestones"][0].unlocked is True  # 3-day badge unlocked via longest_streak
