"""All four model cards on one page: python3 cards.py out.png"""
import sys
from pathlib import Path
from PIL import Image
D = Path(__file__).resolve().parents[4] / "local/art-directions/fp-circuit-fixtures/sheets"
W = 1500
a, b, c, d = [i.resize((W, round(i.height * W / i.width)), Image.LANCZOS) for i in (Image.open(D / ("model-%s.png" % n)) for n in ("small-lamp", "display-panel", "programmable-speaker", "power-switch"))]
im = Image.new("RGB", (W * 2, max(a.height + b.height, c.height)), (182, 186, 189))
im.paste(a, (0, 0)), im.paste(b, (0, a.height)), im.paste(c, (W, 0))
im.save(sys.argv[1])
