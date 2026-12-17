"""Decides what each run saves, based on time to the next deadline (decisions D2 and D21).

Runs arrive at irregular times: GitHub's scheduler ran 4 times in 44 hours when we first
measured it, and an outside trigger can be late too. So the rule never looks at the clock
hour. It asks how long ago the last save of each kind happened, and saves when that is
older than the interval for the current stage of the gameweek. The deadline itself is read
from FPL's data, because a fixed schedule cannot follow deadlines that move each week.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from fpl_assistant.collector.models import Event

NEAR_DEADLINE = timedelta(hours=24)
PRE_DEADLINE = timedelta(hours=3)

# How old the last save may be before a run saves again. Each is a little under the
# intended spacing, so a run that comes a few minutes early still counts.
SLIM_INTERVAL_FAR = timedelta(hours=5, minutes=30)  # aim: every 6 hours
SLIM_INTERVAL_NEAR = timedelta(minutes=50)  # aim: hourly in the last 24 hours
RAW_INTERVAL_FAR = timedelta(hours=23, minutes=30)  # aim: daily
RAW_INTERVAL_PRE = timedelta(minutes=50)  # aim: hourly in the last 3 hours


class Reason(StrEnum):
    MANUAL = "manual"
    PRE_DEADLINE = "pre_deadline"
    NEAR_DEADLINE = "near_deadline"
    SCHEDULED = "scheduled"
    SKIP = "skip"


@dataclass(frozen=True)
class Plan:
    save_slim: bool
    save_raw: bool
    next_gw: int | None
    deadline: datetime | None
    hours_to_deadline: float | None
    reason: Reason


def next_event(events: Iterable[Event], now: datetime) -> Event | None:
    """The first gameweek whose deadline is still in the future."""
    upcoming = [e for e in events if e.deadline_time > now]
    return min(upcoming, key=lambda e: e.deadline_time) if upcoming else None


def _due(last: datetime | None, now: datetime, interval: timedelta) -> bool:
    return last is None or now - last >= interval


def plan(
    now: datetime,
    events: Iterable[Event],
    last_slim: datetime | None = None,
    last_raw: datetime | None = None,
    force: bool = False,
) -> Plan:
    """Decide whether this run saves the slim snapshot, the raw response, or neither."""
    event = next_event(events, now)
    to_deadline = event.deadline_time - now if event else None
    near = to_deadline is not None and to_deadline <= NEAR_DEADLINE
    pre = to_deadline is not None and to_deadline <= PRE_DEADLINE

    slim_due = _due(last_slim, now, SLIM_INTERVAL_NEAR if near else SLIM_INTERVAL_FAR)
    raw_due = _due(last_raw, now, RAW_INTERVAL_PRE if pre else RAW_INTERVAL_FAR)
    save_slim = force or slim_due
    save_raw = force or raw_due

    if force:
        reason = Reason.MANUAL
    elif not (save_slim or save_raw):
        reason = Reason.SKIP
    elif pre:
        reason = Reason.PRE_DEADLINE
    elif near:
        reason = Reason.NEAR_DEADLINE
    else:
        reason = Reason.SCHEDULED

    return Plan(
        save_slim=save_slim,
        save_raw=save_raw,
        next_gw=event.id if event else None,
        deadline=event.deadline_time if event else None,
        hours_to_deadline=(
            round(to_deadline.total_seconds() / 3600, 2) if to_deadline is not None else None
        ),
        reason=reason,
    )


def finished_gameweeks(events: Iterable[Event]) -> list[int]:
    """Gameweeks whose results FPL has finalised."""
    return [e.id for e in events if e.finished and e.data_checked]
