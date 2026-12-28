"""Every call of adopt.py that made machines/, with its options and hand edits, in order.

    python3 art/field/regather.py OUT            write all the modules into the folder OUT
    python3 art/field/regather.py OUT pipes      only these families

A record first: a file listed here with `edits` must be adopted again with those edits (see
pipe.py, monitor.py, exchanger.py, coldbox.py and blastwall.py), which the command line of
adopt.py cannot give. OUT should be an empty folder; compare it with machines/ and copy what
is wanted. Newly approved files may be adopted from the command line; add them here too."""
import json
import sys
sys.dont_write_bytecode = True
from pathlib import Path                            # noqa: E402
import adopt as A                                   # noqa: E402


def cut(design_file, start, end=None):
    """A stretch of a design's file, whole lines, for an edit that replaces it."""
    t = (A.EXPLORE / design_file).read_text()
    a = t.index(start)
    return t[a:t.index(end, a)] if end else t[a:]


DOC={
'signals':'Rail signals: the traffic light, single and in a pair.',
'fusion':'The fusion reactor and its generator.',
'silo':'The rocket silo, and the rocket that stands in it.',
'trains':'Trains: one hexagonal bar of railway red, sawn into lengths on a slant.',

'belts':'Belts, underground belts and splitters. Black rubber at every tier; the rail, the\nhood and the gate drive change. Marks across the rail top count the tier.',
'inserters':"Inserters: one loader crane on four outriggers, six hands. All share the parts `base`\nand `arm`, the pivot and the `arm_rot` drive, so the game drives them alike.",
'chests':'Chests: a box on two bearers with a proud lid, 21, 24 and 28 pixels tall.',
'assemblers':'Assembling machines: a press in three generations, marked with one, two and three bars.',
'furnaces':'Furnaces: a fire you can look down on, fed from any side. Brick, plate, coil; and the\nfoundry, which pours.',
'drills':'Drills and the pumpjack: ochre, power at the back, the hole in the open, ore out to the north.',
'pipes':'The pipe, and what is made to its size: centre 12 above the ground, bore radius 10,\nclamps radius 12. Other modules draw connections with `clamp`, `facet` and `round_disc`.',
'chemistry':'Chemistry: green process plant on skids.',
'science':'Science: the lab, the biolab, and the beacon that serves them.',
'poles':'Poles, the substation, and the masts that catch lightning.',
'power':'Power: olive plant that burns, turns, or stores.',
'heat':'Heat: the copper busbar, and the machines that take heat from it or give it.',
'nuclear':'Nuclear: dark green trim (`uranium`) and one green light (`glow`).',
'rail':'Rail: panel track, the trestle that lifts it, and what stands beside it.',
'robots':'Robots and their port.',
'circuits':'Circuits: combinators, and the small fixtures wired to them.',
'defence':'Defence that does not aim: the wall, the mine and the radar.',
'turrets':'Turrets: drab guns on a jacked steel cross. A part called `turret` or `carriage` turns on `aim`.',
'vehicles':'Vehicles, driven by `travel` and `aim`.',
'biology':'Biology: damson enamel, white plant, and something alive.',
'processing':'Late processing plant: the recycler, the crusher and the electromagnetic plant.',
'space':'Space: what lands, what it lands on, and what waits in orbit.',
'floors':'Yard floors: setts, precast slabs, sealed panels, and lining paint. The game lays the\ndrawings in SHEETS by the rules in laying.py; a model is one tile alone, for the tools.',
'ground':'Made ground: four floors that end at a drop. The game lays the drawings in SHEETS by the\nrules in laying.py; a model is one tile alone, for the tools.',
'crops':'Three crops in five stages, and the four soils they grow in.',
}
pipe_edits=[
 ('def clamp(p, axis, a0, a1, faces, lugs=(4, 3)):','def clamp(p, axis, a0, a1, faces, lugs=(4, 3), cx=CX):'),
 ('    `faces`: +1 or -1, the open ends to close."""','    `faces`: +1 or -1, the open ends to close. `cx`: the pipe\'s centre line, across it."""'),
 ('''    C = (CX, CY, m) if axis == "z" else (m, CY, CX)
    for k in range(-4, 5):''','''    C = (cx, CY, m) if axis == "z" else (m, CY, cx)
    for k in range(-4, 5):'''),
 ('lo, hi = ((CX - RC, LOW, a), (CX + RC, CY + RC, a + 1)) if axis == "z" else ((a, LOW, CX - RC), (a + 1, CY + RC, CX + RC))','lo, hi = ((cx - RC, LOW, a), (cx + RC, CY + RC, a + 1)) if axis == "z" else ((a, LOW, cx - RC), (a + 1, CY + RC, cx + RC))'),
 ('        lug(p, axis, a0, a1, sg, n, faces)','        lug(p, axis, a0, a1, sg, n, faces, cx)'),
 ('def lug(p, axis, a0, a1, sg, n, faces):','def lug(p, axis, a0, a1, sg, n, faces, cx):'),
 ('lo, hi = ((CX - 3, CY + r0, a0), (CX + 3, CY + r1, a1)) if axis == "z" else ((a0, CY + r0, CX - 3), (a1, CY + r1, CX + 3))','lo, hi = ((cx - 3, CY + r0, a0), (cx + 3, CY + r1, a1)) if axis == "z" else ((a0, CY + r0, cx - 3), (a1, CY + r1, cx + 3))'),
 ('rot = ("z", -ang, (CX, CY, 0)) if axis == "z" else ("x", ang, (0, CY, CX))','rot = ("z", -ang, (cx, CY, 0)) if axis == "z" else ("x", ang, (0, CY, cx))'),
]
flame_edits=[
 ('import importlib.util\n',''),('from pathlib import Path\n',''),('from kit.paint import Paint\n','from kit.paint import Paint\nfrom machines import pipes\n'),
 ('_s = importlib.util.spec_from_file_location("main_pipe", Path(__file__).resolve().parent.parent / "fp-pipe-c/pipe.py")\n',''),
 ('MAIN = importlib.util.module_from_spec(_s)                  # the approved pipe, drawn along this turret\'s rear tile\n',''),
 ('_s.loader.exec_module(MAIN)\n',''),
 ('MAIN.CX = Z = 80     ','Z = 80               '),
 ('MAIN.clamp(b, "x", 0, 3, (-1, 1), (4, 3))','MAIN.clamp(b, "x", 0, 3, (-1, 1), (4, 3), Z)'),
 ('MAIN.clamp(b, "x", 61, 64, (-1,), (4, 3))','MAIN.clamp(b, "x", 61, 64, (-1,), (4, 3), Z)'),
 ('MAIN.','pipes.'),
]
ex_edits=[('import sys\nfrom pathlib import Path\n',''),
 ('sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fp-pipe-c"))\n',''),
 ('import pipe as fluid                                             # noqa: E402  the approved round pipe, for its clamps\n','from machines import pipes\n'),
 ('import heatpipe as heat                                          # noqa: E402\n','from heatpipe import CU, FIN, HW, bar_top, hot, plan, splice, wall as bar_wall\n'),
 ('fluid.clamp','pipes.clamp'),('heat.wall','bar_wall'),('heat.','')]
