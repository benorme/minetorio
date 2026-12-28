"""What becomes of parts of the approved models (field/) as the things they show go through
their day. field/items.py says it in words; this says it in the fields of art/TPMODEL.md.

PARTS     {item: {part, or a pattern: {field: value}}}. A part's fields:
            idle       brightness left while the thing does not work, 0 to 1; 0 is not drawn
            unpowered  the same while it has no power
            blink      seconds from one flash to the next, while it works
          or GONE: never drawn, so it is left out of the mod.
LIGHTS    items whose light is painted on what stands still: it goes out while they are idle.
HOLD      {item: {driver: value}} drivers that what the core sends does not mean, and where they stay.
TURN      {item: sixteenths}: how far clockwise its model stands when the core says it faces north.
UNUSED    items the mod has no use for yet.
NOT_YET   families of field/ that need a rule of the mod's own before it can draw them; until then the older models stand.
RATES     how fast belts run, by the first word of their names.

A thing that the core sends no state for stands in the pose its model was approved in, idle and
with power. What is GONE because the core does not say when to show it is marked so below:
once it does, give the part a field instead."""

# How fast the surfaces of belts run, in frames of 1/16 tile to a tick of the core.
RATES = {"": .5, "fast": 1, "express": 1.5, "turbo": 2}


def strip_rate(name):
    return RATES[name.split("-")[0] if name.split("-")[0] in RATES else ""]


GONE = None
IDLE_OUT = {"idle": 0}
UNPOWERED_OUT = {"unpowered": 0}

PARTS = {
    "stone-furnace": {"fire": IDLE_OUT},
    "steel-furnace": {"fire": IDLE_OUT},
    "electric-furnace": {"melt": {"idle": .3}},
    "foundry": {"pour": IDLE_OUT, "drop*": IDLE_OUT},
    "oil-refinery": {"burner": IDLE_OUT},
    "boiler": {"fire": IDLE_OUT},
    "heat-exchanger": {"core": IDLE_OUT},
    "heat-pipe": {"core*": GONE},                       # the core does not say how hot it is
    "centrifuge": {"rotor*": {"idle": .4}},
    "nuclear-reactor": {"glow_*": {"idle": .4}},
    "cryogenic-plant": {"beacon": {"blink": 2}},
    "cargo-pod": {"strobe": {"blink": 1}},
    "lab": {"lamp": UNPOWERED_OUT},
    "biolab": {"lamp": UNPOWERED_OUT},
    "radar": {"lamp": UNPOWERED_OUT},
    "agricultural-tower": {"lamp": UNPOWERED_OUT},
    "laser-turret": {"shot": IDLE_OUT},
    "crusher": {"load": IDLE_OUT},
    "asteroid-collector": {"load": IDLE_OUT},
    "thruster": {"flame": IDLE_OUT},
    "cargo-wagon": {"load": GONE},                      # the core does not say what is in it
    "train-stop": {"sample_name": GONE},                # stands in for text
    "display-panel": {"sample": GONE},                  # stands in for text
    "logistic-robot": {"sample": GONE},
    "roboport": {"out-*": GONE, "hover": GONE},         # real robots are drawn
}

LIGHTS = ("heating-tower", "fusion-reactor", "fusion-generator")

HOLD = {
    "rocket-silo": {"progress": 0},                     # the core sends the craft, the doors follow the launch
    "fluid-wagon": {"progress": 0},                     # the core does not say how full it is
    "solar-panel": {"progress": .5},                    # the core does not say the hour: noon
    "cargo-landing-pad": {"work": 0},                   # where its arms are, not time
    "cargo-bay": {"work": 0},
    "space-platform-hub": {"work": 0},
    "landing-pad-unloading-bay": {"work": 0},
}

TURN = {"gate": 12}                                     # drawn running east and west, which is facing east

ATTACKERS = (*(s + k for s in ("small-", "medium-", "big-", "behemoth-") for k in ("biter", "spitter", "worm-turret")), "biter-spawner", "spitter-spawner",
             *(s + "-demolisher" + p for s in ("small", "medium", "big") for p in ("", "-segment", "-tail")),
             *(k + "-asteroid-chunk" for k in ("metallic", "carbonic", "oxide", "promethium")),
             *("%s-%s-asteroid" % (s, k) for s in ("small", "medium", "big", "huge") for k in ("metallic", "carbonic", "oxide", "promethium")))

UNUSED = ("accumulator-full", "accumulator-draining",   # the core does not say what it is doing
          *ATTACKERS)                                   # the mod cannot walk a leg yet, nor swap near for far on what moves: `step` and `lod` in TPMODEL.md
# What stands in the wild and is solid. field/README.md says what the game must do for each: take a family out of here in the
# change that does it. A cliff without its rule would be laid wrong, and a rock without `solid` could be walked through.
NOT_YET = ("rocks", "cliffs", "ruins", "wrecks")
