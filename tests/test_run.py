import csv
import gzip

import pytest

from fpl_assistant.collector.checks import SnapshotCheckError
from fpl_assistant.collector.run import run
from tests.factories import make_bootstrap, utc


class FakeSource:
    def __init__(self, bootstrap):
        self._bootstrap = bootstrap
        self.calls: list[str] = []

    def bootstrap(self):
        self.calls.append("bootstrap")
        return self._bootstrap

    def live(self, gameweek):
        self.calls.append(f"live/{gameweek}")
        return {"elements": [{"id": 1, "stats": {"minutes": 90, "starts": 1}}]}

    def fixtures(self, gameweek):
        self.calls.append(f"fixtures/{gameweek}")
        return [{"id": 100, "event": gameweek}]


def no_pause(_):
    return None


def test_pre_deadline_run_saves_everything_and_backfills_results(tmp_path):
    source = FakeSource(make_bootstrap())
    result = run(source, tmp_path, utc("2026-12-19T09:00:00"), pause=no_pause)

    names = sorted(path.name for path in result.files_written)
    assert names == [
        "0900Z_bootstrap.json.gz",
        "0900Z_players.csv.gz",
        "gw01_fixtures.json.gz",
        "gw01_live.json.gz",
    ]
    with gzip.open(tmp_path / "snapshots/2026-12-19/0900Z_players.csv.gz", "rt") as handle:
        assert "Hamstring injury" in handle.read()


def test_results_are_fetched_only_once(tmp_path):
    source = FakeSource(make_bootstrap())
    run(source, tmp_path, utc("2026-12-19T09:00:00"), pause=no_pause)
    source.calls.clear()
    run(source, tmp_path, utc("2026-12-19T10:00:00"), pause=no_pause)
    assert source.calls == ["bootstrap"]


def test_skip_hour_writes_nothing(tmp_path):
    bootstrap = make_bootstrap()
    for event in bootstrap["events"]:
        event["finished"] = False
    result = run(FakeSource(bootstrap), tmp_path, utc("2026-12-14T07:00:00"), pause=no_pause)
    assert result.files_written == []
    assert not (tmp_path / "manifest.csv").exists()


def test_failed_check_keeps_raw_response_as_evidence(tmp_path):
    with pytest.raises(SnapshotCheckError):
        run(FakeSource(make_bootstrap(n_players=10)), tmp_path, utc("2026-12-14T07:00:00"))

    assert (tmp_path / "raw/2026-12-14/0700Z_bootstrap.json.gz").exists()
    assert not (tmp_path / "snapshots").exists()
    rows = list(csv.DictReader((tmp_path / "manifest.csv").open()))
    assert rows[0]["reason"] == "check_failed"


def test_manifest_records_each_save(tmp_path):
    source = FakeSource(make_bootstrap())
    run(source, tmp_path, utc("2026-12-19T09:00:00"), pause=no_pause)
    run(source, tmp_path, utc("2026-12-19T10:00:00"), pause=no_pause)
    rows = list(csv.DictReader((tmp_path / "manifest.csv").open()))
    assert [row["reason"] for row in rows] == ["pre_deadline", "pre_deadline"]
    assert rows[0]["next_gw"] == "3"
    assert rows[0]["deadline_utc"] == "2026-12-19T11:00:00Z"
