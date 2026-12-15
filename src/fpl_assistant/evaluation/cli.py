"""`uv run fpl-chatbot-sample`: draw this gameweek's chatbot sample and write it out.

Run on deadline morning, commit the output to the public repo, then ask the chatbot.
The output holds only our own selection (player names, clubs, groups) and the prompt.
FPL's flags and news stay in the private data repo (decision D5).
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from fpl_assistant.collector.checks import SnapshotCheckError, check_snapshot
from fpl_assistant.collector.fetch import FetchError, FplClient
from fpl_assistant.collector.schedule import finished_gameweeks, next_event
from fpl_assistant.evaluation.chatbot_sample import SampleError, draw_sample, prompt_text
from fpl_assistant.evaluation.population import (
    POSITIONS,
    RECENT_GAMEWEEKS,
    Group,
    build_population,
    gameweeks_started,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draw the chatbot baseline sample.")
    parser.add_argument("--out-dir", type=Path, default=Path("predictions"))
    args = parser.parse_args(argv)

    now = datetime.now(UTC).replace(microsecond=0)
    try:
        with FplClient() as client:
            bootstrap = client.bootstrap()
            checked = check_snapshot(bootstrap)
            upcoming = next_event(checked.events, now)
            if upcoming is None:
                raise SampleError("No upcoming deadline found")
            recent = finished_gameweeks(checked.events)[-RECENT_GAMEWEEKS:]
            live = {gw: client.live(gw) for gw in recent}
    except (FetchError, SnapshotCheckError, SampleError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    population = build_population(checked.players, gameweeks_started(live))
    try:
        sample = draw_sample(population, upcoming.id)
    except SampleError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    team_names = {t["id"]: t["name"] for t in bootstrap.get("teams", [])}
    deadline_text = f"{upcoming.deadline_time:%d %B %Y %H:%M} UTC"
    out = args.out_dir / f"gw{upcoming.id:02d}"
    out.mkdir(parents=True, exist_ok=True)

    (out / "chatbot_prompt.md").write_text(
        prompt_text(sample, team_names, deadline_text) + "\n", encoding="utf-8"
    )
    (out / "chatbot_sample.csv").write_text(
        "player_id,web_name,club,position,group\n"
        + "".join(
            f"{m.player_id},{m.web_name},{team_names.get(m.team, '?')},"
            f"{POSITIONS[m.position]},{m.group}\n"
            for m in sample.players
        ),
        encoding="utf-8",
    )
    meta = {
        "gameweek": upcoming.id,
        "deadline_utc": upcoming.deadline_time.isoformat().replace("+00:00", "Z"),
        "drawn_at_utc": now.isoformat().replace("+00:00", "Z"),
        "seed": sample.seed,
        "recent_gameweeks_for_regulars": recent,
        "population_size": {
            "flagged": sum(m.group is Group.FLAGGED for m in population),
            "regular": sum(m.group is Group.REGULAR for m in population),
        },
        "notes": list(sample.notes),
    }
    (out / "sample_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(meta, indent=2))
    print(f"\nWrote {out}/chatbot_prompt.md, chatbot_sample.csv, sample_meta.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
