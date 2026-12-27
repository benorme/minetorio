# The `tpmodel` format, version 1

Written by `art/build.py`, read by the mod. All paths are under
`assets/throughput/`. Never edit the output by hand.

| Path | What |
|---|---|
| `tpmodels/index.json` | `{format, models: [name], families: {family: [name]}}` |
| `tpmodels/<prototype>.json` | one model |
| `textures/block/machine/<prototype>.png` | its texture, power-of-two sides |
| `textures/block/strip/belt_t<tier>_<straight\|curve_w\|curve_e>.png` + `.mcmeta` | scrolling belt surface |
| `textures/block/ground/<bare_earth\|turf\|sand\|stone_path\|concrete>_<0..2>.png` | ground, three variants each |
| `textures/item/<item>.png` | 16x16 icons; use `missing` when there is no file |

All alpha is 0 or 255: render everything as **cutout**, nothing is translucent.

## Space

Pixels, 16 per block. Origin is the footprint's north-west bottom corner; x east,
y up, z south. Every model is authored facing **north** (direction 0). To place
direction `d` (0..15), rotate clockwise seen from above by `d * 22.5` degrees
about the footprint centre `(8w, 8h)`. Coordinates may leave the footprint only
in moving parts, or when `overhang` is true.

"North" means: belts and undergrounds carry items north; inserters pick up from
the north and drop to the south; drills output north; the boiler's steam leaves
north; the shore pump's intake is north and its outlet south; a pipe-to-ground
joins its neighbour to the north.

## Model

| Field | Type | Meaning |
|---|---|---|
| `format` | 1 | |
| `name` | string | prototype name |
| `footprint` | [w, h] | tiles, x then z |
| `height` | int | tallest box, px |
| `texture` | id | sprite id, e.g. `throughput:block/machine/lab` |
| `texture_size` | [w, h] | texels; divide `faces` values by this |
| `shape_key` | string? | which shape-code table applies; `none` means always 0 |
| `overhang` | bool? | static boxes may leave the footprint |
| `strips` | {key: strip}? | animated sprites used by parts |
| `attach` | object? | named points, below |
| `parts` | [part] | parents always come before children |

**Strip:** `{texture, frame: [16, 16], frames: 16}`. The PNG is 16x256, frames
stacked downward, each scrolled one texel further. The `.mcmeta` gives the frame
order and time so an atlas sprite runs at true belt speed: 0.5, 1, 1.5 and 2
texels per tick for tiers 1 to 4.

**Attach:**
- `item_y`: height of the surface items ride on (belts, 4).
- `wire`: [x, y, z] where a power wire meets the pole.
- `hand: {part, pos}`: where a held item is drawn, in that part's space.
- `rest_ext`: the arm extension, in tiles, the geometry was authored at.

## Part

| Field | Type | Meaning |
|---|---|---|
| `name` | string | unique in the model |
| `shapes` | [int]? | draw only when the entity's shape code is listed; absent = always |
| `strip` | string? | faces use this strip, not `texture`; their coordinates are in frame 0 |
| `parent` | string? | inherits that part's transform |
| `anim` | anim? | moving part |
| `boxes` | [box] | |

A part with neither `anim` nor `parent` is static: bake it into the chunk mesh.
Every other part is drawn per frame.

**Box:** `{from: [x,y,z], to: [x,y,z], faces: {dir: [u0,v0,u1,v1]}, glow?: true}`.
`dir` is `north south east west up down`. Hidden faces are already removed; draw
exactly the faces listed. UVs are whole texels, one per pixel, never flipped:
(u0, v0) is the top-left of the face **seen from outside**, where "up" on the
page is world up for side faces, north for `up` and south for `down`. So u runs
east on south, up and down faces, west on north, north on east, south on west.
`glow` faces render full-bright.

## Anim

`value = offset + scale * wave(rate * driver)`

| Field | Default | Meaning |
|---|---|---|
| `kind` | | `spin` and `swing`: rotate by `value` degrees; `slide`: move by `value` px |
| `pivot` | | point on the axis, model space (unused by `slide`) |
| `axis` | | unit vector; rotation is right-handed about it |
| `driver` | | input, below |
| `scale` | | degrees or px per driver unit |
| `offset` | 0 | added after scaling |
| `rate` | 1 | multiplies the driver before the wave |
| `wave` | `none` | `tri`: `1 - abs(2 * frac(v) - 1)`, for strokes |

`spin` turns freely and may be skipped when far away; `swing` is a real pose and
must be drawn. A child applies its own transform inside its parent's:
`M = M_parent * M_self`.

| Driver | Unit | Source |
|---|---|---|
| `work` | seconds spent working, kept by the client | advances while `Anim.state != 0` |
| `progress` | 0..1 | `Anim.progress / 255` |
| `arm_rot` | turns, 0 = pickup side, clockwise from above | `Arm.rot / 65536`, less the entity's own direction if `rot` is absolute |
| `arm_ext` | tiles from pivot to hand | `Arm.ext / 256` |

## Shape codes

| `shape_key` | Codes |
|---|---|
| `belt` | 0 straight; 1 fed from the **west** side, turning to north; 2 fed from the **east** side |
| `underground` | 0 entry (hood at the north end), 1 exit (hood at the south end) |
| `pipe` | bit mask of connected sides: N 1, E 2, S 4, W 8 |
| `fluid_ports` | 0 no ports, 1 ports shown (assembler with a fluid recipe, drill on a fluid-fed ore) |
| `none` | always 0 |

Belt codes are relative to the belt's own direction.

## Adding a machine

Add a function to a file in `art/models/` and list it in `models()`. Use the
hardware in `tp_art/kit.py`: `slot` (item flaps, y 8 to 16), `flange` (pipe
ports, y 3 to 9), `band` (tier enamel), `stack`, `lamp`. Then run
`python3 art/build.py --preview <family>` and look at `local/art-preview/`.

The build fails on: a face outside its texture or not 1:1, a box off the grid, a
static box outside the footprint, two faces fighting in one plane, a colour
outside `tp_art/palette.py`, or a footprint that disagrees with the local
prototype dump (skipped when there is no dump). `--check` verifies that the
files on disk match the source.
