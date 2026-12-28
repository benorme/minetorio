"""Several designs side by side from the same few cameras."""
import sys
from PIL import Image
sys.argv = [sys.argv[0], *sys.argv[1:]]
keys = sys.argv[1].split(",")
views = sys.argv[2:]
import subprocess
from pathlib import Path
S = Path(__file__).resolve().parents[4] / "local/art-directions/fp-loco-d/sheets"
for k in keys:
    subprocess.run([sys.executable, str(Path(__file__).with_name("look.py")), k, *views], check=True, stdout=subprocess.DEVNULL)
ims = [Image.open(S / ("_look_%s.png" % k)) for k in keys]
o = Image.new("RGB", (sum(i.width + 10 for i in ims), max(i.height for i in ims)), (182, 186, 189))
x = 0
for i in ims:
    o.paste(i, (x, 0))
    x += i.width + 10
o.save(S / "_trio.png")
print(S / "_trio.png", o.size)
