from fpl_assistant.collector.models import PlayerSnapshot
from fpl_assistant.evaluation.population import Group, build_population, gameweeks_started
from tests.factories import make_player


def snapshot(player_id, **overrides):
    return PlayerSnapshot.model_validate(make_player(player_id, **overrides))


def live(*starters, doubles=()):
    elements = [{"id": pid, "stats": {"starts": 1}} for pid in starters]
    elements += [{"id": pid, "stats": {"starts": 2}} for pid in doubles]
    elements.append({"id": 999, "stats": {"starts": 0}})
    return {"elements": elements}


def test_gameweeks_started_counts_a_double_gameweek_once():
    counts = gameweeks_started({12: live(1, doubles=[2]), 13: live(1, 2)})
    assert counts == {1: 2, 2: 2}


def test_regular_needs_two_starts_in_recent_gameweeks():
    players = [snapshot(1), snapshot(2)]
    members = build_population(players, {1: 2, 2: 1})
    assert [(m.player_id, m.group) for m in members] == [(1, Group.REGULAR)]


def test_flagged_players_count_even_without_recent_starts():
    players = [snapshot(1, status="d", chance_of_playing_next_round=50)]
    assert build_population(players, {})[0].group is Group.FLAGGED


def test_flag_beats_regular_when_both_apply():
    players = [snapshot(1, status="i", chance_of_playing_next_round=0)]
    assert build_population(players, {1: 4})[0].group is Group.FLAGGED


def test_departed_players_are_excluded_even_if_they_started_recently():
    players = [snapshot(1, status="u", chance_of_playing_next_round=0)]
    assert build_population(players, {1: 4}) == []


def test_available_player_with_chance_below_100_counts_as_flagged():
    players = [snapshot(1, status="a", chance_of_playing_next_round=75)]
    assert build_population(players, {})[0].group is Group.FLAGGED
