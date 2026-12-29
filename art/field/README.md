# The production art

The only source the mod's art is built from. Design work happens in `art/explore/`;
what the owner approves there is moved here and proven to be unchanged.

    python3 art/field/build.py [names]             build into local/field/
    python3 art/field/build.py --check [names]     compare with what was approved; writes nothing
    python3 art/field/build.py --accept [names]    the same, then record it in approved.json
    python3 art/field/build.py --replace name...   record an approved design anew: only once the owner said yes to the change

The approved files are in `local/art-directions/`. From a second worktree the main
checkout's are used; `--approved DIR` or `TP_ART_APPROVED` names another place.

Names may be patterns: `'*-belt'`. Python and Pillow are all it needs.

## What is here

| | |
|---|---|
| `palette.py` | every colour, and which materials are see-through |
| `painters.py` | what is drawn on faces; `finish`, the wear pass, is at the end |
| `shapes.py` | round, sloped and turned things made of boxes |
| `kit/` | boxes, parts, baking, packing, export. Knows nothing of this direction |
| `machines/` | one module per family. A section per design, its models in `MODELS` |
| `items.py` | the table: footprint, wear, shapes, moving parts, what to hide, how it is laid, notes |
| `laying.py` | the rules for what is laid tile by tile, as code to copy; `laying.json` has answers to test against |
| `track.py` | how track is laid along its line, in words in `TRACK.md`; `track.json` has it in numbers |
| `growth.py` | leaves, limbs and bark, drawn on cut-out sheets |
| `rock.py` | stone cut from flat faces |
| `icon.py`, `icons/`, `icons.json` | item icons: the command, what draws them, and a hash of each as decided |
| `sheets.py` | the sheet of all icons |
| `screens.py` | a proposal for the look of the mod's screens; nothing in the game comes from it |
| `show.py`, `scene.py`, `pictures.py` | sheets of what was decided and not approved, and the places in them |
| `adopt.py` | moves an approved design's code into its family's module |
| `regather.py` | every move made so far, with its options and hand edits; recreates `machines/` |
| `approved.json` | hash of each item as it was last accepted. Written by `--accept` and `--replace` only |
| `record.py` | refuses to record an approved design, icon or effect anew unless it is named with `--replace` |

`scripts/verify.sh --art` fails, with the names, when a design is not what this record and the approved files say: `art/build.py --check` compares
each one as it draws it, so that costs no second drawing.

Nothing patches anything at import. A model gets its wear from its row in `items.py`,
not from its name.

## What comes out

`local/field/assets/throughput/` is laid out as the mod's own resources:
`tpmodels/<name>.json`, and under `textures/block/`

- `machine/<name>.png`, clear where the model is see-through;
- `machine/<name>_e.png`, the texels that give light;
- `machine/<name>_g.png`, the see-through texels at their real alpha, same UVs. The model
  names it as `glass`, and each box lists its faces that have any;
- `strip/<name>_<strip>.png` and `_e`, each with its `.mcmeta`, and `_stopped`, one frame;
- `laid/<name>_<sheet>.png` and `_e`, the drawings of what is laid tile by tile;
- `track/track.png`, all of track but the ramp. `track.json`, beside `tpmodels`, says how to lay it.

`local/field/manifest.json` has the table with what follows from the models: parts and
their drivers, quads in all and per shape, parts with glass, files, and a hash that changes
when anything in the item does. `palette.json` and `glass.json` are for the review tools.

## Adding an approved item

1. The register (`art/review/items.json`) must say `approved` and name the design.
   `build.py --check` lists what is approved and not here.
2. `python3 art/field/adopt.py <design>/<file>.py <family>`. Read what it prints: names it
   changed because the family used them already, helpers it shared, and lines it left out.
   Its docstring has the options. A new family is a new name; give the module a docstring.
