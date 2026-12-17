import pytest

from fpl_assistant.evaluation.population import Group, Member
from fpl_assistant.evaluation.report import gate_decision, results_markdown
from fpl_assistant.evaluation.scoring import (
    accuracy,
    bootstrap,
    brier,
    chatbot_probability,
    clubs_with_fixture,
    fpl_adjusted,
    fpl_raw,
    non_starters_missed,
    regular_start_rate,
    score_gameweek,
    started,
)


def member(pid, team=1, group=Group.REGULAR, chance=None, position=3):
    return Member(pid, f"P{pid}", team, position, group, chance)


def live(starter_ids, sub_ids=()):
    elements = [{"id": i, "stats": {"starts": 1, "minutes": 90}} for i in starter_ids]
    elements += [{"id": i, "stats": {"starts": 0, "minutes": 20}} for i in sub_ids]
    return {"elements": elements}


# ---------- outcomes ----------


def test_started_counts_starts_not_minutes():
    assert started(live([1, 2], sub_ids=[3])) == {1, 2}


def test_clubs_with_fixture_reads_both_sides():
    assert clubs_with_fixture([{"team_h": 1, "team_a": 2}, {"team_h": 5, "team_a": 9}]) == {
        1,
        2,
        5,
        9,
    }


# ---------- probabilities ----------


def test_fpl_raw_treats_no_flag_as_certain():
    assert fpl_raw(member(1, chance=None)) == 1.0
    assert fpl_raw(member(1, chance=75)) == 0.75


def test_fpl_adjusted_scales_by_start_rate():
    assert fpl_adjusted(member(1, chance=50), 0.8) == pytest.approx(0.4)


@pytest.mark.parametrize(
    ("answer", "prob", "contradiction"),
    [
        ({"starts": "Yes", "probability": "85"}, 0.85, False),
        ({"starts": "Yes", "probability": "40%"}, 0.40, True),
        ({"starts": "No", "probability": "70"}, 0.70, True),
        ({"starts": "No", "probability": ""}, 0.0, False),
        ({"starts": "yes", "probability": "n/a"}, 1.0, False),
        ({"starts": "unclear", "probability": ""}, None, False),
        (None, None, False),
    ],
)
def test_chatbot_probability_rules(answer, prob, contradiction):
    reading = chatbot_probability(answer)
    assert reading.probability == prob
    assert reading.contradiction is contradiction


def test_start_rate_is_measured_out_of_sample():
    # Player 1 starts every week. Player 2 starts weeks 1-4 only, then is dropped.
    lives = {g: live([1, 2] if g <= 4 else [1]) for g in range(1, 9)}
    # Rounds 5-8: regulars from the 4 weeks before each. Round 5: both regulars, 1 of 2 starts.
    # Round 6: both regulars (2 has 3 starts in weeks 2-5), 1 of 2. Round 7: both (2 starts in
    # 3-4), 1 of 2. Round 8: only player 1 (player 2 has 1 start in 4-7), 1 of 1.
    assert regular_start_rate(lives) == pytest.approx(4 / 7)


def test_start_rate_needs_enough_history():
    with pytest.raises(ValueError):
        regular_start_rate({1: live([1]), 2: live([1])})


# ---------- measures ----------


def test_brier_accuracy_and_misses_on_known_numbers():
    pairs = [(1.0, True), (1.0, False), (0.2, False), (0.6, True)]
    assert brier(pairs) == pytest.approx((0 + 1 + 0.04 + 0.16) / 4)
    assert accuracy(pairs) == 0.75
    assert non_starters_missed(pairs) == 0.5


def test_everyone_starts_rule_scores_well_on_accuracy_but_not_brier():
    pairs = [(1.0, True)] * 8 + [(1.0, False)] * 2
    honest = [(0.8, True)] * 8 + [(0.8, False)] * 2
    assert accuracy(pairs) == accuracy(honest) == 0.8
    assert brier(honest) < brier(pairs)


def test_bootstrap_is_reproducible_and_brackets_the_value():
    pairs = [(0.9, True)] * 20 + [(0.9, False)] * 5
    first, second = bootstrap(pairs, brier), bootstrap(pairs, brier)
    assert first == second
    assert first.low <= first.value <= first.high
    assert first.n == 25 and first.directional


def test_bootstrap_of_nothing():
    estimate = bootstrap([], brier)
    assert estimate.value is None and estimate.n == 0


# ---------- scoring a gameweek ----------


def test_score_gameweek_excludes_clubs_without_a_match_and_joins_chatbot():
    population = [member(1, team=1), member(2, team=1), member(3, team=7), member(4, team=2)]
    fixtures = [{"team_h": 1, "team_a": 2}]
    answers = {1: {"starts": "Yes", "probability": "90"}}
    scored, excluded = score_gameweek(16, population, live([1]), fixtures, 0.8, answers, [1, 2])
    assert excluded == 1
    by_id = {s.member.player_id: s for s in scored}
    assert by_id[1].started and not by_id[2].started
    assert by_id[1].chatbot.probability == 0.9
    assert by_id[2].chatbot.probability is None  # sampled but not answered
    assert by_id[4].chatbot is None  # not sampled


# ---------- go-ahead rule ----------


def _scored_with_rotation(non_starters, total=40):
    population = [member(i) for i in range(total)]
    starters = list(range(non_starters, total))
    scored, _ = score_gameweek(
        16, population, live(starters), [{"team_h": 1, "team_a": 2}], 0.8, None, []
    )
    return scored


def test_gate_passes_at_ten_percent_with_usable_sources():
    decision = gate_decision(_scored_with_rotation(4), sources_usable=True)
    assert decision.rotation.value == pytest.approx(0.10)
    assert decision.rotation_passes and decision.go_ahead is True


def test_gate_fails_below_ten_percent():
    decision = gate_decision(_scored_with_rotation(3), sources_usable=True)
    assert not decision.rotation_passes and decision.go_ahead is False


def test_gate_fails_without_usable_sources_even_with_rotation():
    assert gate_decision(_scored_with_rotation(10), sources_usable=False).go_ahead is False


def test_gate_is_pending_until_sources_recorded():
    assert gate_decision(_scored_with_rotation(10), sources_usable=None).go_ahead is None


def test_results_page_states_decision_and_has_no_player_names():
    scored = _scored_with_rotation(6)
    page = results_markdown([16, 17], scored, 3, {16: 0.81, 17: 0.79}, gate_decision(scored, True))
    assert "Gate 0 results: GW16, GW17" in page
    assert "go ahead with the news reader" in page
    assert "Excluded because their club had no match: 3" in page
    assert "P1" not in page
