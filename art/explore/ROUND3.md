# Round three: Black Works, varied

Round two (`VARIANTS.md`) tried sixteen variants of Heavy Plant at double
scale. The owner liked the two full-freedom sets most and chose **Black
Works** (`hp-free-dark`) as the design to carry on with. Round three is a
control plus six full-freedom variations on Black Works. You are one of them.
Make the strongest version of your own brief; do not converge on the others.

Everything in `BRIEF.md` and `VARIANTS.md` still applies: the scale (one tile
is two blocks, 32 pixels a tile, a player is 29 pixels tall), the seven points
about realism, the working rules, and above all the originality rule. This is
the mod's own artwork, drawn from real-world machinery. Do not open or look at
any game's images, do not search the web for images, and do not reproduce any
game's designs or colour schemes from memory.

## What the owner said

- "I like the full freedom ones the most."
- "Full freedom to variate on the 'black works' design but with a couple
  changes: black works with C the containment gallery would be best. The beacon
  doesn't look good on blackworks and I think the furnaces need a ground up
  redesign. The mining drill is pretty mid too."
- "Please make a hero sheet of all of those that are given, as well as a train
  on rails, refinery, and large mining drill."
- "Keep the original black works with just the changes I mentioned as the
  control."
- "The presentation this time must be super clear. I want a sheet per version
  showing all the items, the items in the world."

## Where to start

1. Read Black Works: `local/art-directions/hp-free-dark/bible.md` and
   `notes.md`, and look at its sheets (`sheets/page.png`, `lineup.png`,
   `scene-foot.png`, the `model-*.png` views).
2. Copy `art/explore/hp-free-dark/` to `art/explore/<your slug>/` and work
   there. It builds all nineteen heroes with round vessels made of turned
   boxes, shading worked out from each model's shape, and seven tones a paint.
