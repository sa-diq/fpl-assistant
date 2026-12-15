"""Synthetic FPL-shaped data for tests (decision D6: no real FPL data in the repo)."""

from datetime import UTC, datetime
from typing import Any


def make_player(player_id: int = 1, **overrides: Any) -> dict[str, Any]:
    player = {
        "id": player_id,
        "web_name": f"Player{player_id}",
        "first_name": "Test",
        "second_name": f"Player{player_id}",
        "team": 1 + player_id % 20,
        "element_type": 1 + player_id % 4,
        "status": "a",
        "news": "",
        "news_added": None,
        "chance_of_playing_next_round": None,
        "chance_of_playing_this_round": None,
        "ep_next": "2.5",
        "ep_this": "2.0",
        "now_cost": 55,
        "form": "3.1",
        "minutes": 900,
        "starts": 10,
        "selected_by_percent": "4.2",
        "transfers_in_event": 100,
        "transfers_out_event": 50,
        "an_extra_field_we_ignore": "x",
    }
    player.update(overrides)
    return player


def make_events(*deadlines_and_state: tuple[str, bool, bool]) -> list[dict[str, Any]]:
    return [
        {"id": i, "deadline_time": deadline, "finished": finished, "data_checked": checked}
        for i, (deadline, finished, checked) in enumerate(deadlines_and_state, start=1)
    ]


EVENTS = make_events(
    ("2026-12-05T11:00:00Z", True, True),
    ("2026-12-12T11:00:00Z", False, False),
    ("2026-12-19T11:00:00Z", False, False),
)


def make_bootstrap(n_players: int = 600, events: list[dict] | None = None) -> dict[str, Any]:
    players = [make_player(i) for i in range(1, n_players + 1)]
    players[0] = make_player(
        1,
        status="d",
        news="Hamstring injury - 75% chance of playing",
        news_added="2026-12-14T09:30:00.123456Z",
        chance_of_playing_next_round=75,
    )
    return {"elements": players, "events": events if events is not None else EVENTS}


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)
