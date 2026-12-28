"""The table of items: everything about each that its model does not say for itself.

`item(module, (w, h), era, design, caption, ...)`:
  module     machines/<module>.py, whose MODELS has the item
  (w, h)     footprint in tiles, facing north
  era        how worn it is (painters.EARLY, MIDDLE, LATE, or NEW: late, but works in dirt)
  design     the approved exploration folder that `build.py --check` compares with
  caption    the line shown with it
and, where they apply:
  tiles      it stands beside its own kind, so its grain runs on from tile to tile
  worn       materials that wear as paint does on this model alone
  shapes     shape code: what it means (the model's `shape_key` names the code)
  moves      moving part, or a pattern: what it is, and what the driver stands for
  codes      where the mod's own table (art/TPMODEL.md) has other codes for the same thing:
             (its shape_key, {our code: its code}); the export then uses the mod's
  states     part, or a pattern, that the game must hide, dim or tint: the rule
  attach     named point: what goes there
  screens    where the game draws: (corner, opposite corner, side it faces, what)
  opacity    a see-through material that differs here from palette.SEE_THROUGH
  variant_of this is a second texture, or a second body, of that item
  notes      what else the mod must know
Lengths are pixels, 32 to a tile. Drivers: `work` seconds spent working, `progress` 0 to 1,
`arm_rot` and `aim` turns clockwise from the model's north, `arm_ext` how far an arm
reaches, `travel` tiles rolled.
build.py checks the table against the models and puts it in manifest.json."""
from painters import EARLY, LATE, MIDDLE, NEW

ITEMS = {}


def item(key, module, footprint, era, design, caption, *, tiles=False, worn=(), shapes=None, codes=None, moves=None, states=None,
         attach=None, screens=None, opacity=None, variant_of=None, notes=""):
    if key in ITEMS:
        raise ValueError(key + " is in the table twice")
    ITEMS[key] = dict(module=module, footprint=footprint, era=era, design=design, caption=caption, tiles=tiles, worn=worn,
                      shapes=shapes or {}, codes=codes, moves=moves or {}, states=states or {}, attach=attach or {}, screens=screens or {},
                      opacity=opacity or {}, variant_of=variant_of, notes=notes)


JOINED = {c: "joined " + ", ".join(s for s, b in (("north", 1), ("east", 2), ("south", 4), ("west", 8)) if c & b) if c else "alone" for c in range(16)}

# ---- belts ---------------------------------------------------------------------------
BEND = {0: "straight", 1: "fed from the west only: a curve", 2: "fed from the east only: a curve"}
ITEM_Y = {"item_y": "height at which items lie"}
SCROLL = "The strips scroll with belt speed; a stopped belt takes the `stopped` texture."
for key, era, design, caption in (
        ("transport-belt", EARLY, "bw-field", "Quarry belt on riveted steel channel; one mark across the rail top"),
        ("fast-transport-belt", MIDDLE, "fp-belt-tiers", "Welded mine conveyor; galvanised cap, two cream marks, one broad skid"),
        ("express-transport-belt", LATE, "bw-field", "Quarry belt in a sealed rail; three marks across its top"),
        ("turbo-transport-belt", LATE, "fp-belt-tiers", "Linear-motor conveyor; finned motors hung outside a steel hull")):
    item(key, "belts", (1, 1), era, design, caption, tiles=True, shapes=BEND, attach=ITEM_Y, notes=SCROLL)
for key, era, caption in (
        ("underground-belt", EARLY, "Riveted drift portal: striped lip goes in, motor on top comes out"),
        ("fast-underground-belt", MIDDLE, "Drift portal, galvanised edges, two bars; bigger finned motor"),
        ("express-underground-belt", LATE, "Stainless drift portal, three bars, a light across the mouth"),
        ("turbo-underground-belt", LATE, "Stainless drift portal, four bars; black linear-motor fins")):
    item(key, "belts", (1, 1), era, "fp-underground-belts", caption, tiles=True, shapes={0: "entry", 1: "exit"}, attach=ITEM_Y,
         notes=SCROLL + " The belt stays level under the hood: hide items from about 14 px into the tile at an entry, and show them from there at an exit.")
for key, era, caption, moves in (
        ("splitter", EARLY, "Swing-gate belt diverter; a cast weight throws the gate over", {"gate": "the gate and its weight swing over"}),
        ("fast-splitter", MIDDLE, "Swing-gate belt diverter; two air rams shove the gate", {"gate": "the gate and tiller swing over", "rod": "the ram that shoves it"}),
        ("express-splitter", LATE, "Belt diverter; twin gates swing in step on servo drums", {"gate_*": "two parallel gates swing together"}),
        ("turbo-splitter", LATE, "Belt diverter; a V plough shuttles on a linear motor beam", {"plough": "the plough and its carriage shuttle"})):
    item(key, "belts", (2, 1), era, "fp-splitters", caption, attach=ITEM_Y, moves=moves, notes=SCROLL)

