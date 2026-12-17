# FPL assistant

**Thesis:** I make AI answers checkable, so people know when to trust them and when not to.

Fantasy Premier League managers lose points every week by picking players who end up not playing, usually because there is no time to read the team news before the deadline. This project is building an assistant that predicts who will actually play, recommends transfers and a captain with the evidence behind each pick, and keeps a public, timestamped record of how often it is right.

**Status:** step 2 of the build. The data collector is written and tested; it is not yet running on a schedule.

## Collector

The collector saves FPL's player data before each deadline and the results after each gameweek, so predictions can later be checked against what happened.

- Triggered about once an hour; saves when the last save is older than 6 hours, or 1 hour within 24 hours of a deadline, plus the full response hourly within 3 hours of one. The rule uses time since the last save, not the clock, because scheduled runs arrive late or not at all
- Checks every response before using it: at least 500 players, every kept field present with the right type, and chance-of-playing not blank for everyone
- Keeps the full response even when a check fails, so nothing collected is lost
- Raw FPL data is stored in a separate private repository, because the Premier League's terms restrict redistributing it. This repository holds code and, later, the project's own predictions and results

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync                                    # install the locked environment
uv run pytest                              # tests (synthetic data only, no network)
uv run ruff check . && uv run ruff format --check .
uv run fpl-collect --force --data-dir data # one real run, saving everything
```

The collector's modules are meant to be read in order; the guide is at the top of `src/fpl_assistant/collector/__init__.py`.
