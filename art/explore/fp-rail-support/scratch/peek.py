"""The support at work: a stand-in deck and the red train on a row of supports,
over Field Plant's machines. The deck here is only a sketch for this picture."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "bw-field"), str(HERE.parent / "_shared2")]
import palette
from painters import *                                           # noqa: F403
from kit import Model
from kit.model import image
import present as P, render as R
from PIL import Image

ART = HERE.parents[2] / "local/art-directions"
lib = P.load("fp-rail-support")
DECK = 80


def deck():
    m = Model("x-deck", (2, 2), "none", res=32, contact=0)
    b = m.part("deck")
    b.box((3, 0, 0), (61, 4, 64), fill("char", -.3), up=fill("char", 0), down=fill("char", 0) + ribs(16, 3, .8, "h"), only=("up", "down"))
    side = fill("char", .2) + ribs(16, 2, .8) + box(0, 0, 64, 1, "char", 1.4) + box(0, 1, 64, 1, "char", -1.4) + box(0, -2, 64, 2, "char", .8)
    for x, d in ((0, "west"), (61, "east")):
        b.box((x, 0, 0), (x + 3, 16, 64), side, up=fill("char", .8), only=("up", "down", "east", "west"))
    return m


m = deck(); m.bake(palette.PALETTE, finish)
lib.models["x-deck"] = m.to_json(); lib.tex[lib.models["x-deck"]["texture"]] = (image(m.sheet).convert("RGBA"), None)
for n in ("locomotive", "cargo-wagon"):
    lib.models[n] = json.loads((ART / "fp-train-b/models" / (n + ".json")).read_text())
    e = ART / "fp-train-b/models" / (n + "_e.png")
    lib.tex[lib.models[n]["texture"]] = (Image.open(ART / "fp-train-b/models" / (n + ".png")).convert("RGBA"), Image.open(e).convert("RGBA").getchannel("A") if e.exists() else None)


def scene(w, d, rail_z, sup_x, items=(), people=(), train=None, extra=()):
    its = [("rail-support", (x, rail_z - .5), 4, 0, None) for x in sup_x] + [(n, a, r, 0, None) for n, a, r in items]
    dark = P.contact(lib, its, w, d)
    qs = P.group(lib, its)
    for x in range(0, w, 2):
        qs += R.placed(lib.mesh("x-deck", 0), 2, 2, (x, rail_z), 4, DECK / 2) + R.placed(lib.mesh("straight-rail", 0), 2, 2, (x, rail_z), 4, DECK / 2 + 2)
    for n, x in train or ():
        qs += R.placed(lib.mesh(n, 0), *lib.footprint(n), (x, rail_z), 4, DECK / 2 + 2)
    for p in people:
        qs += P.person(lib, *p)
    return qs, dark


def ground(w, d, dark, key, reach=0):
    return P.ground_quads(lib, key, lambda x, z: "grass", -reach, -reach, w + reach, d + reach, dark=dark)


def iso(w, d, qs, dark, key, k=2, up=200):
    cam = R.iso(k).to(d * 32 * k + 20, up * k // 2 + 40)
    c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up * k // 2 + 60)
    return c.quads(lib, cam, ground(w, d, dark, key) + qs).image(P.BG)


def eye(w, d, qs, dark, key, pos, yaw, pitch, W=1100, H=700, fov=70):
    c = R.Canvas(W, H, (*P.SKY, 255), persp=True)
    return c.quads(lib, R.Eye(W, H, pos=(pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw=yaw, pitch=pitch, fov=fov), qs + ground(w, d, dark, key, 40)).image()


its = [("assembling-machine-2", (10, 8), 0), ("assembling-machine-2", (13, 8), 0), ("storage-tank", (4, 8), 0), ("electric-furnace", (17, 1), 0)] + [("transport-belt", (14, z), 0) for z in range(0, 8)] + [("inserter", (12, 7), 0)]
W, D = 26, 12
qs, dark = scene(W, D, 3, (0, 7, 15, 22), its, [(9.5, 7.2), (3.6, 7)], [("cargo-wagon", 5), ("locomotive", 10)])
a = iso(W, D, qs, dark, "g1")
views = [((6.2, 1.6, 7.2), 35, 16), ((8.7, 1.6, 7.4), 330, 20), ((9.6, 1.6, 4.2), 90, 6), ((20, 1.6, 10.5), 300, 14)]
es = [eye(W, D, qs, dark, "g2", *v) for v in views]
alone = [("rail-support", (1 + 6 * i, 1), r, 0, None) for i, r in enumerate((0, 2, 4))]
dk = P.contact(lib, alone, 20, 5)
s = iso(20, 5, P.group(lib, alone) + P.person(lib, 5, 4), dk, "g3")
one = R.placed(lib.mesh("rail-support", 0), 3, 3, (0, 0))
shape = [R.render(lib, c, one)[0] for c in (R.iso(2), R.Ortho((4, 0, 0), (0, -4, 0), (0, 0, 1)), R.Ortho((0, 0, -4), (0, -4, 0), (1, 0, 0)), R.top(4))]
shape.append(R.render(lib, R.top(3), scene(6, 5, 1, (1.5,))[0])[0])
row = Image.new("RGB", (2210, 340), P.BG); x = 10
for q in shape[:-1]:
    row.paste((0, 0, 0), (x, max(0, 330 - q.height)), q.getchannel("A").point(lambda v: 255 if v > 127 else 0)); x += q.width + 40
row.paste(shape[-1].convert('RGB'), (x, 10))
out = Image.new("RGB", (max(a.width, 2210), a.height + 1420 + s.height + 350), P.BG)
out.paste(a.convert("RGB"), (0, 0)); y = a.height
for i, e in enumerate(es):
    out.paste(e.convert("RGB"), (i % 2 * 1110, y + i // 2 * 710))
y += 1420; out.paste(s.convert("RGB"), (0, y)); y += s.height; out.paste(row, (0, y))
out.save(ART / "fp-rail-support/peek.png"); print(out.size)
