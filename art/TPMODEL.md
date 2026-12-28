# The `tpmodel` format, version 1

Written by `art/build.py`, read by the mod. All paths are under
`assets/throughput/`. Never edit the output by hand.

| Path | What |
|---|---|
| `tpmodels/index.json` | `{format, models, families, aliases, skipped}`, see Lookup |
| `tpmodels/<prototype>.json` | one model |
| `textures/block/machine/<prototype>.png` | its texture, power-of-two sides |
| `textures/block/strip/<name>.png` | the frames of a surface that runs, one below another |
| `textures/block/ground/<kind>_<0..2>.png` | ground, listed under Ground |
| `textures/item/<item>.png` | 32x32 icons, drawn by `field/icon.py`; use `missing` when there is no file |

All alpha is 0 or 255, so render everything as **cutout**. The exceptions are
sheets named by `glass`, and the pollution haze (see Effects).

Two sources feed one build. `field/` holds the designs the owner approved, at 32
px to a tile, with a table of what each is and does (`field/items.py`); they are
taken as they are, with `states.py` saying what becomes of their parts as they
work. What has no approved design yet comes from `models/`, at 16 px to a tile.
`cut.py` makes the few pieces the mod lays or stretches out of approved ones.

## Lookup

For a prototype name: use `tpmodels/<name>.json` if `models` lists it; else
`aliases[name]` gives `{model, scale?}`: draw that model, scaled about the
footprint centre at ground level (default 1); else `skipped[name]` is the reason
it has no model. Names starting `kit-` are parts and stand-ins, not prototypes.

## Ground

Nine kinds, three interchangeable variants each (`_0`, `_1`, `_2`):
`bare_earth`, `turf` (dead grass), `sand`, `stone_path`, `concrete`, `rock`,
`shallows`, `lava`, `open-space`. Variants are quiet enough to pick evenly by position.
`concrete_1` has a hairline crack and `concrete_2` light pitting; weighting them
lower (8:1:1) looks a little better still.

`lava` is dark crust; draw `lava_<n>_glow.png` over it full-bright (cutout, only
the cracks) so the crust itself stays unlit. `open-space` is the void round a
platform: draw it unlit, and rotate each tile a random quarter turn so the stars
do not line up. Better still, leave it out and let the sky show: on platform
surfaces the mod should use a near-black sky with sparse dim stars, no sun disc,
clouds or horizon fog, so the platform reads as floating.

## Effects

`index.json` has `effects: {name: {texture, frame: [w, h], frames, ticks,
blend?}}`. Files are `textures/effect/<name>.png`, frames stacked downward,
`ticks` game ticks per frame (0 = still). Flat sprites point east (+u): turn them
along the path and draw full-bright, except shells, dust and smoke.

| Name | Use |
|---|---|
| `slug`, `shell`, `rocket`, `acid` | projectiles in flight |
| `tracer` | gunfire: one quad along the line, bright end first |
| `beam_laser`, `beam_arc` | one-block segments; repeat end to end, they join |
| `muzzle`, `flame` | at the barrel (from its left edge); flamethrower and burning ground |
| `impact_flash`, `impact_dust`, `impact_acid`, `blast`, `smoke` | play once and remove; `blast` is 32x32 |
| `health_bar` | four 32x4 rows: 0 empty frame, then fills for over 60%, 30 to 60%, under 30%. Crop the fill's width to 1 + 30 * health |
| `haze_1`, `haze_2`, `haze_3` | pollution, light to heavy. The only textures with partial alpha (`blend`): tile as an overlay or fog layer, one strength per chunk |

## Space

Pixels, `pixels_per_block` to a tile (the name is from when a tile was one block),
16 unless the model says so. Origin is the footprint's north-west bottom corner; x east,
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
| `variants` | int? | with `shape_key` `variant`: how many looks; pick code 0..n-1 by hashing the position |
| `overhang` | bool? | static boxes may leave the footprint |
| `strips` | {key: strip}? | sprites that run, used by parts |
| `pixels_per_block` | int? | 16 or 32; everything measured in px goes by it |
| `emissive`, `emissive_size` | id?, [w, h] | sheet of the texels that give light; only boxes with `lights` use it |
| `glass` | id? | see-through sheet drawn over the faces that boxes list as `glass`, same UVs |
| `lights_idle` | 0..1? | what stays of `emissive` light while the thing does not work; absent = all |
| `hold` | {driver: value}? | drivers that keep this value whatever the core says |
| `pose` | {driver: value}? | what to picture the model at, for icons and corner shading |
| `turn` | 0..15? | how it already stands when the core says north, in sixteenths clockwise |
| `size` | number? | how much larger than its boxes it is to be seen, about its middle on the ground; creatures and asteroids |
| `attach` | object? | named points, below |
| `parts` | [part] | parents always come before children |

