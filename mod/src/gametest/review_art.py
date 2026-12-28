"""Packs designs under review as a throwaway mod, so that the gallery can show them.

    python3 review_art.py OUT ROOT slug:model[,model...] ...

ROOT is the main checkout. Reads ROOT/local/art-directions/<slug>/models and never writes there.
Then: ./gradlew runClientGameTest -Part=OUT

What the kit does not export yet is made here, in the form the loader reads:
- glass, from glass.json (material to opacity) and the palette: see glass();
- the resting frame and the .mcmeta of scrolling strips.
"""
import json
import shutil
import sys
from pathlib import Path
from PIL import Image


def find(root, slug, name):
    for d in (root / "local/art-directions" / slug / "models", root / "art/explore" / slug, root / "local/art-directions" / slug):
        if (d / name).exists():
            return json.loads((d / name).read_text())
    return {}


def panes(root, slug):
    """Colour to opacity."""
    out, want = {}, find(root, slug, "glass.json")
    for ramps in find(root, slug, "palette.json").values():
        for material, tones in ramps.items() if isinstance(ramps, dict) else ():
            for c in tones if material in want else ():
                out[tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))] = want[material]
    return out


def glass(m, image, clear, ref):
    """Model field "glass": a texture with the UVs of "texture" that holds the see-through texels at their
    real alpha; "texture" is clear there. Box field "glass": the faces that have at least one."""
    pane = Image.new("RGBA", image.size)
    px, gx = image.load(), pane.load()
    found = False
    for p in m["parts"]:
        for b in p["boxes"] if "strip" not in p else ():
            faces = []
            for d, (u0, v0, u1, v1) in b["faces"].items():
                for v in range(v0, v1):
                    for u in range(u0, u1):
                        c = px[u, v]
                        if c[3] and c[:3] in clear:
                            gx[u, v] = (*c[:3], round(255 * clear[c[:3]]))
                        if gx[u, v][3]:
                            px[u, v] = (0, 0, 0, 0)
                            faces.append(d) if d not in faces else None
            if faces:
                b["glass"] = faces
                found = True
    if found:
        m["glass"] = ref
    return pane if found else None


def main(out, root, *jobs):
    out, root = Path(out), Path(root)
    shutil.rmtree(out, ignore_errors=True)
    assets = out / "assets/throughput"
    for d in ("tpmodels", "textures/block/machine", "textures/block/strip"):
        (assets / d).mkdir(parents=True)
    names, sources = [], {}
    for job in jobs:
        slug, models = job.split(":")
        src = root / "local/art-directions" / slug / "models"
        clear = panes(root, slug)
        for model in models.split(","):
            name = "review-" + model
            m = json.loads((src / (model + ".json")).read_text())
            m["name"], m["texture"] = name, "throughput:block/machine/" + name
            image = Image.open(src / (model + ".png")).convert("RGBA")
            pane = glass(m, image, clear, m["texture"] + "_g") if clear else None
            if pane:
                pane.save(assets / "textures/block/machine" / (name + "_g.png"))
            image.save(assets / "textures/block/machine" / (name + ".png"))
            if "emissive" in m:
                m["emissive"] = m["texture"] + "_e"
                shutil.copy(src / (model + "_e.png"), assets / "textures/block/machine" / (name + "_e.png"))
            for key, s in m.get("strips", {}).items():
                w, h = s["frame"]
                for field in ("texture", "emissive"):
                    if field not in s:
                        continue
                    file = s[field].rsplit("/", 1)[1]
                    im = Image.open(src / (file + ".png")).convert("RGBA")
                    s[field] = "throughput:block/strip/review-" + file
                    im.save(assets / "textures/block/strip" / ("review-%s.png" % file))
                    meta = {"animation": {"width": w, "height": h, "frametime": 1}}
                    (assets / "textures/block/strip" / ("review-%s.png.mcmeta" % file)).write_text(json.dumps(meta))
                    if field == "texture":
                        im.crop((0, 0, w, h)).save(assets / "textures/block/strip" / ("review-%s_stopped.png" % file))
                        s["stopped"] = s["texture"] + "_stopped"
            (assets / "tpmodels" / (name + ".json")).write_text(json.dumps(m, separators=(",", ":")))
            names.append(name)
            sources[name] = [slug, model]
    (assets / "tpmodels/index-review.json").write_text(json.dumps({"families": {"review": names}}))
    (out / "sources.json").write_text(json.dumps(sources))
    (out / "fabric.mod.json").write_text(json.dumps({"schemaVersion": 1, "id": "throughput-review-art", "version": "1.0.0"}))
    print("\n".join(names))


main(*sys.argv[1:])
