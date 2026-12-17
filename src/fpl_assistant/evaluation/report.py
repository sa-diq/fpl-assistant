"""Builds the Gate 0 results page: aggregate numbers only, no FPL player data (decision D5).

The go-ahead rule (decision D22) is applied in code, so the decision follows the rule
published before the results rather than a judgement made after seeing them.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from fpl_assistant.evaluation.population import Group
from fpl_assistant.evaluation.scoring import (
    Estimate,
    Scored,
    accuracy,
    bootstrap,
    brier,
    in_group,
    non_starters_missed,
    pairs_for,
)

ROTATION_THRESHOLD = 0.10  # D22 test 1: share of unflagged regulars who do not start


@dataclass(frozen=True)
class GateDecision:
    rotation: Estimate
    rotation_passes: bool
    sources_usable: bool | None  # D22 test 2, answered by hand; None until recorded
    go_ahead: bool | None


def rotation_estimate(scored: Sequence[Scored]) -> Estimate:
    regulars = in_group(scored, Group.REGULAR)
    return bootstrap(regulars, lambda items: sum(not s.started for s in items) / len(items))


def gate_decision(scored: Sequence[Scored], sources_usable: bool | None) -> GateDecision:
    rotation = rotation_estimate(scored)
    passes = rotation.value is not None and rotation.value >= ROTATION_THRESHOLD
    go = None if sources_usable is None else (passes and sources_usable)
    return GateDecision(rotation, passes, sources_usable, go)


def _fmt(estimate: Estimate, percent: bool = False) -> str:
    if estimate.value is None:
        return "n/a"
    scale, unit, digits = (100, "%", 1) if percent else (1, "", 3)
    text = f"{estimate.value * scale:.{digits}f}{unit}"
    if estimate.low is not None:
        text += f" ({estimate.low * scale:.{digits}f} to {estimate.high * scale:.{digits}f})"
    return text + (" *directional*" if estimate.directional else "")


def _row(label: str, pairs: Sequence[tuple[float, bool]]) -> str:
    b = bootstrap(pairs, brier)
    a = bootstrap(pairs, accuracy)
    m = bootstrap(pairs, non_starters_missed)
    return f"| {label} | {b.n} | {_fmt(b)} | {_fmt(a, True)} | {_fmt(m, True)} |"


def results_markdown(
    gameweeks: Sequence[int],
    scored: Sequence[Scored],
    excluded: int,
    start_rates: dict[int, float],
    decision: GateDecision,
) -> str:
    gws = ", ".join(f"GW{g}" for g in gameweeks)
    rates = ", ".join(f"GW{g} {r:.1%}" for g, r in sorted(start_rates.items()))
    lines = [
        f"# Gate 0 results: {gws}",
        "",
        "Method fixed in advance: see `docs/gate0-plan.md`. Lower Brier is better. "
        "Brackets are bootstrap 95% intervals. *Directional* means fewer than 30 cases.",
        "",
        f"Players scored: {len(scored)}. Excluded because their club had no match: {excluded}. "
        f"Regulars' recent start rate used for the adjusted FPL version: {rates}.",
        "",
        "## All sources, by group",
        "",
        "| Source and group | n | Brier | Accuracy | Non-starters missed |",
        "|---|---|---|---|---|",
    ]
    for group, name in ((None, "all"), (Group.FLAGGED, "flagged"), (Group.REGULAR, "regulars")):
        subset = in_group(scored, group)
        lines.append(_row(f"FPL raw, {name}", pairs_for(subset, "fpl_raw")))
        lines.append(_row(f"FPL adjusted, {name}", pairs_for(subset, "fpl_adjusted")))

    sample = [s for s in scored if s.chatbot is not None]
    answered = [s for s in sample if s.chatbot.probability is not None]
    contradictions = sum(s.chatbot.contradiction for s in answered)
    lines += [
        "",
        "## ChatGPT vs FPL on the chatbot sample (same players)",
        "",
        "| Source | n | Brier | Accuracy | Non-starters missed |",
        "|---|---|---|---|---|",
        _row("ChatGPT", pairs_for(answered, "chatbot")),
        _row("FPL raw", pairs_for(answered, "fpl_raw")),
        _row("FPL adjusted", pairs_for(answered, "fpl_adjusted")),
        "",
        f"Coverage: ChatGPT answered {len(answered)} of {len(sample)} sampled players. "
        f"Answers whose Yes/No contradicted their own probability: {contradictions}.",
        "",
        "## Go-ahead rule (decision fixed before results)",
        "",
        f"1. Unflagged regulars who did not start: {_fmt(decision.rotation, True)}. "
        f"Threshold 10%: **{'passes' if decision.rotation_passes else 'fails'}**.",
        "2. Usable news source beyond FPL: "
        + {True: "**yes**", False: "**no**", None: "**not yet recorded**"}[decision.sources_usable]
        + ".",
        "",
        "**Decision: "
        + {
            True: "go ahead with the news reader as the main AI piece",
            False: "change course; the question-answering assistant becomes the main AI piece",
            None: "pending test 2",
        }[decision.go_ahead]
        + ".**",
        "",
        "Known bias recorded in advance: festive fixture congestion raises rotation, which may "
        "favour test 1. The rotation rate is re-checked in January.",
    ]
    return "\n".join(lines) + "\n"
