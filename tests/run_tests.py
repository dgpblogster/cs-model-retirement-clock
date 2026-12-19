#!/usr/bin/env python3
"""Assert modelclock's exit codes and labels. Run: python tests/run_tests.py"""
import io, os, sys, contextlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import modelclock  # noqa: E402

FIXED = "2026-12-18"
SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")

CASES = [
    # (argv, expected exit, substrings that must appear)
    (["Claude Opus 5", "--today", FIXED], modelclock.EXIT_EXPIRING,
     ["RETIRING", "2027-02-15", "59 day", "Claude Opus 5.5"]),
    (["Claude Sonnet 4.6", "--today", FIXED], modelclock.EXIT_EXPIRING,
     ["RETIRING", "2027-02-01", "45 day"]),
    (["GPT-5 Chat", "--today", FIXED], modelclock.EXIT_EXPIRING,
     ["RETIRED", "2026-11-12", "FedRAMP"]),
    (["Claude Sonnet 5.5", "--today", FIXED], modelclock.EXIT_OK,
     ["ok", "No published retirement date"]),
    (["Claude Opus 5", "--today", FIXED, "--warn", "30"], modelclock.EXIT_OK,
     ["scheduled", "Nothing retires within 30 days"]),
    (["Claude Opus 5", "--today", "2027-03-01"], modelclock.EXIT_EXPIRING,
     ["RETIRED", "has passed"]),
    (["GPT-7 Nonexistent", "--today", FIXED], modelclock.EXIT_UNKNOWN,
     ["UNKNOWN", "not recognised"]),
    (["--file", os.path.join(SAMPLES, "agents.csv"), "--today", FIXED],
     modelclock.EXIT_EXPIRING,
     ["Store Operations Assistant", "Legacy Order Bot", "RETIRED", "RETIRING"]),
    (["--all", "--today", FIXED], modelclock.EXIT_EXPIRING,
     ["Mistral Large 4", "Grok 4.6"]),
    (["--file", os.path.join(SAMPLES, "nope.csv"), "--today", FIXED],
     modelclock.EXIT_ERROR, []),
]

def run(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = modelclock.main(argv)
    return code, out.getvalue() + err.getvalue()

def main():
    failures = []
    for argv, want_code, musts in CASES:
        code, text = run(argv)
        label = " ".join(argv)
        if code != want_code:
            failures.append(f"{label}\n    exit {code}, expected {want_code}")
            continue
        missing = [m for m in musts if m not in text]
        if missing:
            failures.append(f"{label}\n    missing from output: {missing}")
        else:
            print(f"PASS  exit {code}  {label}")

    # The unknown state must win over the expiring state: a name we cannot resolve
    # hides every other verdict in the same run, so it has to be the one reported.
    mixed = os.path.join(SAMPLES, "_mixed.csv")
    with open(mixed, "w", encoding="utf-8") as fh:
        fh.write("agent,model\nA,Claude Opus 5\nB,Totally Made Up Model\n")
    try:
        code, text = run(["--file", mixed, "--today", FIXED])
        if code != modelclock.EXIT_UNKNOWN:
            failures.append(f"precedence\n    exit {code}, expected {modelclock.EXIT_UNKNOWN}")
        elif "RETIRING" not in text or "UNKNOWN" not in text:
            failures.append("precedence\n    both rows should still be reported")
        else:
            print(f"PASS  exit {code}  unknown outranks expiring")
    finally:
        os.remove(mixed)

    print()
    if failures:
        print(f"{len(failures)} failure(s):")
        for f in failures:
            print("  FAIL  " + f)
        return 1
    print("All tests passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
