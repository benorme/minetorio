# Phase 2: hero models and sheets

Your bible is accepted as the starting point. Now build the hero set and
present it. Read `art/explore/_shared/README.md` first: it documents the shared
kit, the layout of a direction's folder, and the commands. Copy
`art/explore/_example/build.py` as your template. Everything in
`art/explore/BRIEF.md` still applies, above all the originality rule: these are
this mod's own designs, with their own shapes and colours, drawn from
real-world machinery; no game's images are opened and no game's designs or
colour schemes are reproduced from memory.

## Order of work (do not skip ahead)

1. **Block-out.** Build all hero models as plain masses in their family
   colours, no surface detail. Run the presenter for `silhouettes` and
   `lineup` and look at them. Every family must be told apart as a black shape
   at the small size. Change shapes until they are. This step decides whether
   the direction works; spend real effort here.
2. **Colour and tier.** Family colour over real area, tier marks, the era
   steps. Look at `top` and `scale-high`. From above, families are told apart
   by colour, and the big field is neither one colour nor noise.
3. **Material and detail.** Paint faces so each material reads as what it is at
   one screen pixel per texel. Use rotated boxes where a straight box makes a
   machine look like a crate (arms, braces, hoppers, sloped housings, pitched
   covers).
4. **Wear and light.** Wear by age and use; emissive pixels for fire, lamps and
   screens. Look at `scene-iso`, `scene-eye`, `scale-oblique`, `scale-night`.

Look at your own images at every step by opening the PNG files. Do at least
four full review passes, and keep a short log in
`local/art-directions/<slug>/review.md`: for each pass, what you saw wrong and
what you changed.

## Acceptance, in the owner's terms

- The inserter is a believable robotic arm: base, shoulder, elbow, gripper in
  sane proportion. Not goofy.
- Every machine is plausible: you could say how it works by looking.
- The lab and the beacon look new and advanced. The stone furnace looks early.
- The wall is poured concrete (or what your direction says a defensive wall
  is), with no little bricks and no decorative capitals, and it connects
  cleanly in every one of the 16 connection shapes.
- The three assemblers are obviously siblings, and obviously three steps.
- Nothing is cartoonish, toy-like or arcade-like.
- In the small scene the machines belong beside the stand-in vanilla blocks,
  grass and water.
- At eye level, standing among them, they still read.
- In the large field the structure of the factory is visible.

## Limits of the kit and presenter

- Walls and pipes need all 16 connection shapes; belts need straight and both
  curves; animated parts are shown at the fixed pose you give.
- No partial transparency, cast shadows, glow spill, smoke, belt items or
  wires. Design so the direction does not depend on them.
- Quad budgets are checked; belts, pipes, walls and poles must stay very cheap.
- A full present takes a few seconds. Python and Pillow only, one process at a
  time: the owner is using this computer.

## Finish

1. `python3 art/explore/_shared/check.py <slug>` passes.
2. `python3 art/explore/_shared/present.py <slug>` has written every sheet.
3. Your `bible.md` still begins with the title and the one-sentence pitch, and
   is updated wherever the built design departed from it.
4. Report back in under 200 words: what is strongest, what is weakest, your
   own honest ranking of your hero machines from best to worst, total and
   largest quad counts, and anything the kit could not do that hurt the
   direction.

Touch only `art/explore/<slug>/` and `local/art-directions/<slug>/`. No git
commits.