# ---- inserters -----------------------------------------------------------------------
HAND = {"hand": "the carried item, in the space of the part named", "rest_ext": "reach of the hand at rest, in tiles"}
ARM = {"arm": "everything above the slew ring"}
ONE_ARM = "All six share `base`, `arm`, the pivot (16, 0, 16) and the drive. The jaws do not open: the item hangs from them."
for key, era, design, caption, moves in (
        ("burner-inserter", EARLY, "fp-burner-inserter", "Early petrol crane: fuel barrel, flywheel, stack; rope, not rams", {**ARM, "flywheel": "spins while it burns fuel"}),
        ("inserter", EARLY, "bw-field", "Loader crane on four outriggers; knuckle boom, two-jaw grab", ARM),
        ("long-handed-inserter", EARLY, "fp-long-handed-inserter", "Lattice-jib loader: stayed jib reaching two tiles, big weight behind", ARM),
        ("fast-inserter", MIDDLE, "bw-field", "Loader crane on four outriggers, in its quicker trim", ARM),
        ("bulk-inserter", LATE, "fp-bulk-inserters", "Clamshell grab loader: twin booms and a bucket as wide as a belt", ARM),
        ("stack-inserter", LATE, "fp-bulk-inserters", "Palletising arm: a flat vacuum plate, a squaring comb each side", ARM)):
    item(key, "inserters", (1, 1), era, design, caption, moves=moves, attach=HAND, notes=ONE_ARM)

# ---- chests --------------------------------------------------------------------------
item("wooden-chest", "chests", (1, 1), MIDDLE, "fp-early-chests", "Battened packing case on bearers, with rope handles at the ends")
item("iron-chest", "chests", (1, 1), MIDDLE, "fp-early-chests", "Riveted strongbox; two steel straps run right over its canted lid")
item("steel-chest", "chests", (1, 1), MIDDLE, "bw-field", "Steel case; the tallest of the three plain chests")
for key, caption in (
        ("storage-chest", "Teal band, stacked boxes: robots put surplus here"),
        ("passive-provider-chest", "Ice blue band, open ring: robots may take from it when asked"),
        ("active-provider-chest", "Rose band, arrows leaving a load: pushes its contents out"),
        ("requester-chest", "Lime band, arrows into an empty box: robots bring what it asks for"),
        ("buffer-chest", "Violet band, one arrow in and one out: asks, then offers on")):
    item(key, "chests", (1, 1), MIDDLE, "fp-robot-chests-b", caption, moves={"hatch": "the upper hatch leaf slides back for a robot's load: run `work` from 0 to 2 for one visit, else hold it at 0"})

# ---- assemblers ----------------------------------------------------------------------
item("assembling-machine-1", "assemblers", (3, 3), EARLY, "bw-field", "Straight-side press, belt-driven from an oil engine; one bar", moves={"ram": "the press strokes", "wheel": "the flywheel"})
item("assembling-machine-2", "assemblers", (3, 3), MIDDLE, "bw-field", "Hydraulic press on a steel deck; two bars", moves={"ram": "the press strokes"})
item("assembling-machine-3", "assemblers", (3, 3), LATE, "bw-field", "Servo press sealed in its own cell; three bars", moves={"ram[01]": "the two presses stroke in turn"})

# ---- furnaces ------------------------------------------------------------------------
COLD_FIRE = "gives light: hide it when the furnace is out"
item("stone-furnace", "furnaces", (2, 2), EARLY, "fp-stone-furnace-b", "Corbelled brick kiln: every course steps in, an arch on each side",
     moves={"fire": "the fire bed rises and settles"}, states={"fire": COLD_FIRE})
item("steel-furnace", "furnaces", (2, 2), MIDDLE, "fp-steel-furnace-d", "Plate-steel cabinet stove: a fire door each side, red-collared throat",
     moves={"fire": "the fire bed rises and falls in the throat", "draught-*": "the four spin draughts turn"}, states={"fire": COLD_FIRE})
item("electric-furnace", "furnaces", (3, 3), NEW, "bw-field", "Coreless induction furnace; the melt shows through its hood",
     moves={"melt": "the pool of melt heaves"}, states={"melt": "gives light: dim it when the furnace is cold"})
item("foundry", "furnaces", (5, 5), NEW, "fp-foundry", "Smelter's casting wheel; castings cool from white to grey as it turns",
     moves={"wheel": "the mould wheel turns", "furnace": "the furnace tips once in each craft", "pour": "falling metal, turned to flicker",
            "drop*": "falling metal, turned to flicker"},
     states={"pour": "hide when idle: metal must not hang in the air", "drop*": "hide when idle: metal must not hang in the air"},
     notes="`castings` stands still while the wheel turns under it, so that the colours always cool the same way round.")

