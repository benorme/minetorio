# Item briefs, fourth batch

One section per task. `README.md` is the general brief and comes first. These
sections say what each item does in play, its size, its family and some real
ancestors to choose among. They deliberately do not describe how any game
draws it: design from the job and the real machinery.

Conventions. Sizes are tiles, width by length, facing north. "Pipe at" gives
where a fluid connection leaves the footprint, counted from the west or north
edge starting at tile 1; the approved pipe is round, 20 pixels across
(`art/explore/fp-pipe-c/pipe.py`), so make a flange that suits it. Budgets are
quads. Every item is late technology (clean, sealed, lit) unless it says so.

## Paints shared across tasks

Use these exact values in `paints.json` so relatives match.
- **Defence** `drab` `#6b6149`, as the approved gun turret (`fp-gun-turret`).
- **Biology** `damson` `#5c3d4c` as trim over white enamel, stainless and
  glass; what lives inside is seen through the glass and is this mod's own:
  fleshy, fungal, amber-lit, never cute.
- **Space** no paint coat: bare aluminium panels, white thermal tiles, and
  crinkled thermal blanket `foil` `#8a6f3a`, with black radiators. No rust, no
  mud, no skids: it was built in orbit. Bolts, grapple fixtures, stencils.
- **Nuclear** (owner's rule, 2026-12-28: "A good slightly dark green should mean
  everything nuclear related. A consistent and vibrant dark green uranium
  glow."). Anything that holds or works uranium glows with this one light,
  dark to bright: `#0a3d1a` `#0f6a2b` `#18993f` `#3fd268` `#a6f5b4`, mostly the
  middle three, and nothing else in the mod glows green like it. Painted parts
  use `uranium` `#1f5a2f`, as trim. No blue water, no yellow trefoil panels, no
  other bright colour on a nuclear machine: pale or dark steel, that green, and
  black. Applies to the reactor, the centrifuge, fuel and uranium items.
- Assembly blue, smelting oxide, chemistry green, power olive (`kiosk`) and
  the robots' `cream` are Field Plant's own.

## fp-foundry: `foundry`, 5 by 5
Melts ore and casts the molten metal straight into plates, gears and pipe.
Loaded and unloaded by inserters on any side; molten metal in by two pipes on
the south side (tiles 2 and 4), out by two on the north (2 and 4). The biggest
of the smelting family (oxide), above the approved electric furnace: must
share its fire and outdo it. Budget 900. Ancestors: a tilting holding furnace
with a casting launder; a vertical continuous caster; a ladle in a turret over
moulds. The pour is the moving part.

## fp-biolab: `biolab`, 5 by 5
A much larger research building that studies living samples. Science family:
the relative of the approved `lab` in `art/explore/bw-field/lab.py` (a sealed
cell inside a raised glass gallery): same white, same glass, a generation
later, with biology's damson trim. No facing. Budget 900. Ancestors: a
high-containment laboratory; a glasshouse phytotron; a bioreactor hall.

## fp-rail-support: `rail-support`, 3 by 3 (turns with the track)
Holds a railway up in the air so trains cross over the factory; placed in
hundreds, a support every few tiles. The deck level is about five blocks up;
whatever stands below must leave the corners open. Mid technology, dark steel
with the rail family's red as trim (take `railred` from
`art/explore/fp-rail-furniture/`). Budget 250. Ancestors: a military trestle
pier on spread footings; a bolted steel bent. Field kit: base plates and
jacks, nothing poured.

## fp-artillery-turret: `artillery-turret`, 3 by 3
The longest-ranged defence: a big gun that turns slowly right round. A handful
to a base. Drab. Fed shells by inserter. Must be told from the gun turret at
once by scale and outline. The outside of a game prop only. Budget 600.
Ancestors: a coastal or railway gun on a turntable; a field howitzer on a
platform.

## fp-rocket-turret: `rocket-turret`, 3 by 3
Defence that fires rockets from a boxed launcher and turns right round. Drab.
Placed in tens. Its outline is a tilted box of tubes, not a barrel. The
outside of a game prop only. Budget 600. Ancestors: a ship's box launcher on a
pedestal; a trailer launcher on jacks.

## fp-tesla-turret: `tesla-turret`, 4 by 4
Defence that throws an electric arc at what comes near; needs only power. It
strikes in every direction. Placed in tens. Drab base, copper and insulators
above. Budget 700. Ancestors: an impulse-voltage generator stack; a resonant
transformer with a smooth terminal. Keep it clear of the approved beacon (a
relay shelter with drum antennas).

## fp-railgun-turret: `railgun-turret`, 3 by 5
The last and heaviest defence: a very long straight electric gun with a narrow
arc towards its front (north). Drab and bare steel, late. Few to a base. The
outside of a game prop only. Budget 900. Ancestors: a naval test launcher; a
linear motor track with its capacitor bank behind it.

## fp-land-mine: `land-mine`, 1 by 1
A small defence a player buries in rows of hundreds; must be findable by its
owner and low enough to walk past: a disc or box barely proud of the ground
with a small lamp. Drab. Two shapes if the kit allows: unarmed on the ground,
armed and dug in. The outside of a game prop only. Budget 30.

