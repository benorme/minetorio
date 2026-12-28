#!/usr/bin/env python3
"""Small scenes in the real game and in our core, side by side. See README.md.

    bench/bench.py record [pattern...]   build them in the real game (headless) and keep its figures
    bench/bench.py run [pattern...]      build them in our core and compare; --all lists what agrees too
    bench/bench.py prove [pattern...]    spoil every scene on our side: each has to turn red
    bench/bench.py show <scene>          everything both sides wrote down about one scene
    bench/bench.py cover                 which kinds of entity stand in a scene, and which in none
    bench/bench.py marks                 take today's differences as what must not get worse

Patterns are those of a shell, on names of scenes; `step:3` takes a step. The game's
figures lie in `local/bench` of this checkout or of one above it, and never enter
the repository.
"""
import argparse
import fnmatch
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import scenes as describe  # noqa: E402

FACTORIO = Path.home() / "Library/Application Support/Steam/steamapps/common/Factorio/factorio.app/Contents/MacOS/factorio"
# What two runs may differ by: pieces and a share for counts, ticks for when the
# first piece arrives, a share for energy.
PIECES, SHARE, TICKS, ENERGY = 2, 0.005, 2, 0.01
# Where chance decides, so many standard deviations.
SIGMAS = 3.5


def above(path):
    for d in (ROOT, *ROOT.parents):
        if (d / path).exists():
            return d / path
    return None


def fail(text):
    sys.exit("bench: " + text)


def export():
    named = os.environ.get("TP_BUNDLE")
    return Path(named) if named else above("local/export/huel-v3") or fail("no export under local/export")


def folder():
    d = above("local/bench")
    if not d:
        d = above("local/export").parent / "bench"
        d.mkdir()
    return d


def digest(scene):
    """What the game's figures depend on."""
    told = {k: v for k, v in scene.items() if k not in ("wrong", "about", "step", "kind", "luck")}
    return hashlib.sha256(json.dumps(told, sort_keys=True).encode()).hexdigest()[:16]


def chosen(patterns):
    everything = describe.expand(describe.Data(export()))
    if not patterns:
        return everything
    hit = lambda s: any(p == "step:%s" % s["step"] or fnmatch.fnmatch(s["name"], p) for p in patterns)
    return [s for s in everything if hit(s)] or fail("no scene is called " + " ".join(patterns))


def gather(lines):
    """Scene to {tick: figures, 'arrivals': ..., 'error': ...}."""
    out = {}
    for line in lines:
        if not line.strip():
            continue
        r = json.loads(line)
        to = out.setdefault(r["scene"], {})
        if "error" in r:
            to["error"] = r["error"]
        elif "arrivals" in r:
            to["arrivals"] = r["arrivals"] or {}
            to["notes"] = r.get("notes") or []
            to["paths"] = r.get("paths") or {}
            to["speeds"] = r.get("speeds") or {}  # millionths of a tile per tick, after each tick
        else:
            # An empty table of Lua's may read as a list.
            to[str(r["tick"])] = {k: v if v != [] else {} for k, v in r.items()}
            to[str(r["tick"])]["at"] = {k: v or {} for k, v in (r["at"] or {}).items()}
    return out


# --- the real game --------------------------------------------------------------