**Strip:** `{texture, frame: [w, h], frames, rate, emissive?}`. Frames are stacked
downward, each scrolled one texel further. `rate` is frames to a tick of the core,
one frame being 1/16 tile: 0.5, 1, 1.5 and 2 for tiers 1 to 4. The still frame 0 is
in the chunk's mesh; a running belt is drawn a hair above it, and the shader picks
the frame from the core's clock, so a belt that stops costs nothing and needs no
second texture.

**Attach:**
- `item_y`: height of the surface items ride on (belts, 4).
- `wire`: [x, y, z] where a power wire meets the pole.
- `hand: {part, pos}`: where a held item is drawn, in that part's space.
- `rest_ext`: the arm extension, in tiles, the geometry was authored at.
- `couplers`: [z, z] of the heads of a vehicle's front and back couplers.

## Part

| Field | Type | Meaning |
|---|---|---|
| `name` | string | unique in the model |
| `shapes` | [int]? | draw only when the entity's shape code is listed; absent = always |
| `strip` | string? | faces use this strip, not `texture`; their coordinates are in frame 0 |
| `parent` | string? | inherits that part's transform |
| `anim` | anim? | moving part |
| `idle` | 0..1? | brightness left while the thing does not work; 0 is not drawn |
| `unpowered` | 0..1? | the same while it has no power |
| `blink` | seconds? | from one flash to the next, while it works |
| `lod` | `near`, `far`? | draw it only near, or only from 56 blocks on; absent = always |
| `boxes` | [box] | |

A part with none of `anim`, `idle`, `unpowered`, `blink` or a parent that has is
static: it is baked into the chunk's mesh. The rest are instances of meshes that
stay on the GPU, and are written again only when they move or change.

**Box:** `{from: [x,y,z], to: [x,y,z], faces: {dir: [u0,v0,u1,v1]}, glow?: true}`.
`dir` is `north south east west up down`. Hidden faces are already removed; draw
exactly the faces listed. One box may appear as several entries, each with some of
its faces, where overlapping faces were trimmed. Every face has a one-texel gutter
in the texture, filled by extruding its own edge. UVs are whole texels, one per pixel, never flipped:
(u0, v0) is the top-left of the face **seen from outside**, where "up" on the
page is world up for side faces, north for `up` and south for `down`. So u runs
east on south, up and down faces, west on north, north on east, south on west.
`glow` faces render full-bright. A box may also have `rotation: {axis, angle,
origin}` (degrees, right-handed), `lights: {dir: [x0,y0,x1,y1,u,v]}` (a rectangle
of the face and the corner of its picture in `emissive`) and `glass: [dir]`.

## Anim

`value = offset + scale * wave(rate * driver)`

| Field | Default | Meaning |
|---|---|---|
| `kind` | | `spin` and `swing`: rotate by `value` degrees; `slide`: move by `value` px; `step`: a leg, below |
| `pivot` | | point on the axis, model space (unused by `slide`) |
| `axis` | | unit vector; rotation is right-handed about it |
| `driver` | | input, below |
| `scale` | | degrees or px per driver unit |
| `offset` | 0 | added after scaling |
| `rate` | 1 | multiplies the driver before the wave |
| `wave` | `none` | `tri`: `1 - abs(2 * frac(v) - 1)`, for strokes |

`step` is a leg that walks, in one part: it turns about `axis` and is lifted about `lift_axis`, both through `pivot`.
With `t = frac(rate * driver + phase)`, while `t < 0.6` the foot stands and `turn = scale * (1 - 2 * t / 0.6)`, `lift = 0`;
after that `k = (t - 0.6) / 0.4`, `turn = scale * (2 * k * k * (3 - 2 * k) - 1)`, `lift = lift * sin(pi * k)`, all in degrees.
`M = turn * lift`. `rate` is steps to a tile, just so many that a standing foot does not slide; a model drawn at a scale
walks on `travel / scale`. `art/field/body.py` has it as `stride`, and `laying.json` answers for it.

`spin` turns freely and may be skipped when far away; `swing` is a real pose and
must be drawn. A child applies its own transform inside its parent's:
`M = M_parent * M_self`.