## fp-car: `car`, about 1 by 2 (author it 2 blocks by 4.5, facing north)
The player's first vehicle: fast, light, one seat, early-to-mid technology,
fed fuel, with a boot. Wheels are separate parts that can turn. Drab with a
hard-used body. Budget 500. Ancestors: a light field utility vehicle; a desert
patrol buggy. Not a toy car: true panel gaps, tyres, lamps, a spare, jerrycans.

## fp-tank: `tank`, 2 by 3, facing north
The player's heavy vehicle: slow, armoured, drives over trees and walls. Mid
technology. Drab. The top turns separately; tracks are parts that can scroll.
Budget 700. The outside of a game prop only. Ancestors: an armoured
engineering vehicle; an interwar heavy tractor-tank.

## fp-walker: `spidertron`, about 2 by 2 for the body
The player's last vehicle: a walking machine that strides over buildings,
water and walls on long jointed legs, commanded from afar. Design our own:
six legs, round a low cab; each leg in three segments as separate parts, posed
standing. About five blocks to the belly so it clears assemblers' lower parts.
Late: clean plate, exposed hydraulics, robots' cream with drab. Budget 900.
Ancestors: the six-legged walking forestry harvester; a walking excavator; a
dragline's walking shoes. It should look like plant, not an insect.

## fp-electromagnetic-plant: `electromagnetic-plant`, 4 by 4
Makes circuits, coils and batteries with great magnetic fields. No facing for
items; one pipe at the middle of each side (north tile 2, east tile 2, south
tile 3, west tile 3). Assembly blue trim over copper windings and laminated
steel. Budget 700. Ancestors: a large laminated-core transformer or test
magnet; a toroidal winding machine; an induction coil bay. It hums: something
turns or pulses.

## fp-biochamber: `biochamber`, 3 by 3
Grows things: a living culture does the work, fed with nutrients. Pipes: two
in on the north (tiles 1 and 3), two out on the south (1 and 3). Biology
family. Budget 600. Ancestors: a stirred-tank bioreactor; a photobioreactor of
glass tubes. The contents move.

## fp-cryogenic-plant: `cryogenic-plant`, 5 by 5
Works fluids at extreme cold. Pipes: three in on the south (tiles 1, 3, 5),
three out on the north (1, 3, 5). The late big relative of the approved
`chemical-plant` (`art/explore/bw-field/chemical.py`): its green as trim over
stainless and frost-white. Budget 900. Ancestors: an air-separation cold box
with its column; a helium liquefier; vacuum-jacketed vessels with frost at the
vents.

## fp-recycler: `recycler`, 2 by 4, facing north (items leave by the north end)
Breaks finished goods back into parts: an inserter drops things in, scrap
comes out of the front. Players stand them in long rows. Undoes what the
assemblers do, so their blue is its trim, over charcoal and worn steel. Budget
600. Ancestors: a twin-shaft shredder with a feed hopper; a hammer mill with a
discharge conveyor. The rotors are seen turning.

## fp-crusher: `crusher`, 2 by 3
Crushes asteroid pieces aboard a space platform. Space family. Budget 500.
Ancestors: a jaw crusher; a cone crusher; enclosed, since it works in vacuum,
with a sight window on the jaws.

## fp-agricultural-tower: `agricultural-tower`, 3 by 3
Plants and harvests the trees in the fields around it with one long reaching
arm that swings over them. Mast and arm are separate parts. No facing. Biology
damson as trim; mid-to-late. Budget 600. Ancestors: a tower crane crossed with
a timber harvester head; a gantry picker. It must not look like the inserters.

## fp-captive-nest: `captive-biter-spawner`, 5 by 5
A wild creatures' nest, captured and kept alive in a cell: fed through hatches
by inserters, it yields eggs, and if it goes hungry it breaks loose. Biology
family: a heavy containment frame, restraints, feeding ports, warning lamps,
round this mod's own organism (its look is yours to invent: a rooted, breathing,
fungal mass with vents). Uneasy, not gory. Budget 900. The mass breathes.

## fp-heating-tower: `heating-tower`, 3 by 3
Burns anything a player gives it and turns it to heat for heat pipes, one
connection in the middle of each side at ankle to knee height. Power olive,
mid technology. Budget 600. Ancestors: a tall thermal-fluid heater; a refuse
burner with a waste-heat jacket. Fire seen through ports; clear of the boiler
and the furnaces in outline.

## fp-fusion: `fusion-reactor`, 6 by 6, and `fusion-generator`, 3 by 5
The last power plant. The reactor heats plasma and passes it through its
sides: pipes on all four sides at tiles 2 and 5. The generator takes plasma in
at its south end (tiles 1 and 3) and gives electricity; generators stand end
to end in lines, plasma passing on north and at the sides. Olive trim over
stainless, copper coils and black. Budget 1100 and 600. Ancestors: a tokamak
or stellarator with its coils and cryostat; a magnetohydrodynamic channel. The
glow is violet-white and steady.