def record(todo):
    # Being told to stop also stops the game and gives the lock back.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    work = Path(os.environ.get("TP_WORK") or above("local/factorio-run") or fail("no local/factorio-run")).resolve()
    factorio = Path(os.environ.get("FACTORIO", FACTORIO))
    if not os.access(factorio, os.X_OK):
        fail("no Factorio binary at %s (set FACTORIO)" % factorio)
    config = work / "config.ini"
    if not config.is_file() or "write-data=%s/data" % work not in config.read_text():
        fail("%s does not write to %s/data" % (config, work))
    lock = work / "export.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        fail("another export is using %s (if not, remove %s)" % (work, lock))
    own = Path(tempfile.mkdtemp())
    log, out = own / "run.log", work / "data/script-output/bench"
    try:
        mod = own / "mods/throughput-bench"
        shutil.copytree(HERE / "mod", mod)
        text = json.dumps(todo, separators=(",", ":"))
        assert "]====]" not in text
        (mod / "scenes.lua").write_text("return [====[%s]====]\n" % text)
        shutil.rmtree(out, ignore_errors=True)
        game = ["nice", "-n", "10", str(factorio), "--config", str(config), "--mod-directory", str(own / "mods"), "--disable-audio"]
        ticks = max(max(s["ticks"]) for s in todo) + 70
        with open(log, "w") as f:
            for more in (["--create", str(own / "empty.zip")],
                         ["--benchmark", str(own / "empty.zip"), "--benchmark-ticks", str(ticks), "--benchmark-sanitize"]):
                if subprocess.run(game + more, stdout=f, stderr=subprocess.STDOUT).returncode or not (own / "empty.zip").exists():
                    fail("the game stopped:\n" + "\n".join(log.read_text().splitlines()[-25:]))
        if not (out / "out.jsonl").is_file():
            fail("the game wrote nothing:\n" + "\n".join(log.read_text().splitlines()[-25:]))
        got = gather((out / "out.jsonl").read_text().splitlines())
        done = lambda s: s["name"] in got and (
            "error" in got[s["name"]] or "arrivals" in got[s["name"]] and all(str(t) in got[s["name"]] for t in s["ticks"]))
        cut = [s["name"] for s in todo if not done(s)]
        if cut:
            # Ended from outside, or broken: what it wrote says nothing, and what was there stays.
            kept = folder() / "broken"
            kept.mkdir(exist_ok=True)
            shutil.copy(log, kept / "run.log")
            shutil.copy(out / "out.jsonl", kept / "out.jsonl")
            fail("the game ended before %d of %d scenes were done; nothing was recorded, see %s" % (len(cut), len(todo), kept))
    finally:
        lock.rmdir()
        shutil.rmtree(own, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)
    keep = recorded()
    faults = [s for s in todo if "error" in got[s["name"]]]
    for s in faults:
        print("%s: %s" % (s["name"], got[s["name"]]["error"]))
    for s in todo:
        # A faulty scene is one to mend here; it does not push out figures of the same scene.
        old = keep.get(s["name"])
        if s in faults and old and "error" not in old and old["of"] == digest(s):
            continue
        keep[s["name"]] = dict(got[s["name"]], of=digest(s))
    names = {s["name"] for s in chosen([])}
    write(folder() / "game.json", {k: v for k, v in keep.items() if k in names})
    print("%d scenes recorded, %d of them faulty" % (len(todo), len(faults)))
    return 1 if faults else 0


def recorded():
    f = folder() / "game.json"
    return json.loads(f.read_text()) if f.is_file() else {}


def write(path, what):
    part = path.with_suffix(".part")
    part.write_text(json.dumps(what, sort_keys=True))
    os.replace(part, path)


# --- our core --------------------------------------------------------------------

def play(todo, cli):
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(todo, f)
        f.flush()
        run = subprocess.run([cli, "scenes", str(export()), f.name], capture_output=True, text=True)
    if run.returncode:
        fail("tp-cli: " + (run.stderr.strip().splitlines() or ["failed"])[-1])
    return gather(run.stdout.splitlines())


# --- comparing ---------------------------------------------------------------------

def total(boxes, prefix=""):
    """What came out: the watched things together, and by quality."""
    sum_ = {}
    for box in boxes:
        for k, n in box.items():
            sum_[k] = sum_.get(k, 0) + n
    return sum_


def groups(scene):
    """Watched things by name without their number: `left3` belongs to `left`."""
    out = {}
    for t in scene["things"]:
        if t.get("watch"):
            out.setdefault(t["name"].rstrip("0123456789").rstrip("-"), []).append(t["name"])
    return out


