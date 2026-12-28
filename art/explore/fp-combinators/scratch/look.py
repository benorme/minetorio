"""Scratch: the four in a row, a tight block of a dozen by day and night, from above, from far, from a player's eyes."""
import sys
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(E / "_shared2"))
import present as P, render as R          # noqa: E402
from PIL import Image                     # noqa: E402
lib = P.load("fp-combinators")
out = P.OUT / "fp-combinators" / "sheets"
out.mkdir(exist_ok=True)
A, D, S, C = "arithmetic-combinator", "decider-combinator", "selector-combinator", "constant-combinator"
want = sys.argv[1:] or ["row", "block"]


class Night(P.Place):
    def both(self, spec, w, h):
        lb, (sw, sd) = self.lib, self.size
        c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
        qs = P.group(lb, self.items) + self.extra + P.ground_quads(lb, self.key + "e", self.kind, -32, -32, sw + 32, sd + 32, dark=self.dark)
        c.quads(lb, R.Eye(w, h, **{"fov": 70, **spec}), qs)
        return c.image(), c.night(None)


def top(items, w, d, s, key, kind):
    qs = list(P.ground_quads(lib, key, kind, 0, 0, w, d))
    for n, at, dr, sh, pose in items:
        qs += R.placed(lib.mesh(n, sh, pose), *lib.footprint(n), at, dr)
    c = R.render(lib, R.top(s), qs)[0]
    lit = c.getchannel("A").point(lambda v: 255 if v == R.LIT else 0)
    day = c.convert("RGB")
    dim = day.point([int(i * k) for k in (.19, .21, .30) for i in range(256)])
    dim.paste(day, (0, 0), lit)
    return day, dim


def down(ims, gap=8):
    im = Image.new("RGB", (max(i.width for i in ims), sum(i.height + gap for i in ims)), (30, 30, 30))
    y = 0
    for i in ims:
        im.paste(i, (0, y)); y += i.height + gap
    return im


def side(ims, gap=8):
    im = Image.new("RGB", (sum(i.width + gap for i in ims), max(i.height for i in ims)), (30, 30, 30))
    x = 0
    for i in ims:
        im.paste(i, (x, 0)); x += i.width + gap
    return im


if "row" in want:
    row = [(A, (0, 0), 0, 0, None), (D, (2, 0), 0, 0, None), (S, (4, 0), 0, 0, None), (C, (6, 1), 0, 0, None)]
    t = top(row, 7, 2, 12, "r", lambda x, z: "stone")
    q = []
    for n, *_ in row:
        w, h = lib.footprint(n)
        c = R.render(lib, R.iso(4), R.placed(lib.mesh(n), w, h, (0, 0), 0))[0]
        im = Image.new("RGB", (c.width + 20, c.height + 20), P.BG); im.paste(c.convert("RGB"), (10, 10), c.getchannel("A").point(lambda v: 255 if v else 0)); q.append(im)
    down([side(q), t[0]]).save(out / "look-row.png")
if "block" in want:
    # four wide by three deep, on stone; two constants to a column feed it
    K = [A, D, S, D, A, A,  D, S, A, D, D, S]
    it = [(K[i], (4 + i % 6, 3 + 2 * (i // 6)), 0, 0, None) for i in range(12)]
    it += [(C, (4 + i, 7), 0, 0, None) for i in range(6)]
    it += [("assembling-machine-3", (0, 3), 0, 0, None), ("medium-electric-pole" if lib.has("medium-electric-pole") else "small-electric-pole", (11, 4), 0, 0, None), ("steel-chest", (11, 7), 0, 0, None), ("chemical-plant", (4, 0), 0, 0, None), ("lab", (8, 0), 0, 0, None), ("electric-furnace", (12, 0), 0, 0, None)]
    kind = lambda x, z: "stone" if 3.5 <= x < 10.5 and 2.5 <= z < 8.5 else "grass"       # noqa: E731
    pl = Night(lib, "blk", (15, 10), kind, it, [(10.5, 8.6)])
    a, b = top(it, 15, 10, 8, "blk2", kind)
    far = a.resize((a.width // 8, a.height // 8), Image.BOX)
    far2 = a.resize((a.width // 16, a.height // 16), Image.BOX)
    e1 = pl.both(dict(pos=(7.1 * 16, 1.6 * 8, 9.3 * 16), yaw=0, pitch=-22), 1280, 720)
    e2 = pl.both(dict(pos=(10.9 * 16, 1.6 * 8, 7.4 * 16), yaw=305, pitch=-20), 1280, 720)
    side([a.crop((0, 0, 1920, 1280)).resize((1440, 960), Image.LANCZOS), b.resize((1440, 960), Image.LANCZOS)]).save(out / "look-top.png")
    a.crop((480, 370, 1440, 1040)).save(out / "look-top-near.png")
    side([far.resize((far.width * 2, far.height * 2), Image.NEAREST), far2.resize((far2.width * 4, far2.height * 4), Image.NEAREST)]).save(out / "look-far.png")
    down([side(e1), side(e2)]).save(out / "look-eye.png")
    pl.iso(4).save(out / "look-iso.png")
