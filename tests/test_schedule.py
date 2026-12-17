import pytest

from fpl_assistant.collector.models import Event
from fpl_assistant.collector.schedule import Reason, finished_gameweeks, next_event, plan
from tests.factories import EVENTS, utc

events = [Event.model_validate(e) for e in EVENTS]  # GW3 deadline: 2026-12-19 11:00 UTC


def test_next_event_skips_passed_deadlines():
    assert next_event(events, utc("2026-12-13T09:00:00")).id == 3


def test_no_upcoming_deadline_returns_none():
    assert next_event(events, utc("2027-06-01T00:00:00")) is None


def test_first_ever_run_saves_everything():
    decision = plan(utc("2026-12-14T07:23:00"), events)
    assert decision.save_slim and decision.save_raw


@pytest.mark.parametrize(
    ("now", "last_slim", "last_raw", "slim", "raw", "reason"),
    [
        # Far from the deadline: slim every 6 hours, raw daily, whatever the clock says.
        ("2026-12-14T17:58", "2026-12-14T12:10", "2026-12-14T00:06", True, False, Reason.SCHEDULED),
        ("2026-12-14T15:00", "2026-12-14T12:10", "2026-12-14T00:06", False, False, Reason.SKIP),
        ("2026-12-15T05:53", "2026-12-14T17:58", "2026-12-14T00:06", True, True, Reason.SCHEDULED),
        # Within 24 hours: slim hourly. Two triggers in the same hour save only once.
        (
            "2026-12-18T15:07",
            "2026-12-18T14:07",
            "2026-12-18T00:06",
            True,
            False,
            Reason.NEAR_DEADLINE,
        ),
        ("2026-12-18T15:20", "2026-12-18T15:07", "2026-12-18T00:06", False, False, Reason.SKIP),
        # Within 3 hours: raw hourly as well.
        (
            "2026-12-19T09:07",
            "2026-12-19T08:07",
            "2026-12-19T08:07",
            True,
            True,
            Reason.PRE_DEADLINE,
        ),
    ],
)
def test_save_depends_on_time_since_last_save(now, last_slim, last_raw, slim, raw, reason):
    decision = plan(utc(now), events, utc(last_slim), utc(last_raw))
    assert (decision.save_slim, decision.save_raw, decision.reason) == (slim, raw, reason)


def test_late_run_still_saves():
    """The bug found on 17 Dec: a run at 17:58 saved nothing because 17 is not a 6-hour mark."""
    decision = plan(utc("2026-12-16T17:58:00"), events, utc("2026-12-16T06:58:00"), None)
    assert decision.save_slim


def test_plan_reports_gameweek_and_hours():
    decision = plan(utc("2026-12-19T09:00:00"), events)
    assert decision.next_gw == 3
    assert decision.hours_to_deadline == 2.0


def test_force_saves_everything_even_right_after_a_save():
    last = utc("2026-12-14T07:00:00")
    decision = plan(utc("2026-12-14T07:05:00"), events, last, last, force=True)
    assert decision.save_slim and decision.save_raw and decision.reason == Reason.MANUAL


def test_finished_gameweeks_need_finished_and_checked():
    assert finished_gameweeks(events) == [1]
