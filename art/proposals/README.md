# Proposals

Drawings that wait for the owner's word. Nothing in this folder is in the mod, and nothing of it is built before they have said yes, by number.

## The roboport anew: 760, 761, 762 (wishes 46 and 47)

**The owner chose 760 on 28 December 2026**, with its coils changed: the points where they were, the coils shorter, on brackets at the very top of the dark
course. 761 and 762 are not chosen. Then they asked for a little less bulge, a little more angle and a slightly wider top: that shape is `Straight` in
`cask.py`, beside `Round`, which they have seen; `chosen.py` puts both on one picture. Neither is in the game: 765 took their place.

`roboports.py` has the three towers, `roboport_robots.py` the movement of the robots round them, as a film. Common to all: a round tower that bulges, thicker at
the ground than at the top, with one large round opening at the top; aerials near the top; four pointed spikes wound with copper wire, standing exactly where the
rules have the charging places (1.5 tiles aside, 1 tile before and behind the middle); a steel ring on jacks below, a shutter on each side for belts and arms.

| | shape | opening | top | what one knows it by |
|---|---|---|---|---|
| 760 the riveted cask | a barrel of riveted plates, belly at a third of its height | 6.4 blocks up | 9.1 | flat aerials in a ring round its neck, four whips and one discone on the rim |
| 761 the open bottle | the tallest and slimmest: twelve bowed ribs, open between, and a slender neck | 7.5 | 11.8 | one sees the cells inside and who is at home; two lattice masts, one tall with covered dishes, one short |
| 762 the crown | low, dark and fat | 4.4 | 8.9 | eight blade aerials grow from its shoulder and lean out round the opening; robots drop in between them |

A robot that charges hovers with 18 pixels or more from its middle to the nearest part of the tower; its rotors reach 16.

## How the robots move

Heights and what is over the ground are two things. Over the ground a robot is where the core has it, always. Up and down is drawing only, worked out from
its state and the distance to the end of its way, so nothing new has to be computed, saved or sent for it. Times are at 60 ticks a second.

**Waiting for a charging place** (state 4). The core lets them stand still on a ring ten blocks from the middle, many on nearly one spot.
1. It arrives at flying height, ten blocks up, and turns its nose to the port: 0.4 s.
2. If others are there already it stands lower than the one before, by nine tenths of a block, four deep at the most; from the fifth on they share those heights.
3. It bobs by an eighth of a block, once in two seconds, each in its own time, its lamp amber. Nothing else moves, so a queue looks like a queue.

**Down to a spike** (state 5).
1. It leaves the ring at once. Over the last three tiles it comes down in a bend: slow, fast, slow.
2. Over the spike it is a third of a block too high, and settles: 0.25 s. Its copper feet are then half a block above the point.

**Charging** (state 6): 2.4 s for a logistic robot, 4.8 s for a construction robot with full power, longer with too little.
1. Arcs jump from the point to its feet, up to three at once; each lasts a twelfth of a second and the next takes another way. With too little power there are fewer.
2. With each it dips by a twentieth of a block. The point glows as long as somebody hovers there, and only then.
3. When it is full the arcs stop, its lamp turns green, and after 0.2 s it lifts off: 0.7 s to flying height, turning towards where it goes as it rises.

**Going in** (state 7).
1. At flying height to three tiles before the middle, then down in a bend to a block and a quarter above the opening.
2. There the core has it at home, and it is gone from what is sent. The drawing keeps it for 1.3 s more: it stands over the opening and squares itself up, 0.3 s;
   then it sinks four blocks, slow, fast, slow, 1.0 s, past the lights in the lining, which are the last one sees of it.
3. If more come while one sinks, the next stands one robot's height above it. Three at the most are kept so; any more are gone when they arrive.

**Coming out** (it appears over the exact middle in state 2 or 3).
1. It rises from the dark to a block and a half above the opening: 0.57 s, faster than others sink, and turns on its way up.
2. Over the ground the core has it on its way from the first tick. The drawing starts that late, 0.6 s, and has caught up after 1.6 s, five tiles out.
3. It gains flying height over those tiles.
4. One that comes out while another sinks waits below for it: they take turns, the one that comes out first.

**What it would cost.** All of it is a function of place, state and distance for robots within six tiles of a port; the drawing remembers only those that have just
come home (at most three to a port, for 1.3 s) and since when a robot is out (for 1.6 s). Arcs are drawn as lightning is now, in the same draw.
**What the core would have to add:** nothing for any of this. The charge of a robot, 0 to 255, would let the arcs die down as it fills up; that is an extra.

## 763 to 765: without rivets (sheet 52)

Asked for on the changed 760: three more, "with a bot choosing what changes are made based on its own taste, with all removing the rivets for something more suitably technologically
advanced". Drawn in `roboport_smooth.py`, the sheet in `smooth_sheet.py`. The owner chose 765 ("765 approved.", 29 December); it is `art/field/machines/roboport.py` now, and the old
cask is `cask.py` here. Shape, opening, coils and the room for robots are those of the changed 760; no bolt or rivet
is left on any of them.

- **763, the phone mast**: twelve tall cast staves with shadow gaps, a cable run on two sides, long slim aerials in threes and one more group on a pole. 596 faces.
- **764, the radar station**: a smooth pale shell in broad rings, cooling fins under the black top, covered dishes, a ball, and a funnel with a pale lip. 590 faces.
- **765, the substation**: dark; cooling columns behind the coils, service doors between them, flat aerial walls, a rim of blocks with lights inside. 585 faces.

The changed 760 has 641. All three need one texture sheet of 512 x 256, half of what the changed 760 needs. A charging robot keeps 1 px or more from everything; nothing leaves the footprint.