def figures(scene, r):
    """The numbers compared, by name."""
    out = {}
    for tick in scene["ticks"]:
        f = r[str(tick)]
        for kind in ("made", "used", "fluid_made", "fluid_used"):
            for what, n in f[kind].items():
                out[(tick, kind, what)] = n
        for name, boxes in groups(scene).items():
            for what, n in total(f["at"].get(b, {}) for b in boxes).items():
                out[(tick, "in " + name, what)] = n
        for t in scene["things"]:
            if t.get("name") and not t.get("watch"):
                for what, n in f["at"].get(t["name"], {}).items():
                    out[(tick, "in " + t["name"], what)] = n
        for kind in ("belts", "hands"):
            for what, n in f[kind].items():
                out[(tick, "on " + kind, what)] = n
        out[(tick, "energy", "kJ")] = f["energy"] / 1000
    return out


def first(scene, r):
    out = {}
    for name, boxes in groups(scene).items():
        ticks = [r["arrivals"][b][0][0] for b in boxes if r["arrivals"].get(b)]
        out[(0, "first in " + name, "tick")] = min(ticks) if ticks else None
    return out


def room(scene, key, a, b):
    """How far apart two figures may be."""
    _, kind, _ = key
    # What arms bring comes by the hand: at the moment of counting one may be over it or not yet.
    hand = 1 + (scene.get("bonus") or {}).get("bulk_hand", 0) if any(t["is"] == "bulk-inserter" for t in scene["things"]) else 1
    if kind.startswith("first"):
        return TICKS
    if kind == "energy":
        return max(1, a * ENERGY)
    if kind in ("on belts", "on hands"):
        # Where it stands in its cycle: judged by what arrived.
        return max(8, a * 0.1, hand * math.sqrt(sum("inserter" in t["is"] for t in scene["things"])))
    if scene.get("luck"):
        return max(PIECES, a * SHARE, SIGMAS * math.sqrt(a + b))
    return max(PIECES, a * SHARE, hand)


def journey(path, speeds):
    """A carriage's way: places in 1/256 tile and speeds in millionths of a tile, after every tick."""
    speed = lambda t: speeds[t] * 60 / 1e6
    out = {"speed after %2d s" % s: speed(60 * s) for s in (1, 2, 5, 10)}
    if not any(speeds):
        return out
    top = max(speeds)
    # It brakes from the last tick at which it was as fast as ever.
    brake = max(t for t, v in enumerate(speeds) if v == top)
    rest = max(t for t, v in enumerate(speeds) if v)
    out.update({"top speed": top * 60 / 1e6, "braking, tiles": sum(speeds[brake + 1:]) / 1e6,
                "way, tiles": (path[-1] - path[0]) / 256, "at rest, s": rest / 60})
    return out


def way_off(what, game):
    """A tick sooner or later is allowed: as far as it goes in one, as much as it brakes in one."""
    if what.startswith("braking"):
        return max(0.1, game["top speed"] / 60 * 1.05)
    return max(0.3 if "speed after" in what else 0.05, game[what] * SHARE)


def compare(scene, game, ours):
    """Rows of (key, game, ours, apart); a figure is red if it is too far off."""
    for who, r in (("the game", game), ("ours", ours)):
        if "error" in r:
            return [((0, who, r["error"]), None, None, True)]
    a, b = {**first(scene, game), **figures(scene, game)}, {**first(scene, ours), **figures(scene, ours)}
    rows = []
    for name in game.get("paths", {}):
        x, y = (journey(r["paths"][name], r["speeds"][name]) for r in (game, ours))
        rows += [((1, name, k if name == "engine" else name + ", " + k), x[k], y[k], abs(x[k] - y[k]) > way_off(k, x)) for k in x]
    for key in sorted(set(a) | set(b)):
        x, y = a.get(key), b.get(key)
        if key[1].startswith("first"):
            # Where luck decides whether a craft gives anything, only that something came.
            red = (x is None) != (y is None) or x is not None and abs(x - y) > TICKS and not scene.get("luck")
        else:
            x, y = x or 0, y or 0
            red = abs(x - y) > room(scene, key, x, y)
        rows.append((key, x, y, red))
    return rows


def split(rows):
    """What moves, and what it costs in energy: two verdicts."""
    return [r for r in rows if r[0][1] != "energy"], [r for r in rows if r[0][1] == "energy"]


def said(v):
    return "never" if v is None else "%.2f" % v if v != round(v) else "%d" % v


