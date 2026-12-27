# Shared kit and presenter for the art directions

Every direction is drawn with the same cameras, light, scales and layouts, so
only the art differs. Python 3.11 and Pillow; nothing else. Run from the repo root.

```
python3 art/explore/<slug>/build.py                      bake every model
python3 art/explore/<slug>/build.py lab beacon           bake only these
python3 art/explore/_shared/present.py <slug> --model lab   one model, large, from all sides (--shape N)
python3 art/explore/_shared/check.py <slug>              the shared rules
python3 art/explore/_shared/present.py <slug>            every sheet (about 5 to 10 s)
python3 art/explore/_shared/present.py <slug> lineup top    only those sheets
python3 art/explore/_shared/compare.py                   all directions; open local/art-directions/compare/index.html
```

`present.py` works before the set is complete: a missing hero is a hatched box
labelled "(missing)". `art/explore/_example/` is a complete, deliberately plain direction.

## A direction's folder

```
art/explore/<slug>/palette.py     PALETTE = Palette({role: {material: [dark ... light]}})
                   painters.py    your surfaces and marks
                   <family>.py    each has models() -> [Model, ...]
                   build.py       copy _example/build.py and change the imports
local/art-directions/<slug>/bible.md     first heading = title, first sentence of text after it = pitch
                            models/      written by build.py
                            sheets/      written by present.py
```

Do not edit `_shared/`; ask for a change, since it alters every direction.

## A minimal model

```python
from kit import Model, anim
from kit.paint import bevel, emit, rect, solid

def lab():
    m = Model("lab", (3, 3), "none", pose={"work": .3})      # name, footprint in tiles, shape key
    body = m.part("body")
    body.box((1, 0, 1), (47, 24, 47), bevel("shell", 1),     # from, to, paint for every face
             up=solid("shell", 2),                           # per-face overrides
             south=bevel("shell", 1) + emit(rect(None, 6, 20, 6, "screen", 0)))
    body.box((22, 24, 4), (26, 40, 8), solid("steel", 1), rot=("x", 25, (24, 24, 6)))
    m.part("lamp").box((40, 24, 40), (42, 26, 42), solid("lamp", 1), glow=True)
    fan = m.part("fan", anim=anim("spin", (24, 0, 24), (0, 1, 0), "work", scale=90))
    fan.box((14, 25, 23), (34, 26, 25), solid("steel", 2))
    return m
```

- **Space.** Pixels, 16 to a block, whole numbers. x east, y up, z south, from the
  footprint's north-west bottom corner. Author facing **north**: belts carry north,
  inserters pick up at the north, the drill puts ore out at the north. The storage
  tank's ports are north at x 8, east at z 40, south at x 40, west at z 8; the
  chemical plant's are at x 8 and x 40 on the north and south. The scene's pipes run to those.
- **32 pixels.** `Model(..., res=32)`: every length in that model, including pivots,
  slide distances and `attach`, is then in 1/32 block.
- **Paint.** `+` layers paints. A painter is `Paint(fn)`, where `fn(face)` calls
  `face.set / rect / step`. A texel is `(material, tone)`; tones clamp to the ramp.
  `kit/paint.py` has neutral basics and always takes the material from you.
- **Emissive.** `emit(paint)` makes what it draws give light; `glow=True` does it for a whole box.
- **Rotation.** `rot=(axis, degrees, pivot)`; axis is "x", "y", "z" or a vector,
  right-handed (about x, positive tips up toward south; about z, east toward up; about y,
  south toward east). Pivot None is the box's centre. For several boxes together:
  `with part.rotated("x", 30, pivot): part.box(...)`.
- **Overlap.** In one part, a later box wins where two faces share a plane. Faces in
  *different* parts that share a plane flicker, and the check fails them.
- **Contact shadow.** A texel beside another box steps down one tone. `Model(..., contact=0)`
  turns it off. This is the only shading the kit adds; there is no weathering. For your own
  wear pass give `run(..., finish=fn)`: `fn(face, dir, pos, model, box)`, `pos(i, j)` the texel's place.
- **Overhang.** Static boxes must stay in the footprint unless `overhang=True`. Moving parts are free.
- **Round things.** `part.round` (stepped corners) and `part.cyl`.

## Shapes by code

| Hero | Codes needed |
|---|---|
| `transport-belt` | 0 straight, 1 fed from the west and turning north; 2 (from the east) if you can |
| `stone-wall`, `pipe` | all 16 masks of joined sides: N 1, E 2, S 4, W 8 |
| the rest | 0 |

Three ways, freely mixed: `m.part("x", shapes=[5, 10])`; `m.by_shape(codes, fn)`, which calls
`fn(m, code)` for each code; and for walls and pipes `m.connect(None, fn)`, which calls
`fn(part, side)` for each arm and draws it for every mask with that side. A joined side must
reach the tile edge; the check tests it.

Belt surfaces scroll: `belt.strips(m, texel)` then `belt.surface(m, y=4)` in `kit/belt.py`,
where `texel(lat, s)` gives the colour at a place across and along the belt and the kit makes
the straight and both curves.

## Pose