# ---- drills --------------------------------------------------------------------------
item("burner-mining-drill", "drills", (2, 2), EARLY, "fp-burner-mining-drill", "Steam churn drill: a winch lifts the fluted tools and drops them",
     moves={"tools": "the string of tools lifts and drops", "string": "it turns a little at each blow", "winch": "the winch", "sheave": "the wheel at the masthead",
            "flywheel": "the engine's flywheel", "rod": "the piston rod"},
     notes="Its chute stands over the western of the two northern tiles, where its ore comes out.")
item("electric-mining-drill", "drills", (3, 3), MIDDLE, "bw-field", "Rotary blast-hole rig; ore leaves by the stub conveyor",
     moves={"head": "the drill head feeds down and lifts", "auger": "the auger turns", "fan": "the cooler's fan"})
item("big-mining-drill", "drills", (5, 5), NEW, "bw-field", "Blind-shaft borer; a six-block cutterhead turns under four legs",
     moves={"head": "the thrust head feeds down and lifts", "cutter": "the cutterhead turns", "fan[01]": "the coolers' fans"})
item("pumpjack", "drills", (3, 3), MIDDLE, "fp-pumpjack", "Beam pumping unit on one skid, backed up to its wellhead",
     moves={"beam": "beam and horsehead nod", "rod": "the polished rod strokes", "crank": "cranks and counterweights turn", "pitman": "the arms between crank and beam"},
     notes="The outlet is on the north side at x 80 (the east tile). The model has one outlet: turn the whole model for the others.")

# ---- pipes ---------------------------------------------------------------------------
item("pipe", "pipes", (1, 1), MIDDLE, "fp-pipe-c", "Quick-coupled field pipeline: round lengths in bolted clamps", tiles=True, shapes=JOINED,
     notes="Centre 12 px up, bore radius 10, clamp radius 12: every other connection is drawn to this.")
item("pipe-to-ground", "pipes", (1, 1), MIDDLE, "fp-pipe-fittings", "Road-crossing riser: the casing's white wedge points along the run",
     notes="Open end north; the buried run goes south.")
item("pump", "pipes", (1, 2), MIDDLE, "fp-pipe-fittings", "In-line booster: motor by the inlet, body tapers to the outlet",
     moves={"rotor": "the coupling and the motor's fan, on one shaft"}, notes="Inlet south, outlet north.")
item("offshore-pump", "pipes", (1, 1), MIDDLE, "fp-offshore-pump-c", "Irrigation pump set; the trunk plunges through a trash screen",
     moves={"coupling": "the shaft between motor and casing"}, notes="Its trunk reaches 34 px north of the footprint, into the water.")
item("storage-tank", "pipes", (3, 3), MIDDLE, "bw-field", "Site tank with a level gauge on its side", moves={"gauge": "progress is how full it is"})

# ---- chemistry -----------------------------------------------------------------------
item("chemical-plant", "chemistry", (3, 3), MIDDLE, "bw-field", "Skid-mounted process unit: lagged column, jacketed reactor, receiver", moves={"agitator": "the agitator's shaft"})
item("oil-refinery", "chemistry", (5, 5), MIDDLE, "bw-field", "Skid-mounted crude unit; the column stands in its lifting frame",
     moves={"fan[01]": "the air coolers' fans"}, states={"burner": "the heater's fire, gives light: hide it when idle"})
item("cryogenic-plant", "chemistry", (5, 5), LATE, "fp-cryogenic-plant", "Air-separation cold box; its frosted column stands out of the roof",
     moves={"follower": "the orange follower climbs the level column with the craft", "shaft": "the expander's brake disc and shaft"},
     states={"beacon": "a red lamp on the masthead: blink it, or leave it lit"})

# ---- science -------------------------------------------------------------------------
item("lab", "science", (3, 3), LATE, "bw-field", "High-containment lab on jacking columns; the filters lift out",
     moves={"fan[01]": "the extract fans"}, states={"lamp": "red lamp on the stack, gives light: hide it without power"})
item("biolab", "science", (5, 5), LATE, "fp-biolab", "Containment phytotron; a scanner ring rides up the living specimen",
     moves={"scanner": "the ring slides up and down the specimen", "fan": "the roof fan"}, states={"lamp": "red lamp on the roof, gives light: hide it without power"})
item("beacon", "science", (3, 3), LATE, "fp-beacon-a", "Transportable microwave relay: eight drums, two facing each way", moves={"fan[0-3]": "cooling fans in the roof's corners"})

# ---- poles --------------------------------------------------------------------------
WIRE = {"wire": "where every wire ends"}
item("small-electric-pole", "poles", (1, 1), EARLY, "fp-small-electric-pole", "Rural timber line pole; steel braces run from pole to crossarm", attach=WIRE)
item("medium-electric-pole", "poles", (1, 1), MIDDLE, "fp-medium-electric-pole", "Steel joist line pole; two crossed arms, one iron ballast block", attach=WIRE)
item("big-electric-pole", "poles", (2, 2), MIDDLE, "fp-big-electric-pole", "Bolted lattice pylon; arms on all four sides, iron ballast weights", attach=WIRE,
     notes="Its arms reach 14 px past the footprint, high up.")