def main_figures(scene, rows):
    """One line's worth: first piece, and what arrived in one and ten minutes."""
    pick = [r for r in rows if r[0][0] == 1 or r[0][1].startswith("first")]
    for tick in scene["ticks"]:
        out = [r for r in rows if r[0][0] == tick and r[0][1] in ["in " + g for g in groups(scene)]]
        pick += sorted(out, key=lambda r: -max(r[1], r[2]))[:3]
    return pick


def off(rows):
    """How far off, for the marks: the worst red figure's share."""
    worst = 0.0
    for key, x, y, red in rows:
        if red:
            if x is None or y is None:
                return 9.99
            worst = max(worst, abs(x - y) / max(abs(x), 1))
    return min(round(worst, 4), 9.99)


def table(todo, game, ours, everything):
    red, costly = [], []
    print("%-58s %-22s %10s %10s %9s" % ("scene", "what", "game", "ours", "ours/game"))
    for s in todo:
        g = game.get(s["name"])
        if not g:
            continue
        rows, energy = split(compare(s, g, ours[s["name"]]))
        bad = [r for r in rows if r[3]]
        if bad:
            red.append(s["name"])
        if energy and energy[-1][1] > 1:
            costly.append((energy[-1][2] / energy[-1][1], s["name"], energy[-1]))
        if not bad and not everything:
            continue
        if rows[0][1] is None and rows[0][2] is None and rows[0][3]:
            print("%-58s %s: %s" % (s["name"], rows[0][0][1], rows[0][0][2]))
            continue
        shown = main_figures(s, rows)
        shown += [r for r in bad if r not in shown][:0 if any(r[3] for r in shown) else 3]
        name = s["name"]
        for (tick, kind, what), x, y, is_red in shown:
            label = "%s %s" % ({0: "", 1: "", MIN: "1 min", TEN: "10 min"}.get(tick, "%d ticks" % tick), what if tick else kind)
            if tick > 1 and kind not in ["in " + g_ for g_ in groups(s)]:
                label += " " + kind
            ratio = "" if not tick else "-" if not x else "%.1f %%" % (100 * y / x)
            print("%-58s %-22s %10s %10s %9s%s" % (name, label.strip(), said(x), said(y), ratio or "%+d" % ((y or 0) - (x or 0)), "  <--" if is_red else ""))
            name = ""
        for note in ours[s["name"]].get("notes", []):
            print("%-58s ours: %s" % ("", note))
    return red, costly


MIN, TEN = describe.MINUTE, describe.TEN


# --- commands --------------------------------------------------------------------------

def with_recordings(todo, game):
    ready, missing, stale = [], [], []
    for s in todo:
        g = game.get(s["name"])
        (missing if not g else stale if g["of"] != digest(s) else ready).append(s)
    for what, list_ in (("have no recording", missing), ("changed since they were recorded", stale)):
        if list_:
            print("%d scenes %s: %s" % (len(list_), what, " ".join(s["name"] for s in list_[:6]) + (" ..." if len(list_) > 6 else "")))
    return ready


def spoiled(scene):
    s = json.loads(json.dumps(scene))
    wrong = s["wrong"]
    kind = s["things"][wrong["thing"]]["is"]
    for t in [t for t in s["things"] if t["is"] == kind] if wrong["all"] else [s["things"][wrong["thing"]]]:
        for k, v in wrong["set"].items():
            if v is None:
                t.pop(k, None)
            else:
                t[k] = v
    return s


