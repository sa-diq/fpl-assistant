import pytest
from pydantic import ValidationError

from fpl_assistant.collector.models import PlayerSnapshot
from tests.factories import make_player


def test_numbers_sent_as_text_become_floats():
    player = PlayerSnapshot.model_validate(make_player(ep_next="4.2", form="0.0"))
    assert player.ep_next == 4.2
    assert player.form == 0.0


def test_null_is_allowed_where_typed_optional():
    player = PlayerSnapshot.model_validate(make_player(chance_of_playing_next_round=None))
    assert player.chance_of_playing_next_round is None


def test_missing_key_fails_even_when_null_would_be_allowed():
    record = make_player()
    del record["chance_of_playing_next_round"]
    with pytest.raises(ValidationError, match="chance_of_playing_next_round"):
        PlayerSnapshot.model_validate(record)


def test_extra_fields_are_ignored():
    player = PlayerSnapshot.model_validate(make_player())
    assert not hasattr(player, "an_extra_field_we_ignore")