item("substation", "poles", (2, 2), MIDDLE, "bw-field", "Site transformer; every wire ends over its middle", attach=WIRE)
item("lightning-rod", "poles", (1, 1), MIDDLE, "fp-lightning", "Lightning mast on a surge arrester; a yellow sleeve shows charge", moves={"sleeve": "progress is the charge it holds"})
item("lightning-collector", "poles", (2, 2), LATE, "fp-lightning", "Mast on porcelain legs; strikes jump the copper balls to capacitors",
     shapes={0: "at rest", 1: "a strike is passing: the arc shows"}, moves={"low_ball": "progress is the charge: the lower ball rises and closes the gap"})

# ---- power ---------------------------------------------------------------------------
item("boiler", "power", (3, 2), EARLY, "fp-boiler", "Portable locomotive boiler; coal goes in the side, under the dial",
     moves={"rod": "the feed pump's rod"}, states={"fire": COLD_FIRE.replace("furnace", "boiler")})
item("steam-engine", "power", (3, 5), EARLY, "fp-steam-engine", "Marine-type compound generating set; the five-block flywheel turns",
     moves={"wheel": "the flywheel, once a second", "rod[01]": "the two piston rods, in step with it"}, notes="Run `work` in proportion to the power it gives.")
item("steam-turbine", "power", (3, 5), LATE, "fp-steam-turbine", "Condensing turbo-generator; a bolted casing swells to the exhaust",
     moves={"shaft": "the coupling in its yellow cage", "fan": "the exciter's fan"}, notes="Run `work` in proportion to the power it gives.")
item("solar-panel", "power", (3, 3), NEW, "fp-solar-panel", "Single-axis tracker: tilting modules on one olive torque tube",
     moves={"table": "progress is the hour, sunrise 0 to sunset 1: it rolls from east to west"})
for key, was, state in (("accumulator", None, "charging: blue light, two bars"), ("accumulator-full", "accumulator", "full: green light, three bars"),
                        ("accumulator-draining", "accumulator", "draining: amber light, one bar")):
    item(key, "power", (2, 2), MIDDLE, "fp-accumulator", "Station battery on a skid; the lit float rises with the charge", variant_of=was,
         moves={"float": "progress is the charge: the lit float rises in its cage"},
         notes="This texture says " + state + ". The three share one body and one set of UVs: keep one model and change its texture and light by state.")

# ---- heat ----------------------------------------------------------------------------
HOT = "all the light of the heat is here: multiply its colour by temperature, nothing when cold"
item("heat-pipe", "heat", (1, 1), MIDDLE, "fp-heat", "Clamped copper busbar; a hot core glows through the gaps", tiles=True, shapes=JOINED, states={"core*": HOT})
item("heat-exchanger", "heat", (3, 2), LATE, "fp-heat", "Shell-and-tube steam generator; the heat pipe climbs its side", moves={"fan": "the circulating pump's fan"}, states={"core": HOT})
item("heating-tower", "heat", (3, 3), MIDDLE, "fp-heating-tower", "Tube-wall refuse burner; four hoppers in, four copper contacts out",
     moves={"cap": "the stack's counterweighted lid nods in the draught"},
     states={"body": "its fire is painted on the body: leave out the light texture when it is out"})

# ---- nuclear -------------------------------------------------------------------------
item("centrifuge", "nuclear", (3, 3), LATE, "fp-centrifuge", "Gas-centrifuge cascade; eight glowing rotors turn under open wheels",
     moves={"rotor[1-8]": "a rotor and the wheel on its end; neighbours turn opposite ways"}, states={"rotor[1-8]": "they give the light: dim them when idle"},
     notes="The sight glasses are real holes: the glow seen in them is the rotor's.")
item("nuclear-reactor", "nuclear", (5, 5), LATE, "fp-reactor-b", "Ribbed pressure vessel; the core shows through a slot by every rib",
     moves={"rods": "the crown of eight control rods rises and sinks as one: run it slowly"},
     states={"glow_*": "all its running light: multiply the colour by temperature, two fifths when idle"},
     notes="Heat contacts at tiles 1, 3 and 5 of each side, in the size of the heat pipe's; fuel locks at tiles 2 and 4, where an inserter's hand comes down.")

# ---- fusion --------------------------------------------------------------------------
STEADY = "The plasma's light is painted on the body: leave out the light texture when idle."
item("fusion-reactor", "fusion", (6, 6), LATE, "fp-fusion", "Bare-coil tokamak; the plasma ring shows between eight D-shaped coils",
     moves={"fan[01]": "cooling fans on the converter cabinets"}, notes="Ports at tiles 2 and 5 of all four sides. " + STEADY)
