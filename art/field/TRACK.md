# Laying track

Every piece of track but the ramp is the approved `straight-rail`, cut into rails, sleepers and
ballast and laid again along a line. `track.py` is the rule as code; `track.json` is its result
in numbers; `track.png` is its one texture. The game needs only the last two: **no curve, no
sine and no search.** It makes each piece once and moves it from then on.

Lengths are pixels, 32 to a tile, from the piece's position: x east, y up, z south. Directions are
sixteenths, clockwise from north. "Along" is from the first end to the second.

## In the game

1. **At load**, for every entry of `pieces` but the ramp, for each of its `turns` (0 up to that
   number), on the ground and raised, make one mesh: 48, and 4 turns of the ramp's model.
   `mesh()` in `track.py` is this step, 40 lines. A quarter turn takes (x, z) to (-z, x).
2. **To find a piece's mesh**, look up the directions out of its two ends in a table of 16 by 16.
   They name kind, hand and turn at once, whichever end comes first; which end of the
   piece is which follows from the directions too. A ramp has a straight's directions and one high end; its first end is the low one.
3. **To place it**, add its position. Every piece lies on whole tiles, so which tile each quad falls
   in is known at load too.
4. **When a neighbour comes or goes**, and only then, choose again how many sleepers are left out
   and whether an end is shown (below). Both take or leave whole ranges of a mesh.

`laying.json` has two laid pieces, all corners and texels, to test against.

## The line

A cubic between the two ends. The game and the core can read it from `line`: 41 points at even
distances, each x, y, z, heading, grade. Read by straight lines between points it is off by
less than .01 px.

- **Heading** of direction d: `90 * (d / 4) + {0, 26.565, 45, 63.435}[d % 4]`. An odd direction is
  1 across to 2 along, as a half diagonal runs; not 22.5.
- **Handles** point into the piece and are .24 of the distance between the ends at an even
  direction, .43 at an odd one.

| Piece | `kind`, direction | First end | Second end | Length | Runs | Sleepers |
|---|---|---|---|---|---|---|
| straight | 0, 0 | 0, 1, dir 8 | 0, -1, dir 0 | 64 | 1 | 4 |
| diagonal | 0, 2 | -1, 1, dir 10 | 1, -1, dir 2 | 90.51 | 1 | 6 |
| half diagonal | 1, 0 | 1, 2, dir 7 | -1, -2, dir 15 | 143.11 | 1 | 9 |
| curve A | 2, 0 | 0, 2, dir 8 | -1, -3, dir 15 | 164.83 | 5 | 10 |
| curve B | 3, 0 | 1, 2, dir 7 | -2, -2, dir 14 | 160.77 | 5 | 10 |
| ramp | 4, 0 | 0, 8, dir 8, low | 0, -8, dir 0, high | 522.52 | model | 32 |

Ends are in tiles. Direction 2 of a half diagonal or a curve is its mirror image, x for -x. It is
listed by itself, for only the line is mirrored: what lies on it is not.

**Trains** must follow `line`, by share of the distance: a train at `offset` of `length` is at
`offset / length * 40` in the table. Do not put the new handles into a formula that takes that share
for the cubic's own parameter: with these handles a train would run more than a quarter too slow at
the even end of a curve and more than a quarter too fast at the odd one.

A carriage has two joints on the line, 128 px apart, and lies on the chord between them, sloping with
it on a ramp. Its side frames turn (`../cut.py`): a frame `b` px from the carriage's middle turns by
`b / 64` of the angle between chord and line at its joint, about a point `(64*64 + b*b) / 2b` px from
the middle. That puts it on the arc through both joints. Axles then stand within 1.1 px of the middle
of the track, over a quarter turn within .7; on a stiff carriage it would be 4 to 6 px, more than the
width of a rail. Where a ramp begins and ends, some wheels stand above or below the rail for a
moment, for the frames do not nod: up to 2.2 px on goods wagons, 2.7 on the locomotive, 3.5 on the
artillery wagon.

## What lies on it

- **Runs.** `cuts` are the places where the cross-section is set, one more than runs: x, z and the
  unit vector to the right. Each strip of `section` is drawn from cut to cut. `from` and `to` are
  (across, up), `u` its columns in the texture, `rows` the run's rows, the first at the near cut.
  Seen from outside, from the top left against the clock, the corners are:

  | `side` | | | | |
  |---|---|---|---|---|
  | up | far, from | near, from | near, to | far, to |
  | down | near, from | far, from | far, to | near, to |
  | left | far, from | far, to | near, to | near, from |
  | right | near, from | near, to | far, to | far, from |

