"""Turns each source into a probability of starting, and scores it (decisions D18 to D20).

Sources:
- FPL raw: chance of playing / 100; no flag counts as 1.0. What managers read.
- FPL adjusted: raw x the start rate regulars actually achieved recently. A fairer baseline.
- ChatGPT: its stated probability / 100 (only for the 20-player sample).

Measures, each with n and a bootstrap 95% interval:
- Brier score: mean of (probability - outcome) squared. 0 is perfect; lower is better.
- Accuracy: share right when 50% or more is read as "starts".
- Non-starters missed: of players who did not start, the share given 50% or more.
"""

import random
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from fpl_assistant.evaluation.population import Group, Member, gameweeks_started

BOOTSTRAP_SAMPLES = 2000
BOOTSTRAP_SEED = 20261219  # fixed before GW16 so the intervals can be reproduced exactly
MIN_N_FOR_CLAIMS = 30


# ---------- outcomes ----------


def clubs_with_fixture(fixtures: Iterable[Mapping[str, Any]]) -> set[int]:
    """Clubs that had at least one match assigned to the gameweek. Postponed matches are
    removed from a gameweek by FPL, so their clubs drop out here (decision D18)."""
    clubs: set[int] = set()
    for fixture in fixtures:
        clubs.update((fixture["team_h"], fixture["team_a"]))
    return clubs


def started(live: Mapping[str, Any]) -> set[int]:
    """Players with at least one start in the gameweek (a double gameweek counts once)."""
    return {e["id"] for e in live.get("elements", []) if e.get("stats", {}).get("starts", 0) > 0}


# ---------- probabilities ----------


def regular_start_rate(
    live_by_gameweek: Mapping[int, Mapping[str, Any]], window: int = 4, rounds: int = 4
) -> float:
    """How often regulars actually start, measured out of sample (decision D19).

    For each of the last `rounds` gameweeks, regulars are defined from the `window`
    gameweeks before it, then we check whether they started in it. Defining regulars and
    measuring them on the same gameweeks would overstate the rate, so the two never overlap.
    """
    gameweeks = sorted(live_by_gameweek)
    hits = total = 0
    for target in gameweeks[-rounds:]:
        before = [g for g in gameweeks if target - window <= g < target]
        if len(before) < window:
            continue
        counts = gameweeks_started({g: live_by_gameweek[g] for g in before})
        regulars = {pid for pid, n in counts.items() if n >= 2}
        starters = started(live_by_gameweek[target])
        hits += len(regulars & starters)
        total += len(regulars)
    if total == 0:
        raise ValueError("Not enough gameweeks of results to measure the start rate")
    return hits / total


def fpl_raw(member: Member) -> float:
    return 1.0 if member.chance_next is None else member.chance_next / 100


def fpl_adjusted(member: Member, start_rate: float) -> float:
    return fpl_raw(member) * start_rate


@dataclass(frozen=True)
class ChatbotReading:
    probability: float | None  # None: no usable answer
    contradiction: bool  # Yes/No disagrees with its own probability


def chatbot_probability(answer: Mapping[str, str] | None) -> ChatbotReading:
    """ChatGPT's answer as a probability, following decision D19's rules."""
    if not answer:
        return ChatbotReading(None, False)
    says = answer.get("starts", "").strip().lower()
    raw_prob = answer.get("probability", "").strip().rstrip("%")
    try:
        prob = min(max(float(raw_prob) / 100, 0.0), 1.0)
    except ValueError:
        prob = None
    if prob is not None:
        contradiction = (says == "yes" and prob < 0.5) or (says == "no" and prob >= 0.5)
        return ChatbotReading(prob, contradiction)
    if says in ("yes", "no"):
        return ChatbotReading(1.0 if says == "yes" else 0.0, False)
    return ChatbotReading(None, False)


# ---------- measures ----------


def brier(pairs: Sequence[tuple[float, bool]]) -> float:
    return sum((p - float(y)) ** 2 for p, y in pairs) / len(pairs)


def accuracy(pairs: Sequence[tuple[float, bool]]) -> float:
    return sum((p >= 0.5) == y for p, y in pairs) / len(pairs)


def non_starters_missed(pairs: Sequence[tuple[float, bool]]) -> float | None:
    """Of players who did not start, the share predicted to start. None if all started."""
    non_starters = [p for p, y in pairs if not y]
    return sum(p >= 0.5 for p in non_starters) / len(non_starters) if non_starters else None


@dataclass(frozen=True)
class Estimate:
    value: float | None
    low: float | None
    high: float | None
    n: int

    @property
    def directional(self) -> bool:
        """Fewer cases than the project's minimum for claiming a difference."""
        return self.n < MIN_N_FOR_CLAIMS


def bootstrap[T](items: Sequence[T], measure: Callable[[Sequence[T]], float | None]) -> Estimate:
    """The measure plus a 95% interval from resampling the items with replacement."""
    n = len(items)
    if n == 0:
        return Estimate(None, None, None, 0)
    value = measure(items)
    rng = random.Random(BOOTSTRAP_SEED)
    draws = [measure([items[rng.randrange(n)] for _ in range(n)]) for _ in range(BOOTSTRAP_SAMPLES)]
    draws = sorted(d for d in draws if d is not None)
    if not draws:
        return Estimate(value, None, None, n)
    low = draws[int(0.025 * (len(draws) - 1))]
    high = draws[int(0.975 * (len(draws) - 1))]
    return Estimate(value, low, high, n)


# ---------- one scored player ----------


@dataclass(frozen=True)
class Scored:
    gameweek: int
    member: Member
    started: bool
    fpl_raw: float
    fpl_adjusted: float
    chatbot: ChatbotReading | None  # None: not in the chatbot sample


def score_gameweek(
    gameweek: int,
    population: Sequence[Member],
    live: Mapping[str, Any],
    fixtures: Iterable[Mapping[str, Any]],
    start_rate: float,
    chatbot_answers: Mapping[int, Mapping[str, str]] | None,
    chatbot_ids: Iterable[int],
) -> tuple[list[Scored], int]:
    """Score every member whose club had a match. Returns the scored list and how many
    members were excluded because their club had no fixture."""
    clubs = clubs_with_fixture(fixtures)
    starters = started(live)
    sample = set(chatbot_ids)
    scored: list[Scored] = []
    excluded = 0
    for member in population:
        if member.team not in clubs:
            excluded += 1
            continue
        reading = None
        if member.player_id in sample:
            answer = (chatbot_answers or {}).get(member.player_id)
            reading = chatbot_probability(answer)
        scored.append(
            Scored(
                gameweek=gameweek,
                member=member,
                started=member.player_id in starters,
                fpl_raw=fpl_raw(member),
                fpl_adjusted=fpl_adjusted(member, start_rate),
                chatbot=reading,
            )
        )
    return scored, excluded


def pairs_for(scored: Iterable[Scored], source: str) -> list[tuple[float, bool]]:
    """(probability, started) pairs for one source, skipping missing chatbot answers."""
    out: list[tuple[float, bool]] = []
    for s in scored:
        if source == "fpl_raw":
            out.append((s.fpl_raw, s.started))
        elif source == "fpl_adjusted":
            out.append((s.fpl_adjusted, s.started))
        elif source == "chatbot" and s.chatbot and s.chatbot.probability is not None:
            out.append((s.chatbot.probability, s.started))
    return out


def in_group(scored: Iterable[Scored], group: Group | None) -> list[Scored]:
    return [s for s in scored if group is None or s.member.group is group]
