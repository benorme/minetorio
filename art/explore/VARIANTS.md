# Round two: Heavy Plant variants at double scale

Round one produced six art directions (see `BRIEF.md`). The owner chose
**Heavy Plant** as the base: "Heavy plant is the best, I'd like to go ahead
with a variant of it." Round two explores variants of it. You are one of about
fifteen agents, each with a different brief and a different amount of freedom.
Make the strongest version of your own brief; do not converge on the others.

Everything in `BRIEF.md` still applies, above all its originality rule: this is
the mod's own artwork with its own shapes and colours, drawn from real-world
machinery. Do not open or look at any game's images, do not search the web for
images, and do not reproduce any game's designs or colour schemes from memory.

## What the owner said about round one

- "The main issue I see right now is that it looks far too arcadey. I'd really
  like you to put a lot of effort into making much more realistic textures and
  shapes."
- "Please make a version that's more dieselpunk and darker."
- "Make sure everything looks good both in context and at a large scale."
- Earlier, and still true: "Hard dark realistic MACHINES"; a player "must be
  able to recognise what a machine is and what type of that machine it is".

## The scale has doubled

The owner decided that one factory tile is now **two Minecraft blocks**, not
one. Texel density stays at Minecraft's 16 pixels per block, so:

- A tile is 32 pixels. A 3x3-tile machine is 96 pixels across (6 blocks). A
  belt is 2 blocks wide. An inserter stands on a 2x2-block footprint.
- One pixel is 1/16 of a block: about 6 cm. The player is 29 pixels tall and
  10 wide. Use this for every proportion: a door is about 14 wide and 32 tall,
  a handrail is 1 pixel thick and 17 high, ladder rungs are 5 apart, a bolt is
  1 pixel, a pipe is 2 to 6, a walkway is 12 to 16 wide.
- Machines now tower over the player the way real plant does. An assembler is
  five or six blocks tall. Design for someone standing at its foot as well as
  for someone flying over it.

Author models with the kit's 32-pixel mode, where the kit's "block" is one
tile.

## Why round one read as arcade, and what realism means at this size

1. **Flat fills with a border on every face.** Real surfaces are large quiet
   areas broken by a few structured features: panel seams, weld lines, access
   doors, vents, nameplates. No outline around every face.
2. **Even, saturated paint.** Real plant paint is greyed by dust and sun,
   darker in recesses and under overhangs, lighter on upward faces, chipped to
   primer and metal at edges and wherever hands, boots and tools touch.
3. **Chunky parts all about the same size.** A real machine has a hierarchy:
   one dominant mass, a few secondary masses (motor, gearbox, hopper, control
   cabinet), then many small fittings (conduit, junction boxes, valves, lamps,
   handrails). It is asymmetric where function is asymmetric.
4. **Detail at the wrong scale.** At 16 pixels per tile a rivet was 20 cm
   across. Now details can be true size, so make them true size.
5. **No grounding.** Real plant stands on a foundation: a slab with a chamfer,
   anchor bolts, grout, a drain, cable and pipe entries, stained ground.
6. **No shading logic.** Paint ambient occlusion into the texture where parts
   meet and under overhangs; keep light coming from above.
7. **Toy colour signals.** Pure bright colour belongs only to small real
   signals: a lamp, hazard tape, a valve handwheel, a stencil. Family colour is
   real paint: deep, slightly dulled, on a dark working base.

More tones per material are allowed now (five to seven). Noise is allowed only
as low-contrast material grain. Nothing may be cute.

## Freedom levels

Your prompt gives you one of these. Stay inside it; the point of the round is
to see what each lever does on its own.

- **Texture only.** Shapes are frozen: use the shared double-scale base in
  `art/explore/hp-base2x/` unchanged (every box, every position). You repaint
  faces: materials, wear, lighting painted into the texture. Palette as your
  prompt says.
- **Colour only.** Shapes and painting method are frozen (the base's painters
  as they are). You change only palette values.
- **Shape.** You rebuild the masses and parts. Palette and painting follow your
  prompt.
- **Full.** Anything may change, as long as it is still recognisably grown
  from Heavy Plant: real plant equipment, one paint colour per family, tier by
  stencilled bars and by construction era, belts black at every tier.
- **Study.** Several alternative designs of a few machines, side by side.

## The machines

The round-one hero set of 19 (in `BRIEF.md`), at the new scale. For shape and
full-freedom variants, quality beats coverage: build this **front row** to your
full standard first: `transport-belt`, `inserter`, `assembling-machine-1`,
`-2`, `-3`, `stone-furnace`, `electric-furnace`, `electric-mining-drill`,
`lab`, `chemical-plant`, `stone-wall`. The other eight may be the shared base
models repainted in your palette and method, so your sheets are complete.

## Tools

- Heavy Plant as built in round one: code in `art/explore/heavy-plant/`, bible
  and review log in `local/art-directions/heavy-plant/`, sheets beside them.
  Read the bible and look at the sheets before anything else.
- The shared base at double scale, `art/explore/hp-base2x/`, appears with a
  `READY.md` when its agent has finished it (expected early in the round).
  Texture-only and colour-only variants start from it. While you wait, read,
  look and plan; check for it once a minute; if it has not appeared after 25
  minutes, port Heavy Plant yourself by doubling every coordinate.
- Round-one kit and presenter: `art/explore/_shared/` (read its README). It
  already supports 32-pixel models. Use `present.py <slug> --model <name>` for
  work in progress.
- The round-two presenter is being built in `art/explore/_shared2/` and
  appears with its own `READY.md`: double scale with a correctly sized block
  and player for reference, ambient occlusion, a hero list read from your
  folder, and a per-machine comparison across variants. Use it for your final
  sheets. If it has not appeared when you are otherwise finished, check once a
  minute for up to 25 minutes, then fall back to the round-one presenter and
  say so.

## Process

1. Look at Heavy Plant's sheets and write, at the top of
   `local/art-directions/<slug>/notes.md`, what specifically makes them read as
   arcade and what your variant will do about it within your freedom level.
2. Work one machine to a finished standard first (an assembler or the electric
   furnace), look at it at eye level and from above, and only then do the rest.
3. Check the large field early. Detail that turns a thousand machines into
   noise is a failure; so is a field of one colour.
4. At least four review passes, looking at your own PNG files each time, with a
   short log in `notes.md`: what you saw, what you changed.
5. Finish with the checker passing and every sheet written.

## Working rules

- Your code goes in `art/explore/<slug>/`, your outputs in
  `local/art-directions/<slug>/`. Touch nothing else.
- Python and Pillow only. One process at a time. Renders at this size are
  slower: iterate with single-model views and run full sheets sparingly.
- No git commits.

## Report (under 200 words)

What you changed from the base and what you kept; what is strongest and
weakest; whether it still reads as arcade and why; whether families and tiers
still read at a glance and from above; quad counts (total and largest); what
the kit or presenter could not do.
