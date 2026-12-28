"""The sheets themselves, laid out to look at: tops at 1:1, edge strips at 3:1."""
from pathlib import Path
from PIL import Image
T = Path(__file__).resolve().parents[4] / "local/art-directions/fp-made-ground/tiles"
names = ["landfill", "foundation", "ice-platform", "space-platform-foundation"]
im = Image.new("RGB", (2 * 520, 2 * 520), (20, 20, 24))
for i, n in enumerate(names):
    im.paste(Image.open(T / (n + "_top.png")).convert("RGB"), (i % 2 * 520, i // 2 * 520))
im.save(T.parent / "look-tops.png")
rows = [Image.open(f).convert("RGBA") for n in names for k in ("lip", "side", "verge") for f in [T / ("%s_%s.png" % (n, k))] if f.exists()]
out = Image.new("RGB", (256 * 4 + 20, sum(r.height * 4 + 12 for r in rows)), (90, 20, 90))
y = 0
for r in rows:
    r = r.resize((r.width * 4, r.height * 4), 0)
    out.paste(r, (10, y), r)
    y += r.height + 12
out.save(T.parent / "look-strips.png")
