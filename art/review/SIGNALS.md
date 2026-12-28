# Rail signal and rail chain signal: third try

Two rounds were turned down.

1. `fp-rail-furniture` (67, 68): "too old timey". The three-light head was right.
   What spoiled it: a glowing toy cube on the mast, a big bright red cabinet, a
   full-height ladder, a slab of ballast, and a chain signal made of two round
   searchlights that did not look related to it.
2. `fp-signals-a/b/c` (141 to 143): "Way too far the other way now. They should
   look like the traffic lights originally. I think just trial some more
   traditional ones but try to make them look good."

So: **an ordinary railway traffic light, drawn very well.** Anyone must say
"traffic light" at first sight, in black silhouette and at forty blocks.

## What every version has

- A dark upright head with **three round lamps in a column: red on top, amber,
  green at the bottom**. One burns; the other two show as dark coloured glass.
- A proper hood over each lamp, deep enough to throw a shadow on the head.
- A plain steel post. Modern working railway, not heritage: no lanterns, finials,
  ladders, step irons, clocks or cast bases.
- A small foot: a steel base plate with bolts or a short sleeper grillage, well
  inside the tile. One small grey equipment box at most, below knee height.
- Rail red only as a thin band or a number plate edge. Black, galvanised steel,
  a thin white border on the backplate if it helps the lamps read. Nothing else.
- Height 72 to 92 px (player 29, wagon 66 to 71), so the lamps clear a wagon or
  stand level with a driver's eyes. Lamps at least 11 px across.

## What makes it look good

- **Proportion first.** Draw the black shape before anything else. Head about a
  third of the height, post slim against it, nothing sticking out for decoration.
- **The burning lamp is the picture.** Round, even steps from a pale centre to a
  deep rim, a lit underside on its own hood, a faint wash of its colour on the
  housing beside it. The unlit lamps must never be mistaken for lit ones.
- Clean outlines: no saw-teeth, no stair-stepped hood edges. Use turned boxes
  where a slope is needed.
- It must look right from behind and from the side too: a finished back with a
  hinged door and a cable, and a small lit repeater window in the back of the
  head (10 px or less, flush, no cube) so a player behind it can read it.
- From straight above, the hood of the head and the repeater show which way it
  faces.

## The pair

The chain signal is the same signal, clearly the relative of the first, and
different in outline from any distance: it says what lies one stretch further on.
Your prompt says how your version does it.

## Facts

One tile (32 by 32 px). Track on the **west**, train runs **north**, so the
driver sees the **south** faces. Shape codes 0 green, 1 amber, 2 red: only the
parts `lamp@0`, `lamp@1`, `lamp@2` differ. Keys `rail-signal` and
`rail-chain-signal`. Placed in hundreds: stay under 90 quads drawn for one shape.
`art/explore/fp-rail-furniture/furniture.py` has a working lens, lit lamp and
hood; improve on them. `art/explore/fp-signals-a/scratch/peek.py` draws a
junction by day, by night and from above: copy it for your own junction picture,
since the yard scene places no signal.