## fp-lightning: `lightning-rod`, 1 by 1, and `lightning-collector`, 2 by 2
Stand in storms, take the strikes and feed them to the grid. The rod is the
simple early one, the collector the large late one with a wider reach; placed
in tens. Galvanised steel, porcelain and copper with olive trim, one idea in
two eras. Budget 80 and 350. Ancestors: a lightning mast with a surge
arrester; an early-streamer air terminal; an insulated guyed mast. Clear of
the electric poles in outline: nothing here carries wires away.

## fp-rocket-silo: `rocket-silo`, 9 by 9
Builds a rocket part by part, then opens and launches it. The biggest thing on
the ground, one to a few in a base. Low and wide when closed: a ring of heavy
machinery round a covered shaft; two door leaves that slide or hinge as
separate parts; inserters load from any side. Mid-to-late, dark plate with
white and hazard marks. Budget 1400. Ancestors: a missile silo's hardened
cover; a shaft headworks; a launch ring with hold-down arms. Also draw the
rocket itself as `rocket-silo-rocket`, budget 500: a sober freight rocket,
about seven blocks across and thirty tall.

## fp-space-hub: `space-platform-hub`, 8 by 8, and `cargo-bay`, 4 by 4
The hub is the heart of a space platform: storage, controls, docking for cargo
pods. Bays join its edges and add storage, standing edge to edge. Space
family. Budget 1200 and 400. Ancestors: a space station's node and truss; a
pressurised logistics module.

## fp-landing-pad: `cargo-landing-pad`, 8 by 8
On the ground: cargo pods come down on it from orbit, and its stores are
emptied by inserters from any side. One to a planet. The robots' cream as trim
over dark deck plate: relative of the roboport being redrawn. Low, wide, plain
from above: a target. Budget 900. Ancestors: a helideck; a drone-ship deck; a
container quay with catch arms.

## fp-asteroid-collector: `asteroid-collector`, 3 by 3, facing north
On a space platform's edge: reaches out and grabs passing asteroid pieces into
its hold. Space family. Budget 600. Ancestors: a spacecraft robot arm with a
capture snare; a grab dredger's clamshell. The arms are separate parts.

## fp-thruster: `thruster`, 4 wide, the body about 5 long with the exhaust
## beyond it to the south
Pushes a space platform along. Fuel enters on the west side at the front and
the east side at the middle, oxidiser on the east side at the front and the
west side at the middle (as the game's data has it); stands in rows side by side.
Space family. Budget 700. Ancestors: an orbital manoeuvring engine with its
bell, gimbal and turbopump; clustered vacuum engines. A bright steady flame as
a separate part.

## fp-cargo-pod: `cargo-pod`, about 1.5 by 1.5 on the ground, 3 blocks tall
Carries goods and players between orbit and ground: falls, lands, opens. Space
family above, scorched below. Budget 300. Ancestors: an unmanned re-entry
capsule; an air-drop container. Legs or crush feet, a hatch, a parachute can.

## Batch five: what the register had missed

Found on 2026-12-28 by comparing the register with everything the save lets a
player place. The first list held only machines and rails.

**Floors** (`fp-floors`): `stone-brick`, `concrete`, `hazard-concrete`,
`refined-concrete`, `refined-hazard-concrete`. A works yard. One tile is two by
two blocks, 32 px a tile, and a player sees hundreds of them at once under
everything else, so they are quiet: darker and flatter than the machines on
them, no strong grid from afar, no visible repeat over 16 by 16 tiles (several
variants, chosen by position). Brick is laid setts; concrete is cast slabs with
saw-cut joints and tie holes, a relative of the approved precast wall
(`fp-stone-wall-d`); refined is a ground, sealed industrial floor. Hazard kinds
are the same floors with worn painted warning stripes in the project's own
paint, turned either way. Each needs an edge against grass and against the
others, and a side face, since Minecraft shows one.

**Made ground** (`fp-made-ground`): `landfill`, `foundation`, `ice-platform`,
`space-platform-foundation`. The save has 336,455 tiles of landfill: it must
pass as ground, tipped and rolled spoil, the calmest of all. Foundation holds
over lava, oil and deep water: heavy caissons, seen from the side too. The ice
platform is cut and pinned sea ice. The space platform is bare aluminium deck
panels on a truss, in the paint of the approved space machines, with an
underside and an edge against nothing at all.

**Crops** (`fp-crops`): the plants grown from `yumako-seed`, `jellynut-seed` and
`tree-seed` in five growth stages, and four soils in two pairs. They stand in
rows round the approved agricultural tower (`fp-agricultural-tower`), which must
reach them. Plants of our own invention from real botany, one clear outline
each: say which real plants. A ripe plant must read as ripe from forty blocks.

**Track** (`fp-track`): `rail-ramp`, with everything else the approved straight
track (15) and rail support (87) still lack: both ground curves, the half
diagonal, the diagonal straight, and the raised straight, diagonal and curves.
The save has about 3,600 ground curves and diagonals.

**Unloading bay** (`fp-unloading-bay`): `landing-pad-unloading-bay`, a sibling
of the approved landing pad (`fp-landing-pad`, 108).
