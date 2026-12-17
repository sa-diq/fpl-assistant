"""One collector run: fetch, check, decide what to save, save, log.

Order matters. The raw response is saved before the check, so that when a check fails
the evidence is kept and nothing collected in that run is lost (decisions D3 and D4).
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from fpl_assistant.collector import storage
from fpl_assistant.collector.checks import SnapshotCheckError, check_snapshot
from fpl_assistant.collector.models import Event
from fpl_assistant.collector.schedule import Plan, finished_gameweeks, plan


class Source(Protocol):
    def bootstrap(self) -> dict: ...
    def live(self, gameweek: int) -> dict: ...
    def fixtures(self, gameweek: int) -> list: ...


@dataclass
class RunResult:
    plan: Plan
    files_written: list[Path] = field(default_factory=list)
    warnings: tuple[str, ...] = ()


def run(
    source: Source,
    data_dir: Path,
    now: datetime,
    force: bool = False,
    pause: Callable[[float], None] = time.sleep,
) -> RunResult:
    """Run once. Raises SnapshotCheckError (after saving the raw response) if checks fail."""
    bootstrap = source.bootstrap()
    snapshot_utc = f"{now:%Y-%m-%dT%H:%M:%SZ}"

    try:
        checked = check_snapshot(bootstrap)
    except SnapshotCheckError:
        evidence = _save_json(storage.raw_path(data_dir, now), bootstrap)
        _log(data_dir, snapshot_utc, None, [evidence], "check_failed")
        raise

    last_slim, last_raw = storage.last_saves(data_dir / "manifest.csv")
    decision = plan(now, checked.events, last_slim, last_raw, force=force)
    result = RunResult(plan=decision, warnings=checked.warnings)

    if decision.save_raw:
        result.files_written.append(_save_json(storage.raw_path(data_dir, now), bootstrap))
    if decision.save_slim:
        slim = storage.slim_csv(checked.players, snapshot_utc, decision.next_gw)
        path = storage.snapshot_path(data_dir, now)
        result.files_written.append(storage.write_file(path, storage.gzip_bytes(slim)))

    result.files_written += _save_new_results(source, data_dir, checked.events, pause)

    if result.files_written:
        _log(data_dir, snapshot_utc, decision, result.files_written, decision.reason)
    return result


def _save_new_results(
    source: Source, data_dir: Path, events: tuple[Event, ...], pause: Callable[[float], None]
) -> list[Path]:
    """Save live stats and fixtures once for each finalised gameweek not yet on disk."""
    written: list[Path] = []
    for gameweek in finished_gameweeks(events):
        live_path, fixtures_path = storage.results_paths(data_dir, gameweek)
        if live_path.exists() and fixtures_path.exists():
            continue
        written.append(_save_json(live_path, source.live(gameweek)))
        written.append(_save_json(fixtures_path, source.fixtures(gameweek)))
        pause(1.0)  # be polite to the API between requests
    return written


def _save_json(path: Path, obj: object) -> Path:
    return storage.write_file(path, storage.gzip_bytes(storage.json_bytes(obj)))


def _log(
    data_dir: Path, snapshot_utc: str, decision: Plan | None, files: list[Path], reason: str
) -> None:
    storage.append_manifest(
        data_dir / "manifest.csv",
        {
            "snapshot_utc": snapshot_utc,
            "next_gw": decision.next_gw if decision else None,
            "deadline_utc": decision.deadline if decision else None,
            "hours_to_deadline": decision.hours_to_deadline if decision else None,
            "saved": ";".join(path.name for path in files),
            "reason": reason,
        },
    )