| Driver | Unit | Source |
|---|---|---|
| `work` | seconds spent working, kept by the client | advances while `Anim.state != 0` |
| `progress` | 0..1 | `Anim.progress / 255` |
| `arm_rot` | turns, 0 = pickup side, clockwise from above | `Arm.rot / 65536`, less the entity's own direction if `rot` is absolute |
| `arm_ext` | tiles from pivot to hand | `Arm.ext / 256` |
| `aim` | turns, 0 = model north, clockwise from above | turret or gun heading, less the entity's direction |
| `travel` | tiles moved since spawn | rolling stock, vehicles, walking creatures |
| `attack` | 0..1 | through one bite, shot or strike; 0 at rest |
| `rise` | 0..1 | how far a worm is out of its burrow; 1 when nothing is said |
| `bogie_front`, `bogie_back` | how the track runs under a carriage's front and its back joint, in turns clockwise from its own heading; 0 on straight track | the side frames of rolling stock, which carry its axles (`cut.py`) |

## Shape codes

| `shape_key` | Codes |
|---|---|
| `belt` | 0 straight; 1 fed from the **west** side, turning to north; 2 fed from the **east** side |
| `underground` | 0 entry (hood at the north end), 1 exit (hood at the south end) |
| `pipe` | bit mask of connected sides: N 1, E 2, S 4, W 8 |
| `fluid_ports` | 0 no ports, 1 ports shown (assembler with a fluid recipe, drill on a fluid-fed ore) |
| `pipe` | also used by `heat-pipe` and `stone-wall` (connected neighbours) |
| `lit` | 0 dark, 1 lit (lamp) |
| `signal` | 0 clear, 1 caution, 2 stop, 3 unlit |
| `variant` | 0..`variants`-1, any |
| `none` | always 0 |

Belt codes are relative to the belt's own direction.

`progress` also drives: gate (1 = sunk, open), silo doors (1 = open), power switch
(1 = closed circuit), battery charge.

## Track

`track.json` and `textures/block/track/track.png` are all of track but the ramp:
see `field/TRACK.md`. `TrackKit.java` makes a mesh of each kind of piece, turn and
height once, and every piece in the world is one of those, moved. Ramps are the `rail-ramp` model. Raised track lies 3 tiles up. Vehicles stand on
the track's own height. `kit-drawbar` is stretched between couplers of a train
that do not meet.

## Floors and made ground

These have no model. `art/build.py` writes `laying.json` (rule, rank, widths and
sheets of each) and the sheets themselves to `textures/block/laid/`, padded to
whole sixteens with their own edge. `Laying.java` is `field/laying.py` in Java and
is tested against `field/laying.json`; `world/Laid.java` says which tile is drawn
as which. `FloorModel.java` joins the tops of a game chunk where the light is
even, and lays a tile block by block only where it bends. Soils are the exception:
an ordinary model of 16 shapes, its shape taken from the place (`soilShape`).
What the rule wants and the mod does not do yet: liquids one block lower under
foundation and ice platform.

## Hidden faces

A still face on a tile's border is left out where still faces of the next thing
cover all of it (`BakedTpModel.Cell`). Holes and glass cover nothing. So let boxes
of a run end flush on the border, with the same section at both ends.

## Dynamic models

Robots (`logistic-robot`, `construction-robot`) are authored at y 0 to 9; the mod
adds flight height. Borer body rings (`*-demolisher-segment-*`) are single rings
to string along the creature's path. `cargo-pod` and `rocket-silo-rocket` rise
with `travel`, which for these two is height above the ground in tiles; shape 1
(`lit`) shows the engine fire. Asteroids (`small`, `medium`, `big`; `huge` is an
alias of `big` at 2.25) and `*-asteroid-chunk` have no motion of their own:
tumble them slowly about their centre and drift them south.

## Style of `models/`

Dieselpunk, all original. Materials and tier colours live in
`tp_art/palette.py`; the tier table there is the only place a tier hue is
written. `tp_art/weather.py` puts rust, chips, oil and dust on every face from
geometry and a position hash, so model files paint surfaces clean.

## Adding a machine

An approved design goes into `field/` (see its README), and `states.py` says
what its parts do. For anything else add a function to a file in `art/models/` and list it in `models()`. Use the
hardware in `tp_art/kit.py`: `slot` (item flaps, y 8 to 16), `flange` (pipe
ports, y 3 to 9), `band` (tier enamel), `stack`, `lamp`. Then run
`python3 art/build.py --preview <family>` and look at `local/art-preview/`.

The build fails on: a face outside its texture or not 1:1, two faces without a
clear gutter between them, a box off the grid, a
static box outside the footprint, two faces fighting in one plane, a colour
outside `tp_art/palette.py`, or a footprint that disagrees with the local
prototype dump (skipped when there is no dump). `--check` verifies that the
files on disk match the source.
