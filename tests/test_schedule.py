import pytest

from fpl_assistant.collector.models import Event
from fpl_assistant.collector.schedule import Reason, finished_gameweeks, next_event, plan
from tests.factories import EVENTS, utc

events = [Event.model_validate(e) for e in EVENTS]


def test_next_event_skips_passed_deadlines():
    assert next_event(events, utc("2026-12-13T09:00:00")).id == 3


def test_no_upcoming_deadline_returns_none():
    assert next_event(events, utc("2027-06-01T00:00:00")) is None


@pytest.mark.parametrize(
    ("now", "slim", "raw", "reason"),
    [
        ("2026-12-14T07:00:00", False, False, Reason.SKIP),  # far off, not a 6-hour mark
        ("2026-12-14T06:00:00", True, False, Reason.SCHEDULED),  # far off, 6-hour mark
        ("2026-12-15T00:00:00", True, True, Reason.SCHEDULED),  # daily raw at midnight UTC
        ("2026-12-18T15:00:00", True, False, Reason.NEAR_DEADLINE),  # 20 h before
        ("2026-12-19T09:00:00", True, True, Reason.PRE_DEADLINE),  # 2 h before
    ],
)
def test_plan_by_time_to_deadline(now, slim, raw, reason):
    decision = plan(utc(now), events)
    assert (decision.save_slim, decision.save_raw, decision.reason) == (slim, raw, reason)


def test_plan_reports_gameweek_and_hours():
    decision = plan(utc("2026-12-19T09:00:00"), events)
    assert decision.next_gw == 3
    assert decision.hours_to_deadline == 2.0


def test_force_saves_everything():
    decision = plan(utc("2026-12-14T07:00:00"), events, force=True)
    assert decision.save_slim and decision.save_raw and decision.reason == Reason.MANUAL


def test_finished_gameweeks_need_finished_and_checked():
    assert finished_gameweeks(events) == [1]
