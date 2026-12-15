"""Checks a bootstrap-static response before anything is built from it.

The run stops with SnapshotCheckError when the response is clearly broken. Problems that
leave the data usable, such as an unknown status code, are returned as warnings instead.
"""

from collections import Counter
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from fpl_assistant.collector.models import KNOWN_STATUSES, Event, PlayerSnapshot

MIN_PLAYERS = 500
MAX_ERRORS_SHOWN = 5


class SnapshotCheckError(Exception):
    """The response is broken in a way that makes the slim snapshot untrustworthy."""


@dataclass(frozen=True)
class CheckedSnapshot:
    players: tuple[PlayerSnapshot, ...]
    events: tuple[Event, ...]
    warnings: tuple[str, ...]


def check_snapshot(bootstrap: dict[str, Any]) -> CheckedSnapshot:
    """Validate players and gameweeks. Raise SnapshotCheckError if the data is unusable."""
    raw_players = bootstrap.get("elements")
    raw_events = bootstrap.get("events")
    if not isinstance(raw_players, list) or not isinstance(raw_events, list):
        raise SnapshotCheckError("Response has no 'elements' or 'events' list")

    if len(raw_players) < MIN_PLAYERS:
        raise SnapshotCheckError(
            f"Only {len(raw_players)} players returned (expected at least {MIN_PLAYERS}). "
            "FPL may be mid-update or the response may be truncated."
        )

    players, errors = _validate_all(PlayerSnapshot, raw_players)
    events, event_errors = _validate_all(Event, raw_events)
    errors += event_errors
    if errors:
        shown = "; ".join(errors[:MAX_ERRORS_SHOWN])
        raise SnapshotCheckError(f"{len(errors)} records failed validation. First: {shown}")

    if all(p.chance_of_playing_next_round is None for p in players):
        raise SnapshotCheckError(
            "chance_of_playing_next_round is null for every player; "
            "the field may have been renamed or emptied"
        )

    unknown = Counter(p.status for p in players if p.status not in KNOWN_STATUSES)
    warnings = tuple(
        f"Unknown status code '{code}' on {count} players" for code, count in unknown.items()
    )
    return CheckedSnapshot(players=tuple(players), events=tuple(events), warnings=warnings)


def _validate_all[M: (PlayerSnapshot, Event)](
    model: type[M], records: list[Any]
) -> tuple[list[M], list[str]]:
    """Validate every record, collecting all errors instead of stopping at the first."""
    valid: list[M] = []
    errors: list[str] = []
    for record in records:
        try:
            valid.append(model.model_validate(record))
        except ValidationError as error:
            record_id = record.get("id", "?") if isinstance(record, dict) else "?"
            fields = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
            errors.append(f"{model.__name__} id={record_id}: bad or missing {fields}")
    return valid, errors
