"""Scratch: the first corner, top and eye view of each chest, side by side; the row cropped close."""
from pathlib import Path
from PIL import Image
D = Path(__file__).resolve().parents[4] / "local/art-directions/fp-robot-chests-a/sheets"
K = ["storage", "passive-provider", "active-provider", "requester", "buffer"]
ims = [Image.open(D / ("model-%s-chest.png" % k)).convert("RGB") for k in K]
W, H = ims[0].size
o = Image.new("RGB", (5 * 520, 520 + 520 + 460), (182, 186, 190))
for i, im in enumerate(ims):
    o.paste(im.crop((40, 80, 730, 760)).resize((520, 512), Image.LANCZOS), (i * 520, 0))
    o.paste(im.crop((40, 790, 730, 1460)).resize((520, 505), Image.LANCZOS), (i * 520, 520))
    o.paste(im.crop((1530, 798, 2268, 1450)).resize((520, 460), Image.LANCZOS), (i * 520, 1040))
o.save(D / "five.png")
r = Image.open(D / "look-row.png").convert("RGB")
r.crop((650, 270, 3250, 1690)).save(D / "row.png")
