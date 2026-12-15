"""Command-line entry: `uv run fpl-collect` or `uv run python -m fpl_assistant.collector`.

Exit code 0 means the run completed; 1 means a fetch or data check failed. On GitHub
Actions, warnings and errors are also printed as annotations so they show on the run page.
"""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from fpl_assistant.collector.checks import SnapshotCheckError
from fpl_assistant.collector.fetch import FetchError, FplClient
from fpl_assistant.collector.run import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect an FPL snapshot.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--force", action="store_true", help="save everything, ignore schedule")
    parser.add_argument("--now", help="pretend the time is this ISO 8601 UTC value (testing)")
    args = parser.parse_args(argv)

    now = datetime.fromisoformat(args.now) if args.now else datetime.now(UTC)
    now = now.astimezone(UTC).replace(second=0, microsecond=0)

    try:
        with FplClient() as client:
            result = run(client, args.data_dir, now, force=args.force)
    except (FetchError, SnapshotCheckError) as error:
        _annotate("error", str(error))
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    for warning in result.warnings:
        _annotate("warning", warning)
    print(
        json.dumps(
            {
                "reason": result.plan.reason,
                "next_gw": result.plan.next_gw,
                "hours_to_deadline": result.plan.hours_to_deadline,
                "files_written": [path.as_posix() for path in result.files_written],
                "warnings": list(result.warnings),
            }
        )
    )
    return 0


def _annotate(level: str, message: str) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::{level}::{message}")


if __name__ == "__main__":
    sys.exit(main())
