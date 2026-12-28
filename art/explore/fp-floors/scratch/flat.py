"""The sheets flat: a close crop and a whole patch, side by side, and the edge sheets."""
import sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[4]
M = ROOT / "local/art-directions/fp-floors/models"
N = ["stone-brick", "concrete", "hazard-concrete", "refined-concrete", "refined-hazard-concrete"]
out = Image.new("RGB", (5 * 400 + 40, 400 + 10 + 512 // 2 * 0 + 390 + 10 + 200), (182, 186, 189))
for i, n in enumerate(N):
    im = Image.open(M / (n + "_sheet.png")).convert("RGB")
    out.paste(im.crop((40, 40, 140, 140)).resize((400, 400), 0), (i * 410, 0))
    out.paste(im.crop((60, 60, 450, 450)), (i * 410, 410))
    e = Image.open(M / (n + "_edge.png")).convert("RGBA").crop((0, 0, 100, 48)).resize((400, 192), 0)
    out.paste(e, (i * 410, 810), e)
    print(n, [round(v) for v in im.resize((1, 1), Image.BOX).getpixel((0, 0))])
out.save(sys.argv[1])
