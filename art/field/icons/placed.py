"""Icons of what can be placed: the approved models themselves, from the same corner and in the same light, made small."""
import numpy as np
from PIL import Image
import scene
from items import ITEMS
from .solid import NEAR, RIGHT, SIZE, UP, outlined

R = scene.R
SS = 8
FROM = {"rail": "straight-rail"}                    # items whose model has another name
LOOKS = {"locomotive": (0, 8, None)}                                          # name: (shape, direction, pose) where the first look tells too little
HEAD = {"small-electric-pole": .42, "medium-electric-pole": .36, "big-electric-pole": .50, "rail-signal": .5, "rail-chain-signal": .56, "lightning-rod": .3, "lightning-collector": .6,
        "programmable-speaker": .75, "train-stop": .8}     # tall and thin: only so much from the top, or nothing is seen
NOSE = {"locomotive": .58, "cargo-wagon": .58, "fluid-wagon": .58}            # long: only so much of its near end
_LIB = None


def draw(name, n=SIZE):
    global _LIB
    _LIB = _LIB or scene.Lib()
    key = FROM.get(name, name)
    shape, way, pose = LOOKS.get(name, (sorted(ITEMS[key]["shapes"])[0] if ITEMS[key]["shapes"] else 0, 0, None))
    qs = R.placed(_LIB.mesh(_LIB.get(key), shape, pose), *ITEMS[key]["footprint"], (0, 0), way)
    x0, y0, x1, y1 = R.bounds(R.Ortho(tuple(RIGHT), tuple(-UP), tuple(NEAR)), qs)
    y1 = y0 + (y1 - y0) * HEAD.get(name, 1)
    if name in NOSE:
        x1, y0 = x0 + (x1 - x0) * NOSE[name], y1 - (y1 - y0) * NOSE[name]
    k = (n - 2) * SS / max(x1 - x0, y1 - y0) * (1.12 if name in HEAD else 1)
    cam = R.Ortho(tuple(RIGHT * k), tuple(-UP * k), tuple(NEAR)).to(n * SS / 2 - k * (x0 + x1) / 2, n * SS / 2 - k * (y0 + y1) / 2 if name not in HEAD else SS - k * y0)
    im = R.Canvas(n * SS, n * SS).quads(_LIB, cam, qs).settle()
    return small(np.asarray(im.col.convert("RGBA"), float), np.asarray(im.z, float), n, k)


def small(a, z, n, k):
    """An eighth the size: what is mostly there is there wholly, edges of what stands before are kept, and the contrast that the mean takes is given back."""
    al = a[..., 3:] / 255
    cells = lambda v: v.reshape(n, SS, n, SS, -1).sum((1, 3))      # noqa: E731
    cover = cells(al)[..., 0]
    c = cells(a[..., :3] * al) / np.maximum(cover, 1e-6)[..., None]
    on = cover >= SS * SS * .42
    deep = cells(np.where(al > 0, z[..., None], 0))[..., 0] / np.maximum(cover, 1e-6)
    pad = np.pad(np.where(on[..., None], c, np.nan), ((1, 1), (1, 1), (0, 0)), constant_values=np.nan)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            blur = np.nanmean([pad[1 + i:n + 1 + i, 1 + j:n + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
    c = np.where(on[..., None], c + .75 * (c - np.nan_to_num(blur)), 0)
    jump = np.zeros((n, n))
    for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
        near, there = np.roll(deep, st, ax), np.roll(on, st, ax)
        jump = np.maximum(jump, np.clip((near - deep) * k / SS / 5 - .5, 0, 1) * there * on)
    grey = c.mean(-1, keepdims=True)
    c = grey + (c - grey) * 1.22
    c = c * np.clip(158 / max(1, np.percentile(c[on].mean(-1), 86)), 1.1, 2.0) + 5        # dark machines are lifted, for the slot is dark too
    c = c * (1 - .34 * jump[..., None])
    out = np.zeros((n, n, 4), np.uint8)
    out[on, :3] = (np.clip(c[on], 0, 255) // 6 * 6).astype(np.uint8)
    out[on, 3] = 255
    return outlined(out)