wall_edits=[('    for side in ends:                                                        # the section of the unit','    for side in [s for s in ("west", "east", "north", "south") if s in ends]:    # the section of the unit')]
cold_edits=[('''    for fn in (cold_box, exchanger, vessels, vaporizers, expander):
        n = count(m)
        fn(*((b, m) if fn in (cold_box, exchanger, expander) else (b,)))
        TALLY[fn.__name__] = count(m) - n
    n = count(m)
''','''    cold_box(b, m), exchanger(b, m), vessels(b), vaporizers(b), expander(b, m)
'''),('    TALLY["ports"] = count(m) - n\n','')]
# the wagon's own, beside the turret's gun, which has helpers of the same names
wagon_edits=[('def web(d, marks=None):','def beam_web(d, marks=None):'),('{d: web(d, mk), inn: web(inn)}','{d: beam_web(d, mk), inn: beam_web(inn)}'),
 ('def shell(b, c, z0, skip):','def ready_shell(b, c, z0, skip):'),('        shell(b, c, z, skip)','        ready_shell(b, c, z, skip)')]
SLABS=json.loads((A.EXPLORE/'fp-floors/slabs.json').read_text())
floor_edits=[
 # the slabs were found by a search; only what it found is needed
 (cut('fp-floors/floors.py','LAID = Path','\n\n\ndef search('),'# Found by a search that lifts slabs and lays them again until no fault is left (art/explore/fp-floors/floors.py).\nLAID = {\n'
  +'\n'.join('    %s: %s,'%(json.dumps(k),json.dumps(tuple(map(tuple,v))).replace('[','(').replace(']',')')) for k,v in SLABS.items())+'\n}\n\n\n'
  'def laid(name, k):\n    """The slabs of a patch, (x, y, w, h) in tiles."""\n    return LAID["%s %d" % (name, k)]'),
 # drawings come back as faces; build.py saves them
 (cut('fp-floors/floors.py','def write_sheets(out):'),'''def sheets(name):
    """What the game lays: every tile of the floor, for each hand and wear it has, and its edge."""
    out = {}
    for hand, inside in (("left", False), ("right", False), ("left", True), ("right", True)) if name in BASE else (("left", False),):
        f = Face(2 * S, 2 * S, pal=PALETTE)
        for k in range(PATCHES):
            for y, row in enumerate(floor(name, k, hand, inside)):
                f.px[k // 2 * S + y][k % 2 * S:k % 2 * S + S] = row
        out["sheet" + "_inside" * inside + "_right" * (hand == "right")] = f
    base = BASE.get(name, name)
    w = W_EDGE[base]

    def at(x, y):
        if y < 16:
            return side(base, x, y)
        if y < 24:
            return edge(base, x, y - 16) if y - 16 < w else None
        if y < 32:
            return line(name, x, y - 24) if name in BASE and y - 24 < W_LINE else None
        if y < 40 and x < w and y - 32 < w:
            return edge(base, 8, max(x, y - 32))
        if name in BASE and y < 40 and 8 <= x < 8 + W_LINE and y - 32 < W_LINE:
            return line(name, 8, max(x - 8, y - 32))
        return None
    f = Face(S, 64, pal=PALETTE)
    f.px = [[at(x, y) for x in range(S)] for y in range(64)]
    _round(f)
    out["edge"] = f
    return out
'''),
 ('from kit.paint import Paint, hash_\nfrom painters import T, _G, h01\n','from kit.paint import Face, Paint, hash_\nfrom painters import PALETTE, T, _G, _round, h01\n'),
]
# the approved straight and the raised deck are baked when first asked for, not at import
ramp_edits=[('import math\nfrom bisect import bisect\n','import math\nfrom bisect import bisect\nfrom functools import lru_cache\n'),
 ('from painters import T, add, bolts, box, fill, finish, frame, h01, shade, text\n','from painters import T, Wear, add, bolts, box, fill, finish, frame, h01, shade, text\n'),
 ('m.bake(PALETTE, finish)','m.wear = Wear()\n    m.bake(PALETTE, finish)'),
 ('def stock():\n    m =','@lru_cache(None)\ndef stock():\n    """Faces of the approved straight, by what they belong to."""\n    m ='),('\nSTOCK = stock()\n',''),('STOCK[','stock()['),
 ('def deck_stock():','@lru_cache(None)\ndef deck_stock():'),('DECK = deck_stock()\n',''),('DECK[','deck_stock()['),
 ('def packed():','@lru_cache(None)\ndef packed():'),('\n\nFILL = packed()\n',''),('(0, 2), FILL, k)','(0, 2), packed(), k)')]