def cover(todo, data):
    """Every sort of entity that can be placed, by what the art approved and by class."""
    used = {t["is"] for s in todo for t in s["things"]} | {o["is"] for s in todo for o in s.get("ore", [])}
    approved = json.loads((ROOT / "art/review/items.json").read_text())["items"]
    names = sorted({i["key"] for i in approved if i.get("status") == "approved"})
    known = [n for n in names if n in data.kinds]
    missing = [n for n in known if n not in used]
    print("%d of %d approved designs that are entities stand in a scene" % (len(known) - len(missing), len(known)))
    by = {}
    for n in missing:
        by.setdefault(data.kinds[n], []).append(n)
    for kind in sorted(by):
        print("  missing, %s: %s" % (kind, " ".join(by[kind])))
    other = [n for n in names if n not in data.kinds]
    if other:
        print("  approved, but no entity of that name: " + " ".join(other))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["record", "run", "prove", "show", "cover", "marks", "list"])
    p.add_argument("patterns", nargs="*")
    p.add_argument("--cli", default=str(Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target")) / "quick/tp-cli"))
    p.add_argument("--all", action="store_true", help="also list the scenes that agree")
    p.add_argument("--missing", action="store_true", help="record only what has no recording or changed")
    p.add_argument("--row", help=argparse.SUPPRESS)  # for verify.sh
    a = p.parse_intermixed_args()

    def end(code, status, text):
        if a.row:
            Path(a.row).write_text("%s\t%s\n" % (status, text))
        print(text)
        sys.exit(code)

    if a.row and not above("local/export/huel-v3") and not os.environ.get("TP_BUNDLE"):
        end(0, "SKIP", "no export under local/export")
    todo = chosen(a.patterns)
    if a.command == "list":
        for s in todo:
            print("%d  %-60s %s" % (s["step"], s["name"], s["about"]))
        return
    if a.command == "cover":
        return cover(todo, describe.Data(export()))
    game = recorded()
    if a.command == "record":
        if a.missing:
            todo = [s for s in todo if game.get(s["name"], {}).get("of") != digest(s)]
        sys.exit(record(todo) if todo else 0)
    if not game:
        end(0, "SKIP", "no recordings under local/bench: bench/bench.py record")
    ready = with_recordings(todo, game)
    if not ready:
        end(0, "SKIP", "no recordings of these scenes")
    if a.command == "prove":
        # What is red already proves nothing: something else has to turn red.
        reds = lambda s, ours: {r[0] for r in split(compare(s, game[s["name"]], ours[s["name"]]))[0] if r[3]}
        ours, bad = play(ready, a.cli), play([spoiled(s) for s in ready], a.cli)
        blind = [s["name"] for s in ready if not reds(s, bad) - reds(s, ours)]
        print("%d scenes spoiled on our side, %d turned red" % (len(ready), len(ready) - len(blind)))
        if blind:
            print("still green: " + " ".join(blind))
        sys.exit(bool(blind))
    ours = play(ready, a.cli)
    if a.command == "show":
        for s in ready:
            g, o = game[s["name"]], ours[s["name"]]
            for (tick, kind, what), x, y, is_red in compare(s, g, o):
                print("%6d  %-18s %-36s %12s %12s%s" % (tick, kind, what, said(x), said(y), "  <--" if is_red else ""))
            for b in g.get("arrivals", {}):
                print("game  %s: %s" % (b, g["arrivals"][b][:24]))
                print("ours  %s: %s" % (b, o.get("arrivals", {}).get(b, [])[:24]))
        return
    marks = folder() / "marks.json"
    now = {s["name"]: off(split(compare(s, game[s["name"]], ours[s["name"]]))[0]) for s in ready}
    if a.command == "marks":
        was = json.loads(marks.read_text()) if marks.is_file() else {}
        write(marks, {**was, **now})
        end(0, "PASS", "marks set for %d scenes" % len(now))
    red, costly = table(ready, game, ours, a.all)
    if costly:
        fine = [c for c in costly if not c[2][3]]
        print("energy, ten minutes: %d of %d scenes within %d %%; ours is %.0f %% of the game's at the least, %.0f %% at the most" % (
            len(fine), len(costly), ENERGY * 100, 100 * min(costly)[0], 100 * max(costly)[0]))
    was = json.loads(marks.read_text()) if marks.is_file() else {}
    worse = [n for n, v in now.items() if v > was.get(n, 0) + 0.01] if was else []
    text = "%d of %d scenes agree with the game" % (len(ready) - len(red), len(ready))
    if was:
        text += "; %d worse than the marks%s" % (len(worse), ": " + " ".join(worse[:5]) if worse else "")
    if a.row:
        end(bool(worse), "FAIL" if worse else "PASS", text)
    end(bool(red), "", text)


if __name__ == "__main__":
    main()
