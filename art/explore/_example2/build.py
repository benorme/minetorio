#!/usr/bin/env python3
"""Throwaway test direction: round-one Heavy Plant's exported models with every
length and texel doubled. Not art; it only exercises the round-two presenter."""
import json
import shutil
import sys
from pathlib import Path
from PIL import Image

OUT = Path(__file__).resolve().parents[3] / "local/art-directions"
SRC, DST = OUT / (sys.argv[1] if len(sys.argv) > 1 else "heavy-plant") / "models", OUT / "_example2/models"
dbl = lambda v: [2 * a for a in v]      # noqa: E731


def attach(v):
    if isinstance(v, dict):
        return {k: attach(a) for k, a in v.items()}
    if isinstance(v, list):
        return [attach(a) for a in v]
    return v * 2 if isinstance(v, (int, float)) and not isinstance(v, bool) else v


shutil.rmtree(DST, ignore_errors=True)
DST.mkdir(parents=True)
shutil.copy(SRC / "palette.json", DST)
for f in SRC.glob("*.png"):
    im = Image.open(f)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(DST / f.name)
MOD = OUT.parents[1] / "mod/src/main/resources/assets/throughput"
EXTRA = """locomotive cargo-wagon fluid-wagon kit-rail kit-sleeper train-stop rail-signal rail-chain-signal boiler steam-engine offshore-pump
solar-panel accumulator pumpjack oil-refinery gun-turret laser-turret radar roboport splitter underground-belt medium-electric-pole big-electric-pole""".split()
for n in EXTRA:                             # today's mod art, only to fill the works scene
    for f in [MOD / "textures/block/machine" / (n + ".png"), *(MOD / "textures/block/strip").glob("*.png")]:
        im = Image.open(f).convert("RGBA")
        im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(DST / f.name)
for f in [*SRC.glob("*.json"), *(MOD / "tpmodels" / (n + ".json") for n in EXTRA)]:
    if f.stem == "palette":
        continue
    m = json.loads(f.read_text())
    assert m.get("pixels_per_block", 16) == 16
    m["pixels_per_block"], m["height"], m["texture_size"] = 32, m["height"] * 2, dbl(m["texture_size"])
    if "attach" in m:
        m["attach"] = attach(m["attach"])
    for s in m.get("strips", {}).values():
        s["frame"] = dbl(s["frame"])
    for p in m["parts"]:
        a = p.get("anim")
        if a:
            a["pivot"] = dbl(a["pivot"])
            if a["kind"] == "slide":
                a["scale"] *= 2
                a["offset"] = a.get("offset", 0) * 2
        for b in p["boxes"]:
            b["from"], b["to"] = dbl(b["from"]), dbl(b["to"])
            b["faces"] = {d: dbl(uv) for d, uv in b["faces"].items()}
            if "rotation" in b:
                b["rotation"]["origin"] = dbl(b["rotation"]["origin"])
    (DST / f.name).write_text(json.dumps(m, separators=(",", ":")))

# one model made with the kit, to show a pane of glass with something behind it
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared2"))
from kit import Model, Palette                                   # noqa: E402
from kit.model import image                                      # noqa: E402
from kit.paint import bevel, solid                               # noqa: E402
roles = json.loads((DST / "palette.json").read_text())
roles["test"] = {"test glass": ["#5f8f99", "#7fb4be"], "test shell": ["#5a5d60", "#74787b", "#8f9396"], "test dye": ["#8c3a2a", "#b8523a"]}
(DST / "palette.json").write_text(json.dumps(roles, indent=1))
m = Model("glass-test", (2, 2), res=32)
p = m.part("body")
p.box((2, 0, 2), (62, 10, 62), bevel("test shell", 1))
p.box((2, 44, 2), (62, 52, 62), bevel("test shell", 1))
for x, z in ((2, 2), (56, 2), (2, 56), (56, 56)):
    p.box((x, 10, z), (x + 6, 44, z + 6), bevel("test shell", 1))
p.box((22, 10, 22), (42, 36, 42), bevel("test dye", 0))
g = m.part("glass")
for lo, hi, d in (((8, 10, 4), (56, 44, 5), "north"), ((8, 10, 59), (56, 44, 60), "south"), ((4, 10, 8), (5, 44, 56), "west"), ((59, 10, 8), (60, 44, 56), "east")):
    g.box(lo, hi, solid("test glass", 1), only=[d], solid=False)
m.bake(Palette(roles))
(DST / "glass-test.json").write_text(m.dumps())
image(m.sheet).save(DST / "glass-test.png")
(Path(__file__).resolve().parent / "glass.json").write_text('{"test glass": 0.45}\n')
(DST.parent / "level.txt").write_text("other\n")
(DST.parent / "bible.md").write_text("# Test port at double scale\n\nRound-one Heavy Plant with every pixel doubled, to exercise the round-two presenter only.\n")
print("ok", DST)
