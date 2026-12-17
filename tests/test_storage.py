import csv
import gzip
import io

from fpl_assistant.collector.checks import check_snapshot
from fpl_assistant.collector.storage import append_manifest, gzip_bytes, last_saves, slim_csv
from tests.factories import make_bootstrap, utc


def test_slim_csv_has_header_and_one_row_per_player():
    players = check_snapshot(make_bootstrap()).players
    rows = list(csv.DictReader(io.StringIO(slim_csv(players, "2026-12-19T09:00:00Z", 3).decode())))
    assert len(rows) == 600
    first = rows[0]
    assert first["chance_of_playing_next_round"] == "75"
    assert first["news"].startswith("Hamstring")
    assert first["next_gw"] == "3"
    assert first["news_added"].endswith("Z")
    assert rows[1]["chance_of_playing_next_round"] == ""


def test_gzip_output_is_identical_for_identical_input():
    assert gzip_bytes(b"same data") == gzip_bytes(b"same data")
    assert gzip.decompress(gzip_bytes(b"same data")) == b"same data"


def test_manifest_writes_header_once(tmp_path):
    path = tmp_path / "manifest.csv"
    append_manifest(path, {"snapshot_utc": "a", "reason": "scheduled"})
    append_manifest(path, {"snapshot_utc": "b", "reason": "skip"})
    lines = path.read_text().splitlines()
    assert lines[0].startswith("snapshot_utc,")
    assert len(lines) == 3


def test_last_saves_reads_slim_and_raw_times_separately(tmp_path):
    path = tmp_path / "manifest.csv"
    append_manifest(
        path,
        {"snapshot_utc": "2026-12-16T00:06:00Z", "saved": "a_players.csv.gz;b_bootstrap.json.gz"},
    )
    append_manifest(path, {"snapshot_utc": "2026-12-16T06:58:00Z", "saved": "c_players.csv.gz"})
    append_manifest(path, {"snapshot_utc": "2026-12-16T07:00:00Z", "saved": "gw15_live.json.gz"})
    assert last_saves(path) == (utc("2026-12-16T06:58:00"), utc("2026-12-16T00:06:00"))


def test_last_saves_without_manifest(tmp_path):
    assert last_saves(tmp_path / "manifest.csv") == (None, None)
