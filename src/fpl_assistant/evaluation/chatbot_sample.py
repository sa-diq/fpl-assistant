"""The 20 players a general chatbot is asked about each gameweek (decision D17).

Ten unflagged regulars, spread by position like an FPL squad, and ten doubtful players
(25 to 75 percent chance of playing), drawn at random. The seed is the gameweek number,
fixed here in code before any deadline, so nobody chooses the players and anyone can
repeat the draw from the same snapshot.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

from fpl_assistant.evaluation.population import Group, Member

REGULAR_QUOTA = {1: 2, 2: 3, 3: 3, 4: 2}  # GK, DEF, MID, FWD
DOUBTFUL_CHANCES = frozenset({25, 50, 75})
DOUBTFUL_TARGET = 10


class SampleError(Exception):
    """The population cannot fill the sample as designed."""


@dataclass(frozen=True)
class ChatbotSample:
    gameweek: int
    seed: int
    regulars: tuple[Member, ...]
    doubtful: tuple[Member, ...]
    notes: tuple[str, ...]

    @property
    def players(self) -> tuple[Member, ...]:
        return self.regulars + self.doubtful


def draw_sample(population: Sequence[Member], gameweek: int) -> ChatbotSample:
    """Draw the sample with the gameweek number as the seed."""
    seed = gameweek
    rng = random.Random(seed)
    # Sort before drawing so the result depends only on the data and the seed,
    # never on the order FPL happened to list the players.
    ordered = sorted(population, key=lambda m: m.player_id)
    notes: list[str] = []

    regulars: list[Member] = []
    for position, quota in REGULAR_QUOTA.items():
        pool = [m for m in ordered if m.group is Group.REGULAR and m.position == position]
        if len(pool) < quota:
            raise SampleError(f"Only {len(pool)} regulars in position {position}, need {quota}")
        regulars += rng.sample(pool, quota)

    doubtful_pool = [
        m for m in ordered if m.group is Group.FLAGGED and m.chance_next in DOUBTFUL_CHANCES
    ]
    if len(doubtful_pool) < DOUBTFUL_TARGET:
        notes.append(f"Only {len(doubtful_pool)} doubtful players this gameweek; all were included")
        doubtful = doubtful_pool
    else:
        doubtful = rng.sample(doubtful_pool, DOUBTFUL_TARGET)

    return ChatbotSample(
        gameweek=gameweek,
        seed=seed,
        regulars=tuple(regulars),
        doubtful=tuple(doubtful),
        notes=tuple(notes),
    )


def prompt_text(sample: ChatbotSample, team_names: dict[int, str], deadline_text: str) -> str:
    """The fixed question asked every gameweek. Only the player list and dates change.

    The answer is requested as a CSV block keyed by player id, so it can be scored by code
    without anyone retyping it (decision D23). The full reply is kept as evidence.
    """
    lines = [f"{m.player_id}: {m.web_name} ({team_names.get(m.team, '?')})" for m in sample.players]
    return "\n".join(
        [
            "For each Premier League player below, will he be in his club's starting "
            f"eleven for their next Premier League match (FPL Gameweek {sample.gameweek}, "
            f"deadline {deadline_text})?",
            "",
            "Search for the latest team news before answering. Give your answer as one CSV "
            "code block with exactly these columns:",
            "player_id,starts,probability,reason,source",
            "where player_id is the number before each name, starts is Yes or No, "
            "probability is your chance that he starts from 0 to 100, reason is one short "
            "line without commas, and source is a link. One row per player, in this order.",
            "",
            *lines,
        ]
    )
