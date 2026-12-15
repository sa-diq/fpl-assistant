"""Collects FPL snapshots before deadlines and results after each gameweek.

Reading order. Each module only uses the ones above it:

1. models.py    The shape of the data we keep: player fields and gameweek deadlines.
2. checks.py    Rejects broken responses before anything is built from them.
3. schedule.py  Decides, each hour, whether to save, based on the next deadline.
4. fetch.py     Gets JSON from FPL, retrying problems that usually pass.
5. storage.py   Writes the slim CSV, the raw response, results and the manifest.
6. run.py       One complete run: fetch, check, decide, save, log.
7. cli.py       The `fpl-collect` command that GitHub Actions calls.
"""
