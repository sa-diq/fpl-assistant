"""Who counts when we measure start predictions (decision D16).

The population is every regular starter plus every flagged player, minus anyone who has
left the club. Departed players and fringe squad members are left out because predicting
"won't start" for them is trivially right and would inflate any accuracy figure.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from fpl_assistant.collector.models import PlayerSnapshot

RECENT_GAMEWEEKS = 4
MIN_RECENT_STARTS = 2
EXCLUDED_STATUSES = frozenset({"u", "n"})  # left the club; not available to FPL
FLAGGED_STATUSES = frozenset({"d", "i", "s"})  # doubtful, injured, suspended
POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


class Group(StrEnum):
    FLAGGED = "flagged"
    REGULAR = "regular"


@dataclass(frozen=True)
class Member:
    player_id: int
    web_name: str
    team: int
    position: int
    group: Group
    chance_next: int | None


def gameweeks_started(live_by_gameweek: Mapping[int, Mapping[str, Any]]) -> dict[int, int]:
    """Count, per player, the gameweeks in which they started at least once.

    A double gameweek counts once: the question is whether a player is a regular starter,
    not how many matches his club played.
    """
    counts: dict[int, int] = {}
    for live in live_by_gameweek.values():
        for element in live.get("elements", []):
            if element.get("stats", {}).get("starts", 0) > 0:
                counts[element["id"]] = counts.get(element["id"], 0) + 1
    return counts


def is_flagged(player: PlayerSnapshot) -> bool:
    chance = player.chance_of_playing_next_round
    return player.status in FLAGGED_STATUSES or (chance is not None and chance < 100)


def build_population(
    players: Iterable[PlayerSnapshot], recent_starts: Mapping[int, int]
) -> list[Member]:
    """Regular starters plus flagged players, excluding departed ones. Flagged wins ties."""
    members: list[Member] = []
    for player in players:
        if player.status in EXCLUDED_STATUSES:
            continue
        if is_flagged(player):
            group = Group.FLAGGED
        elif recent_starts.get(player.id, 0) >= MIN_RECENT_STARTS:
            group = Group.REGULAR
        else:
            continue
        members.append(
            Member(
                player_id=player.id,
                web_name=player.web_name,
                team=player.team,
                position=player.element_type,
                group=group,
                chance_next=player.chance_of_playing_next_round,
            )
        )
    return members