item("fusion-generator", "fusion", (3, 5), LATE, "fp-fusion", "Magnetohydrodynamic channel; plasma runs through four ring magnets",
     moves={"fan[01]": "cooling fans on the inverter house"},
     notes="Plasma in at south 1 and 3, out at north 2 and at tiles 2 and 3 of both sides; spent fluid out at north 1 and 3. " + STEADY)

# ---- rail ---------------------------------------------------------------------------
item("straight-rail", "rail", (2, 2), MIDDLE, "bw-field", "Portable track panel on pressed-steel sleepers",
     notes="Runs north. The only piece of track in the set: curves and slopes are the mod's to lay.")
item("rail-support", "rail", (3, 3), MIDDLE, "fp-rail-support", "Bolted steel trestle; its red crosshead shows either side of the deck",
     notes="The deck's underside is at y 80 and the track runs north. The four corner tiles are free.")
item("train-stop", "rail", (2, 2), NEW, "fp-train-stop-b", "Wagon-number reader gantry; board and lamps light when a train is due",
     shapes={0: "idle", 1: "a train is expected: board, lamps and light bars are lit"}, moves={"camera_*": "the two cameras pan, idle or not"},
     states={"sample_name": "a stand-in for the station's name: never draw it"},
     screens={"name_south": ((-51, 104, 41), (-9, 116, 41), "south", "the station's name, dark letters on pale"),
              "name_north": ((-51, 104, 23), (-9, 116, 23), "north", "the station's name again")},
     notes="The track is on the west and the train runs north. The arm reaches two tiles west of the footprint, over it: "
           "it needs bounds that hold it, and must not collide. Nothing hangs below 87 px.")

ASPECT = {0: "green: clear", 1: "amber: caution", 2: "red: stop"}
for key, caption in (("rail-signal", "Three-section traffic light; the same light shows small on its back"),
                     ("rail-chain-signal", "The same light twice, side by side on a short cross arm")):
    item(key, "signals", (1, 1), MIDDLE, "fp-signals-f", caption, shapes=ASPECT, codes=("signal", {0: 0, 1: 1, 2: 2}),
         notes="The track is on the west and the train runs north: its driver sees the south face, and the north face repeats the light smaller. "
               "`lamp` is both faces and the insides of the visors. There is no unlit shape (the mod's code 3).")

# ---- trains ------------------------------------------------------------------------
SLANT = ("Its ends hang over the footprint along the slant. Vehicles couple 7 tiles from centre to centre, which leaves the drawbars short: "
         "draw the bar between them in code.")
item("locomotive", "trains", (2, 6), MIDDLE, "fp-loco-b", "Modern freight engine; one six-sided bar, every end sawn on one slant",
     moves={"axle_*": "a pair of wheels", "fan[01]": "the cooler fans in the roof"}, notes=SLANT)
item("cargo-wagon", "trains", (2, 6), MIDDLE, "fp-loco-b", "Freight wagon; a length of the engine's six-sided bar, open on top",
     moves={"axle_*": "a pair of wheels", "load": "progress is how full it is: the load slides up along the slant"},
     states={"load": "hide it when empty; tint it by the item carried"}, notes=SLANT)
item("fluid-wagon", "trains", (2, 6), MIDDLE, "fp-wagon-fluid", "Pressure tank wagon; a steel barrel lying in the train's own sawn bar",
     moves={"axle_*": "a pair of wheels", "fluid_*": "progress is how full it is: the liquid rises in the side gauge"},
     states={"fluid_*": "flat pale grey: multiply it by the fluid's colour. At progress 0 it is behind the gauge's cover"},
     notes=SLANT + " The flange a pump meets is at the wagon's middle only.")

# ---- robots ------------------------------------------------------------------------
item("roboport", "robots", (4, 4), LATE, "fp-roboport-b", "Cell-mast aerials over a hive of docked robots; four copper coils",
     moves={"out-*": "a docked robot backs out of its cell", "hover": "robots bob over the charging coils"},
     states={"out-*": "stand-ins: hide them if real robots are drawn there", "hover": "stand-ins: hide them if real robots are drawn there"},
     notes="A robot charging over a coil has its feet at y 78.")
FLIGHT = {0: "in flight", 1: "in flight, far off: 8 quads, nothing moves", 2: "folded, in a cell of the roboport", 3: "in flight with a sample load: for pictures, never in the game"}
ROTORS = {"rotor-*": "spins in flight"}
item("logistic-robot", "robots", (1, 1), LATE, "fp-robots", "Heavy-lift cargo drone; two jaws grip the load between its legs", shapes=FLIGHT,
     moves={**ROTORS, "jaw-*": "progress 0 empty, 1 closed round a load", "sample": "does not move; the format needs a drive"}, states={"sample": "never draw it (shape 3)"},
     attach={"hand": "middle of the top of the carried item, which may be 8 px each way"}, notes="y 0 is its feet. Drawn in the air, not on a tile.")
