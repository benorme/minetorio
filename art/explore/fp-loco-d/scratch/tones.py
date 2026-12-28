"""Where each big red plane lands between two tones, after the wear pass."""
import sys, json
from collections import Counter
from pathlib import Path
E = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(E / "fp-loco-d"), str(E / "bw-field"), str(E / "_shared2")]
import palette
palette.PAINTS.update(json.loads((E / "fp-loco-d/paints.json").read_text())["PAINTS"])
palette.PALETTE = palette.make()
import painters
real = painters._round
seen = {}
def spy(f):
    if f.w * f.h > 500:
        v = sorted(t[1] for r in f.px for t in r if t and len(t) == 2 and t[0] == "railred")
        if len(v) > 300:
            seen[len(seen), f.w, f.h] = [round(v[int(len(v) * q)], 2) for q in (.05, .25, .5, .75, .95)]
    real(f)
painters._round = spy
import train
for m in train.models():
    seen.clear()
    m.bake(palette.PALETTE, painters.finish)
    print(m.name)
    for k, v in seen.items():
        print("  ", k[1:], v)
