import gzip
from datetime import UTC, datetime

import pytest

from fpl_assistant.collector.checks import check_snapshot
from fpl_assistant.collector.storage import append_manifest, gzip_bytes, slim_csv
from fpl_assistant.evaluation.inputs import (
    InputError,
    last_snapshot_before,
    load_deadline,
    load_snapshot,
    parse_chatbot_csv,
)
from tests.factories import make_bootstrap

DEADLINE = datetime(2026, 12, 19, 11, 0, tzinfo=UTC)


def write_snapshot(data_dir, day, hhmm):
    players = check_snapshot(make_bootstrap()).players
    path = data_dir / "snapshots" / day / f"{hhmm}Z_players.csv.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip_bytes(slim_csv(players, f"{day}T{hhmm[:2]}:{hhmm[2:]}:00Z", 16)))
    return path


def test_last_snapshot_before_picks_latest_strictly_before_deadline(tmp_path):
    write_snapshot(tmp_path, "2026-12-18", "2307")
    best = write_snapshot(tmp_path, "2026-12-19", "1007")
    write_snapshot(tmp_path, "2026-12-19", "1100")  # at the deadline: too late
    write_snapshot(tmp_path, "2026-12-19", "1207")
    assert last_snapshot_before(tmp_path, DEADLINE) == best


def test_no_snapshot_before_deadline_is_an_error(tmp_path):
    write_snapshot(tmp_path, "2026-12-19", "1207")
    with pytest.raises(InputError, match="No snapshot"):
        last_snapshot_before(tmp_path, DEADLINE)


def test_snapshot_round_trip_keeps_nulls_and_numbers(tmp_path):
    path = write_snapshot(tmp_path, "2026-12-19", "1007")
    players = load_snapshot(path)
    assert len(players) == 600
    assert players[0].chance_of_playing_next_round == 75
    assert players[1].chance_of_playing_next_round is None
    assert players[0].ep_next == 2.5
    assert players[1].news == ""  # empty text stays text, not null


def test_deadline_comes_from_manifest(tmp_path):
    append_manifest(
        tmp_path / "manifest.csv",
        {"snapshot_utc": "x", "next_gw": 16, "deadline_utc": "2026-12-19T11:00:00Z"},
    )
    assert load_deadline(tmp_path, 16) == DEADLINE
    with pytest.raises(InputError):
        load_deadline(tmp_path, 17)


def test_parse_chatbot_csv_in_a_fenced_block_with_chatter_around_it():
    reply = """Here is the latest team news.

```csv
player_id,starts,probability,reason,source
384, Yes, 95, Ever-present in goal, https://example.com/a
19,No,30,Hamstring; late fitness test,https://example.com/b
Note,this row is not a player,,,
```
Let me know if you need more."""
    answers = parse_chatbot_csv(reply)
    assert set(answers) == {384, 19}
    assert answers[384]["starts"] == "Yes"
    assert answers[19]["probability"] == "30"


def test_parse_chatbot_csv_without_a_fence():
    answers = parse_chatbot_csv("player_id,starts,probability\n7,Yes,80\n")
    assert answers[7]["probability"] == "80"


def test_parse_chatbot_csv_without_header_is_an_error():
    with pytest.raises(InputError):
        parse_chatbot_csv("Salah will start.")


def test_gz_helper_reads_what_storage_writes(tmp_path):
    path = tmp_path / "x.json.gz"
    path.write_bytes(gzip.compress(b'{"a": 1}'))
    from fpl_assistant.evaluation.inputs import load_json_gz

    assert load_json_gz(path) == {"a": 1}
