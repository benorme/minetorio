# Round-two presenter: one tile is two Minecraft blocks

Python 3.11 and Pillow. Run from the repo root.

```
python3 art/explore/_shared2/present.py <slug> --model lab     one model, large: four corners, top, front, eye level with a player (--shape N)
python3 art/explore/_shared2/check.py <slug>                   the rules
python3 art/explore/_shared2/present.py <slug>                 every sheet
python3 art/explore/_shared2/present.py <slug> lineup top      only these
python3 art/explore/_shared2/present.py <slug> --no-ao ...     flat light, as round one drew it
python3 art/explore/_shared2/compare.py                        all variants; open local/art-directions/compare2/index.html
python3 art/explore/_shared2/compare.py --machine lab          only that machine's sheet
```

The kit here is the same as `_shared/kit`; use either. Modelling, shape codes, poses and the
exported format are in `_shared/README.md` and unchanged. Author with `Model(..., res=32)`.

## Round three

```
python3 art/explore/_shared2/present.py <slug> version         one tall sheet with everything: version.png and version.jpg (only when named)
python3 art/explore/_shared2/round3.py                         all finished bw-* versions; open local/art-directions/round3/index.html
python3 art/explore/_shared2/round3.py --machine lab           only that machine's sheet
python3 art/explore/_shared2/round3.py bw-control bw-real      only these, finished or not
```

The version sheet (`version.py`) shows the header, every machine, the changed machines large and at eye level, the world,
and the field. Its text comes from `bible.md` and the optional `card.json`; `READY3.md` has the details. `round3.py` leaves out a
version that lacks anything its line-up lists or any of the eight changed machines, and says so.

- The changed machines fill their panels on a version sheet, so they are not at one scale there. On the
  `round3/changed/` sheets they are: one scale and one camera for every version.
- Both sheets turn the mining drills to direction 8, so the side the ore leaves by faces the viewer.
- The yard (`scene-yard`, `scene-yard-eye`) is the same layout and cameras for every version; edit them in `layout.py`.

## Settings files

Put these beside your code in `art/explore/<slug>/` (or in `local/art-directions/<slug>/`). All optional.

**`heroes.json`**: what your line-up shows, in groups. Default: the round-one 19. The checker requires what it lists.

```json
[{"title": "Assembly", "models": ["assembling-machine-1", "assembling-machine-2"]},
 {"title": "Rail", "models": ["locomotive", {"key": "rail-signal", "shapes": [0, 1, 2]}, {"key": "train-stop", "label": "station stop"}]}]
```

`shapes` stands those shape codes side by side. Without it belts, walls and pipes appear as a short run.
The other sheets that need the 19 (factory, foot, field) draw any you lack as hatched boxes.

**`study.json`**: several designs of a few machines. Adds a `study` sheet, and the designs join their machine's
sheet in the comparison if their key starts with the machine's (`inserter-a`, `inserter-crane`)
or end with it (`crane-inserter`). A direction whose level is study and that has no `study.json` is listed by those names.
With a study and no `heroes.json`, the line-up is the study's models; the factory sheets are
drawn only if all 19 heroes exist.

```json
[{"title": "Inserter", "alternatives": [{"label": "A: gantry", "model": "inserter-a"}, {"label": "B: crane", "model": "inserter-b"}]}]
```

**`glass.json`**: which palette materials are see-through, and how opaque: `{"window glass": 0.45}`.
Every texel of that material, in any model, is blended over what is behind it.
- The material's colours must not be used by any other material; texels are recognised by colour.
- Give glass boxes `solid=False`, or the kit removes the faces behind them. Give them only the outward
  face (`only=["south"]`), and build something behind the glass worth seeing.
- Paint the texels opaque as usual: the exported PNG stays 0 or 255 alpha and the check passes.
- In the large field, glass shows its own machine's inside but not what stands behind the machine.
- The game does not do this yet: it would need these faces in a translucent render layer.

**`level.txt`** in `local/art-directions/<slug>/`: one word: texture, colour, shape, full, study or reference.

## What changed from round one

- **Scale.** Ground is drawn at block resolution, two by two blocks to a tile. The reference cube is one block, the
  player 29 by 10 pixels, eyes 1.6 blocks (26 pixels) up. Thin lines on the pale tiles are blocks.
- **Smooth light.** Inner corners, undersides and the foot of a machine darken, fading out half a block away; full
  cover would be 60% darker, a plain wall-to-floor corner is 30%. The ground beside a machine darkens too. Light-giving
  texels are exempt. It is worked out from the model's own boxes, once per model, on a grid of four texels. So
  **paint less shading at joints than you would for flat light**: the kit's one-tone contact step and this add up.
  Minecraft does this between whole blocks only; inside a machine the mod would have to bake it into its vertices.
- **Still true.** One brightness per face direction (up 1, north and south .8, east and west .6, down .5). No cast shadows,
  no glow spill, no smoke, no items on belts, no wires.
- **Not handled.** Neighbouring machines do not darken each other. Turned boxes get a coarser estimate.
- **Sheets.** New: `scene-foot` (at the foot of an assembler, 80 degree view; the other eye views are 70),
  `scene-works` and `scene-works-eye`, `study`. Models over 26 in the line-up are drawn two thirds the size.

## The comparison

`compare2/index.html` puts the per-machine sheets first (every variant at one scale from the same two cameras), then the
stacked sheets, then each variant's board by level, round-one Heavy Plant first. The machine sheets are drawn fresh
from the models; the stacked sheets reuse each variant's own, so run `present.py` for a variant before comparing.
Round one's models are redrawn at the new scale into `compare2/baseline/` (delete that folder to redraw).
Names come from the first heading of `bible.md`, else the slug. `hp-base2x` is left out as identical to the baseline;
name slugs on the command line to choose your own set. A half-built model is reported and left out.

## The works

Drawn when a direction has at least four of: locomotive, cargo-wagon, train-stop, rail-signal, boiler,
steam-engine, solar-panel, accumulator, pumpjack, oil-refinery, gun-turret, laser-turret, radar, roboport,
splitter, underground-belt. It also uses these if present: fluid-wagon, rail-chain-signal,
offshore-pump, medium-electric-pole, big-electric-pole, fast-transport-belt, and the hero 19. A corner appears when its
main machine exists; anything else missing is left out.

- **Rails**: a two-by-two-tile `straight-rail` or `rail` running north; or `kit-rail` (one rail, one tile of run,
  centred in a one-tile footprint) with `kit-sleeper` (2 by 1 tiles); otherwise plain bars.
- **Directions**: the locomotive faces north; undergrounds use shape 0 for the entry and 1 for the exit; a boiler gives steam north;
  the shore pump draws from the north. Footprints as in the game's data; vehicles as in the mod (2 by 6, 2 by 5).

## Check

As round one, plus: 32 pixels per tile is required; heroes come from `heroes.json`; footprints of all machines are
compared with the game's data; budgets for others go by footprint (600 over 4 tiles, 350 for 4, 200 for 2 or 3,
150 for 1); over 7.5 tiles tall is a warning.