item("construction-robot", "robots", (1, 1), LATE, "fp-robots", "Inspection drone; two folded tool arms and a lamp under the chin", shapes=FLIGHT,
     moves={**ROTORS, "arm-*": "progress 0 in transit, 1 at work: the tool arms swing down"}, notes="y 0 is its feet. Drawn in the air, not on a tile.")

# ---- circuits ------------------------------------------------------------------------
STUDS = {"in_red": "red wire in", "in_green": "green wire in", "out_red": "red wire out", "out_green": "green wire out"}
READOUT = {"screen": ((5, 17, 39), (17, 17, 47), "up", "the job's symbol, or the signal")}
LAMP = {"lamp": "gives light: show it while it has an output"}
item("small-lamp", "circuits", (1, 1), MIDDLE, "fp-circuit-fixtures", "Caged site lamp: a plain glass jar in a steel guard, on a cast foot",
     shapes={0: "lit", 1: "dark"}, codes=("lit", {0: 1, 1: 0}), states={"lens@0": "one flat pale colour: multiply it by the circuit's colour"})
item("power-switch", "circuits", (2, 2), MIDDLE, "fp-circuit-fixtures", "Air-break switch: copper blade up is open, down and lit is closed", shapes={0: "open", 1: "closed"},
     attach={"wire_west": "first copper wire", "wire_east": "second copper wire", "blade_pivot": "to swing the blade between the two shapes: axis z, 76 degrees"})
item("programmable-speaker", "circuits", (1, 1), MIDDLE, "fp-circuit-fixtures", "Site loudspeaker: four enamelled horns, one facing each way")
item("display-panel", "circuits", (1, 1), MIDDLE, "fp-circuit-fixtures", "Hooded site display; the game draws the icon and word on its screen",
     attach={"screen": "lower west corner of the screen"}, states={"sample": "a stand-in picture: never draw it"},
     screens={"screen": ((6, 20, 21), (26, 36, 21), "south", "icon and word")})
for key, sign, moves in (("arithmetic-combinator", "a fan under a plus-shaped guard does the sums", {"fan": "spins while it has an output"}),
                         ("decider-combinator", "gate lever on a diamond, in line when passing", {"gate": "work 0 in line, passing; a quarter turn across, holding"}),
                         ("selector-combinator", "a stepping switch, its wiper picks a contact", {"wiper": "steps round the contacts"})):
    item(key, "circuits", (1, 2), LATE, "fp-combinators", "Field signal processor; " + sign, moves=moves, states=LAMP, attach=STUDS, screens=READOUT, notes="Input south, output north.")
item("constant-combinator", "circuits", (1, 1), LATE, "fp-combinators", "One-tile set, no front: a red and a green stud on every side",
     moves={"switch": "flips when it is turned on or off"}, states=LAMP,
     attach={"red_1": "red wire, north", "green_1": "green wire, north", "red_2": "red wire, south", "green_2": "green wire, south"},
     screens={"screen": ((10, 17, 12), (22, 17, 20), "up", "the signal it gives")})

# ---- defence -------------------------------------------------------------------------
item("stone-wall", "defence", (1, 1), MIDDLE, "fp-stone-wall-d", "Precast T-shaped blast walls, one unit to a tile, joint after joint", tiles=True, shapes=JOINED)
item("gate", "defence", (1, 1), MIDDLE, "fp-gate", "Rising steel barrier: drops into the ground in two stages",
     moves={"casing": "progress 0 shut, 1 sunk and open", "leaf": "progress 0 shut, 1 sunk: its red lens sinks past the fixed green one"},
     notes="Authored running east and west. A wall beside a gate keeps its flat end: do not count the gate as a joined side in the wall's shape. "
           "Sunk parts go below y 0 and rely on the ground to hide them.")
item("land-mine", "defence", (1, 1), NEW, "fp-land-mine", "1940s pressed-steel disc mine; the red lamp lights once it is dug in",
     shapes={0: "just laid, safe", 1: "armed: dug in, lamp lit"}, moves={"plate": "the plate sinks a pixel when trodden on: hold `work` at 0 until then"})
item("radar", "defence", (3, 3), MIDDLE, "fp-radar", "Trailer-mounted search radar, jacked off its wheels; the net sweeps",
     moves={"scanner": "the whole antenna head turns, once a second", "fan": "the roof cooler's fan"}, states={"lamp": "red lamp on the head, gives light: hide it without power"})

# ---- turrets ------------------------------------------------------------------------
SHOT = "recoils with each shot: hold `work` at 0 between bursts"
item("gun-turret", "turrets", (2, 2), MIDDLE, "fp-gun-turret", "Twin 25 mm anti-aircraft gun; box magazines stand on the breeches",
     moves={"turret": "turns right round", "guns": "their fixed elevation", "barrels": SHOT})
item("flamethrower-turret", "turrets", (2, 3), MIDDLE, "fp-flamethrower-turret", "Refinery fire monitor; oil main, vessel, valve, swan neck, nozzle",
     moves={"turret": "turns a sixth of a turn each way, no more", "barrel": "nods as it plays", "pilot": "the pilot flame flickers"},
     states={"pilot": "gives light: hide it when there is no fuel"}, notes="The jet is the game's: it starts at the end of `barrel`.")
