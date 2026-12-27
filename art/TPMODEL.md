# The `tpmodel` format, version 1

Written by `art/build.py`, read by the mod. All paths are under
`assets/throughput/`. Never edit the output by hand.

| Path | What |
|---|---|
| `tpmodels/index.json` | `{format, models, families, aliases, skipped}`, see Lookup |
| `tpmodels/<prototype>.json` | one model |
| `textures/block/machine/<prototype>.png` | its texture, power-of-two sides |
| `textures/block/strip/belt_t<tier>_<straight\|curve_w\|curve_e>.png` + `.mcmeta` | scrolling belt surface |
| the same name + `_stopped.png` | one still frame, for a belt that is backed up |
| `textures/block/ground/<kind>_<0..2>.png` | ground, listed under Ground |
| `textures/item/<item>.png` | 16x16 icons; use `missing` when there is no file |

All alpha is 0 or 255, so render everything as **cutout**. The one exception is
the pollution haze (see Effects).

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
| `variants` | int? | with `shape_key` `variant`: how many looks; pick code 0..n-1 by hashing the position |
| `overhang` | bool? | static boxes may leave the footprint |
| `strips` | {key: strip}? | animated sprites used by parts |
| `attach` | object? | named points, below |
| `parts` | [part] | parents always come before children |

**Strip:** `{texture, stopped, frame: [16, 16], frames: 16}`. `stopped` is the still
twin of `texture`; same UVs. The PNG is 16x256, frames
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
exactly the faces listed. One box may appear as several entries, each with some of
its faces, where overlapping faces were trimmed. Every face has a one-texel gutter
in the texture, filled by extruding its own edge. UVs are whole texels, one per pixel, never flipped:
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
| `aim` | turns, 0 = model north, clockwise from above | turret or gun heading, less the entity's direction |
| `travel` | tiles moved since spawn | rolling stock, vehicles, walking creatures |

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

## Track kit

Rails are not tile-aligned boxes, so the mod repeats these along the path. All
dimensions are px; the path runs down the centre line x = 16 of a 32 px strip.

| Piece | Use |
|---|---|
| `kit-rail` | one rail, 16 px of run along z, centred on x = 8. Place two, 18 px apart (centres at 7 and 25 of the strip) |
| `kit-sleeper` | 30 x 6 px timber, y 1 to 4, one every 10 px of path |
| `ground/rock` | ballast, a 32 px wide ribbon at y 1, under the sleepers |
| `kit-deck` | raised track: deck y 48 to 52 with kerbs, 16 px of run; rails and sleepers sit 52 px higher |
| `rail-support` | the pillar under `kit-deck`; its cap ends at y 48 |

Rail head is at y 7. Vehicle models already sit on it: draw them at the track's
own ground height (or +52 raised). Rolling stock is 6 tiles long and centred on
its footprint; `rail-ramp` interpolates height 0 to 52.

## Dynamic models

Robots (`logistic-robot`, `construction-robot`) are authored at y 0 to 9; the mod
adds flight height. Borer body rings (`*-demolisher-segment-*`) are single rings
to string along the creature's path. `cargo-pod` and `rocket-silo-rocket` rise
with `travel`, which for these two is height above the ground in tiles; shape 1
(`lit`) shows the engine fire. Asteroids (`small`, `medium`, `big`; `huge` is an
alias of `big` at 2.25) and `*-asteroid-chunk` have no motion of their own:
tumble them slowly about their centre and drift them south.

## Style

Dieselpunk, all original. Materials and tier colours live in
`tp_art/palette.py`; the tier table there is the only place a tier hue is
written. `tp_art/weather.py` puts rust, chips, oil and dust on every face from
geometry and a position hash, so model files paint surfaces clean.

## Adding a machine

Add a function to a file in `art/models/` and list it in `models()`. Use the
hardware in `tp_art/kit.py`: `slot` (item flaps, y 8 to 16), `flange` (pipe
ports, y 3 to 9), `band` (tier enamel), `stack`, `lamp`. Then run
`python3 art/build.py --preview <family>` and look at `local/art-preview/`.

The build fails on: a face outside its texture or not 1:1, two faces without a
clear gutter between them, a box off the grid, a
static box outside the footprint, two faces fighting in one plane, a colour
outside `tp_art/palette.py`, or a footprint that disagrees with the local
prototype dump (skipped when there is no dump). `--check` verifies that the
files on disk match the source.
