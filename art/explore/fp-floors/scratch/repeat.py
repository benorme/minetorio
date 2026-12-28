"""repeat.py <out>: 96 by 96 tiles of each plain floor under rival rules for picking the patch, 6 px to a tile, as it is and
with its contrast doubled, so that a repeat the eye might find shows."""
import sys
from scene import *                                              # noqa: F403
from kit.paint import hash_
from PIL import ImageEnhance
RULES = [("walk", lambda x, z: (x + 2 * z) & 3), ("walk, half steps, hashed", lambda x, z: (x + 2 * z + (z >> 1) + hash_(x >> 2, z >> 2, 7)) & 3), ("hash", lambda x, z: hash_(x, z, 7) & 3)]
ims = []
for n in ("stone-brick", "concrete", "refined-concrete"):
    sh = png(n + "_sheet").convert("RGB")
    ps = [sh.crop((k % 2 * 256, k // 2 * 256, k % 2 * 256 + 256, k // 2 * 256 + 256)).resize((48, 48), Image.BOX) for k in range(4)]
    for t, f in RULES:
        im = Image.new("RGB", (576, 576))
        for z in range(12):
            for x in range(12):
                im.paste(ps[f(x, z)], (x * 48, z * 48))
        im.paste(ImageEnhance.Contrast(im).enhance(3).crop((0, 288, 576, 576)), (0, 288))
        ims.append(im)
grid(ims, 3).save(sys.argv[1])
