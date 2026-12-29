# The big map

Wish 6: the whole factory seen from above, as in the original. Place, remove and turn things from there, use blueprints, open
machines from afar, and read how much ore a field still holds by pointing at it. This is the plan; step 1 is being built.

What the original does is written here **from memory** wherever it is not marked otherwise. What can be measured without its window
is measured before we copy it; how its map looks and answers cannot be, and there the owner corrects us.

## What the player gets

**M** opens and closes it; it fills the window and the game goes on behind it. Free in Minecraft, and none of the owner's keys.

| Does | How |
| --- | --- |
| Move | drag with the left button, or the walking keys |
| Closer, further | the wheel, towards what the pointer is on: from the whole factory to one machine |
| Back to oneself | a button, and the key for jumping |
| Another world | a list at the left: every planet and platform one's side has seen |
| What is that? | point at it: name, what it makes and whether it runs; for ore the kind, this tile, and the whole field |
| Leave | M, the inventory key or Escape |

Later steps take over the keys one has in the world: **F** picks what is under the pointer into the hand, **R** turns it, **Q** empties
the hand. A click opens a machine.

## Two ways of drawing

*Far:* a dot to a tile, as the small map has it now. *Close*, from about 12 pixels a tile on: every machine as its own model seen
straight from above, with the marks of the Alt view on it.

The close view is **not** a second camera in the Minecraft world. For that the game would have to load the land there, for each jump
hundreds of its chunks, and guests could not do it at all. Our models are drawn once from above into one large picture, each kind and
shape once; the map then lays those pictures side by side. It works anywhere, at once, and costs a rectangle for a machine. What one
gives up: arms do not swing there, and what Minecraft players built of blocks shows as dots only.

## What the small map gives already

- the colours, and from a chunk of the core its 32 by 32 dots;
- which chunks one's side has seen (`tp_query_seen`), and that nothing else is ever asked for or shown;
- a thread of its own for all questions, so that neither the picture nor the tick waits for them;
- the news of what changed, so that only that is read again;
- arrows for players, and the strip and buttons beside it.

To be rebuilt: it keeps only the 121 chunks round the player, for one world. The keeping moves out into a store of its own that both
maps read, one for each world, and what one map has read the other has too.

## How it stays fast in the whole factory

The owner's factory has 28,366 chunks in all its worlds together (measured earlier, for the Alt view).

- **Reading.** What is in the window comes first, from the middle outwards, then the rest of that world in the background. Four chunks
  took at most 1.9 ms on the map's own thread (small map, real factory, 28 December), so all 28,366 would take some 13 seconds, spread
  out. A reader makes the next tick wait, so it rests between.

  Measured on 29 December with the core alone, the real factory running at 60 ticks a second and a second thread reading, 12 seconds each
  way, with a run without reading before and after each:

  | the map reads | half of the ticks under | 99 % under | longest | ticks late |
  |---|---|---|---|---|
  | nothing (five runs) | 0.69 to 1.79 ms | 2.4 to 3.9 ms | 4.0 to 13.1 ms | 1 in all |
  | 80 chunks a second | 1.73 ms | 2.4 ms | 6.8 ms | 0 |
  | some 700 a second | 0.86 ms | 1.9 ms | 2.1 ms | 0 |
  | one at a time, 1 ms between | 1.17 ms | 1.9 ms | 4.0 ms | 0 |
  | without any pause | 0.85 ms | 1.8 ms | 4.8 ms | 0 |

  The tick differs more from one run to the next than with and without a reader, so nothing is seen of the reading, and what it might cost
  below that is not known. Without a pause all 22,144 chunks seen were read in 0.1 seconds. The map rests for 1 ms after every eighth chunk.
