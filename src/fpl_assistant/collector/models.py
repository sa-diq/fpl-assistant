"""The parts of FPL's data the collector keeps, and the types each part must have.

These models are the collector's definition of "required". A field typed
`X | None` with no default must still be present in the response, but may be null. FPL
sends some numbers as text (for example ep_next "4.2"); Pydantic converts them to floats.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

# Status codes seen on 15 Dec 2026. An unknown code is reported as a warning, not an
# error: the data is still worth saving, and missed data cannot be collected again.
KNOWN_STATUSES = frozenset({"a", "d", "i", "n", "s", "u"})


class PlayerSnapshot(BaseModel):
    """One player's availability, news, expected points and price at one moment."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    id: int
    web_name: str
    first_name: str
    second_name: str
    team: int
    element_type: int
    status: str
    news: str
    news_added: datetime | None
    chance_of_playing_next_round: int | None
    chance_of_playing_this_round: int | None
    ep_next: float | None
    ep_this: float | None
    now_cost: int
    form: float
    minutes: int
    starts: int
    selected_by_percent: float
    transfers_in_event: int
    transfers_out_event: int


class Event(BaseModel):
    """One gameweek: its deadline and whether FPL has finalised its results."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    id: int
    deadline_time: datetime
    finished: bool
    data_checked: bool


SLIM_FIELDS: tuple[str, ...] = tuple(PlayerSnapshot.model_fields)
