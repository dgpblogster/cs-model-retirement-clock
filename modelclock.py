#!/usr/bin/env python3
"""
modelclock.py - how long the model behind your Copilot Studio agent has left.

Copilot Studio publishes retirement dates for its models. An agent you shipped in
August can be running on a model with a published end date you were never told about.
This reads the dates out of models.json and tells you which of your agents are on a
clock, so a build can fail before a migration date does.

Usage:
  python modelclock.py "Claude Opus 5"          one model
  python modelclock.py --all                    every model, soonest first
  python modelclock.py --file samples/agents.csv   an inventory of agent,model rows
  python modelclock.py --file x.csv --warn 90   widen the warning window

Exit codes:
  0  nothing inside the warning window
  1  an error: bad file, unreadable data, unknown column
  2  something retires inside the warning window, or is already retired
  3  a model name was not recognised at all

Exit 2 is the one to wire into a build. Exit 3 matters just as much and is easy to
miss: a name this tool does not know is a name that moved, and that is the case you
most want to hear about.
"""

import argparse
import csv
import datetime as dt
import json
import os
import sys

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_EXPIRING = 2
EXIT_UNKNOWN = 3

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA = os.path.join(HERE, "models.json")
DEFAULT_WARN_DAYS = 60


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def index(data):
    """One lookup of every model name we know, lowercased, pointing at its state."""
    out = {}
    for row in data.get("current", []):
        out[row["model"].lower()] = ("current", row)
    for row in data.get("retiring", []):
        out[row["model"].lower()] = ("retiring", row)
    for row in data.get("retired", []):
        out[row["model"].lower()] = ("retired", row)
    return out


def days_until(date_str, today):
    return (dt.date.fromisoformat(date_str) - today).days


def describe(name, state, row, today, warn_days):
    """Return (severity, line). Severity: 0 fine, 2 inside the window, 3 unknown."""
    if state is None:
        return EXIT_UNKNOWN, (
            f"UNKNOWN   {name}\n"
            f"          Not in this snapshot. Either the name is wrong, or the model "
            f"was added or renamed after the capture date. Check the Learn page."
        )

    if state == "retired":
        extra = row.get("exceptions")
        line = (
            f"RETIRED   {name}\n"
            f"          Retired {row['retired']}. Replacement: {row['replacement']}.\n"
            f"          Agents on this model may have been switched already."
        )
        if extra:
            line += f"\n          Exceptions: {extra}"
        return EXIT_EXPIRING, line

    if state == "retiring":
        left = days_until(row["retires"], today)
        if left < 0:
            head = f"RETIRED   {name}\n          The published date {row['retires']} has passed."
            return EXIT_EXPIRING, head + f"\n          Replacement: {row['replacement']}."
        severity = EXIT_EXPIRING if left <= warn_days else EXIT_OK
        label = "RETIRING" if severity == EXIT_EXPIRING else "scheduled"
        return severity, (
            f"{label:9} {name}\n"
            f"          Retires {row['retires']}, {left} day(s) from now. "
            f"Replacement: {row['replacement']}.\n"
            f"          Went GA {row.get('ga', 'unknown')}."
        )

    # current: no published end date, but the six-month policy still applies
    ga = row.get("ga")
    if ga:
        age = (today - dt.date.fromisoformat(ga)).days
        return EXIT_OK, (
            f"ok        {name}\n"
            f"          No published retirement date. GA {ga}, {age} day(s) ago."
        )
    return EXIT_OK, f"ok        {name}\n          No published retirement date."


def read_inventory(path):
    """Read agent,model rows. Accepts any column order; needs a 'model' column."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"{path} is empty.")
        cols = {c.strip().lower(): c for c in reader.fieldnames}
        if "model" not in cols:
            raise ValueError(
                f"{path} has no 'model' column. Found: {', '.join(reader.fieldnames)}. "
                f"Export agent and model from the Build tab into two columns."
            )
        agent_col = cols.get("agent") or cols.get("name")
        rows = []
        for r in reader:
            model = (r.get(cols["model"]) or "").strip()
            if not model:
                continue
            agent = (r.get(agent_col) or "").strip() if agent_col else ""
            rows.append((agent, model))
        return rows


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Report how long a Copilot Studio model has before it retires."
    )
    p.add_argument("model", nargs="?", help="a model name, as the Build tab shows it")
    p.add_argument("--all", action="store_true", help="report every model we know")
    p.add_argument("--file", help="CSV of your agents, with a 'model' column")
    p.add_argument("--warn", type=int, default=DEFAULT_WARN_DAYS,
                   help=f"warning window in days (default {DEFAULT_WARN_DAYS}, "
                        f"matching the published notice period)")
    p.add_argument("--data", default=DEFAULT_DATA, help="path to models.json")
    p.add_argument("--today", help="override today's date (ISO) for testing")
    args = p.parse_args(argv)

    if not (args.model or args.all or args.file):
        p.print_help()
        return EXIT_ERROR

    try:
        data = load(args.data)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read {args.data}: {exc}", file=sys.stderr)
        return EXIT_ERROR

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    known = index(data)
    src = data.get("_source", {})
    captured = src.get("captured", "unknown")
    stale = (today - dt.date.fromisoformat(captured)).days if captured != "unknown" else None

    targets = []
    if args.all:
        order = (
            [(r["model"], "retired") for r in data.get("retired", [])]
            + sorted(((r["model"], "retiring") for r in data.get("retiring", [])),
                     key=lambda t: known[t[0].lower()][1]["retires"])
            + [(r["model"], "current") for r in data.get("current", [])]
        )
        targets = [(None, m) for m, _ in order]
    elif args.file:
        try:
            targets = read_inventory(args.file)
        except (OSError, ValueError) as exc:
            print(f"{exc}", file=sys.stderr)
            return EXIT_ERROR
        if not targets:
            print(f"No model rows found in {args.file}.", file=sys.stderr)
            return EXIT_ERROR
    else:
        targets = [(None, args.model)]

    worst = EXIT_OK
    print(f"Model retirement snapshot captured {captured}. Today is {today}.")
    if stale is not None and stale > 30:
        print(f"WARNING: that snapshot is {stale} days old. Re-read the Learn page "
              f"before you act on any date below.")
    print()

    for agent, model in targets:
        state_row = known.get(model.lower())
        state, row = state_row if state_row else (None, None)
        severity, line = describe(model, state, row, today, args.warn)
        if agent:
            print(f"{line}\n          Agent: {agent}")
        else:
            print(line)
        print()
        # Unknown outranks expiring: a name we cannot resolve hides everything else.
        if severity == EXIT_UNKNOWN:
            worst = EXIT_UNKNOWN
        elif severity == EXIT_EXPIRING and worst != EXIT_UNKNOWN:
            worst = EXIT_EXPIRING

    if worst == EXIT_UNKNOWN:
        print("At least one model name was not recognised. Check it against the Learn page.")
    elif worst == EXIT_EXPIRING:
        print(f"At least one model retires within {args.warn} days, or has retired already.")
    else:
        print(f"Nothing retires within {args.warn} days.")
    return worst


if __name__ == "__main__":
    sys.exit(main())
