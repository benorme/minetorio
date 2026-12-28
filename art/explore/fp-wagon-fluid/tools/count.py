"""Where the quads go: python3 count.py"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "bw-field"), str(HERE.parent / "_shared2")]
import palette                                                    # noqa: E402
palette.PAINTS.update(json.loads((HERE / "paints.json").read_text())["PAINTS"])
palette.PALETTE = palette.make()
import tankwagon as t                                             # noqa: E402
from kit import Model                                             # noqa: E402


def n(m):
    m.bake(palette.PALETTE)
    return sum(len(b.face) for p in m.parts for b in p.boxes)


def one(fn):
    m = Model("x", (2, 6), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    fn(m, b)
    return n(m)


for name, fn in {"chassis": t.chassis, "barrel": lambda m, b: t.barrel(b), "top gear": lambda m, b: t.top_gear(b), "filling, both": lambda m, b: t.filling(b),
                 "gauges": lambda m, b: [t.gauge(m, b, s) for s in (-1, 1)]}.items():
    print("%-14s %d" % (name, one(fn)))
print("%-14s %d" % ("all", n(t.wagon())))
