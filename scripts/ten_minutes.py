#!/usr/bin/env python3
"""Ten minutes of the imported save against ten minutes of the real game.

    scripts/ten_minutes.py <world.tps> [--cli <tp-cli>] [--recording <folder>] [--set]

For every surface and everything made there: no figure may be further from the
game's than when the marks were last set. Too much counts like too little. A run
of 600 ticks does not show what this does: stock on belts hides a stall.

The folder is `local/ten-minutes`, of this checkout or of one above it. It holds
`trace.jsonl`, the game's production statistics as the exporter records them, and
`marks.json`, which `--set` writes from this run. Both are the save's own figures
and never enter the repository.

`<world.tps>` may also be the output of `tp-cli made --ticks 36000 --every 36000`.
Exit code: 0 holds, 1 something is further off, 2 no recording or a broken run.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

TICKS = 36_000
UNIT = 65_536  # one unit of fluid in the core
# What two runs may differ by without a fault: a share of the game's figure, and
# a few pieces for what is made seldom.
SHARE, PIECES = 0.03, 5
KINDS = ("made", "fluid_made")


def folder():
    here = Path(__file__).resolve().parent.parent
    for d in (here, *here.parents):
        if (d / "local/ten-minutes/trace.jsonl").is_file():
            return d / "local/ten-minutes"
    return None


def rows(lines):
    """First and last figure of everything, by (surface, kind, name)."""
    first, last, start, end = {}, {}, None, None
    for line in lines:
        r = json.loads(line)
        start = r["tick"] if start is None else start
        end = r["tick"]
        surface = r.get("name", r.get("surface"))
        for kind in KINDS:
            for what, n in r.get(kind, {}).items():
                key = (surface, kind, what)
                if r["tick"] == start:
                    first[key] = first.get(key, 0) + n
                last.setdefault(key, {})
                last[key][r["tick"]] = last[key].get(r["tick"], 0) + n
    made = {k: v[max(v)] - first.get(k, 0) for k, v in last.items()}
    return made, (end or 0) - (start or 0)


def ours(source, cli):
    if source.suffix == ".jsonl":
        return source.read_text().splitlines()
    run = subprocess.run([cli, "made", str(source), "--ticks", str(TICKS), "--every", str(TICKS)],
                         capture_output=True, text=True)
    if run.returncode:
        sys.exit("ten_minutes: %s" % (run.stderr.strip().splitlines() or ["tp-cli failed"])[-1])
    return run.stdout.splitlines()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("world", type=Path)
    p.add_argument("--cli", default="target/release/tp-cli")
    p.add_argument("--recording", type=Path)
    p.add_argument("--set", action="store_true", help="take this run as the new marks")
    p.add_argument("--row", help=argparse.SUPPRESS)  # for verify.sh
    a = p.parse_args()

    def end(code, status, text):
        if a.row:
            Path(a.row).write_text("%s\t%s\n" % (status, text))
        print(text)
        sys.exit(code)

    where = a.recording or folder()
    if not where:
        end(2, "SKIP", "no recording under local/ten-minutes")
    game, length = rows(open(where / "trace.jsonl"))
    mine, ran = rows(ours(a.world, a.cli))
    if (length, ran) != (TICKS, TICKS):
        end(2, "FAIL", "recorded %d ticks, ran %d, want %d" % (length, ran, TICKS))
    mine = {k: v // UNIT if k[1] == "fluid_made" else v for k, v in mine.items()}

    keys = sorted(k for k in set(game) | set(mine) if game.get(k, 0) or mine.get(k, 0))
    marks = where / "marks.json"
    if a.set:
        text = ",\n".join(json.dumps([*k, mine.get(k, 0)]) for k in keys)
        part = marks.with_suffix(".part")
        part.write_text("[\n%s\n]\n" % text)
        os.replace(part, marks)
        end(0, "PASS", "marks set for %d figures" % len(keys))
    if not marks.is_file():
        end(2, "SKIP", "no marks yet: run scripts/ten_minutes.py with --set")
    was = {tuple(k): n for *k, n in json.loads(marks.read_text())}

    worse, better, near = [], [], 0
    for k in keys:
        real, now, before = game.get(k, 0), mine.get(k, 0), was.get(k, 0)
        slack = max(real * SHARE, PIECES)
        near += abs(now - real) <= max(real * 0.05, PIECES)
        moved = abs(now - real) - abs(before - real)
        line = "%-14s %-32s game %10d  ours %10d  before %10d" % (k[0], k[2], real, now, before)
        if moved > slack:
            worse.append((moved / max(real, PIECES), line))
        elif moved < -slack:
            better.append((moved / max(real, PIECES), line))
    for title, found in (("closer to the game", better), ("FURTHER FROM THE GAME", worse)):
        if found:
            print("%s, %d:" % (title, len(found)))
            for _, line in sorted(found, key=lambda x: -abs(x[0])):
                print("  " + line)
    text = "%d of %d figures within 5 %% of the game; %d closer than the marks, %d further" % (
        near, len(keys), len(better), len(worse))
    end(1 if worse else 0, "FAIL" if worse else "PASS", text)


if __name__ == "__main__":
    main()
