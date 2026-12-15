import pytest

from fpl_assistant.collector.checks import MIN_PLAYERS, SnapshotCheckError, check_snapshot
from tests.factories import make_bootstrap, make_player


def test_valid_response_passes(bootstrap):
    checked = check_snapshot(bootstrap)
    assert len(checked.players) == 600
    assert len(checked.events) == 3
    assert checked.warnings == ()


def test_too_few_players_fails():
    with pytest.raises(SnapshotCheckError, match="Only 10 players"):
        check_snapshot(make_bootstrap(n_players=10))


def test_exactly_the_minimum_passes():
    assert len(check_snapshot(make_bootstrap(n_players=MIN_PLAYERS)).players) == MIN_PLAYERS


def test_missing_field_fails_and_names_it(bootstrap):
    del bootstrap["elements"][5]["now_cost"]
    with pytest.raises(SnapshotCheckError, match="id=6: bad or missing now_cost"):
        check_snapshot(bootstrap)


def test_wrong_type_fails(bootstrap):
    bootstrap["elements"][2]["minutes"] = "lots"
    with pytest.raises(SnapshotCheckError, match="minutes"):
        check_snapshot(bootstrap)


def test_all_null_chance_of_playing_fails(bootstrap):
    for player in bootstrap["elements"]:
        player["chance_of_playing_next_round"] = None
    with pytest.raises(SnapshotCheckError, match="null for every player"):
        check_snapshot(bootstrap)


def test_missing_lists_fail():
    with pytest.raises(SnapshotCheckError, match="no 'elements'"):
        check_snapshot({"events": []})


def test_unknown_status_is_a_warning_not_an_error(bootstrap):
    bootstrap["elements"][3] = make_player(4, status="x")
    checked = check_snapshot(bootstrap)
    assert checked.warnings == ("Unknown status code 'x' on 1 players",)
