"""The train on its track, from the places a player sees it. look.py [out name] [views]"""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
from PIL import Image                                            # noqa: E402
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
SLUG = "fp-loco-f"
lib = P.load(SLUG)
Z, X, N = 6, 26, 36                                              # track row, locomotive's west tile, field
items = [("locomotive", (X, Z), 4, 0, None)] + [("cargo-wagon", (X - 6 * k, Z), 4, 0, None) for k in (1, 2, 3)]
items = [(n, a, d, s, {"work": .3} if n == "locomotive" else p) for n, a, d, s, p in items]
place = P.Place(lib, "tr", (N, 14), lambda x, z: "stone" if 5 <= z < 9 else "grass", items + P.track(lib, 0, Z, N), [(X + 3, Z + 3.2), (X - 9, Z + 3.4)])
E = lambda x, z, yaw, pitch, y=1.6, fov=60: dict(pos=(x * 16, y * 8, z * 16), yaw=yaw, pitch=pitch, fov=fov)       # noqa: E731
VIEWS = {
    "three-quarter": E(34.6, 11.2, -62, 6),                      # standing by the track, train coming
    "front": E(42, 8.6, -79, 5, fov=36),
    "side": E(29, 15.2, 0, 4),
    "going": E(8, 11.5, 62, 7),
    "tail": E(22.8, 10.2, 52, 9),
    "high": E(36, 16, -48, -24, 12, 50),
    "far": E(50, 15, -72, 3, fov=40),
    "close": E(31.2, 9.6, -40, 14, fov=70),
    "face": E(38, 10.4, -72, 4, 3.4, 30),
    "nose": E(33.6, 9.9, -50, 14, fov=60),
    "fans": E(31, 11, -52, -30, 14, 30),
    "crown": E(24, 12, 18, 14, fov=46),
    "cab": E(30.5, 10.6, -16, 14, fov=46),
    "wagon": E(18, 11.6, -28, 6, fov=60),
    "load": E(21, 11.5, -40, -40, 9, 50),
    "deck": E(25.5, 10.2, 14, 12, fov=70),
}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "look"
    names = sys.argv[2:] or ["three-quarter", "front", "side", "going", "high", "top"]
    w, h = 1000, 620
    im = Image.new("RGB", (w * 2 + 10, (h + 10) * ((len(names) + 1) // 2)), (182, 186, 189))
    for i, n in enumerate(names):
        if n == "top":
            c = R.Canvas(1000, 620)
            k = 4                                                # a texel is two pixels
            cam = R.top(k).to(-(X + 7) * 16 * k + w, -(Z + 1) * 16 * k + h // 2)
            qs = P.group(lib, items + P.track(lib, 0, Z, N))
            pic = Image.new("RGB", (w, h), (182, 186, 189))
            r = R.Canvas(w, h).quads(lib, cam, qs).settle()
            q = r.col.convert("RGBA")
            pic.paste(q.convert("RGB"), (0, 0), q.split()[3])
        else:
            pic = place.eye(VIEWS[n], w, h)
        if len(names) == 1:
            im = Image.new("RGB", (w, h))
        im.paste(pic, (i % 2 * (w + 10), i // 2 * (h + 10)))
    im.save(ROOT / "local/art-directions" / SLUG / "sheets" / (out + ".png"))


main()