Moving parts are drawn still, at `pose={driver: value}` from the model over these defaults:
`work` .3, `progress` .4, `arm_rot` .12 turns, `arm_ext` = `attach.rest_ext`, `aim` .08, `travel` 0.
The scene and the field set `arm_rot` themselves, the same for everyone, so drive the
inserter's turn with `arm_rot` (0 over the pickup, .5 over the drop).

## Exported format

`art/TPMODEL.md`, version 1, plus these. All are optional; a model without them is unchanged.

| Where | Field | Meaning |
|---|---|---|
| model | `pixels_per_block`: 32 | Units of every length and texel in the model. Absent = 16. Scale by 16/this. |
| model | `emissive`: id | Second texture, same size and UVs as `texture`: the light-giving texels, clear elsewhere. |
| model | `pose`: {driver: value} | For the sheets only; the game ignores it. |
| strip | `emissive`: id | The same for a scrolling strip. |
| box | `emissive`: [dir] | Faces with at least one light-giving texel: draw these again, full-bright, from the emissive texture. Not listed on strips (test the strip's own field) or on `glow` boxes. |
| box | `rotation`: {`axis`: [x,y,z], `angle`: degrees, `origin`: [x,y,z]} | Below. |

**`rotation`.** `from`, `to` and `faces` describe the box unrotated. Turn it right-handed about
the unit vector `axis` through the point `origin` (model pixels) by `angle` (any number, not only
multiples of 22.5): `p' = origin + R(axis, angle) * (p - origin)`. It applies first, inside the
part: `M = M_parent * M_anim * M_rotation`. UVs do not change. Shade a turned face by the
direction its *turned* normal is nearest to. Faces that rotation could expose are always exported.

Files are flat in `models/`: `<name>.json`, `<name>.png`, `<name>_e.png`, `<name>_<strip>.png`,
and `palette.json`. Strips have no `stopped` twin or `.mcmeta` yet; the mod's build adds those.

## How the sheets are drawn

- Light is one level per face direction: up 1.0, north and south .8, east and west .6, down .5.
  No gradients, no cast shadows. Emissive texels ignore it.
- `lineup`, `silhouettes`, `tiers`, `scene-iso`: from the south-east; a block is 64 px tall. `top`: 64 px a tile.
- Texels are never smoothed when enlarged. Where a texel is smaller than a pixel (far away, and in the
  scale views) texels are averaged, as the game's mipmaps do; picking single texels would invent noise.
- The far row in `silhouettes` is a block at 26 px: thirty blocks away, 1080p, 70 degree view.

Limits: no partial transparency (cutout only), no glow cast on neighbours, no smoke or particles, no items
on belts, no power wires. Alpha is 0 or 255. Boxes only; at a crossing of two boxes the nearer pixel wins.

## The fixed scene (`layout.py`, `factory()`)

28 by 21 tiles, x east, z south.

- Ore x 1 to 5, z 11 to 16; the drill at 2,12 feeds the ore belt, z 11, x 2 to 12, eastward.
- Stone furnaces at 4,8 7,8 10,8, fed from the ore belt by inserters at z 10, emptied by inserters at
  z 7. An electric furnace at 6,13 with an inserter at 7,12.
- Plate belt: z 6, x 1 to 17, east, a curve at 18,6, then north along x 18.
- Assembling machines 1, 2, 3 at 4,2 8,2 12,2 with inserters at z 5; a fast inserter 15,3 into a steel chest 16,3.
- Express belt x 19, z 0 to 12, north; fast inserters 20,6 and 20,10 into four labs at 21,5 24,5 21,9 24,9.
  Beacon 21,1, substation 25,2.
- Storage tank 10,13; pipes 13 to 15,15 and a corner 16,15 into the chemical plant 16,12.
- Wall z 18, x 14 (end) to 26 (corner), north to 26,13 (end). Small poles at 6,9 12,9 2,1 11,4 15,11.
- Water in the south-west, stone under the labs, dirt patches, six plain cubes, a grey player figure.

`scene-eye` stands at x 1, z 6.5 on the plate belt, eyes 1.6 blocks up, looking east, 7 degrees down.

## The scale field (`field_cell()`)

One cell is 80 by 26 tiles, two production lines of 13. A line, north to south: machines (3), inserters,
two input belts, inserters, machines (3), inserters, output belt, inserters. Twelve machines to a block, two
blocks to a line, a 4-tile stone avenue after each with a substation, a tank or beacon, a chest and a pipe run.
Line 1: assembler 2 and lab over assembler 3 and drill, all plain belts. Line 2: electric furnace and
chemical plant over stone furnace and assembler 1, one of the two input belts express. That is 96 machines
and 464 belts, shown on its own at the top of `scale-high`. The field is that cell 2 by 6: 160 by 156
tiles, 1,152 machines, 5,568 belts.

## Rules (`check.py`)

Fails on: a missing hero or shape; a footprint that disagrees with the prototype dump; a face outside its
texture, not one texel per pixel, or without a one-texel gutter; a box off the grid, empty, or static and
outside the footprint; two faces in one plane; an arm that stops short of its edge; partial alpha; a
colour outside the declared palette; more than 1.5 times the quad budget. Warns when over budget, or taller
than 4.25 blocks (the room the sheets leave).

Budgets, quads for one shape: 3x3 machines 600, 2x2 350, inserters 150, chest 80, wall 70, belts, pipe
and small pole 60.
