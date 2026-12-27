"""One file per machine family. Each module has `models()`; see art/TPMODEL.md.

ALIASES maps a prototype to another's model, with an optional scale. SKIPPED
lists prototypes that need no model, and why.
"""


def _a(model, scale=None):
    return {"model": model, "scale": scale} if scale else {"model": model}


ALIASES = {
    "infinity-chest": _a("steel-chest"), "bottomless-chest": _a("steel-chest"), "linked-chest": _a("steel-chest"), "proxy-container": _a("iron-chest"),
    "simple-entity-with-force": _a("iron-chest"), "simple-entity-with-owner": _a("iron-chest"),
    "infinity-pipe": _a("pipe"), "heat-interface": _a("heat-pipe"), "infinity-cargo-wagon": _a("cargo-wagon"), "linked-belt": _a("transport-belt"),
    "electric-energy-interface": _a("accumulator"), "landing-pad-unloading-bay": _a("cargo-bay"), "tree-plant": _a("tree-08"),
}

for _i in ("small-3", "small-4"):
    ALIASES["crash-site-spaceship-wreck-" + _i] = _a("crash-site-spaceship-wreck-small-1")
for _i in ("small-5", "small-6"):
    ALIASES["crash-site-spaceship-wreck-" + _i] = _a("crash-site-spaceship-wreck-small-2")
for _t in ("02", "03", "04", "06", "07", "08"):
    ALIASES["tree-%s-stump" % _t] = _a("kit-stump")
for _n, _k in (("wall", 1), ("iron-chest", 1), ("steel-chest", 1), ("wooden-chest", 1), ("passive-provider-chest", 1), ("transport-belt", 1),
               ("small-electric-pole", 1), ("medium-electric-pole", 1), ("gun-turret", 2), ("laser-turret", 2), ("substation", 2), ("big-electric-pole", 2),
               ("construction-robot", 3), ("roboport", 3)):
    ALIASES[_n + "-remnants"] = _a("kit-debris-%d" % _k)
for _s, _k in (("small", .6), ("medium", .8), ("big", 1.0), ("behemoth", 1.3)):
    for _n in ("biter-corpse", "spitter-corpse", "worm-corpse-burrowed"):
        ALIASES["%s-%s" % (_s, _n)] = _a("kit-carcass", _k)
for _n in ("biter-spawner-corpse", "spitter-spawner-corpse"):
    ALIASES[_n] = _a("kit-debris-3", 1.3)
for _s in ("small", "medium"):
    for _n in ("upper", "lower"):
        ALIASES["%s-demolisher-trail-%s" % (_s, _n)] = _a("kit-slag")
# Borer rings come in dozens of sizes: nearest authored ring, scaled.
_RINGS = {.435: "small-demolisher-segment-x0_435", .55: "small-demolisher-segment-x0_55", .7425: "medium-demolisher-segment-x0_7425",
          .9: "medium-demolisher-segment-x0_9", 1.02: "medium-demolisher-segment-x1_02", 1.27: "big-demolisher-segment-x1_27"}
for _s, _list in (("small", "325 385 485 495 54 545 585 6 635 64 65 665 68 685 7 705 76"), ("medium", "4875 5775 6525 7275 81 8175 825 8775 9525 96 975 9975 +0275 +05 +0575 +14"),
                  ("big", "+09 +36")):
    for _x in _list.split():
        _v = 1 + float("." + _x[1:]) if _x[0] == "+" else float("." + _x)
        _k = min(_RINGS, key=lambda r: abs(r - _v))
        ALIASES["%s-demolisher-segment-x%s" % (_s, "1_" + _x[1:] if _x[0] == "+" else "0_" + _x)] = _a(_RINGS[_k], round(_v / _k, 3))

for _k in ("metallic", "carbonic", "oxide", "promethium"):
    ALIASES[_k + "-asteroid-chunk"] = _a("kit-chunk-" + _k)
    ALIASES["huge-%s-asteroid" % _k] = _a("big-%s-asteroid" % _k, 2.25)

_TRACK = "track: extrude the track kit along the path (TPMODEL.md)"
_EFFECT = "short-lived visual effect: use particles"
_SHADOW = "a drawn shadow in a 2D game; real geometry needs none"
SKIPPED = {
    "straight-rail": _TRACK, "half-diagonal-rail": _TRACK, "curved-rail-a": _TRACK, "curved-rail-b": _TRACK, "rail-ramp": _TRACK,
    "elevated-straight-rail": _TRACK, "elevated-curved-rail-a": _TRACK, "elevated-curved-rail-b": _TRACK, "elevated-half-diagonal-rail": _TRACK,
    "cargo-pod-shadow": _SHADOW, "rocket-silo-rocket-shadow": _SHADOW,
    "small-demolisher-ash-cloud-trail": _EFFECT, "medium-demolisher-ash-cloud-trail": _EFFECT, "lightning": _EFFECT, "laser-beam": _EFFECT,
    "acid-splash-fire-spitter-medium": _EFFECT, "acid-splash-fire-spitter-big": _EFFECT, "acid-splash-fire-spitter-behemoth": _EFFECT,
    "acid-stream-spitter-behemoth": _EFFECT, "blood-fountain-hit-spray": _EFFECT, "medium-scorchmark-tintable": _EFFECT,
    "entity-ghost": "draw the target's own model, translucent", "tile-ghost": "draw the target's own tile, translucent",
    "item-on-ground": "draw the item's icon", "character": "the Minecraft player stands here",
}