item("artillery-turret", "turrets", (3, 3), NEW, "fp-artillery-turret", "Railway gun on a ring rail; the tail davit lifts the next shell",
     moves={"carriage": "turns right round", "cradle": "its fixed elevation", "barrel": SHOT}, notes="The muzzle reaches 3.6 tiles past the footprint: it needs bounds that hold it.")
item("rocket-turret", "turrets", (3, 3), LATE, "fp-rocket-turret", "Ship's box launcher; the next rocket lies in a trough on each side",
     moves={"turret": "turns right round", "launcher": "its fixed elevation"})
item("tesla-turret", "turrets", (4, 4), NEW, "fp-tesla-turret", "Laboratory resonant transformer; a capacitor bank on every side",
     moves={"disc": "the studded spark-gap disc"}, notes="It does not turn. The game draws the arc, from the ring: about 112 px up, 44 px out from the middle.")
item("railgun-turret", "turrets", (3, 5), LATE, "fp-railgun-turret", "Naval test launcher; swings on a curved rail, bank and cables behind",
     moves={"carriage": "swings on its rail, 0.047 of a turn each way, no more", "breech": "its fixed elevation", "barrel": SHOT})
item("laser-turret", "turrets", (2, 2), LATE, "fp-laser-turret-b", "Twin square mouths, a bar of light in each; heat-sink fins on top",
     moves={"turret": "turns right round", "charge": "the gauges on the yoke drop and climb again, four times a second", "emitter": "its fixed elevation",
            "shot": "a bright plate slides out of the muzzle at each shot"},
     states={"shot": "hide it when not firing"}, notes="Reaches 0.7 tiles past the footprint.")

# ---- vehicles -----------------------------------------------------------------------
item("car", "vehicles", (2, 2), MIDDLE, "fp-car", "Desert patrol field car; jerrycans ride where a second door would be",
     moves={"wheel_*": "the wheels roll", "steer_*": "aim is the steering, -1 to 1: 24 degrees each way"}, notes="The driver sits with his hips at (25.5, 16, 37).")
item("tank", "vehicles", (2, 3), NEW, "fp-tank", "Armoured engineer tank: push-blade, short demolition gun, winch",
     moves={"idler_[lr]": "rolls", "sprocket_[lr]": "rolls", "road_*": "a road wheel rolls", "turret": "turns right round", "gun": "its fixed elevation", "barrel": SHOT,
            "blade": "progress 0 up, 1 dropped to push", "fan[01]": "the engine deck's fans"},
     notes="The track strips `left` and `right` must scroll with travel, not with time. One `travel` drives both sides: to turn on the spot the game must drive them apart.")
LEG = {"*_hip": "swings the leg fore and aft: a stand-in walk in two tripods", "*_thigh": "the boom", "*_shin": "the shin", "*_slide": "the sliding inner leg", "*_foot": "the foot"}
item("spidertron", "vehicles", (2, 2), NEW, "fp-walker", "Six-legged walking harvester; open rams work boom, knee and foot",
     moves={"fan": "the roof fan", **LEG}, attach={side + n: "hip, root, knee, ankle, hinge axis, and both ends of the leg's two rams" for side in "lr" for n in "123"},
     notes="The model only slews its hips. The game must place the feet and solve boom, shin, slide and foot (their drives have scale 0; pivots and axes are right), "
           "then turn each `_barrel` and `_rod` to face the other's pin. Things under 80 px pass beneath the belly.")

# ---- biology ------------------------------------------------------------------------
item("biochamber", "biology", (3, 3), LATE, "fp-biochamber", "Glass-domed bioreactor; a bracket fungus grows round the stirrer",
     moves={"culture": "turns with the stirrer", "crown": "rises and falls on it", "fan": "the motor's fan"}, opacity={"pane": .22})
item("agricultural-tower", "biology", (3, 3), NEW, "fp-agricultural-tower", "Tower crane with a timber harvester's claw; seedlings under glass",
     moves={"arm": "slews right round to the plot", "jib[12]": "arm_ext 0 in, 1 out: both lengths slide", "carriage": "travel 0 to 1 runs it back along the jib, 70 px",
            "drop": "progress lowers the head, 0 up to 1 down", "rod": "progress lowers the head, 0 up to 1 down", "head": "turns to line up with the plant",
            "claw_*": "the claw grips", "saw": "the saw swings through", "drum": "the seedling drum", "fan": "the cooler's fan"},
     states={"lamp": "lamp at the jib's end, gives light: hide it without power"}, notes="The arm reaches far past the footprint: it needs bounds that hold it at full reach.")
