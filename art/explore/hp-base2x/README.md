# Heavy Plant at double scale: the shared base

Copy this folder to `art/explore/<slug>/` (no edits needed to run it: the slug is the folder's name), then change only your layer.

| Level | Edit | Leave byte-identical |
|---|---|---|
| Colour only | `palette.py` (hex values; keep material names, ramp lengths and `BASE`) | `painters.py`, `shapes/` |
| Texture only | `painters.py`, `palette.py` | `shapes/` |
| Shape, full | anything | |

Proof for the first two: `python3 art/explore/<slug>/shapes_digest.py` must print the geometry hash in `READY.md`,
and `diff -r -x __pycache__ art/explore/hp-base2x/shapes art/explore/<slug>/shapes` must print nothing.

- `shapes/`: one file per family, boxes only. A box carries the name of its surface: `b.box(lo, hi, "crown")`.
- `painters.py`: surfaces, marks, `SKINS` (model, then surface name, then the paint for each face), and `finish` (edge light
  and wear on every face). A new shape needs a `SKINS` entry for each new surface name. Boxes that share a name share a skin.
- In a painter used by a skin, `face.dir`, `face.box.lo`, `.hi`, `.name` and `face.model.name` say what is being painted.
  Inside `at`, `emit` and `doubled` the face is a fresh one without these. For the ends of a round bar `face.dir` is
  `"cap"` and `face.box` is None.
- Ladders, railings, wheel spokes and fans are thin boxes whose holes are painted (texel `None`). The digest does not
  see them; a texture-only variant should keep them open where they are open.
- Belt rubber is `belt_texel`; walls get tie holes, pour line and damp foot in `finish`.
