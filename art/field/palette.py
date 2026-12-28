"""The one palette. A material of a machine is seven tones, dark to light, made from one base
colour (tone 3): shadows go cold and near black, lights go dusty. Painters work in
fractions of a tone; painters.finish rounds them at the end.

Ground and what grows on it need closer steps than plate, whose tone is a fifth brighter
than the last: `GROUND` has nine, `FLOOR` seventeen, `GROWING` and `SOIL` nine drawn through
three colours. T(material, d) counts from the middle of any of them.

A name means one colour. Before adding one, look for a near neighbour here."""
from kit import Palette

MID = 3


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def ramp(base, dust=.10, cold=.35, gain=(.36, .55, .77, 1, 1.2, 1.43, 1.72)):
    b, out = _rgb(base), []
    for k, g in enumerate(gain):
        c = [v * g for v in b]
        grey = sum(c) / 3
        if k < MID:                                 # shadows lose colour toward a cold black
            t = cold * (MID - k) / MID
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (.94, 1, 1.1))]
        else:                                       # lights are bleached and dusty
            t = dust * (k - MID)
            c = [v * (1 - t) + grey * w * t for v, w in zip(c, (1.1, 1.03, .9))]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c))
    return out


def fine(base, step=1.055, n=17):
    """Seventeen tones, about a twentieth apart: a floor is a hundred tiles of one colour."""
    b, out = _rgb(base), []
    for k in range(n):
        d = k - n // 2
        c = [v * step ** d for v in b]
        grey = sum(c) / 3
        t = .03 * abs(d)                            # both ends lose colour: shadows go cold, lights dusty
        w = (.95, 1, 1.08) if d < 0 else (1.06, 1.02, .93)
        c = [v * (1 - t) + grey * q * t for v, q in zip(c, w)]
        out.append("#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c))
    return out


def grad(lo, mid, hi):
    """Nine tones through three chosen colours: shadow, middle, light."""
    a, b, c = _rgb(lo), _rgb(mid), _rgb(hi)
    out = []
    for k in range(9):
        p, q, t = (a, b, k / 4) if k <= 4 else (b, c, (k - 4) / 4)
        out.append("#%02x%02x%02x" % tuple(round((u ** 1.6 * (1 - t) + v ** 1.6 * t) ** (1 / 1.6)) for u, v in zip(p, q)))
    return out


# Coats of paint, and anything else whose lights should look dusty.
PAINTS = {
    # one to a family
    "blue": "#2d465c",                              # assemblers, processing
    "oxide": "#6a3122",                             # furnaces
    "yellow": "#81622a",                            # drills (quarry ochre)
    "orange": "#8a4620",                            # inserters
    "green": "#2c5142",                             # chemistry, and whatever carries fluid
    "white": "#a6acab",                             # science
    "kiosk": "#414c38",                             # power (olive)
    "radome": "#7f8786",                            # beacon
    "cream": "#8a836d",                             # circuit fixtures, trims
    "wine": "#48212a",                              # flamethrower turret: the pilot's gas bottle
    "drab": "#6b6149",                              # turrets, mines, vehicles: greyer than the ochre, browner than the olive
    "darkdrab": "#625a44",                          # radar only: a shade under `drab`
    "railred": "#7e2620",                           # rail
    "damson": "#5c3d4c",                            # biology
    "uranium": "#1f5a2f",                           # trim of everything nuclear; its light is `glow`
    "water": "#25708a",                             # water service
    "signal": "#749486",                            # combinators: instrument green
    "wirered": "#94281f", "wiregreen": "#2b7d3d",   # collars of circuit studs
    "lampgo": "#1f9a4c", "lampamber": "#d2851a", "lampred": "#c92a1d",          # signals: a burning lamp,
    "offgo": "#16301f", "offamber": "#40300f", "offred": "#431813",             # a dark one,
    "washgo": "#22402f", "washamber": "#4a3c22", "washred": "#4d2723",          # and its light on the housing
    "enamel": "#99a5ab",                            # cryogenic plant: a colder white
    "teal": "#28605d", "ice": "#6a8aa2", "rose": "#743648", "lime": "#757b36", "violet": "#524672",     # the five robot chests
    # drawn as they are; the wear pass leaves them alone
    "lens": "#fff3dc",                              # the small lamp's jar, to be tinted by the game
    "cell": "#1b283c",                              # solar cells
    "dullfoil": "#8a6f3a",                          # `foil` with dustier lights: crusher, rocket silo
    "freight": "#304a90", "works": "#a89638",       # the two robots
    "fluid": "#b4b8ba",                             # the fluid wagon's gauge, to be tinted by the game
    "plasma": "#7d76b8",                            # fusion
    "plume": "#7890b8", "fuelmark": "#80545a", "oxmark": "#5c7c8a",     # thruster
    "shoot": "#56663a",                             # seedlings
    "flesh": "#98797a", "gill": "#653b41", "murk": "#5c3f1c", "broth": "#a07838"}      # biochamber's culture
METALS = {
    "iron": "#38332f", "char": "#2d3134", "graphite": "#1f2125", "steel": "#6a6e71",
    "galv": "#6b7375", "stainless": "#87919a", "alu": "#787f81", "copper": "#8a5535",
    "blacked": "#41474d", "blued": "#3b4757", "purpled": "#473c46", "strawed": "#5f5039",       # steel furnace: tempered plate
    "busbar": "#764737",                            # heat pipe and heat exchanger: dark copper
    "contact": "#724638",                           # heating tower's terminals: `busbar` as it stood that day
    "foil": "#8a6f3a"}                              # gold blanket on whatever is built in orbit
EARTH = {
    "rubber": "#1d1e20", "concrete": "#6d6a62", "stone": "#54504a", "brick": "#6b3d29",
    "timber": "#3d3025", "porcelain": "#5c3525", "rust": "#5d3721", "dirt": "#574a38", "oil": "#191613",
    "canvas": "#514b38", "crate": "#5f4b33",
    "firebrick": "#8f6243",                         # stone furnace
    "frost": "#8ba2ae",                             # cryogenic plant
    "specimen": "#80463f", "fungus": "#86705a", "agar": "#a06a2a",      # biolab
    "hide": "#5e3d35", "nestbone": "#8d755b", "ichor": "#a5611d"}       # captive nest
FLOOR = {
    "sett": "#57534c", "sett blue": "#525453", "sett brown": "#59514a", "sett bed": "#403b33",      # granite, and the grit between
    "slab": "#67645b",                              # precast yard slabs: the wall's concrete, gone darker underfoot
    "ground slab": "#474b4e",                       # hard aggregate, ground and sealed
    "lining": "#86671e", "lining worn": "#77663c", "lining sealed": "#5c5439"}      # `safety` yellow, dulled, and what is left of it
GROUND = {"spoil": "#6d604e", "rubble": "#7a7365",  # landfill
          "caisson": "#545350",                     # foundation
          "floe": "#82949d", "snow": "#a5b2b8", "deepice": "#486876",       # ice platform
          "deck": "#646b6d"}                        # space platform
GROWING = {
    "blade": ("#131c0f", "#374d26", "#75854a"),     # banana leaf, upper side
    "under": ("#232f1c", "#4d5f39", "#89945f"),     # and its waxy underside
    "rib": ("#3b4526", "#7c8450", "#aeae7c"),
    "straw": ("#241a12", "#665035", "#a08c63"),     # dead leaf and husk
    "sheath": ("#1b1a11", "#4a4c2d", "#7f8053"),
    "russet": ("#30180d", "#864d27", "#c08d52"),    # ripe skin
    "bract": ("#160d10", "#3b2329", "#6d4a4c"),
    "wax": ("#18231e", "#4a6153", "#93a490"),       # cactus, with its bloom
    "cork": ("#1b1612", "#51443a", "#8a7a68"),
    "spine": ("#4a4335", "#a89c7f", "#d6ccb0"),
    "skin": ("#250e10", "#70302e", "#b06c58"),
    "needle": ("#111d15", "#354e36", "#74875b"),
    "plate": ("#19130f", "#4d3e34", "#847161"),     # old bark, low on the trunk
    "flake": ("#2f170d", "#85502f", "#bd8a60")}     # Scots pine's bark, high on the trunk
WILD = {                                        # wild growth: darker and greyer than the grass it stands on
    "oakleaf": ("#141d0e", "#3a5125", "#7c8c45"), "oakbark": ("#19130e", "#4c4034", "#877a66"),
    "fir": ("#0f1914", "#2a4632", "#64805c"), "firbrown": ("#20130c", "#65402a", "#a57a52"), "firbark": ("#170f0c", "#4a3529", "#7d6450"),
    "larchleaf": ("#1a2411", "#4c6430", "#98a55c"), "larchgold": ("#2f170c", "#8a4a20", "#cb8a45"),
    "aspen": ("#172210", "#45602b", "#8c9d55"), "ashbark": ("#1a1a16", "#54544a", "#95947f"),       # Lombardy poplar
    "birchleaf": ("#1b270f", "#4e6b2c", "#a3b05c"), "birchskin": ("#55534d", "#a5a297", "#d9d6c8"), "birchtwig": ("#1f1614", "#4d3a33", "#83695d"), "scar": ("#121110", "#33302c", "#6b665d"),
    "hazelleaf": ("#17230f", "#42602a", "#87a052"), "hazelwood": ("#1c140e", "#57452f", "#93805f"),
    "oliveleaf": ("#20271c", "#5b6a4c", "#a3ac8c"), "olivebrown": ("#2a2213", "#6f6240", "#ada07a"), "olivebark": ("#1a1814", "#565046", "#938b7c"),
    "mapleleaf": ("#16210f", "#3d5a28", "#809550"), "maplebrown": ("#24180b", "#6a4b22", "#aa8648"), "maplered": ("#25100c", "#74301f", "#b8683f"),
    "thornleaf": ("#1a2110", "#4d5c2e", "#93995a"), "thornbrown": ("#2a2010", "#735c30", "#b19a62"), "thornred": ("#27130c", "#7a4326", "#b98150"),
    "thornbark": ("#140f0c", "#3e3028", "#756253"),
    "sallow": ("#2a200f", "#6a5a2c", "#a69655"),    # leaves that dirty air has turned
    "greywood": ("#191a1a", "#565653", "#9a988e"),  # and what is left when it has taken them all
    "bleached": ("#38322a", "#8a7d68", "#cabfa6"), "beard": ("#262c20", "#69745a", "#a8b08e"),
    "charwood": ("#0b0a0b", "#232224", "#4d4a4c"), "lavalichen": ("#2b312b", "#76806f", "#bcc4ae"), "lichenbark": ("#1d2116", "#4f5a3c", "#8a9468"),
    # the swamps of Gleba: coal-age trees, bog plants, and fungi as tall as a man and taller
    "mangleaf": ("#0f1911", "#2d472b", "#74894f"), "mangbark": ("#17110e", "#4b3b32", "#8f7c6a"),
    "bracket": ("#190e0a", "#523324", "#977150"), "pore": ("#4a4133", "#a3967d", "#dcd2b9"),
    "trumpet": ("#090808", "#292422", "#63584f"), "trumpash": ("#1d1b1b", "#575351", "#99918a"),
    "sigilbark": ("#14130f", "#45423a", "#8a8471"), "sigilleaf": ("#131c13", "#3a5336", "#889863"),
    "lotusleaf": ("#13221a", "#3c5e42", "#8fab84"), "lotusback": ("#282f1e", "#66744a", "#a6ae81"), "lotuspink": ("#5c3740", "#b58b8c", "#e8d6cd"),
    "pitcher": ("#192311", "#576a2e", "#b2b76b"), "pitchred": ("#250d0c", "#692a22", "#ab654b"),
    "fernleaf": ("#0e1b0d", "#31522a", "#7d994f"), "fernpost": ("#110b08", "#38261c", "#765742"),
    "puffskin": ("#2b2419", "#867759", "#d0c39f"), "spore": ("#17110b", "#4a3b28", "#8b7554"),
    "morelrib": ("#382712", "#957641", "#d5bb80"), "morelpit": ("#110b07", "#39271b", "#745840"), "morelstem": ("#484033", "#aa9e83", "#e4dbc3"),
    "horsetail": ("#0f1a13", "#33533a", "#839f74")}
MINERAL = {                                     # rock and ore as they lie, broken: nothing here is polished or painted
    "ironstone": ("#141518", "#4b4d54", "#a3a7ad"), "ochre": ("#24120c", "#633525", "#a3694a"),     # haematite in bands, and its red earth
    "nugget": ("#24110a", "#804527", "#cf8f61"), "verdigris": ("#14251f", "#42695a", "#86a894"),    # copper, and what the weather makes of it
    "coalface": ("#050506", "#1b1c1f", "#6d7178"), "limestone": ("#46423a", "#918b7d", "#d9d4c6"),
    "pitchblende": ("#0b0d0e", "#2b3032", "#687071"),
    "wolfram": ("#08090d", "#272a35", "#878ca0"), "quartz": ("#5f5e5d", "#b0ada7", "#efece6"),
    "calcite": ("#847d70", "#d2ccc0", "#fdfbf5"),
    "tar": ("#050505", "#131110", "#48433b"), "sulphur": ("#4a3c0e", "#a48c30", "#e0d384"), "vitriol": ("#2a3607", "#768a22", "#c6d667"),
    "brine": ("#0b343e", "#2a8390", "#9adbd8"), "salt": ("#87918f", "#cad1ce", "#fdfefd"), "fluorite": ("#1d123a", "#573b96", "#b196e2"),
    "greystone": ("#2b2c2d", "#6f706f", "#b2b1ac"), "sandrock": ("#5a4730", "#ab966b", "#e3d8b0"), "ironbed": ("#38241a", "#7b553a", "#b48e68"),          # the ground's own stone, broken open
    "lavastone": ("#101116", "#3d3d44", "#83848c"), "cinder": ("#100b0c", "#372b2c", "#786463"), "ashstone": ("#24241f", "#605f57", "#a09e92"),
    "hullskin": ("#24282a", "#7d8586", "#cfd3cf"), "burnt": ("#0c0b0b", "#2d2a28", "#6d655c"), "primer": ("#171a17", "#585d50", "#9a9f8d"),           # a ship: bare metal outside, soot, and the green that keeps the inside from rusting
    "kiln": ("#2c261f", "#918874", "#e2d9c3"), "kilnglass": ("#060607", "#191b1d", "#566063"),           # the ruins: fired clay the colour of bone, and what lightning makes of it
    "fishback": ("#1d2b2c", "#4a605f", "#8ba19b"), "fishside": ("#5f7372", "#b3c0b9", "#f2f4ea"), "fishfin": ("#5a2a20", "#a4553f", "#d99a78"),
    "windstone": ("#2f201d", "#7d6354", "#b9a18d"), "shale": ("#1b1b1d", "#46443f", "#8b887b"), "fulgur": ("#17141c", "#524a5c", "#b9afc8"),
    "turf": ("#1c2710", "#48602a", "#83984e"), "crust": ("#3b3c33", "#7f8272", "#b9bba6"),                     # moss and lichen on it
    "bluerust": ("#122523", "#3d655e", "#8db3a6"), "redrust": ("#2b120c", "#703524", "#b57152"), "berg": ("#345c80", "#84b2d6", "#eef8ff")}
FAUNA = {                                       # what lives here: horn, shell and hide, never bright
    "chitin": ("#0a0808", "#2b2320", "#7b6c60"), "keel": ("#261a12", "#6d5339", "#b89e78"),       # biters: the shell, and its worn rim
    "horn": ("#120c09", "#54402c", "#b59c78"), "joint": ("#160f0c", "#4a3226", "#8c6b52"),        # jaws and spurs; legs
    "rufous": ("#1d0f0a", "#553122", "#94694c"), "slate": ("#0a0b0d", "#25282b", "#696d6f"),      # spitters: fore body, tail
    "amber skin": ("#26150a", "#774c22", "#c49a5a"), "ember": ("#1c0a04", "#6e3410", "#d08a3a"),   # what shows between a spitter's plates; eyes
    "slate skin": ("#1a1a19", "#5a564e", "#a69f8f"),                                             # ribs of the spitters' nest
    "slime": ("#17170f", "#4a4a34", "#8f8e6c"), "belly": ("#3d382b", "#8f8567", "#cdc4a2"), "gum": ("#2a1311", "#6f3f38", "#b08070"),      # worms
    "loam": ("#1c130c", "#4c3a29", "#80684c"),                                                    # earth thrown up round a burrow
    "meteor": ("#141110", "#45403c", "#a09a92"), "chondrite": ("#0b0b0c", "#242322", "#57534e"), "space ice": ("#3c4a52", "#8fa3ad", "#e2ebee"),      # asteroids
    "matrix": ("#120f12", "#353038", "#7a727c"), "promethium": ("#0f3a3c", "#3f8d8a", "#b9ece2"),
    "basalt": ("#101112", "#3c3d3e", "#8b8a86"), "scale": ("#23221f", "#6f6b62", "#b5b0a3"), "brimstone": ("#3a2f10", "#8a7534", "#c9b878"),      # demolishers
    "urchin": ("#2b2627", "#80746f", "#cfc4b8"), "urchinfoot": ("#1f1a1c", "#62555a", "#a09297")}      # a stomper's shell: lime, a little violet left in it
SOIL = {
    "laterite": ("#2f1a13", "#5d3626", "#855843"),
    "humus": ("#130e0b", "#33271e", "#5b4a39"),
    "ash": ("#17171a", "#333337", "#56565b"),
    "pumice": ("#3c3a38", "#706c66", "#9b968c"),
    "clover": ("#121a0e", "#2f3f20", "#5e6b3b"),
    "lichen": ("#262b26", "#525c4e", "#858d79"),
    "hose": ("#0f0f10", "#29292b", "#4a4a4c"),      # the drip line
    "sedum": ("#1b1512", "#453229", "#6f5644")}
MARKS = {"stencil": ["#6f6d66", "#8f8d84", "#aeaba1", "#c8c5ba"], "ink": ["#141517", "#1d1f21"],
         "safety": ["#4d3a10", "#6b5115", "#8c6a18", "#ad851f", "#c79c2c"], "valve": ["#4a1512", "#6d1f1a", "#8c2b23"]}
LIGHT = {"fire": ["#5a1a08", "#a2300d", "#e05a18", "#ff9a30", "#ffe093"], "sodium": ["#d98a35", "#ffc06a", "#ffe3b0"],
         "room": ["#3b4d55", "#5b727b", "#84a0a8", "#b3cbd0", "#dcebec"],
         "cold": ["#14262d", "#1f3f49", "#2f6470", "#4b8f9b", "#83c1c8", "#c6ebec", "#f2ffff"],
         "arc": ["#a9d4ff", "#eef8ff"], "go": ["#4fd35c"], "amber": ["#ffb02e"], "red": ["#ff3b2c"],
         "glow": ["#0a3d1a", "#0f6a2b", "#18993f", "#3fd268", "#a6f5b4"]}                 # the one uranium light
GLASS = {"pane": ["#84a9b5", "#d6eaf0"],            # see-through
         "glass": ["#0a1013", "#101a1f", "#182830", "#253b45", "#3a5661", "#6b8b95"]}      # painted dark glazing, opaque

# Materials the game draws see-through, and how opaque. No other material may use their colours.
SEE_THROUGH = {"pane": .24, "broth": .27}

PALETTE = Palette({
    "paint": {k: ramp(v) for k, v in PAINTS.items()},
    "metal": {k: ramp(v, .05) for k, v in METALS.items()},
    "earth": {k: ramp(v, .05) for k, v in EARTH.items()},
    "marks": MARKS, "light": LIGHT, "glass": GLASS,
    "floor": {k: fine(v) for k, v in FLOOR.items()},
    "ground": {k: ramp(v, .02, .15, [1.075 ** (i - 4) for i in range(9)]) for k, v in GROUND.items()},
    "growing": {k: grad(*v) for k, v in {**GROWING, **WILD, **MINERAL, **FAUNA}.items()},
    "soil": {k: grad(*v) for k, v in SOIL.items()}})