item("captive-biter-spawner", "biology", (5, 5), LATE, "fp-captive-nest", "Column-guided gasholder; the nest swells where the gas bell rose",
     moves={"lung[0-7]": "eight lungs swell and fall back in turn", "crown": "lifts in its clamp"},
     notes="The lamps of the signal stack are all painted lit. A game that shows its state there needs a texture for each.")

# ---- processing ----------------------------------------------------------------------
item("electromagnetic-plant", "processing", (4, 4), LATE, "fp-electromagnetic-plant", "Epstein frame: a coil on each side of a lapped, laminated core",
     moves={"carousel": "six half-made coils turn through the field"})
item("recycler", "processing", (2, 4), LATE, "fp-recycler", "Twin-shaft shredder; look down the hopper at the hooked rotors",
     moves={"rotor[01]": "the two rotors turn into each other", "drum": "the conveyor's head drum"})
item("crusher", "processing", (2, 3), LATE, "fp-crusher", "Jaw crusher for vacuum: twin flywheels, a lit window on the jaws",
     moves={"flywheel[01]": "a flywheel", "pinion[01]": "the motor's pinion on it", "jaw": "the jaw bites", "load": "the rock works down"}, states={"load": "hide it when there is no rock"})

# ---- space -------------------------------------------------------------------------
item("cargo-landing-pad", "space", (8, 8), LATE, "fp-landing-pad", "Offshore helideck on jack-up legs; four arms close on the landed pod",
     moves={"arm[0-3]": "a cradle arm: open at work 0, closed on the pod at 0.5, open again at 1", "sock": "the wind sock swings"},
     notes="A pod stands on the deck at y 56. Do not run `work` freely: it is the arms' position.")
item("landing-pad-unloading-bay", "space", (4, 4), LATE, "fp-unloading-bay", "Roller-deck cargo dock under the pad's own deck; four lanes in front",
     moves={"table": "the turntable in the middle, 30 degrees a second: run it only while goods pass"},
     notes="Its rollers reach one tile north of the footprint: the game's data gives it that fifth tile, where nothing may stand. The other three sides meet the pad, a cargo bay or another of these.")
item("cargo-pod", "space", (1, 1), LATE, "fp-cargo-pod", "Re-entry capsule: charred below, crush legs, hatch that drops as steps",
     moves={"hatch": "progress 0 shut, 1 down: it becomes the steps"}, states={"strobe": "gives light: blink it"}, notes="48 px across, centred on its one tile.")
item("cargo-bay", "space", (4, 4), LATE, "fp-space-hub", "Logistics module on end: cargo doors, a berth each side, dock on top",
     moves={"dock_guide[0-3]": "the dock's guides open at work 0.5 and close again at 1"})
item("space-platform-hub", "space", (8, 8), LATE, "fp-space-hub", "Station node: pinwheel of four modules, eight berths, four docks",
     moves={"dock[0-3]_guide[0-3]": "a dock's guides open at work 0.5 and close again at 1", "radiator_*": "the black radiators feather a few degrees", "dish": "sweeps to and fro"},
     notes="Its berths stand 64 and 192 px along each side, a bay's at 64: bays placed on the four-tile grid meet it ring to ring.")
item("asteroid-collector", "space", (3, 3), LATE, "fp-asteroid-collector", "Two station robot arms take turns raking rock into an open hold", worn=("foil",),
     moves={"upper[12]": "a shoulder", "fore[12]": "an elbow", "grab[12]": "a wrist", "finger*": "a finger of the grab", "lookout": "the sensor head scans"},
     states={"load": "the rock in the hold: hide it when empty"}, attach={"hand": "rock carried by the first arm", "hand2": "rock carried by the second"},
     notes="A trip of an arm takes 5 seconds of `work`; the two are half a trip apart.")
item("thruster", "space", (4, 5), LATE, "fp-thruster", "Vacuum upper-stage engine; black carbon bell on a gimbal",
     moves={"engine": "swings two degrees each way on its gimbal"}, states={"flame": "hide it without thrust: it also carries the glow inside the bell"},
     notes="The bell opens south and hangs over the footprint to 7.1 tiles, the flame to about 10.7. Fuel in at west 1 and east 3, oxidiser at east 1 and west 3.")

# ---- the silo ----------------------------------------------------------------------
item("rocket-silo", "silo", (9, 9), NEW, "fp-rocket-silo", "Lift-launch missile silo; two hinged leaves, four hold-down claws",
     moves={"leaf_*": "progress is the launch, not the craft: 0 shut, 1 up", "claw[0-3]": "progress is the launch: 1 closed on the rocket", "fan[0-3]": "the blast ducts' fans, while parts are built"},
     notes="Raise the rocket only once progress is 1: a leaf half open is in its way. It comes up through the drawn floor of the shaft; held, its engine bells are 62 px up, centred on the silo.")
item("rocket-silo-rocket", "silo", (4, 4), LATE, "fp-rocket-silo", "Clustered-tank freight booster; one engine under each of eight tanks", variant_of="rocket-silo",
     notes="Drawn where it is, not on a tile. Its true base is 110 px across.")
