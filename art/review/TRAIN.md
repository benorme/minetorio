# The train, started over

`README.md` is the general brief. This is the design brief for the locomotive
and its wagon. Six agents each take one idea from the end of this file.

## What the owner wants

"Lets start over on this from the original idea. Freight train that isn't
totally boxy and boring. Something a bit sleek but functional and well
considered to be iconic form."

Said earlier and still true: it should look "faster and more sleek yet still
industrial"; the colour "more reddy than mauve/maroon"; Foundry's gondola wagon
"look[s] pretty good" (`art/explore/bw-foundry/rail.py`).

## What has been turned down, and the likely reasons

Look at them before you draw: items 28 to 30 on `local/art-review/sheet-04.jpg`
and 69 to 71 on `sheet-10.jpg`.
- A centre-cab shunter: plain, slow.
- Three streamliners (28 was "a good start" but "silly"): stubby body, soft
  round nose, toy stripe, portholes.
- A low wedge, a shovel nose and a gas turbine: rejected outright. Each is an
  ordinary box body with a special nose stuck on one end. The nose is a
  costume; the body behind it is untouched. The slopes are arbitrary, the detail
  is spread evenly, and nothing explains the shape.

Do not start from any of those models. Start from a blank page.

## What makes a form iconic

- **One gesture.** A child could draw it in five lines and a player would name
  it. The gesture shapes the whole machine from coupler to coupler, not its
  front.
- **The shape has a reason.** Every big volume is something: the cab, the
  engine, the cooling, the fuel, the ballast. Let the volumes be read and let
  their arrangement make the outline.
- **Proportion first.** The footprint is two tiles by six: 64 by 192 pixels, 4
  by 12 blocks. Keep the main body low (about 48 to 56 pixels above the rail)
  so that it reads long, and spend height in one place only.
- **Contrast.** A big calm surface against one dense, detailed zone. Not
  detail everywhere.
- **A face.** From the front, a clear and memorable arrangement of windscreen
  and lamps: serious, not a cartoon.
- **From above** too: a player mostly sees the roof. The plan must show which
  end leads and look like nothing else on the map.
- **Crisp in this kit.** The kit draws boxes at any angle with flat textures.
  Large flat planes meeting at clean creases look sharp; approximated curves and
  diagonal texture cuts look saw-toothed. Design in planes and chamfers.
- **Still a freight engine:** couplers, buffers or a plough, handrails where a
  person walks, access doors, dirt low down. No passenger windows, no chrome
  jewellery, no portholes.

## The wagon

It belongs to the engine: the same line at sill height, the same way of ending
a surface, the same red, so that a train of them is one long thing. An open
wagon with ribbed sides, in the spirit of Foundry's gondola. The load should be
visible from above.

## Method

1. Before modelling, draw six quick side profiles as flat black shapes (Pillow
   polygons are enough) plus the plan for each, at one scale with the player and
   a wagon behind. Save the sheet as
   `local/art-directions/<slug>/sheets/profiles.png`, choose one and write why in
   `notes.md`.
2. Block it out with plain boxes and look from trackside and above. Fix the
   proportions before any painting.
3. Then build, paint and check as usual. Look at it moving away and coming
   towards the camera, and with three wagons behind it.

Slug as your prompt says; items `locomotive` and `cargo-wagon`, footprints and
facing as Field Plant's (`art/explore/bw-field/rail.py`), its `straight-rail`
unchanged. Paint: `railred` `#7e2620` or a little brighter, plus dark steel and
one light neutral if you need it. Budgets 600 and 400 quads.

## The six ideas

- **A, long nose both ways.** A strong central cab between two long, low,
  sloping hoods: one shape seen the same coming and going. Real ancestor: the
  Alpine articulated electric locomotives with long snouts, and centre-cab
  road diesels. The gesture is a hill.
- **B, one extrusion.** The whole engine is one chamfered section, like a bar
  of rolled steel, cut off at a steep clean angle at the front. The cut face is
  the windscreen and lamps. Real ancestor: modern dual-cab freight electrics.
  The gesture is a single slash.
- **C, brow.** A heavy, high forehead leaning over two big square windscreens,
  shoulders falling away to flat sides that taper in towards the top. Real
  ancestor: the big twin-engined British diesels of the 1950s. The gesture is a
  bull's head.
- **D, crease.** A sharp vertical prow line runs up the nose, over the roof and
  the whole length of the engine as a ridge, with flat planes falling to either
  side. Real ancestor: the sharp-nosed American freight cab units of the late
  1940s. The gesture is a blade.
- **E, bare machine.** No body at all over the engine: a deep load-bearing side
  frame, the power unit, silencer and cooling drum set in it in full view under
  a slim spine, and one faceted cab pod hung out in front. Real ancestor: a
  modern gen-set or rail-grinding unit. The gesture is a cab leading a spine.
- **F, step.** A wide low hood in front, a cab set two thirds back and a great
  flared radiator behind it: the volumes climb from the nose to the tail in
  three clean terraces. Real ancestor: heavy-haul road engines run long hood
  low. The gesture is a stair with a crown.