3. Bring what it left out into the shared files:
   - `paints.json`: into `palette.py`. If the name is taken by another colour, or the
     colour by another name, choose one name and adopt again with `--paint old=new`.
   - `PAINT.add` or `METAL.add`: into the sets at the top of `painters.py`. If only this
     model wears that material, use `worn` in the table instead.
   - `ERA` and `TILES`: `era` and `tiles` in the table.
   - `glass.json`: `SEE_THROUGH` in `palette.py`, or `opacity` in the table.
   - Drawings beside the model (a floor's tiles): `--sheets NAME`, the function that makes
     them, and `sheets` and `laid` in the table.
4. Add its row to `items.py`. The parts, notes and caption are in the design's `card.json`,
   `notes.md` and docstring. The build checks the row against the model.
5. `build.py --check <name>` must say `same`. It names the first thing that differs: the
   order of a set of strings, a helper shared that was not quite the same, a paint missing
   from `PAINT`. If shared code is the cause, give it an option; do not change the look.
6. `build.py --accept <name>`, then `build.py`. Add the call to the list in `regather.py`.

## Decided, not approved

What no player places (trees, ores, rocks, icons) the owner left to us: "create the sheets for me to skim, but go
ahead with what you decide". Such an item has the design `decided` in `items.py` and the status `decided` in the
register, never `approved`; its check compares it with what `--accept` last recorded, since there is no approved file.

    python3 art/field/show.py art/review/sheet-30.json             draws the sheet, and copies it to the owner's Downloads
    python3 art/field/show.py art/review/sheet-30.json --record    puts its numbers in the register

If the owner asks for a change by number, change the drawing, `--accept` it and draw the sheet again.

## Changing one

Change the design in its exploration folder and have it approved. Then adopt the file
again: its section is replaced, the others stay. Check and accept as above. Changes made
by hand inside a section are lost by that. Some files have such edits: `regather.py` holds
them, so make those modules with it and not from the command line.

If `--check` says an item is no longer the version that was recorded, both this set and
the approved files moved together: `--replace` it only if the owner approved that. `--accept` refuses, and records nothing.

The bends of the four belts were changed here and not in an exploration folder (743). Their design is called
`fp-belt-bends`: as long as `local/art-directions` has no folder of that name, the record alone is what they are held to.
`joints.py --check` measures whether belts close at their bends.

Shared code (`painters.py`, `shapes.py`, `kit/`, `palette.py`) touches every item: run the
whole check after a change there. It uses about 90 seconds of processor time, in three
processes; on a busy machine it takes some minutes.

## Two things the mod may rely on

- Shape codes in the exported models are those of `art/TPMODEL.md` where that has a table
  for them. The designs of the lamp and the signals used others; `codes` in `items.py`
  translates, and the check translates back.
- Whatever the game must hide, dim or tint is a part of its own, listed under `states`.

## Laid tile by tile

Floors, made ground, the four soils and the three plants follow rules in `laying.py`; `laid` in
the manifest names the rule and gives its numbers. The models of floors and made ground show one
tile alone, for tools and icons. In the world the game draws `quads(at, x, z)` from the sheets.
`--check` lays every shape of the approved models again from the sheets and compares texels.

Quads for one tile, by how many of its sides are open:

| | none | one | two | three | four | 8 by 8 tiles, joined |
|---|---|---|---|---|---|---|
| floor, beside ground or a lower floor | 1 | 2 | 3 | 4 | 5 | 1 |
| floor, landfill, foundation, ice, at a drop | 1 | 3 | 5 | 7 | 9 | 1 |
| landfill, beside natural ground | 1 | 2 | 3 | 4 | 5 | 1 |
| space platform, at a drop | 2 | 7 | 10 | 12 | 12 | 17 |
| soil | 1 | 2 | 3 | 4 | 5 | 64 |

Each inside corner adds one, except on landfill and ice. Plants, stage 0 to 4: banana 6, 16, 29,
37, 60; prickly pear 4, 8, 23, 51, 51; pine 4, 12, 16, 21, 49. Rail ramp 400. Artillery wagon 596.

**Never seen when tiles lie side by side**, and marked `hidden` in the manifest:

- a floor's four sides, wherever the ground beside it is as high: that is nearly always, and
  leaves 1 quad of 5;
- a soil's four one-pixel sides, wherever the next tile is any of the four soils;
- made ground needs no mark: its rule has no side, lip or truss but at a drop. No floor, soil or
  made ground has a bottom, except the space platform, which is seen from below.

**Joining.** Tops, sides, strips and undersides run on from tile to tile, so neighbours that show
the same sheet, in the same light, make one quad (`join`). A patch of 8 by 8 tiles is one chunk:
its top is one quad in place of 64. Soils cannot join: each tile takes its own drawing. The
platform's underside joins only from west to east, for each tile of it is drawn mirrored.

## Trees

22 looks, for every kind in the save. Two upright cut-out sheets, crossed, carry the whole tree with its limbs. Near
by, boughs hang round them and a post stands for the bole; far off, one level sheet covers them for whoever looks down, cut to the crown at its height so that it never sticks out edge-on.
The old trees, made of boxes, took 57 to 63 quads and read as stacks of crates.

| quads | in leaf | thinning | nearly gone | bare | far off |
|---|---|---|---|---|---|
| living | 13 to 24 | 12 to 21 | 7 to 18 | 4 to 12 | 5, bare 4 |
| dead | 8 or 9 | | | | 4 |

The densest forest of the save has 283 trees in a 32 by 32 tile chunk: about 4,700 quads near and 1,400 far.

What the game must do:

1. The shape is the core's tree stage, 0 to 3. Dead trees have one shape, whatever the stage.
2. Leave out parts whose `lod` is `far` when near, and those that say `near` when far. In the sheets the change is at 56
   blocks and cannot be seen there; nearer is worth trying. Parts without `lod` are drawn at both.
3. Turn and size each by `laying.wild(key, px, pz)` from its position in 1/256 tile: trees do not stand on the grid.
   `laying.json` has answers. Keep it through all stages.
4. Put them in the chunk's mesh. Do not cut their faces at tile borders or where the light bends, and leave out the
   corner darkening made for machines: it would double their quads and shows as dark squares on the leaves. One light
   for the whole tree, that of its foot, is right.
5. Draw them as cut-out, both windings as given: each sheet has its back already, so culling stays on.
6. Take the `.mcmeta` along: it keeps the leaves from thinning out in the smaller mip levels (Minecraft's own leaves
   have the same line).
7. They reach past their footprint, up to 2.4 tiles from the middle, and stand up to 11 blocks tall at the largest size.

## Gleba's trees

Ten kinds, `swamp.py`, that grow where trees would: a mangrove, a Sigillaria, a tree fern, bracket fungus on a broken alder, black trumpets, pitcher
plants, puffballs, morels, lotus and giant horsetail. The save has none, as nobody has been to Gleba.

| quads | |
|---|---|
| woody | 18 to 26 |
| fungi and pitchers | 25 to 32 |
| lotus | 16 |
| horsetail (`water-cane`) | 4 |

Horsetail is the one that counts: the planet's rules put up to four on every five tiles of shallow water, so a chunk of nothing else has some 3,300 quads.

What the game must do: the same as for the other trees. They have the rule `wild` and the four stages. Stages 1 and 2 look the same, but for the
mangrove. The prototypes take in `pollution` and not spores, so none should ever wither on Gleba itself. They have no far version, as the game uses none.

## Remains

`remains.py`: what a demolisher and a stomper leave. The rule is `wild` with `looks`, and they are solid as rocks are, so the game treats them as rocks.

| | quads |
|---|---|
| `small-`, `medium-`, `big-demolisher-corpse` | 28 to 46, three looks |
| `small-`, `medium-`, `big-stomper-shell` | 41 to 50, two looks |

A demolisher's head and every one of its forty rings leaves a heap of its own where it dies, each less than a tile from the last. The heaps are meant to
stand in one another: together they are the broken animal. That is about 1,500 quads for one that was killed. A stomper leaves one shell. The living
stomper is not drawn yet; its shell says what it must be: a sea urchin on five long spines.

`big-volcanic-rock-hot` and `huge-volcanic-rock-hot` are rocks like the others (`rocks.py`, 28 to 35 quads). The cracks at their foot glow, by the `light` of
their quads as the chimneys' do. `crash-site-chest-1` and `-2` are in `salvage.py`, with `solid` as the wrecks have it.
They are chests of 48 places, so a click must open them.

## Ores and wells

Eight ores and four wells. An ore is one repeating drawing of 8 by 8 tiles in six steps, laid level a quarter of a pixel
over whatever ground is there, with holes where the ground shows. The same pieces keep their places in all six steps and
go one after another, so a patch thins out and never jumps. Near by, lumps stand on it, each ore's in its own shape:
plates, round nodules, cubes, boulders, blades, slanted crystals, heaps of junk.

| quads on a tile | iron | copper | coal | stone | uranium | tungsten | calcite | scrap |
|---|---|---|---|---|---|---|---|---|
| lumps, by arrangement, rich | 15 10 5 0 | 8 4 4 0 | 20 15 5 0 | 15 10 5 0 | 15 10 5 0 | 20 12 8 0 | 15 10 5 0 | 8 4 4 0 |
| lumps, mean over the save | 6.9 | 3.7 | 9.1 | 6.7 | 7.0 | 9.1 | 6.8 | 2.5 |

The level sheets of all ore in the save, joined within chunks of 8 by 8 tiles, counted with nothing built on them:

| | tiles | quads |
|---|---|---|
| Nauvis | 160,368 | 42,870 |
| Vulcanus | 55,312 | 16,812 |
| Fulgora | 15,795 | 12,460 |

The lumps of the densest 32 by 32 tiles are 10,605 quads, so they are for near by only. A well is 1 quad and 30 to 35 more
near by. All this is counted from the models, not measured in the game.

What the game must do:

1. `ore_step(key, amount)` gives the step, 0 to 5, from what is left in the tile; the limits are `steps` in the manifest.
   Rebuild a chunk only when a step changes, not with every item mined.
2. At the edge of a patch, where one of the four neighbours is not the same ore, draw no more than `ore_rim(x, z)`. So a
   tile that is mined out may change its four neighbours too. `ore_shown` does both; sheet and lumps go by its answer.
3. Lay `quads(at, x, z)` from `sheets`, with tiles named "iron-ore/4", and `join` them within a chunk. The parts `bed0` to
   `bed5` of the model show one tile alone, for tools and icons: leave them out of the world.
4. `ore_lumps(x, z, step)` gives the shape code and the direction of the lumps. They are `lod` `near`: draw them
   within about 16 tiles; from higher up they cannot be told from the sheet. Leave them out on tiles that are built on. The level sheet may stay there.
5. Nothing here stops a player, as in the original.
6. No corner darkening and no cutting at tile borders. Take the `.mcmeta` along, as for the trees.
7. Uranium has a second sheet, `_e`: those texels are drawn at full light, by night too. They are the nuclear green.
8. A well is turned by `laying.wild`, by quarters. Leave out its part `near` while a machine stands on it. Its drawing
   reaches a quarter of a tile past the footprint. `vent` is where it may bubble or steam; nothing in the art moves.

`laying.json` has answers for all of these rules.

## Rocks and cliffs

Seventeen rocks and five cliffs, in `rock.py` (what a stone is), `machines/rocks.py` and `machines/cliffs.py`. A stone is cut from
flat faces, each one quad with holes round its edge, so it is as angular as real rock and costs little.

| quads for one | near | far |
|---|---|---|
| rocks of Nauvis | 34 to 47 | 16 to 22 |
| basalt rocks | 29 to 35 | 23 to 35 |
| chimneys | 21 to 39 | 15 to 33 |
| Fulgora's rock and fulgurite | 32 to 61 | 17 to 43 |
| a cliff's piece of 4 by 4 tiles: Vulcanus | 23 to 49 | 12 to 18 |
| the same on other planets | 33 to 74 | 7 to 14 |
| a piece of a crater's rim | 64 or 65 | 30 |

| all in the save | things | near | far | densest 32 by 32 tiles, near and far |
|---|---|---|---|---|
| Nauvis | 9,434 | 387,924 | 168,920 | 710, 308 |
| Vulcanus | 50,569 | 1,954,070 | 970,824 | 2,434, 1,680 |
| Fulgora | 1,449 | 62,878 | 35,443 | 1,847, 1,148 |

Counted from the models, not measured in the game. If the mod builds one version only, the near one is the one to build. Those of
Vulcanus are made for that: its columns stand side by side, and a cliff leaves out the faces that the pieces before and after it hide,
so its seam columns are the same in every piece. No rock or cliff has a face that looks down.

What the game does (`Wild`, `Cliff` and `Solid` in the mod):

1. A rock's shape code is `look(key, px, pz)`, its turn and size `wild(key, px, pz)`, all by its position in 1/256 tile. Nothing moves:
   build them into the mesh of the ground they stand on.
2. Parts with `lod` `near` go beyond about 24 tiles, and parts with `lod` `far` take their place. A cliff has both: never draw the two together.
   The mod draws the near one everywhere.
   A rock has only `near` parts, the rubble at its foot, and the rest is always drawn.
3. Cliffs stand on a grid of 4 by 4 tiles, one to a cell, and the entity's position is the middle of the cell. `cliff_ends` tells whether it has
   a neighbour where it comes from and where it goes to; about one end in a hundred in the save has none. `cliff(orientation, x, z, ends)`
   gives the shape code and the direction, x and z being the position rounded down. When a cliff is blown up, ask again for its two neighbours.
4. The low ground is to the right of the way a cliff goes. The ground itself is level on both sides, as in the original.
5. A crater's rim, `crater-cliff`, is not on that grid. `crater(orientation, x, z)` gives its shape code and direction, by eighths of a circle.
6. What a player bumps into is `solid` in the model file and in the manifest, by shape code:
   - a rock: `[width, height]` in pixels, 16 to a block, a square in the middle, whichever way it is turned; multiply both by its size from `wild`.
     The mod takes only the height from it: the square is narrower than the rock, and a player's eyes came to be inside. `art/build.py` adds
     `heights`, a finer table made from the drawing itself, which the mod turns and sizes with the rock;
   - a cliff: 8 rows of 8 heights in blocks, from the north-west of its cell, for direction 0. Turn the table with the piece, clockwise. No
     cliff can be walked, stepped or jumped across; that is checked for every shape that goes through;
   - a crater's rim: 12 rows of 12 about its middle. For the four ways between the compass points take code + 16, and turn that by quarters.
7. No corner darkening. Take the `.mcmeta` along, as for the trees. The seams in a chimney's mouth are in its `_e` sheet, at full light.
8. The `-hot` volcanic rocks, of which the save has none, have no drawing. Use the plain ones.

`laying.json` has answers for all of these rules: `looks`, `cliffs` and `craters`.

## Ruins and wrecks

Ten ruins of Fulgora in `machines/ruins.py`, the ship and eleven pieces of it in `machines/wrecks.py`. The ruins are all of one fired clay,
the thin parts as flat sheets with two sides, the ribs and blocks solid. The ship is bare metal, with green primer inside.

| quads for one | |
|---|---|
| the many: small, medium, stonehenge, big | 17 to 22, 40, 49, 25 |
| the landmarks: attractor, huge, colossal, vault | 50, 78 or 82, 89, 184 |
| sunk ones | 20, 23 |
| the ship; its pieces | 125; 10 to 42 |

All 11,475 ruins of the save together have 377,384 quads, and the densest 32 by 32 tiles 1,485. Counted from the models. There is one version, no far one:
the big ones are meant to be seen from far off, and what is far costs no more than what is near.

What the game does (`Wild` and `Solid` in the mod):

1. A ruin's shape code is `look`, its turn `wild`, both by position, as for a rock. Those as wide as long stand by quarters of a turn, the others by
   halves. All are drawn at size 1. The ship and its pieces have one look and never turn.
2. `solid` is a table by shape code, as for a cliff: rows from the north-west of the footprint, a value for each block, for direction 0; turn it with the
   model. A number is how high the block is filled, in blocks. `[from, to]` is a roof: one can walk under it. So the long hall is open from end to end, and
   a player who gets over the wall of a tower stands on the ground inside. The sheets are too thin for solidity to be taken from the boxes.
3. Nothing moves and nothing glows: build them into the mesh of the ground. No corner darkening. Take the `.mcmeta` along, as for the trees.
4. `fulgoran-ruin-attractor` still draws lightning. Its head is at the top of the model, 11.6 blocks up in look 0 and 9.9 in look 1, a little off the middle.
5. The two chests of the crash site have no drawing; the save has none.

## Item icons

One picture of 32 by 32 pixels for each of the 314 items and fluids that are not hidden, and for `rocket-part` and `missing`. What can be
placed is the approved model made small (`icons/placed.py`); the rest is drawn as a solid thing in the same light (`icons/solid.py`).
The eight chests are drawn too (`icons/boxes.py`, sheet 45): made small, their models are eight boxes in eight colours. Each has a build of its
own instead, which is left at 16 pixels and in grey: boards, a barrel lid, a tall one with a door, and for the five that robots serve a hatch
that is shut, half open, heaped, thrown back over nothing, or in two leaves.

    python3 art/field/icon.py              draws them into local/field/assets/throughput/textures/item
    python3 art/field/icon.py --check      the same, and compares them with what was decided; no two may look alike
    python3 art/field/icon.py --sheet      the sheet of all of them; --accept and --record as for the models
    python3 art/field/icon.py --chests     the sheet of the chests, at every interface scale and in grey

What the game must do:

1. Nothing in its code: the names are the item's or fluid's own, as `ItemIcons` looks for them. An item and a fluid never share a name, but for the ten
   parameters, which have no icon here. `art/build.py` puts the pictures into the mod's `textures/item`. It draws only those that differ from
   `icons.json`, and its `--check` compares the files with that record; `icon.py --check` compares the drawings with it.
2. What has no icon shows `missing`: barrels of fluids that cannot be barrelled, loaders, the editor's infinite and linked things, parameters,
   unknowns, guns built into vehicles, trees and vents, and `science`, `coin`, `cargo-pod`, `space-platform-hub`, `rocket-silo-rocket`. All are hidden or never held.
3. How a slot shows them, read from the code of 26.4.1, not seen in the game. The atlas `minecraft:items` is made without mipmaps and sampled
   to the nearest texel (`AtlasManager`: only the atlas of blocks has mipmaps). `GuiItemAtlas` draws each item once into a square of 16 times
   the interface scale and keeps it, and the screen copies that square, so a hundred slots of one item cost one drawing and a hundred quads.
   So at scale 2 a pixel of an icon is a pixel of the screen, at 4 it is two by two, at 3 every other one is doubled, and at 1 only every
   second column and row is taken, the odd ones: nothing is averaged. That is why every stroke that matters is two pixels wide. The names
   must stay under `textures/item`: under `textures/block` they would get mipmaps, and soft edges with them.
   The same atlas serves belts and hands. An icon on a belt is smaller than its 32 pixels from some 30 blocks away, and with no mipmap it
   can only sparkle as one walks. If that is seen, put a second picture of 8 by 8 beside each and take it beyond that distance, by its corner
   coordinates alone: no other texture, no other draw.
4. The bars and signs in the upper left corner are part of the picture. Keep counts at the lower right and the notches of quality at the lower
   left, where they are, or they cover each other.
5. On belts and in hands the same pictures are drawn, two triangles each, so nothing there costs more than before. The atlas takes four times the
   space for them, a third of a megapixel in all.
6. On a full belt neighbours overlap by a third, now as before, in one plane. If they flicker, lift every other one by a hair.

## Effects

`python3 art/field/effects.py` draws what flies, burns, smokes and sparks, items 648 to 673, and 687, on sheet 47: 27 pictures, a tenth of a megapixel in
all. `--accept` records them in `effects.json`, `--check` compares with that record, and `art/build.py` puts them into the mod's
`textures/block/effect`, as it does with the icons. They are decided, not approved.

What holds for all but `smoke`, `steam` and `dust`, which are soft (see below): a texel is there or it is not, so nothing has to be sorted and one draw does for all of
them. Both sides are multiples of 16, because they lie in the atlas of blocks: one narrower picture would cost every block in the game a mipmap level. 16 texels are a block.

**What flies** lies along its way: across is its width, up is where it flies. The picture leaves room beside the light, so it has to be drawn wider than
the plain stripe is now. In blocks (these are for `Shots.LOOKS`, where there is a picture):

| picture | half its width | length of a piece | |
|---|---|---|---|
| `ray` | .21 | a fifth of its way | the white core is a quarter of the width; let it grow thin as it does |
| `lightning` | .40 | a fifth of its way | begins and ends in the middle, so its pieces join wherever they stray |
| `bullet` | .11 | 3 | |
| `spit` | .25 | 1 | |
| `flame` | .30 | 1.4 | overlaps its neighbours; `flame-cloud` flies with it, a sixth of its size at first and a third larger than its picture at last |
| `shell` | .30 | 1.2 | |
| `rocket` | .25 | 1.5 | its flame is in the picture |

What gives its own light: `ray`, `lightning` and `flame` with their hits and muzzles, `bullet` and `bullet-muzzle`, `shell-muzzle`, `shell-hit`, `rocket-hit`, `sparks`. The smoke in those
is drawn as black soot, so that it does not shine by night. The rest takes the light of its place.

**What faces the camera**: `<name>-muzzle`, `<name>-hit`, `flame-cloud`, `death`, `smoke`, `steam`, `dust`, `sparks`. Square frames, one below another; those of `smoke`, `steam` and `dust` are not
in turn, they are four puffs to choose from. How long each frame should be there, in ticks of the sim: `FACING` in `effects.py`; four for all, as the mod has it now, does as well, but a muzzle flash wants two and the great explosion six. `flame-hit` and `sparks`
go round without a seam; `flame-hit` serves for any fire. `death` belongs where a creature dies, `shell-hit` is the large explosion and `rocket-hit` the small one.
The middle of a frame is the middle of what it shows, except for five that stand on something: with `shell-hit`, `rocket-hit`, `spit-hit` and `death` the ground is
0.3 of their size below the middle, with `flame-hit` 0.44.

**Smoke, steam, dust and sparks of machines.** `gives_off` in `tpmodels/index.json` says for each machine what leaves it, `at` which point of its model in pixels (32 to a
tile, from the north-west corner of its footprint, to be turned with it), the `size` of a puff at first and at last, in blocks across, how high it `rise`s in blocks, of
how many `faces` it is (thirty-two at the most), the ticks of a puff's `life`, and how many sources may stand `alone` together. `Plumes.java` draws it so:

1. One record for each source, and one draw for all. The list is written when a machine starts, stops or changes its load, six times a second at the most, or when the
   camera has gone eight blocks. In between nothing is done on the processor: the shader (`plume.vsh`) has each puff at an age of its own by the clock. They leave close
   together, swell, slow down, go with a wind that swings slowly, wear thin from their edges and are gone. A `life` must go into the clock's 9,600 ticks; `effects.py --check` asks that.
2. Smoke, steam and dust are half see-through, so they are drawn after everything solid, and write no depth. The furthest source comes first, so black smoke and white
   steam hide each other as they should. Puffs of one source are of one colour, so those are not sorted. Sparks have hard edges as before.
3. The nearest 512 sources, none beyond 64 blocks; the further off, the fewer puffs each, though larger ones. **Great ones**, whose puffs end wider than five blocks (steam engine,
   steam turbine, boiler, heating tower), are seen sixteen times as far as they are wide, up to 160 blocks.
4. Up to 20 blocks from the player each source gives all it has. From there to 44 blocks the many count: with `n` of a kind within 16 blocks the share of each is
   `(alone / n)^0.7`, so that a hall of hundreds stays in sight. Of the great ones about three in such a circle go on giving all they have, and the rest is gone from 30
   blocks on: fewer sources, not thinner ones, or there would be nothing massive about them. Which ones stay hangs on where they stand, so none comes or goes as one walks.
   What they cost is the area they cover, layer upon layer; `COVER` in `Plumes.java` is the limit to that, and above it each has fewer puffs.
   As a great puff widens every other one goes and the rest take over its density, and what is worn off its rim is not painted: from above that is half the
   area for the same look. Who looks down from above sees
   the machines through them.
5. `dust` hardly climbs: it rolls away on all sides, a block or so. `sparks` stay where they are and turn their pages, one time in five.
6. Only while it works. One that starts begins with its first puff at the chimney; when one stops, the last puffs still drift off. One that works slowly gives thinner,
   smaller puffs, in four steps; for boilers, engines and turbines that is the part of their output that is wanted. A step counts only once it is clearly left.
7. Under a roof the puffs go aside below it and do not grow wider than the room. Blocks above a source are looked for up to the height it climbs, a few sources at a time, never all in one picture.
8. An engine under way has a record of its own in every picture. How old a puff is hangs on the way it has gone, not on the clock, so each stays in the air where the
   engine left it. Cars and tanks have entries too.
9. What gives off what tells something: dark smoke where fuel burns, steam where there is steam or cold vapour, dust where rock is broken, sparks where hot metal is worked.
   So an electric furnace does not smoke. In the vacuum of a platform the crusher gives off nothing.
10. In the pictures of smoke, steam and dust, four puffs one below another, alpha says how thick the puff is there, not how well it covers. The shader cuts away what
   is thinner than its age allows and softens the edge, so a puff frays as it grows old.

## Screens: a proposal

`python3 art/field/screens.py` draws sheet 46, items 643 to 647: machine, chest, recipe list with groups, the counts, and
machine and chest once more in colours of our own (647: bottle-green enamel, a band in the paint of what was opened, cream for what is chosen). It is **proposed**, not
decided: nothing of it may be built before the owner has answered. It is drawn in the mod's own measure, 236 by 236 units, which fits the
smallest window, with rectangles alone, as `Style` draws now. If it is wanted, this is what `client/screen` has to do:

1. **Counts and wells in passes.** Today each count and each icon begins a layer of its own (`nextStratum` in `Ui.count`, `Ui.icon`, `Icons`). Each
   layer is drawn after the one before, so nothing is put together: three draws a slot or more, some 150 for a full chest, where 3 in all would
   do (read from `GuiRenderer`, not measured). Draw all wells, then
   `nextStratum`, all icons, `nextStratum`, all counts and what is lit under the mouse. That holds whatever becomes of the rest.
2. **Numerals.** A font of our own: a picture of our own numerals, three by five units with their dark line in it, as a `bitmap` provider in
   `assets/throughput/font/count.json`, and the count as a text in that font. One quad a numeral, no scaling, whole pixels at every
   interface scale. Shrunk to three quarters, as now, a pixel of a letter is one and a half pixels at scale 2 and two and a quarter at 3.
3. **What is written over the slots.** In the code it lies above the counts: the game puts it in a last layer. But its ground is the game's own, 240 of
   255 opaque, so white counts shine through it; a picture of a tooltip over grey words shows them at that strength. If counts were seen
   at full strength over it, that has another cause, which was not found. The cure for the ground: two pictures of our own, `tooltip/throughput_background` and
   `tooltip/throughput_frame` under `textures/gui/sprites`, fully opaque, and `throughput:throughput` as the style that `setTooltipForNextFrame` takes
   last; for things in the player's own slots the item component `tooltip_style`.
4. **Colours.** `STEEL` and `ENAMEL` in `screens.py` are the two sets; which one is the owner's to say. Wells are lighter with something in them (`#585a55`) than empty (`#2e302e`). Dim words are `#a39f94`: today's `#85827a` is hard to read at scale 2.
5. **Groups.** The importer reads group, subgroup and order already, to sort the signals (`tp-import`, `protos/circuits.rs`), but does not pass them on. A
   recipe needs two small numbers more, group and subgroup; the names of the groups come from the player's own game, as all names do. The
   eight groups in the picture are only an example. Lay the list out when it is opened or searched, not every tick.
6. **Under each part a bar**: what is there against what the next one takes. The screen has both already: the slot's count and the recipe.
7. **Sort and Take all** are actions of the core, or they are left out: nothing may move that the core did not move.

## Fish

`machines/fish.py`: a roach of 8 quads; the old one had 11. The save has 52,507. It is drawn two blocks long with its nose to the north, within the height
that the old one had, so that `Swimmer` can halve it, turn it and put it under the surface as it does now. It stands still in the mesh of its
chunk: nothing in it moves. Its underside has a belly, for a player who dives.

## What attacks

Sheets 36 and 38 to 40, items 600 to 642, all decided and none approved. They are drawn from real animals: the biter is a tiger
beetle, the spitter a bombardier beetle, the worm a lamprey with a cobra's hood, the demolisher the giant millipede
Arthropleura behind a horseshoe crab's shield. `body.py` has what they are made of: solids cut by planes, limbs, and
sheets with the limb drawn on them.

| quads, near / far | small | medium | big | behemoth or huge |
|---|---|---|---|---|
| biter | 55 / 36 | 53 / 31 | 86 / 35 | 86 / 37 |
| spitter | 59 / 33 | 59 / 33 | 82 / 33 | 90 / 33 |
| worm | 79 / 34 | 97 / 36 | 99 / 40 | 125 / 40 |
| demolisher's head | 57 / 15 | 65 / 18 | 81 / 24 |  |
| its ring, forty of them | 17 / 4 | 29 / 4 | 25 / 6 |  |
| its tail | 33 / 16 | 33 / 16 | 39 / 16 |  |
| metallic asteroid | 13 / 8 | 17 / 8 | 31 / 8 | 46 / 8 |
| carbonic asteroid | 18 / 13 | 51 / 13 | 78 / 13 | 112 / 13 |
| oxide asteroid | 19 / 16 | 29 / 24 | 49 / 24 | 54 / 24 |
| promethium asteroid | 35 / 26 | 56 / 26 | 75 / 26 | 93 / 27 |

The biters' nest takes 281 / 89, the spitters' 318 / 108, an asteroid's chunk 9 to 33 near.

The mod draws what moves about as herds (`Herd`, `herd.vsh`): one mesh near and one far to a sort, walked by the graphics chip. That
allows a part one motion of its own on a body that bobs in time with its legs; `HerdMesh` refuses a model that asks for more.

1. Walking is `step`, by `travel` alone, so the graphics chip can do all of it: a creature at rest changes nothing. Three
   legs of a beetle always stand. Give each creature some `travel` of its own to begin with, or a swarm walks in step.
2. `attack` runs from 0 to 1 through one bite: the jaws open until a half and shut at 1. A spitter lifts its tail and
   fires at `muzzle` when it is at a half, over its own head. So does a worm, its neck drawn in and its mouth lifted.
3. `rise` brings a worm out of its burrow; the burrow stays when it is down, and `aim` turns the neck, not the burrow.
4. A nest breathes by `work`: give each its own start. It costs one instance a part and nothing in the chunk's mesh.
5. A demolisher is three models. Lay the rings along the path of the head, each at the distance of its own scale behind
   the one before, and draw it at the ring's scale divided by `at` of its `laid`. `attach.next` of the head says
   where the first begins. Its legs take `travel / scale - .12 * n`, n its place in the row: a wave runs down the body.
6. A dead creature needs no model: the same one, turned over by 180 degrees about its length, legs at `lift` 60.
7. An asteroid tumbles by `work`, about an axis of its own, round its middle at height 0. The huge ones are drawn at half
   size: `laid.scale` is 2.

## Robots at a roboport

The core knows where a robot is over the ground and what it is about; how high it is, and what is seen of it at a roboport, is made up while drawing
(`Docking.java`, the electricity in `Arcs.java`). A roboport only has to keep to these places, `attach` in its model and the constants in `Docking`:

- `mouth`: the middle of a round opening, 102 px high and at least 50 px wide, with a dark shaft under it down to 54 px. A robot that is home hangs over it, squares up
  and sinks; one that sets out rises from the floor of the shaft, straight up until its feet are clear, and then catches up with where the core has it.
- `charge`: the point of a coil, 58 px high, 48 px aside and 32 px before and behind the middle, where the rules have robots charge. A robot's feet hang 7 px over it.
- Nothing stands within 16 px of those four places from 65 to 82 px up, nor over the opening. Aerials end under 160 px, where robots fly.

Those that wait hang one above another, 14 px apart, four at most. Farther than 40 tiles from the camera none is remembered: they only have the right height.

## What the game must do for these and for nothing else

1. Read `sheets` and build floors and made ground by rule, not from their models: which piece by
   place, which strips by the eight neighbours, redrawn when one of the eight changes.
2. Know `ground` from `drop` (a liquid or empty space) beside a tile, and a floor's `rank`.
3. Repeat the lowest 16 rows of a side for each further block down: floors below one block, made
   ground below two. Platforms never need it.
4. Lay liquid under foundation and ice platform one block lower than Minecraft would, 18 px below
   the top. Flush, only the top of their sides shows. Landfill wants Minecraft's own level.
5. Take a soil's shape from the kinds of its corners, not from the hash that picks other variants.
   Neither soils nor floors are ever turned.
6. Take a plant's shape from its growth, `stage` 0 to 4, and turn it by sixteenths by position.
   Nothing in it moves: rebuild its mesh when the stage changes, not each frame.
7. Draw strips just above the top, so near that they must not flicker: .06 to .25 px in
   `laying.py`; try it from a distance.
8. Keep paint readable far off: the sheets are 512 px, and Minecraft's block atlas shares one
   mip level count among all its textures. If they blur or bleed, give them a texture of their own.
   All of them share one sheet with the game's own (`BlockSheetTest`): keep what is drawn together in the
   top left of its picture, and glass or light on a second picture no larger than it needs.
9. Artillery wagon: run `progress` to 1 before the gun leaves dead ahead and back to 0 before the
   train moves. Planted, it stands 26 px outside its footprint on each side. The gun turns about a
   point 16 px behind the wagon's middle.
10. Rail ramp: turn it by quarters, never mirror it, and run trains along the height in its note.

Not settled by the design, and so the game's to choose: at what growth stages 1 to 3 begin
(`plant_stage` divides it evenly), and a plant's scale (the design allows .94 to 1.06 by position).
A ripe plant is up to 6.9 blocks high, and the agricultural tower's head clears 4.7: its arm
passes through leaves.