3. The lab the owner chose is design C of the lab study: model
   `lab-containment` in `art/explore/hp-study-lab/containment.py` (with that
   folder's `glass.json`), sheets in `local/art-directions/hp-study-lab/sheets/`
   (`study.png`, `door.png`, `context-containment.png`). It is a sealed steel
   cell inside a raised glass gallery, with an exhaust stack.
4. Rail and refinery have a starting point in `art/explore/hp-reference/`
   (`locomotive`, `cargo-wagon`, `straight-rail`, `oil-refinery`): use it for
   footprints and which way things face, not as the design to keep.

## The set: twenty-four models

The nineteen heroes, plus `locomotive`, `cargo-wagon`, `straight-rail`,
`oil-refinery` and `big-mining-drill`. A third furnace, `steel-furnace` (two
by two tiles, between the other two), is welcome if you have time. Put this
`heroes.json` in your code folder so every version's sheets line up:

```json
[{"title": "Belts and handling", "models": ["transport-belt", "express-transport-belt", "inserter", "fast-inserter", "steel-chest"]},
 {"title": "Assembly", "models": ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]},
 {"title": "Smelting", "models": ["stone-furnace", "electric-furnace"]},
 {"title": "Mining", "models": ["electric-mining-drill", "big-mining-drill"]},
 {"title": "Science", "models": ["lab", "beacon"]},
 {"title": "Fluids and refining", "models": ["pipe", "storage-tank", "chemical-plant", "oil-refinery"]},
 {"title": "Rail", "models": ["locomotive", "cargo-wagon", "straight-rail"]},
 {"title": "Power and defence", "models": ["small-electric-pole", "substation", "stone-wall"]}]
```

Footprints in tiles: big mining drill and refinery five by five; locomotive,
wagon and rail as the reference set has them. Quad budgets are the checker's,
with two exceptions: the refinery and the big mining drill may reach 900.
Black Works broke the budget on the chemical plant (644 against 600) and the
inserters (about 200 against 150). Bring both inside it: inserters are placed
in thousands.

## The machines the owner wants changed

Build these first and to your full standard. For each, the notes say what the
machine does, why the Black Works one fell short (the reviewer's reading of the
owner's remark), and real ancestors to choose among. Pick one ancestor per
machine and commit to it; do not blend three.

**Lab: the containment gallery.** Three by three tiles. Rebuild design C in
your own paints and method. Keep its idea and outline: the sealed cell you can
see through the glass, the raised gallery, the stack. It is late technology, so
it is clean, pale and lit; it is still plant, not an office.

**Beacon.** Three by three. It holds modules and makes every machine around it
work faster, in all directions. It has no facing. Late bases place it in long
rows between rows of machines, in thousands, so it must look right repeated
edge to edge, cost few quads (aim for 400 or under) and read from above as its
own kind of thing. Black Works drew a radar bar turning on a drum: it reads as
a radar (which is a different machine), it implies a facing, and it sits apart
from the rest of the set on a black plinth. Ancestors: grading rings on a
high-voltage insulator stack; an antenna tuning hut with its loading coil and
capacity hat; a resonant transformer with a toroid; a ring of waveguide horns;
a microwave relay drum cluster on a short tower. Make it symmetrical all round.

**Furnaces, from the ground up.** Stone furnace, two by two: burns fuel, turns
ore into plate, the first machine a player builds. Electric furnace, three by
three: late, electric, with module slots. Both are loaded and emptied by
inserters from any side, so there is no front: design for access all round.
They stand in rows of dozens to hundreds, and their glow is the factory's main
light at night. Black Works drew a brick box with a hipped lid and a stub
chimney, which reads as a generic oven, and a round pot crowded by a gantry and
a cabinet, which reads as clutter from above; the two share a colour but not a
form. Make the family visible in the shape, with the tiers as eras of one idea.
Ancestors for the early one: beehive or bottle kiln, cupola furnace, crucible
pit furnace, a small blast furnace with its stove, a bloomery. For the late
one: an electric arc furnace with its swinging roof, electrode mast and tilting
cradle; a coreless induction furnace with its coil box and fume hood; a
submerged-arc smelter.

**Electric mining drill.** Three by three. It sits on an ore patch, mines the
ground around it, and drops ore out of one side on to a belt: it has a facing,
which is the side the ore leaves by, and that side must be findable at a
glance. Hundreds stand edge to edge on an ore field, and from above that field
should look like a mine. Something on it visibly turns. Black Works drew a
yellow generator cab beside a lattice headframe: it reads as a small pithead
with a truck parked next to it, with no visible cutting and no visible
discharge. Ancestors: a rotary blast-hole drill rig (mast, rotary head, drill
string, dust hood); a cable-tool churn drill with its walking beam; an auger
rig; a raise borer; each with a discharge chute or stub conveyor.

**Big mining drill.** Five by five, late technology: the electric drill's much
larger, newer descendant, in the same family paint and obviously a heavier
class of machine. It also faces the side its ore leaves by. Ancestors: a
headframe with twin sheaves and a winder house; a blind-shaft boring machine;
a bucket-wheel head on a slewing base; a tunnelling cutterhead turned to face
down.

**Train on rails.** A locomotive and a cargo wagon that couple into a train,
and a straight rail piece that tiles end to end (it is placed in tens of
thousands: keep it very cheap). Real diesel-era freight: a road switcher or a
centre-cab shunter, a gondola or hopper, flat-bottom rail on sleepers and
ballast. The rail family has its own paint, as every family does.

**Oil refinery.** Five by five. The chemical plant's bigger relative: crude oil
in, several products out through pipes on two sides. Ancestors: a crude
distillation column with its fired heater, exchangers, pipe rack and
platforms. It should be the tallest thing in the set and read as one unit, not
a pile of vessels.

## The control and the six variations

Your prompt names yours.

- **`bw-control`: the control.** Black Works exactly as it is, with only the
  owner's changes: the lab becomes the containment gallery; the beacon, both
  furnaces and the mining drill are redesigned in Black Works' own manner; the
  train, rail, refinery and big mining drill are added in that manner; the two
  budget overruns are fixed without changing how those machines look. Every
  other model, paint and method stays as it is.
- **`bw-pitch`: blacker.** The dark end. Oil, soot and bare iron; paint
  survives as worn patches of family colour; lamps, furnace glow and lit glass
  carry the night. Find how dark it can go while a player still tells every
  family apart at a glance and from above.
- **`bw-foundry`: older and heavier.** Heavy industry of the 1930s: cast
  frames, riveted plate, brick and girder, lineshafts and belts, tall stacks.
  More mass, thicker sections, fewer and larger parts.
- **`bw-welded`: later.** Process plant of the 1960s and 70s: welded plate,
  lagged pipework and pipe racks, sheet cladding, cable trays, sodium lamps.
  Cleaner lines, still dirty.
- **`bw-field`: field plant.** Everything arrives on a skid: lifting lugs,
  fork pockets, bolted frames, modular housings, stencilled numbers, shipping
  marks. Plant that one engineer could set down on a frontier and bolt
  together.
- **`bw-skyline`: outline first.** Every family owns one unmistakable tall or
  wide feature, so each machine can be named from its black silhouette alone,
  from the ground and from above. Detail serves the outline.
- **`bw-real`: crossed with Heavy Plant, Real.** The owner liked that set too
  (`hp-free-real`: read its bible, look at its sheets). Black Works' darkness
  and wear on truer proportions and quieter, more photographic surfaces.

The six have full freedom: any model, paint or method may change, as long as
the result is plainly Black Works' descendant (real plant, one dulled paint per
family on a dark working base, tier by stencilled bars and by era, belts black
at every tier, late machines clean and lit).

## What you hand in

- Code in `art/explore/<slug>/`, outputs in `local/art-directions/<slug>/`:
  `bible.md` (its first heading is your version's name, its first sentence the
  pitch), `notes.md` (review log), `level.txt` containing `full`, and
  `card.json`:

  ```json
  {"tag": "Variation: field plant",
   "changes": ["up to five lines, each under 90 characters, on how this differs from Black Works"],
   "captions": {"lab": "", "beacon": "", "stone-furnace": "", "electric-furnace": "",
                "electric-mining-drill": "", "big-mining-drill": "", "oil-refinery": "", "locomotive": ""}}
  ```

  A caption names the real machine the design comes from and one thing to
  notice, in under 70 characters. The control's tag is `Control`.
- Every sheet: `python3 art/explore/_shared2/present.py <slug>`. This now
  includes `scene-yard` and `scene-yard-eye`: a mine, smelters, a refinery, the
  lab and beacon, and a train on rails, the same layout for every version.
- The version sheet: `python3 art/explore/_shared2/present.py <slug> version`.
  It is being built while you work and is ready when
  `art/explore/_shared2/READY3.md` exists. If it is not there when you are
  otherwise finished, check once a minute for up to twenty minutes, then finish
  without it and say so.
- The checker passing: `python3 art/explore/_shared2/check.py <slug>`.

## Process

1. Build the changed machines first, in the order above, each looked at from
   the ground beside a player and from above before you move on
   (`present.py <slug> --model <name>`).
2. Look at the yard early (`present.py <slug> scene-yard scene-yard-eye`). A
   row of your furnaces, a field of your drills and a train on your rails are
   what the owner will judge.
3. Then the rest of the set, as far as your brief asks.
4. At least four review passes, looking at your own PNG files, logged in
   `notes.md`.

One Python process at a time. No git commits. Touch nothing outside your two
folders.

## Report (under 200 words)

What you kept and changed from Black Works; the real ancestor of each changed
machine; what is strongest and weakest; whether every family still reads from
above; quad counts (total, largest, and any over budget); what the tools could
not do.
