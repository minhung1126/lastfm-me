#!/usr/bin/env python3
"""Plan GitHub Releases for completed Last.fm calendar snapshots."""

from __future__ import annotations

import argparse
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from lastfm_me.release_calendar import (
    DEFAULT_TIMEZONE,
    ReleasePlan,
    current_local_date,
    due_releases,
    release_plan_json,
)


def parse_local_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} must use YYYY-MM-DD format"
        ) from exc


def append_github_output(path: Path, values: dict[str, str]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for name, value in values.items():
            if "\n" not in value:
                handle.write(f"{name}={value}\n")
                continue
            delimiter = f"LASTFM_{name.upper()}_EOF"
            handle.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", DEFAULT_TIMEZONE),
        help=f"IANA timezone for release boundaries. Defaults to {DEFAULT_TIMEZONE}.",
    )
    parser.add_argument(
        "--today",
        type=parse_local_date,
        default=None,
        help="Local date used to decide due releases. Defaults to today in --timezone.",
    )
    parser.add_argument(
        "--output",
        help="Write due releases as JSON to this path.",
    )
    parser.add_argument(
        "--github-output",
        default=os.environ.get("GITHUB_OUTPUT", ""),
        help="Append count and plan_path outputs for GitHub Actions.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print a human-readable release plan.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print due releases as JSON.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    today = args.today
    if today is None:
        env_today = os.environ.get("LASTFM_RELEASE_TODAY", "").strip()
        today = parse_local_date(env_today) if env_today else current_local_date(args.timezone)

    plans = due_releases(today=today, timezone_name=args.timezone)
    plan_json = release_plan_json(plans)
    output_path = Path(args.output).resolve() if args.output else None

    if output_path is not None:
        output_path.write_text(plan_json + "\n", encoding="utf-8", newline="\n")

    if args.github_output:
        append_github_output(
            Path(args.github_output),
            {
                "count": str(len(plans)),
                "plan_path": str(output_path) if output_path is not None else "",
            },
        )

    if args.json:
        print(plan_json)
    elif args.dry_run:
        if not plans:
            print(f"No calendar releases are due for {today.isoformat()} ({args.timezone}).")
        for plan in plans:
            print(f"Would create {plan.tag}: {plan.title}")
    elif output_path is not None:
        print(f"Planned {len(plans)} calendar releases in {output_path}.")
    else:
        print(f"Planned {len(plans)} calendar releases.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
