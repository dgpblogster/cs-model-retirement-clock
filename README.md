# cs-model-retirement-clock

Tells you how long the model behind a Copilot Studio agent has left.

Copilot Studio publishes a retirement date and a replacement for each model it is
withdrawing. Those dates are easy to miss: they sit in a table on a page you would only
open if you already suspected there was a problem. An agent shipped in August can be
running on a model with a published end date nobody mentioned when it shipped.

This reads the published dates and tells you which of your agents are on a clock. It is
meant to run in a build, so the build fails before a migration date does.

Companion to **Copilot Studio | Your Agent's Model Has an Expiry Date** on
[The Workbench](https://www.theworkbench.blog).

## What it needs

Python 3.8 or later. No packages, no network, no credentials. It never contacts
Copilot Studio, so it costs nothing to run and consumes no Copilot Credits.

## Use it

One model, named the way the **Build** tab shows it:

```
python modelclock.py "Claude Opus 5"
```

```
RETIRING  Claude Opus 5
          Retires 2027-02-15, 59 day(s) from now. Replacement: Claude Opus 5.5.
          Went GA 2026-08-07.
```

Everything the snapshot knows, soonest first:

```
python modelclock.py --all
```

Your own agents, which is the point of the thing:

```
python modelclock.py --file samples/agents.csv
```

The file is a CSV with a `model` column and, if you want the output labelled, an
`agent` column. Column order does not matter. Build it by opening each agent, selecting
the **Build** tab, and reading the **Model** list in the components panel.

Widen the window if you want more runway than the published notice period:

```
python modelclock.py --file samples/agents.csv --warn 90
```

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Nothing retires inside the warning window |
| 1 | An error: missing file, no `model` column, unreadable data |
| 2 | Something retires inside the window, or has retired already |
| 3 | A model name was not recognised |

Exit 2 is the one to wire into a build. **Exit 3 matters just as much** and is the one
people ignore: a name this tool does not know is usually a name that changed, which is
exactly the case you want to hear about. When both appear in one run, 3 wins, because an
unresolved name hides every other verdict.

The default window is 60 days, which matches the notice period Microsoft
[aims to give](https://learn.microsoft.com/microsoft-copilot-studio/agents-experience/authoring-agent-model-availability#general-model-lifecycle-guidance).
Aims to. Security, compliance, legal or capacity reasons can shorten it, and so can the
model provider retiring the model themselves.

## The data is a snapshot, not an authority

`models.json` holds the published tables as they read on the date in its `_source`
block. Microsoft changes them. The tool prints the capture date on every run and warns
when it is more than 30 days old.

**Re-read [the retirement lifecycle tables](https://learn.microsoft.com/microsoft-copilot-studio/agents-experience/authoring-agent-model-availability#model-retirement-lifecycle)
before you act on any date this prints.** Updating `models.json` is a five-minute job and
the file is laid out to make it obvious what to change.

One thing the published tables cannot tell you: whether your own agents get switched
automatically when a date arrives. That is in the notice sent to your tenant, not in the
documentation. The lifecycle table says to check your retirement notice, and there is no
way around that from here.

## Tests

```
python tests/run_tests.py
```

Eleven cases, covering each exit code, the warning-window boundary, a date that has
already passed, and the precedence rule between an unknown name and an expiring one.

## Contributions

Issues and pull requests are turned off. This repo accompanies a blog post and is kept
as the article describes it. If a date here is wrong, the Learn page is the one to
trust, and a note through the blog is welcome.
