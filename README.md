# RouteReceipt
### A bilingual switchboard that can explain why a call stopped at midnight

A workshop has a staffed overnight desk. A holiday starts at midnight. The same person calls one second apart and gets two different outcomes. Which rule caused the change?

| Local time in São Paulo | Staff available | Decision | Evidence consulted |
|---|---|---|---|
| Dec 24, 23:59:59 | Portuguese night desk | Transfer to night-pt | Clock, calendar, shift, queue |
| Dec 25, 00:00:00 | Same desk | Record a callback request | Clock, calendar |
| Same midnight, closure removed in memory | Same desk | Transfer to night-pt | Counterfactual using modified calendar |

**O que mudou à meia-noite?** O plantão continuou ativo, mas o feriado passou a ter prioridade. A demonstração confere as regras em inglês e português e mostra qual delas mudou a decisão.

All examples are fictional. This project runs locally, places no calls and uses no customer records.

## Try it

Use Node 22 or newer, npm, and Python 3.9+ with IANA time-zone data on macOS or Linux. Only the dependency installation requires internet.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python3 -I -B replay.py
```

Expected output includes these lines.

```text
PASS | 4 verified receipts | 15 routes | holiday counterfactual | citation swap rejected
2026-12-25T02:59:59Z night-pt clock+calendar+shift+queue
2026-12-25T03:00:00Z CALLBACK clock+calendar
```

The demo mounts [route.v5](route.v5) in a temporary home, starts the official Knolo MCP server over standard input and output, and searches for four distinct policy sections. A single exact document must come back for each. The runner checks the source text against each excerpt and links its object ID to the corresponding verified receipt. It reads the machine-readable DATA line from each matched source, then runs the decision tests.

A real shift receipt cannot justify the holiday decision. The last check deliberately swaps a valid shift receipt into the calendar slot and requires a rejection. The proof establishes which evidence came back. The case expectations test how the program applies it. The hypothetical open holiday never changes the published pack.

## Inspect the evidence

| Lookup | Source | Redacted query receipt |
|---|---|---|
| lanternclock | [Local time](files/clock.md) | [Clock](proof/clock.json) |
| lanterncalendar | [Exception coverage](files/calendar.md) | [Calendar](proof/calendar.json) |
| lanternshift | [Overnight duty](files/shift.md) | [Shift](proof/shift.json) |
| lanternqueue | [Language and availability](files/queue.md) | [Queue](proof/queue.json) |

[Recorded verification, citations and all 15 cases](proof/results.json) include empty vs. missing queues, the start and end of shifts, unknown languages, dates outside coverage, and timezone offsets.

```sh
./node_modules/.bin/knolo verify route.v5
./node_modules/.bin/knolo receipt verify proof/calendar.json --pack route.v5
./node_modules/.bin/knolo receipt cite proof/calendar.json --pack route.v5
```

| Image pin | Value |
|---|---|
| SHA-256 | `37bd459be3aa39d5e64e3d640e4d1d3f3b71af2903612c73c740f695babcbcfb` |
| State root | `sha256-ad9c9c2c3ac44d0009a78b7fb7c28c4aeeee8f5f9a9706e3ee7eccc5ed047888` |

## Reuse

Use [the four files](files/) as a starter policy for another fictional exercise. To build a separate edition, use an empty temporary home and the published Knolo Box CLI. Build only the files scope. New builds can produce different pins.

```sh
base="$PWD"
tmp="$(mktemp -d)"
mkdir -p "$tmp/skills" "$tmp/managed"
(
  export HOME="$tmp"
  export PATH="$base/node_modules/.bin:$PATH"
  knolo-box init --config "$tmp/box.json" --skills "$tmp/skills" --managed-skills "$tmp/managed" --files "$base/files" --agent publisher
  knolo-box build --config "$tmp/box.json"
  knolo-box export --config "$tmp/box.json" --out "$tmp/export" --scope files --license Apache-2.0
  knolo verify "$tmp/export/files.v5"
)
```

For a new edition in a fresh directory, copy the exported files.v5 as route.v5 and the generated policy.json from the temporary .knolo/box directory. Set PIN and STATE in replay.py to the new edition's values. With no proof directory present, run `python3 -I -B replay.py --record` to export new redacted receipts, then run the normal replay.

## Attribution

Original entry for [Knolo Open-Source Challenge, Lane 3](https://github.com/HiveForensics-AI/knolo-core/issues/294). Codex generated the example policies, code, tests, documentation and pack and ran the local checks. The fictional records are original. Source, examples and pack are offered under [Apache-2.0](LICENSE). The Knolo packages are separate dependencies and retain their respective licenses.
