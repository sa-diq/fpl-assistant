"""Loads what scoring needs from the private data folder and the public predictions folder.

Data folder (a local clone of the private data repo, decision D5):
- the last slim snapshot saved before the deadline: what FPL said beforehand
- results for the gameweek: who started, and which clubs had a match (decision D18)
- results for the gameweeks before it: who counts as a regular (D16) and the start rate (D19)

Predictions folder (public repo): ChatGPT's answer as a CSV block (decision D23).
"""

import csv
import gzip
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import NoneType
from typing import Any, get_args

from fpl_assistant.collector.models import PlayerSnapshot

SNAPSHOT_NAME = re.compile(r"(\d{4})Z_players\.csv\.gz$")


class InputError(Exception):
    """A required input is missing or unreadable."""


def snapshot_time(path: Path) -> datetime:
    """Read the save time from a path like snapshots/2026-12-19/0907Z_players.csv.gz."""
    match = SNAPSHOT_NAME.search(path.name)
    if not match:
        raise InputError(f"Not a snapshot file name: {path}")
    day = datetime.strptime(path.parent.name, "%Y-%m-%d")
    return day.replace(hour=int(match[1][:2]), minute=int(match[1][2:]), tzinfo=UTC)


def last_snapshot_before(data_dir: Path, deadline: datetime) -> Path:
    """The most recent slim snapshot saved strictly before the deadline."""
    candidates = [
        p
        for p in (data_dir / "snapshots").glob("*/*_players.csv.gz")
        if snapshot_time(p) < deadline
    ]
    if not candidates:
        raise InputError(f"No snapshot saved before {deadline:%Y-%m-%d %H:%M} UTC")
    return max(candidates, key=snapshot_time)


def load_snapshot(path: Path) -> list[PlayerSnapshot]:
    """Read a slim snapshot back into validated players.

    CSV cannot tell null from empty text, so an empty cell becomes null only for fields that
    allow null (such as chance_of_playing_next_round); for text fields like news it stays "".
    """
    nullable = {
        name
        for name, field in PlayerSnapshot.model_fields.items()
        if NoneType in get_args(field.annotation)
    }
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [
        PlayerSnapshot.model_validate(
            {
                k: (None if v == "" and k in nullable else v)
                for k, v in row.items()
                if k in PlayerSnapshot.model_fields
            }
        )
        for row in rows
    ]


def load_json_gz(path: Path) -> Any:
    if not path.exists():
        raise InputError(f"Missing {path}")
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def load_live(data_dir: Path, gameweek: int) -> dict[str, Any]:
    return load_json_gz(data_dir / "results" / f"gw{gameweek:02d}_live.json.gz")


def load_fixtures(data_dir: Path, gameweek: int) -> list[dict[str, Any]]:
    return load_json_gz(data_dir / "results" / f"gw{gameweek:02d}_fixtures.json.gz")


def load_deadline(data_dir: Path, gameweek: int) -> datetime:
    """The gameweek's deadline, from the manifest's record of what FPL announced."""
    manifest = data_dir / "manifest.csv"
    if not manifest.exists():
        raise InputError(f"Missing {manifest}")
    with manifest.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("next_gw") == str(gameweek) and row.get("deadline_utc"):
                return datetime.fromisoformat(row["deadline_utc"].replace("Z", "+00:00"))
    raise InputError(f"No deadline for gameweek {gameweek} in {manifest}")


def parse_chatbot_csv(text: str) -> dict[int, dict[str, str]]:
    """Find the CSV block in ChatGPT's reply and return its rows keyed by player id.

    Tolerates a ```csv fence or none, extra spaces and a missing source column. Rows whose
    player_id is not a number are ignored and show up later as missing answers.
    """
    fenced = re.search(r"```(?:csv)?\s*\n(.*?)```", text, re.DOTALL)
    body = fenced[1] if fenced else text
    start = body.find("player_id")
    if start == -1:
        raise InputError("No 'player_id' header found in the chatbot answer")
    reader = csv.DictReader(io.StringIO(body[start:]), skipinitialspace=True)
    answers: dict[int, dict[str, str]] = {}
    for row in reader:
        raw_id = (row.get("player_id") or "").strip()
        if raw_id.isdigit():
            answers[int(raw_id)] = {k: (v or "").strip() for k, v in row.items() if k}
    return answers


def load_chatbot_answers(predictions_dir: Path, gameweek: int) -> dict[int, dict[str, str]] | None:
    """ChatGPT's answers for the gameweek, or None if it was not asked that week."""
    path = predictions_dir / f"gw{gameweek:02d}" / "chatbot_answer.md"
    if not path.exists():
        return None
    return parse_chatbot_csv(path.read_text(encoding="utf-8"))


def load_chatbot_sample_ids(predictions_dir: Path, gameweek: int) -> list[int]:
    path = predictions_dir / f"gw{gameweek:02d}" / "chatbot_sample.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return [int(row["player_id"]) for row in csv.DictReader(handle)]
