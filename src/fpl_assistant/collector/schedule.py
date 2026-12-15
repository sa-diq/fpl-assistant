"""Decides what each hourly run saves, based on time to the next deadline (decision D2).

GitHub wakes the collector every hour. This module reads the live deadline from FPL's data,
because a cron schedule cannot follow deadlines that move each week.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from fpl_assistant.collector.models import Event

SLIM_EVERY_HOURS = 6
NEAR_DEADLINE_HOURS = 24
PRE_DEADLINE_HOURS = 3
DAILY_RAW_HOUR_UTC = 0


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


def plan(now: datetime, events: Iterable[Event], force: bool = False) -> Plan:
    """Decide whether this run saves the slim snapshot, the raw response, or neither."""
    event = next_event(events, now)
    hours = (event.deadline_time - now).total_seconds() / 3600 if event else None

    near = hours is not None and hours <= NEAR_DEADLINE_HOURS
    pre = hours is not None and hours <= PRE_DEADLINE_HOURS
    on_slim_hour = now.hour % SLIM_EVERY_HOURS == 0
    on_daily_raw_hour = now.hour == DAILY_RAW_HOUR_UTC

    if force:
        reason = Reason.MANUAL
    elif pre:
        reason = Reason.PRE_DEADLINE
    elif near:
        reason = Reason.NEAR_DEADLINE
    elif on_slim_hour:
        reason = Reason.SCHEDULED
    else:
        reason = Reason.SKIP

    return Plan(
        save_slim=force or near or on_slim_hour,
        save_raw=force or pre or on_daily_raw_hour,
        next_gw=event.id if event else None,
        deadline=event.deadline_time if event else None,
        hours_to_deadline=round(hours, 2) if hours is not None else None,
        reason=reason,
    )


def finished_gameweeks(events: Iterable[Event]) -> list[int]:
    """Gameweeks whose results FPL has finalised."""
    return [e.id for e in events if e.finished and e.data_checked]
