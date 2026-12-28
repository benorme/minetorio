#!/usr/bin/env python3
"""Ten minutes of the imported save against ten minutes of the real game.

    scripts/ten_minutes.py <world.tps> [--cli <tp-cli>] [--recording <folder>] [--set]

For every surface and everything made there: no figure may be further from the
game's than when the marks were last set. Too much counts like too little. A run
of 600 ticks does not show what this does: stock on belts hides a stall. The same
is asked of the last two minutes by themselves, and of each surface as a whole:
ten minutes in one sum hide a factory that slowly runs dry. And no arm may stand
for the last half minute with something in hand for a machine that is not full of
its own product: the game has none, and such a machine never gets anything else.
Where there are some the marks hold their number, which may only fall.

Which asteroids come by a platform is chance. Runs that differ in nothing else
differ by a tenth to a fifth in ten minutes and by half in two, so what is caught
there is judged over the ten minutes only and by the spread of a count.

The folder is `local/ten-minutes`, of this checkout or of one above it. It holds
`trace.jsonl`, the game's production statistics as the exporter records them, and
`marks.json`, which `--set` writes from this run. Both are the save's own figures
and never enter the repository.

`<world.tps>` may also be the output of `tp-cli made --ticks 36000 --every 7200`.
Exit code: 0 holds, 1 something is further off, 2 no recording or a broken run.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

TICKS = 36_000
LAST = 7_200  # the end, looked at by itself
UNIT = 65_536  # one unit of fluid in the core
# What two runs may differ by without a fault: a share of the game's figure, and
# a few pieces for what is made seldom.
SHARE, PIECES = 0.03, 5
SHARE_LAST = 0.10  # a short stretch swings more
ALL = "(everything)"
STUCK = ("(all)", "stuck", "(arms)")
KINDS = ("made", "fluid_made")


def folder():
    here = Path(__file__).resolve().parent.parent
    for d in (here, *here.parents):
        if (d / "local/ten-minutes/trace.jsonl").is_file():
            return d / "local/ten-minutes"
    return None


def rows(lines):
    """What was made of everything, by (surface, kind, name): in all, and in the
    last two minutes."""
    seen, ticks = {}, set()
    for line in lines:
        r = json.loads(line)
        ticks.add(r["tick"])
        surface = r.get("name", r.get("surface"))
        for kind in KINDS:
            for what, n in r.get(kind, {}).items():
                at = seen.setdefault((surface, kind, what), {})
                at[r["tick"]] = at.get(r["tick"], 0) + n
    start, end = min(ticks, default=0), max(ticks, default=0)

    def by(at, tick):  # a name is left out while there is nothing to say of it
        return max((n for t, n in at.items() if t <= tick), default=0)

    made = {k: (by(at, end) - by(at, start), by(at, end) - by(at, end - LAST)) for k, at in seen.items()}
    return made, end - start


def chance(k):
    return k[2].endswith("-asteroid-chunk") or (k[2] == ALL and k[0].startswith("platform"))


def ours(source, cli):
    if source.suffix == ".jsonl":
        return source.read_text().splitlines()
    run = subprocess.run([cli, "made", str(source), "--ticks", str(TICKS), "--every", str(LAST)],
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
    lines = ours(a.world, a.cli)
    mine, ran = rows(lines)
    stuck = ["%s: %s" % (r["name"], s) for r in map(json.loads, lines) for s in r.get("stuck", ())]
    if (length, ran) != (TICKS, TICKS):
        end(2, "FAIL", "recorded %d ticks, ran %d, want %d" % (length, ran, TICKS))
    mine = {k: tuple(n // UNIT for n in v) if k[1] == "fluid_made" else v for k, v in mine.items()}
    for found in (game, mine):
        whole = {}
        for (surface, kind, _), v in found.items():
            if kind == "made":
                was = whole.get(surface, (0, 0))
                whole[surface] = (was[0] + v[0], was[1] + v[1])
        found.update({(surface, "made", ALL): v for surface, v in whole.items()})

    none = (0, 0)
    keys = sorted(k for k in set(game) | set(mine) if any(game.get(k, none)) or any(mine.get(k, none)))
    single = [k for k in keys if k[2] != ALL]
    marks = where / "marks.json"
    if a.set:
        text = ",\n".join([json.dumps([*k, *mine.get(k, none)]) for k in keys] + [json.dumps([*STUCK, len(stuck), len(stuck)])])
        part = marks.with_suffix(".part")
        part.write_text("[\n%s\n]\n" % text)
        os.replace(part, marks)
        end(0, "PASS", "marks set for %d figures" % len(single))
    if not marks.is_file():
        end(2, "SKIP", "no marks yet: run scripts/ten_minutes.py with --set")
    was = {tuple(m[:3]): m[3:] for m in json.loads(marks.read_text())}
    if any(len(v) != 2 for v in was.values()):
        end(2, "FAIL", "marks from before the last two minutes counted: set them again with --set")

    print("%-14s %34s %38s" % ("everything", "ten minutes: game, ours", "the last two: game, ours"))
    for k in keys:
        if k[2] == ALL:
            real, now = game.get(k, none), mine.get(k, none)
            part = ["%10d %10d %5s" % (r, n, "%d %%" % (100 * n / r) if r else "") for r, n in zip(real, now)]
            print("%-14s %34s %38s" % (k[0], *part))

    worse, better = [], []
    for i, (title, share) in enumerate((("ten minutes", SHARE), ("last two", SHARE_LAST))):
        for k in keys:
            real, now, before = game.get(k, none)[i], mine.get(k, none)[i], was.get(k, none)[i]
            slack = max(real * (SHARE if k[2] == ALL else share), PIECES)
            if chance(k):
                if title != "ten minutes":
                    continue
                slack = max(slack, 4 * max(real, before) ** 0.5)
            moved = abs(now - real) - abs(before - real)
            line = "%-12s %-14s %-32s game %10d  ours %10d  before %10d" % (title, k[0], k[2], real, now, before)
            if abs(moved) > slack:
                (worse if moved > 0 else better).append((moved / max(real, PIECES), line))
    for title, found in (("closer to the game", better), ("FURTHER FROM THE GAME", worse)):
        if found:
            print("%s, %d:" % (title, len(found)))
            for _, line in sorted(found, key=lambda x: -abs(x[0])):
                print("  " + line)
    allowed = was.get(STUCK, none)[0]
    if stuck:
        print("Arms that stand loaded at a machine that wants for something, %d, before %d:" % (len(stuck), allowed))
        for line in stuck[:20]:
            print("  " + line)
    near = [sum(abs(mine.get(k, none)[i] - game.get(k, none)[i]) <= max(game.get(k, none)[i] * 0.05, PIECES) for k in single)
            for i in (0, 1)]
    text = "%d of %d figures within 5 %% of the game, %d in the last two minutes; %d closer than the marks, %d further" % (
        near[0], len(single), near[1], len(better), len(worse))
    if stuck:
        text += "; %d arms are stuck, %d before" % (len(stuck), allowed)
    bad = worse or len(stuck) > allowed
    end(1 if bad else 0, "FAIL" if bad else "PASS", text)


if __name__ == "__main__":
    main()
