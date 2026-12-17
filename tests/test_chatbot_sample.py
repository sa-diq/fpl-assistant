from collections import Counter

import pytest

from fpl_assistant.evaluation.chatbot_sample import (
    REGULAR_QUOTA,
    SampleError,
    draw_sample,
    prompt_text,
)
from fpl_assistant.evaluation.population import Group, Member


def member(player_id, position, group=Group.REGULAR, chance=None):
    return Member(player_id, f"P{player_id}", 1 + player_id % 20, position, group, chance)


def population(n_regular_per_position=10, n_doubtful=15):
    members = [
        member(pos * 100 + i, pos) for pos in (1, 2, 3, 4) for i in range(n_regular_per_position)
    ]
    members += [
        member(1000 + i, 1 + i % 4, Group.FLAGGED, (25, 50, 75)[i % 3]) for i in range(n_doubtful)
    ]
    members += [member(2000, 3, Group.FLAGGED, 0)]  # injured: not "doubtful", never sampled
    return members


def test_regulars_follow_the_position_quota():
    sample = draw_sample(population(), gameweek=16)
    assert Counter(m.position for m in sample.regulars) == Counter(REGULAR_QUOTA)


def test_ten_doubtful_players_with_25_to_75_percent():
    sample = draw_sample(population(), gameweek=16)
    assert len(sample.doubtful) == 10
    assert {m.chance_next for m in sample.doubtful} <= {25, 50, 75}


def test_same_gameweek_gives_the_same_players_whatever_the_input_order():
    first = draw_sample(population(), gameweek=16)
    second = draw_sample(list(reversed(population())), gameweek=16)
    assert first.players == second.players


def test_different_gameweek_gives_a_different_draw():
    assert draw_sample(population(), 16).players != draw_sample(population(), 17).players


def test_too_few_doubtful_players_takes_all_and_says_so():
    sample = draw_sample(population(n_doubtful=4), gameweek=16)
    assert len(sample.doubtful) == 4
    assert "Only 4 doubtful" in sample.notes[0]


def test_too_few_regulars_in_a_position_is_an_error():
    with pytest.raises(SampleError, match="position"):
        draw_sample(population(n_regular_per_position=1), gameweek=16)


def test_prompt_lists_every_player_with_club():
    sample = draw_sample(population(), gameweek=16)
    text = prompt_text(sample, {t: f"Club{t}" for t in range(1, 21)}, "19 December 2026 11:00 UTC")
    assert "Gameweek 16" in text
    assert "player_id,starts,probability,reason,source" in text
    player_lines = [line for line in text.splitlines() if line.split(":")[0].isdigit()]
    assert len(player_lines) == 20