- **Sleepers** stand square to the line at `sleepers`. `sleeper` has their faces as (across, up,
  along) from that spot. They take the four of `sleeper_versions` in turn, an offset in the texture.
- **Heights.** 0 on the ground, 96 raised. Tracks lie over each other in every turnout and crossing,
  and two faces in one plane flicker. So each kind has a level of its own at each turn: all but the
  rails goes down by `lower[turns]`, under a pixel, and the rails by `rails_lower` of that, a seventh,
  as wheels stand on them and a higher step shows as a line on the rail. Curves of one kind and turn
  also lie over each other, side by side in a yard: move a curve at tile x, z down by a further
  `odd_place_lower` where `(x >> 2) + (z >> 1)` is odd. The ballast is then 1.1 px or more above the
  ground, two pieces' decks 1/64 px or more apart and their rails 1/448 px, a 7000th of a block.
- **On the ground** draw `ground`, `rails` and all faces of a sleeper; **raised**, `rails`,
  `raised`, and no face that is `ground_only`.

## How ends meet

- Two pieces that join have the same place and heading there, so the same cross-section: no gap and
  no overlap, on the ground, raised, and from one kind to another.
- **The ramp** begins and ends with that cross-section too, level at both ends: ground track joins at
  its low end, raised track at its high one. Its rails there lie within .13 px of it. It is a fixed
  model: turn it, never mirror it. Its height at s, measured on the level from the low end, is
  `s*s/1024` to 128, then a quarter of a pixel each pixel to 384, then `96 - (512-s)*(512-s)/1024`.
- **Free ends.** `ends` closes rails and girders where no track joins. Elsewhere it is never seen.
- **Turnouts.** Where two pieces leave one end the same way, the straighter is laid whole. The other
  leaves out its sleepers there that lie within 9 px of the first one's line. `left_out` gives, for
  its first and its second end, how many for each kind that may be the straighter one; take the most.
  The order is straight, diagonal, half diagonal, curve B, curve A; of a pair of mirrored curves the
  one with direction 0 is laid whole.

## Quads

| | A piece | A tile | Each free end | Far away | A tile |
|---|---|---|---|---|---|
| straight | 29 | 14.5 | 2 | 7 | 3.5 |
| diagonal | 39 | 13.8 | 2 | 9 | 3.2 |
| half diagonal | 54 | 12.1 | 2 | 12 | 2.7 |
| curve A | 95 | 18.4 | 2 | 25 | 4.9 |
| curve B | 95 | 18.9 | 2 | 25 | 5 |
| raised straight | 41 | 20.5 | 4 | | |
| raised diagonal | 47 | 16.6 | 4 | | |
| raised half diagonal | 56 | 12.5 | 4 | | |
| raised curve A, B | 175 | 34, 34.8 | 4 | | |
| ramp | 400 | 25 | | | |

The approved straight has 39: the ends, and six undersides that nobody can see, are left out here.
In a large factory more than nine pieces in ten are straight, so that row is the one that counts.

**For a distance**, keep the faces marked `far`: the ballast and the tops of rails and sleepers.
What goes is the sides of sleepers, 16 of a straight's 29, then the sides and feet of the rails, 6. A
sleeper's side is a quarter of a block high, about two pixels on a 1080-line screen a hundred blocks
away. Nobody has approved that look: show it to the owner first. Raised track is seen from below,
and there is little of it: it has no such version.

## How this was checked

`build.py --check` lays every kind from the export and compares it with the approved fixed models:
straight track has the same texels in the same places, all sleepers do, and rails and deck lie within
.04 px of their place across the line. Along it they differ by up to 1.9 px, because the models are
boxes of whole pixels with square ends. Two things look different, as the design's notes expect: the
stones at the edge of the ballast follow a curve here, where the models have one cut-out painted
square to the compass; and plain stretches of rail show other rows of the same rail.

Not in the approved design, and decided here: the order of two equal curves in a turnout and their
counts, and every level but that of straight track. `build.py` stops if any two pieces come nearer
to each other's planes than that, or one to the ground (`flat_faces_apart`). In the owner's factory
1637 pairs of pieces lie over each other; 40 of them, all curve A beside curve A, need the odd places.
