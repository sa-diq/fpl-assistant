"""Writes snapshots, raw responses, results and the manifest to disk (decision D3).

Files are gzipped with a fixed timestamp inside the archive, so identical data always
produces identical bytes and git records no false changes.
"""

import csv
import gzip
import io
import json
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from fpl_assistant.collector.models import SLIM_FIELDS, PlayerSnapshot

MANIFEST_FIELDS = (
    "snapshot_utc",
    "next_gw",
    "deadline_utc",
    "hours_to_deadline",
    "saved",
    "reason",
)


def gzip_bytes(data: bytes) -> bytes:
    return gzip.compress(data, mtime=0)


def json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def slim_csv(players: Iterable[PlayerSnapshot], snapshot_utc: str, next_gw: int | None) -> bytes:
    """One row per player, with the snapshot time and next gameweek on every row."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["snapshot_utc", "next_gw", *SLIM_FIELDS])
    for player in players:
        values = [_cell(getattr(player, field)) for field in SLIM_FIELDS]
        writer.writerow([snapshot_utc, "" if next_gw is None else next_gw, *values])
    return buffer.getvalue().encode("utf-8")


def write_file(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def append_manifest(path: Path, row: dict[str, Any]) -> None:
    is_new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        if is_new:
            writer.writeheader()
        writer.writerow({key: _cell(row.get(key)) for key in MANIFEST_FIELDS})


def last_saves(manifest: Path) -> tuple[datetime | None, datetime | None]:
    """When the last slim snapshot and the last raw response were saved, from the manifest.

    The manifest is the collector's own record, committed with the data, so this works the
    same on a laptop and on a fresh GitHub runner.
    """
    if not manifest.exists():
        return None, None
    last_slim: datetime | None = None
    last_raw: datetime | None = None
    with manifest.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            when = datetime.fromisoformat(row["snapshot_utc"].replace("Z", "+00:00"))
            saved = row.get("saved") or ""
            if "_players.csv.gz" in saved:
                last_slim = max(filter(None, (last_slim, when)))
            if "_bootstrap.json.gz" in saved:
                last_raw = max(filter(None, (last_raw, when)))
    return last_slim, last_raw


def snapshot_path(data_dir: Path, now: datetime) -> Path:
    return data_dir / "snapshots" / f"{now:%Y-%m-%d}" / f"{now:%H%M}Z_players.csv.gz"


def raw_path(data_dir: Path, now: datetime) -> Path:
    return data_dir / "raw" / f"{now:%Y-%m-%d}" / f"{now:%H%M}Z_bootstrap.json.gz"


def results_paths(data_dir: Path, gameweek: int) -> tuple[Path, Path]:
    folder = data_dir / "results"
    return folder / f"gw{gameweek:02d}_live.json.gz", folder / f"gw{gameweek:02d}_fixtures.json.gz"


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    return value
