"""Working views: look.py <plant> [stage ...] : iso from two sides, eye level with a player, and forty blocks off."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
OUT = ROOT / "local/art-directions/fp-crops/work"
OUT.mkdir(exist_ok=True)


def main(key, stages):
    """Above: from the south-east and the north-west. Below: at eye level from 7 blocks off, forty blocks off, from above."""
    lib = P.load("fp-crops", ao=False)
    n, step = len(stages), 3 if max(stages) < 4 or len(stages) > 2 else 4
    items = [(key, (i * step + 1, 2), 0, s, None) for i, s in enumerate(stages)]
    kind = lambda x, z: "dirt" if 2 <= z < 4 and 1 <= x % step < 3 else "grass"           # noqa: E731
    pl = P.Place(lib, "w", (n * step, 6), kind, items, [(.1, 4.6)])
    w = n * step * 16
    a = pl.iso(2 if n > 3 else 3)
    d = w * .62 + 30
    b = pl.eye(dict(pos=(w * .5, 1.6 * 8 + 14, 48 + d), yaw=0, pitch=5, fov=46), 1700, 760)
    far = pl.eye(dict(pos=(w * .5, 1.6 * 8, 48 + 320), yaw=0, pitch=3), 1920, 1080).crop((560, 420, 1360, 640))
    t = R.top(3)
    c = R.Canvas(n * step * 48, 6 * 48)
    c.quads(lib, t, P.ground_quads(lib, "w", pl.kind, 0, 0, n * step, 6) + P.group(lib, items))
    top = c.image()
    im = P.Image.new("RGB", (max(a.width, 1700), a.height + 760 + max(220, top.height)), P.BG)
    im.paste(a, (0, 0)), im.paste(b, (0, a.height)), im.paste(far, (0, a.height + 760)), im.paste(top, (820, a.height + 760))
    im.save(OUT / (key + ".png"))
    print(im.size)


if __name__ == "__main__":
    main(sys.argv[1], [int(v) for v in sys.argv[2:]] or [0, 1, 2, 3, 4])
