"""`uv run fpl-score`: score FPL's flags and ChatGPT against who actually started.

Reads the private data folder (a local clone of the data repo) and the public predictions
folder, and writes an aggregate results page that is safe to publish (decision D5).
"""

import argparse
import sys
from pathlib import Path

from fpl_assistant.evaluation import inputs
from fpl_assistant.evaluation.population import (
    RECENT_GAMEWEEKS,
    build_population,
    gameweeks_started,
)
from fpl_assistant.evaluation.report import gate_decision, results_markdown
from fpl_assistant.evaluation.scoring import Scored, regular_start_rate, score_gameweek

RATE_ROUNDS = 4


def score(gameweek: int, data_dir: Path, predictions_dir: Path) -> tuple[list[Scored], int, float]:
    deadline = inputs.load_deadline(data_dir, gameweek)
    players = inputs.load_snapshot(inputs.last_snapshot_before(data_dir, deadline))

    history = range(gameweek - RECENT_GAMEWEEKS - RATE_ROUNDS, gameweek)
    lives = {g: inputs.load_live(data_dir, g) for g in history if g >= 1}
    recent = {g: lives[g] for g in range(gameweek - RECENT_GAMEWEEKS, gameweek)}
    population = build_population(players, gameweeks_started(recent))
    start_rate = regular_start_rate(lives, window=RECENT_GAMEWEEKS, rounds=RATE_ROUNDS)

    scored, excluded = score_gameweek(
        gameweek,
        population,
        inputs.load_live(data_dir, gameweek),
        inputs.load_fixtures(data_dir, gameweek),
        start_rate,
        inputs.load_chatbot_answers(predictions_dir, gameweek),
        inputs.load_chatbot_sample_ids(predictions_dir, gameweek),
    )
    return scored, excluded, start_rate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score Gate 0 for one or more gameweeks.")
    parser.add_argument("--gameweeks", type=int, nargs="+", required=True)
    parser.add_argument("--data-dir", type=Path, required=True, help="private data folder")
    parser.add_argument("--predictions-dir", type=Path, default=Path("predictions"))
    parser.add_argument(
        "--sources-usable",
        choices=["yes", "no"],
        help="Gate 0 test 2: is at least one news source beyond FPL usable?",
    )
    parser.add_argument("--out", type=Path, default=Path("predictions/gate0_results.md"))
    args = parser.parse_args(argv)

    all_scored: list[Scored] = []
    excluded_total = 0
    rates: dict[int, float] = {}
    try:
        for gameweek in args.gameweeks:
            scored, excluded, rate = score(gameweek, args.data_dir, args.predictions_dir)
            all_scored += scored
            excluded_total += excluded
            rates[gameweek] = rate
    except (inputs.InputError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    usable = None if args.sources_usable is None else args.sources_usable == "yes"
    decision = gate_decision(all_scored, usable)
    page = results_markdown(args.gameweeks, all_scored, excluded_total, rates, decision)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    print(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