- **Keeping.** A byte a tile: 28 MB for everything. Halved and halved again for the far views, a third more.
- **Drawing.** The picture is cut into squares of 256 by 256 dots, drawn from the size that fits the zoom. A window shows some 60 of them
  at any zoom. Kept on the graphics chip: those in sight and the last used, 32 MB at most. Close up, some 5,000 machines are in
  the window; they are one list of rectangles for each chunk, made again only when that chunk changes.
- **Goal**, checked with the real factory: the map opens in one frame, costs less than 1 ms of a frame at every zoom, and the tick
  stays within what it varies by today. The world behind it is hidden, so it need not be drawn; to be
  tried, as it would leave more for the map.

If reading turns out too slow, one new question to the core gives the finished dots of 32 by 32 chunks at once. It would need a new
interface number, so it is only built if the measurement asks for it.

## What the core and the server have to give

The core changes only through actions, as everywhere. What is there: chunks, what was seen, all about one machine, how much ore a tile
holds, and the actions to lay a plan for robots (`AC_PLACE_GHOST`), to take it back, and to mark for removal. Missing:

| For | What | Where |
| --- | --- | --- |
| step 2 | Trains, stops and their names for a whole world in one answer. The original's list of trains (O) needs the same | new question |
| step 2 | What is watched **now**, by a radar or a player, apart from what was seen once | new question |
| step 3 | Opening and setting machines from afar: allowed for one's own side, in land that is watched now. The server decides, not the client's word. Today it refuses all beyond one's reach | server |
| step 4 | Laying plans and marking for removal is refused by the server for players today; the same rule as for step 3 | server |
| step 5 | A blueprint as one action of many plans, so that all of it lands in the same tick for everybody | new action |

**Several players.** Whoever hosts reads the core directly. A guest has no core, so for guests the server sends the dots, packed, for chunks
their side has seen, and the answer to "what is that?". The map asks one interface for both, from the first step on; the guest's side of it
comes with step 2.

**Land seen once but not watched now** keeps the look it had when it was last watched, as in the original; otherwise the map would tell what
others build or where nests grow. Until step 2 our map shows its present state. That is no harm alone, and must be right before others play.

## The steps

Each can land alone, and after each there is something to try.

1. **Look.** Open, move, zoom, see all of the factory in every world, and what is under the pointer, ore fields with their whole sum. Dots at
   every zoom. Changes nothing in core, server or stored form.
2. **Look closely.** Machines from above with the Alt view's marks; trains, stops and their names; what is watched now; guests. Pictures for the
   owner's yes first.
3. **Reach.** Click a machine to open its menu from afar and set it. As in the original one cannot take things out or put them in from there.
4. **Build.** Lay plans with what is in hand, turn, pick, mark for removal, take back. Robots do the work, as in the original; without robots a
   plan waits. Within one's own reach things are simply placed.
5. **Blueprints.** Copy and paste a piece of the factory, keep blueprints, books of them, and their strings.
6. **Everything else.** Pollution, electricity and robot areas, turrets' ranges and nests as layers to switch on; marks with a name set by hand;
   search; pointing something out to the others.

## Decided by the owner

- Close up: our own models, seen from straight above.
- Building from the map lays plans that robots carry out, as in the original. Where no robots reach, the map says so in one line when
  a plan is laid; otherwise it would look broken.
- Y opens research, M the map.

## From memory, for the owner to correct

None of this could be measured without the original's window.

- It opens where one stands, as close as one last had it.
- The wheel goes towards what the pointer is on.
- Pointing at ore tells the kind, this tile, and the whole field. A field goes on over gaps of up to two bare tiles; how far the original
  reaches we do not know.
- A click on the small map opens the big one.

## Step 1 as built

- `Chart` keeps the land of one world for both maps, `Pages` its picture, `BigMap` is the screen, `Pointed` what the pointer is on.
- What a guest sees until step 2: the land they have been near, and a sentence that says why it is not more.
- In one of the game's own worlds: what the game has loaded, or had. Machines at their heights show there as blocks of the land, and only
  once one has been near them.