UTIL="Pole, substation, chest, pipe, tank and beacon."
L=[
('belts','bw-field/conveyors.py',{}),
('belts','fp-belt-tiers/belts.py',dict(share=['LO','HI','TOP','R'])),
('belts','fp-underground-belts/portal.py',dict(share=['LO','HI','TOP','R'])),
('belts','fp-splitters/splitters.py',{}),
('inserters','bw-field/handlers.py',{}),('inserters','fp-burner-inserter/burner.py',{}),('inserters','fp-long-handed-inserter/longreach.py',{}),('inserters','fp-bulk-inserters/loaders.py',{}),
('chests','fp-early-chests/chests.py',{}),('chests','bw-field/utility.py',dict(only=['steel-chest'],edits=[(UTIL,'Steel chest: a ribbed case under a proud lid, castings at its corners.')])),
('assemblers','bw-field/assembler1.py',{}),('assemblers','bw-field/assembler2.py',dict(tag='2')),('assemblers','bw-field/assembler3.py',dict(tag='3')),
('furnaces','fp-stone-furnace-b/stonefurnace.py',{}),('furnaces','fp-steel-furnace-d/cabinet.py',{}),('furnaces','bw-field/furnaces.py',dict(edits=[('Furnaces: one idea in three eras. A round pot in a square carrying frame, a\nshoulder, and an open throat that shows its fire to the sky. Four mouths, one to\na side: anyone can load it from anywhere.\n\nStone: a sectional cupola, dry-laid blocks inside bolted iron hoops.\nSteel: the same shaft all in plate, with a hot-blast main round its waist.\n','')])),('furnaces','fp-foundry/foundry.py',{}),
('drills','fp-burner-mining-drill/burnerdrill.py',{}),('drills','bw-field/mining.py',{}),('drills','bw-field/bigdrill.py',{}),('drills','fp-pumpjack/pumpjack.py',{}),
('pipes','fp-pipe-c/pipe.py',dict(edits=pipe_edits,rename={'lug':'clamp_lug'})),('pipes','bw-field/utility.py',dict(only=['storage-tank'],edits=[(UTIL,'Storage tank: a round site tank with its level gauge.')])),('pipes','fp-offshore-pump-c/volute.py',{}),
('chemistry','bw-field/chemical.py',{}),('chemistry','bw-field/refinery.py',{}),('chemistry','fp-cryogenic-plant/coldbox.py',dict(edits=cold_edits)),
('science','bw-field/lab.py',{}),('science','fp-biolab/biolab.py',dict(paint={'flesh':'specimen'})),('science','fp-beacon-a/relay.py',{}),
('poles','fp-small-electric-pole/pole.py',{}),('poles','fp-medium-electric-pole/steelpole.py',{}),('poles','fp-big-electric-pole/pylon.py',{}),('poles','bw-field/utility.py',dict(only=['substation'],edits=[(UTIL,'Substation: one square transformer, every wire over its middle.')])),('poles','fp-lightning/storm.py',{}),
('power','fp-boiler/boiler.py',{}),('power','fp-steam-engine/engine.py',dict(tag='engine')),('power','fp-steam-turbine/turbine.py',dict(tag='turbine')),('power','fp-solar-panel/tracker.py',{}),('power','fp-accumulator/accumulator.py',dict(also=['accumulator-full','accumulator-draining'])),
('heat','fp-heat/heatpipe.py',{}),('heat','fp-heat/exchanger.py',dict(edits=ex_edits)),('heat','fp-heating-tower/tower.py',dict(paint={'busbar':'contact'},tag='tower')),
('nuclear','fp-centrifuge/cascade.py',{}),
('rail','bw-field/rail.py',dict(edits=[('Rail: portable track panels on pressed-steel sleepers, a centre-cab field\nshunter with lift-off bonnets, and a skeleton wagon carrying three demountable\ntubs. Wine red over black running gear, a cream band and a cream cab roof.','Straight track: portable panels on pressed-steel sleepers.')])),('rail','fp-rail-support/trestle.py',dict(tag='support')),
('robots','fp-roboport-b/roboport_b.py',{}),
('circuits','fp-circuit-fixtures/fixtures.py',{}),('circuits','fp-combinators/combinators.py',dict(tag='combinator')),
('defence','fp-stone-wall-d/blastwall.py',dict(edits=wall_edits)),('defence','fp-land-mine/mine.py',{}),('defence','fp-radar/surveillance.py',dict(paint={'drab':'darkdrab'})),
('turrets','fp-gun-turret/turret.py',{}),('turrets','fp-flamethrower-turret/monitor.py',dict(edits=flame_edits,tag='flame')),('turrets','fp-artillery-turret/howitzer.py',{}),('turrets','fp-rocket-turret/launcher.py',{}),('turrets','fp-tesla-turret/arc_turret.py',{}),('turrets','fp-railgun-turret/railgun.py',{}),
('vehicles','fp-car/car.py',{}),('vehicles','fp-tank/vehicle.py',{}),
('biology','fp-biochamber/biochamber.py',{}),('biology','fp-agricultural-tower/tower.py',dict(tag='tower')),('biology','fp-captive-nest/nest.py',dict(paint={'gill':'nestbone'},tag='nest')),
('processing','fp-electromagnetic-plant/epstein.py',{}),('processing','fp-recycler/shredder.py',{}),('processing','fp-crusher/crusher.py',dict(paint={'foil':'dullfoil'})),
('space','fp-landing-pad/landingpad.py',{}),('space','fp-asteroid-collector/collector.py',{}),('space','fp-cargo-pod/capsule.py',{}),
('chests','fp-robot-chests-b/containers.py',dict(tag='robot')),
('pipes','fp-pipe-fittings/fittings.py',dict(tag='fitting')),
('rail','fp-train-stop-b/gantry.py',dict(tag='stop')),
('robots','fp-robots/robots.py',dict(drop=['for _k'],tag='robot')),
('defence','fp-gate/gate.py',{}),
('turrets','fp-laser-turret-b/head.py',dict(helpers=['mount.py'])),
('vehicles','fp-walker/walker.py',dict(tag='walker')),
('nuclear','fp-reactor-b/vessel.py',dict(tag='reactor')),
('fusion','fp-fusion/fusion.py',{}),
('silo','fp-rocket-silo/silo.py',{}),('silo','fp-rocket-silo/rocket.py',dict(also=['rocket-silo-rocket'],paint={'foil':'dullfoil'})),
('space','fp-space-hub/station.py',dict(tag='hub')),('space','fp-thruster/thruster.py',{}),
('trains','fp-loco-b/train.py',{}),('trains','fp-wagon-fluid/tankwagon.py',dict(tag='fluid')),
('space','fp-unloading-bay/unloadingbay.py',dict(tag='bay')),
('signals','fp-signals-f/signals.py',{}),
('trains','fp-wagon-artillery-c/wagon.py',dict(helpers=['gun.py'],edits=wagon_edits,tag='artillery')),
('floors','fp-floors/floors.py',dict(sheets='sheets',edits=floor_edits)),
('ground','fp-made-ground/ground.py',dict(sheets='sheets')),
('rail','fp-track/ramp.py',dict(helpers=['track.py'],edits=ramp_edits,tag='ramp')),
('crops','fp-crops/banana.py',dict(helpers=['brush.py'],tag='banana')),
('crops','fp-crops/prickly.py',dict(helpers=['brush.py'],tag='prickly')),
('crops','fp-crops/pine.py',dict(helpers=['brush.py'],tag='pine')),
('crops','fp-crops/soils.py',dict(helpers=['brush.py'],tag='soil')),
]

if len(sys.argv) < 2:
    sys.exit(__doc__)
A.MACHINES, want = Path(sys.argv[1]).resolve(), set(sys.argv[2:])
A.MACHINES.mkdir(parents=True, exist_ok=True)
for f, src, kw in L:
    if want and f not in want | {"pipes"}:          # other families draw with the pipes' clamps
        continue
    fam = A.Family(f)
    if not fam.sections:
        fam.doc = DOC[f]
        fam.write()
    A.adopt(src, f, **kw)
