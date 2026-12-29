# Throughput: design contract

Throughput is an original factory-automation mod for Minecraft (Fabric, 26.4.1).
It imports a factory layout exported from the player's own Factorio install and
runs it in a native simulation core. This file is the contract every crate and
module is written against. If code and this file disagree, fix one of them in
the same change.

## 0. Hard rules

1. **Nothing of Wube's goes in the repo.** No game images, sounds, locale text,
   Lua data files, prototype dumps, or API doc pages. Prototype data and display
   names are read from the player's own install at export time and live under
   `local/` (git-ignored). Art is original: do not open the game's graphics
   files, and do not imitate its sprites or palette. Design each machine from
   what it does (see §14).
2. **The core owns all simulation state.** Minecraft is a renderer and an input
   device. No factory state lives in block entities, block states or MC ticks.
3. **Determinism.** Same snapshot + same action stream gives bit-identical state
   on every platform and thread count.
   - Positions and belt maths are integers. `f64` is allowed for energy and
     ratios at the edges (prototype parsing, GUI) with `+ - * /` and `sqrt`
     only; no float is stored in sim state. No libm, no `mul_add`, no
     `f32`, no `as` casts from float to int except through `tp_base::f2i`.
   - Never iterate a `HashMap`/`HashSet`. Use `Vec`, `BTreeMap`, sorted keys.
   - No wall clock, no addresses, no thread ids in sim-visible state. One RNG
     (`tp_base::Rng`) stored in the world.
   - Any parallel pass must give the same result as the serial pass.
4. **One way in, one way out.** External code changes the sim only by pushing
   `Action`s, and learns of side effects only through `Event`s and views.
   Single-player uses exactly this path. This is what makes lockstep
   multiplayer a transport patch later, so there are no exceptions.
5. **Snapshot and checksum from day one.** Every stateful type implements
   `Snapshot` and `StateHash`. Required tests in every sim crate:
   *replay* (two runs, same checksum every N ticks) and *round-trip* (run,
   save, load, continue both, same checksums).
6. **Hot-loop discipline.** No allocation in steady-state ticks. Struct-of-arrays
   in dense `Vec`s, `u32` indices not pointers, no `dyn` per entity. Idle things
   cost zero: they sleep and are woken (§6). Nothing polls.
7. **Small.** Sim crates depend on `std` and `tp-base` only. `serde` is allowed
   in `tp-import` and `tp-cli` only.

**Open differences**

- Rule 3, one RNG. The world keeps a seed and a count of draws and makes a fresh `Rng` per draw
  (`tp-sim/src/world.rs`, `next_rng`; its comment that `Rng` cannot be saved is out of date).
  `tp-circuit` keeps an `Rng` of its own, made from the same seed. `tp-combat` and `tp-space`
  expect a `&mut Rng` from their caller, which the world does not have yet.
- Rule 6, nothing polls. An arm in front of a standing lane that holds only things it does not
  want may look again every `ARRIVAL_TIMER` (16) ticks (`tp-sim/src/inserter.rs`, `watch`).
  `tp_belt::WaitKind::Moved` was made for this and is not used there.
- Rule 7. `tp-belt` has `serde_json` as a dev-dependency, for the tests that read an export
  (`tp-belt/Cargo.toml`).

## 1. Repository

```
crates/tp-base     shared primitives (ids, fixed point, RNG, snapshot, hash)
crates/tp-belt     transport lanes (§7)
crates/tp-power    electric networks (§10)
crates/tp-fluid    pipe segments, pumps, heat (§16)
crates/tp-circuit  signal networks and combinators (§17)
crates/tp-rail     track graph, signals, routing, train motion (§18)
crates/tp-logi     logistic networks and robots (§19)
crates/tp-combat   pollution, enemies, turrets, damage (§20)
crates/tp-space    platforms, routes, rockets and cargo pods (§21; not in the world yet)
crates/tp-sim      world, entities, inventories, machines, inserters, actions
crates/tp-import   export bundle -> World (serde lives here)
crates/tp-land     land made up from a seed: pure functions, no world (§24)
crates/tp-ffi      C ABI cdylib used by the mod (§12)
crates/tp-cli      headless: census, check, protos, import, check-world, run, checksum, bench
exporter/          runs inside the player's Factorio, writes the bundle (§13)
mod/               Fabric mod (Java 25)
art/               model + texture generator (original art, §14)
local/             git-ignored: save copy, exports, worlds, dumps
```

The subsystem crates know nothing of each other or of the world. Each is checked against a naive
reference model by random play. `tp-sim` owns the glue, in files named after the subsystem. How
to add an entity class is written at the top of `tp-sim/src/lib.rs`.

Build profiles: `release` (thin LTO, no debug info) for daily work, `dist` (fat LTO) for the
library shipped in the jar. Both unwind, so that `tp-ffi` can contain a panic.

## 2. Units

| Thing | Representation |
|---|---|
| Time | `Tick = u64`, 60 per second. `World::now()` is the next tick to run |
| Clock | `u64` in Q20: `CLOCK_ONE = 1 << 20` per tick at full speed (§6) |
| Position | `i32` fixed point, 256 units per tile (`Pos {x, y}`) |
| Tile / chunk | `i32` tile coords, chunk = 32 x 32 tiles |
| Direction | `Dir(u8)` 0..15, N=0, E=4, S=8, W=12 |
| Orientation | `u16`, 65536 per full turn, north 0, clockwise |
| Energy / power | integer micro-joules: `u64` per tick, `u128` pooled stores |
| Fluid amount | `u64` in 1/65536 of a unit |
| Temperature | `i32` in 1/100 degree |
| Effects, bonuses | `i32` basis points (10 000 = 100 %) |
| Probability | 1/2^32 |
| Train speed | 1/2^24 tile per tick |
| Items | `ItemStack {item: ItemId(u16), quality: QualityId(u8), count: u32}` |

Floats appear only in prototype tables (speeds, durations, temperatures) and in the arithmetic
that folds them into a cached integer. Angles and curves use short series in `+ - * /` and
`sqrt`, so every platform agrees.

Sim (x, y) maps to Minecraft (x, z). One tile is two blocks on each horizontal axis, and machines are twice as tall (owner's decision, 2026-12-27; it was one block before, and the mod's code still assumes that until its next pass: see docs/STATUS.md). The simulation works in tiles and is unaffected. Ground is MC y=64, machines stand at
y=65.

## 3. Prototypes

`tp-import` parses the bundle's `prototypes.json` (the game's own data dump) into
`tp_sim::Prototypes`: plain structs in dense tables. Ids are assigned by sorted name inside each
category, so every peer derives the same ids. Forces are the exception: they keep the order of
`forces.jsonl`. The sim only reads the numeric fields it needs. Tests use small synthetic
prototype sets with invented names; a test that needs a real export finds it through `TP_BUNDLE`
or `local/export/` and is skipped when absent.

Facts that only some prototypes have sit beside the tables: `signals` (display order, virtual
signals), `plumbing` (segment extent, heat buffers, recipe boxes), `rail` (path penalties), and
`extra` (consumer priority, roboport stores, beacon counting, what joins walls and gates).

**An id is not a meaning.** Tables are sorted by name, so number 0 is whatever comes first in the
alphabet: among the qualities that is the epic one, among the forces the enemy. "The usual one"
is asked for: `Prototypes::plain()` for the quality without a level, the force named "player", a
tile or fuel category by name. For a while mined ore and simple crafts had quality 0; nothing
took them, and half the factory stood still after some minutes. The test prototypes therefore keep
their plain quality away from 0 (`testing::PLAIN`), and `Action.build` in Java has no short form.

**Open differences**

- The importer fills neither `extra`, `plumbing` nor `signals.virtuals`
  (`tp-import/src/protos.rs`). In an imported world every consumer therefore has the default
  priority, roboports have no energy store and walls do not join.

## 4. World storage

- `EntityId(u32)`: stable, monotonic, never reused, below 2^30 because lane tokens use the top
  two bits. A 16-byte `EntitySlot` per id holds the class and dense row index in one word (class
  in the top 6 bits, row in the low 26), the timer token, and the first waiter link. A second
  waiter link and the cold fields every entity has (`EntityInfo`: position, prototype, surface,
  direction, quality, force) are kept apart, by entity id.
- Each class has its own dense rows with swap-remove and back-pointer fix-up. Crafters,
  inserters, drills and labs split them into a 64-byte hot row (what a wake or timer touches)
  and a cold row.

| Id | Class | Id | Class | Id | Class |
|---|---|---|---|---|---|
| 0 | Inert | 8 | Pole | 16 | Roboport |
| 1 | Chest | 9 | Source (solar, accumulator, plain generator) | 17 | Track |
| 2 | Crafter | 10 | Device (combinator, lamp, switch, speaker, panel) | 18 | RailSignal |
| 3 | Belt (also underground, splitter) | 11 | Pipe (also tank, heat pipe) | 19 | TrainStop |
| 4 | Loader | 12 | Pump (also offshore) | 20 | Stock (rolling stock) |
| 5 | Inserter | 13 | Boiler (also heat exchanger) | 21 | Beacon |
| 6 | Drill | 14 | Generator (uses fluid or fuel) | 22 | Turret |
| 7 | Lab | 15 | Reactor | 23 | Wall |
| 24 | Gate | 25 | Radar | 26 | Nest |
| 27 | Tree | 28, 29 | free | 30 | CargoBay |
| 31 | Thruster | 32 | Collector (of asteroid chunks) | | |

- Per surface: chunk map (`BTreeMap<(i32, i32), Chunk>`). A chunk holds the tile ids, the solid
  entity covering each tile, an overlay list of entities that overlap without claiming tiles
  (track), ore kind and amount, the poles centred in it, and the *watches*: who picks from or
  drops to a tile and has to look again when something appears or disappears there.
- Robots, ghosts and loose items at building sites are not entities; they have their own id
  spaces (§19). A train is a list of `Stock` entities, but only the rail crate knows where it is
  (§18).
- Inventories live in one arena per world: `InvId(u32)` -> slot range, a bar, an optional filter
  run, and two waiter list heads, `on_add` and `on_remove` (§6). A *pinned* inventory (input and
  output of a crafter whose recipe is chosen or fixed) keeps an emptied slot reserved for its
  item.
- Automation reaches an entity only through `port.rs` (wants, put, take, what to sleep on), so
  arms, drills and loaders do not know classes.
- `WorldBuilder` builds a world in a given state, for importing and tests. It runs the code that
  player actions run and then puts saved state on top. Order: surfaces with tiles and ore,
  forces, entities, their state, `finish`. Railways want all track first, then crossings,
  signals and stops, then trains. A reference it cannot use is counted, not fatal.

## 5. Tick order

`World::tick` runs twelve stages (`timing::Stage`, also the order in `tp_stats`):

| # | Stage | What happens |
|---|---|---|
| 1 | Actions | Actions stamped for this tick, by `(player, sequence)`. Then power switches told to change, then one commit of all belt edits, after which every machine near an edit finds its targets again |
| 2 | Power | Each network's satisfaction, then every clock advances (§10). Then whoever cares that a clock started, stopped or slowed: beacons, roboport stores |
| 3 | Deadlines | The timing wheel slot in insertion order, then each clock's brownout queue while its head is due (§6). The timer of an arm or a machine only puts it on the wake queue |
| 4 | Belts | Awake lanes, downstream first (§7). Lane waiters whose condition came true join the wake queue |
| 5 | Wake | Arms put off in the last tick, then the wake queue, first in first out: each entity runs one step of its state machine. Entities woken meanwhile are appended and run in the same stage. Then the *late queue*: crafters, drills and labs, as many as were woken until now |
| 6 | Fluids | Heat, boilers, then sources, pumps and sinks, then generators, which pay for this tick and offer for the next (§16) |
| 7 | Circuits | Emitters that were touched are sampled, networks settle, conditions that flipped are applied (§17) |
| 8 | Trains | Per surface: timers, claims, schedules, motion, signals (§18) |
| 9 | Robots | Robots that finish something, then new assignments; their effects on inventories, then on entities (§19) |
| 10 | Combat | Gates for trains that come near, then the combat crate's tick, then its effects: rounds, draw, deaths, nests founded, repairs asked for (§20) |
| 11 | Space | Pods that land, platforms' decisions, motion and asteroids, then trade; their effects in the order the crate gave them (§21). Nothing at all while no platform is under way and no timer is due |
| 12 | Statistics | Pollution and the networks' meters are read into the counters, then every ring whose step is over takes its points (§23) |

Then `now += 1`. Whatever stages 6 to 11 wake runs in the next tick. The order is fixed and part
of the snapshot version. Where the real game's observable timing differs by a tick, we change
the order here, in one place, guided by recorded traces.

**Order within stage 5**, measured on recorded ticks: belts, then arms, then machines.

- Machines see what arms did in the same tick. What machines wake runs in the next tick, other
  machines included.
- An arm that waits for an inventory to change acts one tick after the change, whoever made it
  (`Entities::wake_list_next`). Anything else that waits on one runs in the same stage.
- An arm that waits on a lane acts in the tick in which the belts brought or cleared it.
- Of arms at one belt line the ones that take act before the ones that lay, and one that found no
  room lays in the very tick in which another made it (`BeltNet::gaps_made`). At the mouth of an
  underground belt it is the other way round: who lays there acts first, and room made there is
  used a tick later (10 cells, tick by tick). Which was built first does not matter.
- A craft or mining cycle counts the tick it starts in. The next one starts where it ended, in
  the same step.
- Which of two arms at one store goes first is not known (`tp-import/tests/machines.rs`).

A change of power topology may move a machine to another clock; its jobs are shifted at once
(§10).

**Open differences**

- `circuits.rs` says a power switch flipped by a signal changes at the end of stage 1 of the
  next tick, topology being off limits elsewhere. Stage 9 also applies pending switches
  (`robots.rs`, `stage_robots`), so it changes in the tick of the flip, and robots build and
  remove poles there too. Power runs next either way; only the event is a tick earlier.

## 6. Sleep and wake

An entity that cannot progress registers a waiter on what it is waiting for, then does nothing
until woken:

- inventory `on_add` (something to take) or `on_remove` (room to put)
- a belt lane condition, kept by the belt crate under a token (§7)
- a fluid tap or heat node, kept by the fluid crate (§16)
- a timer

Inventory waiter lists are circular singly linked lists held by their tail, so registering is
O(1), order is first in first out, and nothing allocates. An entity has two links; nearly all
use one, while an arm can wait on source and target at once. A source that changes moves its
whole list onto the world wake queue; a bit per entity keeps it from being queued twice. A wake
is a hint: the entity checks its condition again and may go back to sleep. Waits may be left in
place when an entity moves on for another reason.

**Timing wheel.** Anything whose finish time is computable schedules one event: 4096 one-tick
slots, each a chain of 15-event blocks from one pool, plus an ordered map for later ticks.
Events carry `(EntityId, token)`; the entity keeps its current token, so cancelling is bumping
the token. Robots share the wheel under a reserved entity id with the robot crate's own tokens.

**Clocks.** The world clock (id 0) advances `CLOCK_ONE` every tick. Clock 1 is frozen:
everything electric without a network, and every machine stopped by a circuit condition, is on
it. The other clocks belong to power networks, one per consumer class, and advance by that
class's satisfaction (§10). A brownout slows the clock, so every machine on it slows without
being visited.

**Jobs are deadlines on a clock.** Anything that takes time is `Job { clock, start, end }`,
`end - start` being the work in clock units. It is finished when `clock >= end`; progress is
`(clock - start) / (end - start)`. The next job starts at the previous `end`, so overshoot
carries and a machine faster than one cycle per tick completes several in a loop.

**Where a deadline waits.** A job on a clock at full speed goes on the wheel at the tick it will
finish if nothing changes: with steady power, exactly one event per job. If the clock is short
of `end` when that fires, or was already slow at the start, the job goes to that clock's
*brownout queue*, a heap ordered by `(end, entity)`. After clocks advance, every non-empty queue
pops while `head.end <= clock`. A blackout costs nothing and completion ticks are exact whatever
the satisfaction does. A job on the frozen clock waits nowhere.

Only two things touch a running job: a change to that machine's own speed (rescale what is left,
keeping the fraction), and a move to another clock (shift `start` and `end` by the difference
between the clocks).

## 7. Belts (`tp-belt`)

There is one `BeltNet` per surface. Three layers:

- **Lines.** A line is one lane of one piece, with a length, a speed and a link: to the start of
  another line, into the side of one, or into a splitter.
- **Segments.** Runs of lines with one speed and one exit, cut at `SEG_CAP = 8192` units (32
  tiles). They are rebuilt from lines and invisible to results: behaviour does not depend on
  where a cut falls.
- **`TileBuilder`** derives lines and links from pieces on a tile grid.

A position is the distance from the **start** of a line or segment. (The export counts from the
exit end; `WorldBuilder::line_item` converts.) Items keep `SPACING = 64` units; speeds are at
most 63 units per tick, so at most one item leaves a lane per tick.

**Storage.** A 32-byte segment struct holds the front gap, the start-to-last-item distance, a
hint to the first gap with slack, and the exit. A ring holds 6 bytes per item: the gap to the
item ahead and the payload (item, quality, stack count).

**A tick** advances each awake segment, downstream first. The front item moves by the speed, or
as far as what is ahead allows; past the end it is handed over. If it moved its whole step,
nothing behind changes: O(1). Otherwise the shortfall is absorbed by the first gaps with slack,
amortised O(1). A segment in which nothing moved sleeps until whatever blocks it moves. Exported
items are sometimes closer than `SPACING` (0.24 % of pairs in the first save); such a pair is
accepted, never closes further, and opens normally.

**Two rounds.** The game ends a line at every underground *entrance* and at splitters, nowhere
else, and a queue does not set off as one across those ends. Measured, 1,068 of 1,074 recorded
starts:

- A game line is *active* at the start of a tick if anything in it changed since the start of
  the last one, if it could move when that ended, or if a hand took an item from the line right
  ahead of it (one joint, not further).
- Round one steps the active lines, downstream first. One that cannot move has had its turn.
- Round two steps the lines that slept and were let go in this tick, each once. So a queue at
  rest sets off as one, while a lane still closing up behind it follows a tick later.
- No item moves twice. A splitter input that slept joins round one as soon as an output has room,
  or it would never get its share; it has used its turn only if it moved.

Segments still run on through the entrances. As long as all of one runs or all of it rests the
difference does not exist and costs nothing. Only while its front stands and something behind
moves, or after a hand reached into a lane at rest, is it `UNEVEN`: then one bit per game line
says which are active (`units.rs`), with constant-time answers for the usual cases. Whether a line
slept outlives a rebuild of its segment. In the six starts that do not fit, the item ahead has just
left the recorded area, and the line behind set off with the front instead of a tick later.

**Order.** Depth-first upstream from lanes that end nowhere: a lane, its straight feeder with
everything behind it, then its side feeders by `(entry, line)`. A cycle is cut at its lowest
line that leaves by side entry or splitter, else at its lowest line. The cut holds a one-item
*hand* that is put down after its target has moved, so a full loop rotates.

**Side entry.** The item lands as far past the entry as its step has left, or right behind the
item ahead if that is nearer. Only an item standing there or further on, or one closer behind
than `SPACING`, keeps it out.

**Splitters** have eight lines: inputs 0..4, outputs 4..8, each left half then right half, left
lane then right lane. The two lanes are independent. Per lane a turn alternates outputs and
another alternates inputs; priorities replace the turns; a filter sends matching items to one
side and all others to the other. An item lands `SPLITTER_ENTRY` (51 units) plus the rest of its
step into the output. With an input priority set, an item is squeezed in at the very start of
the output if only that spot is free.

**Geometry** is measured, not guessed: straight 256; curve 295 outer and 106 inner; splitter 179
in and 128 out; underground half 128 plus 256 per tile of buried run, which belongs to the
entrance; side entries at 68 and 189 along the target. All of it is in `geom.rs`, with the
counts that confirm it.

**Machine access.** `peek`, `items`, `take`, `try_insert` and `find_space` are bounded scans of
one segment. `drop_near` leaves an item where a machine drops it: a tick's step further on, not
past the end of the game line, or lined up behind the item ahead, at most 61 units back.
`next_arrival` predicts when an item gets somewhere. `wait` registers a token for
`Item {lo, hi}`, `Space {pos}`, `Moved {pos}` or `Gap {pos, floor}` (room for `drop_near`) and
returns it once, on the first tick at whose end that holds. The world's
token is the entity id with a tag in the top two bits: 0 and 1 for the lanes it takes from, 2
for its drop point.

Waiters are not polled. Each is listed at the segment whose movement can end its wait and has a
tick before which it cannot: an item has so far to come, and a gap can only come along from the
next one upstream or open where a game line starts, as items close up stay close up within a
line. Each list knows its next due tick. Takes and inserts move only the bounds they can affect.

**Holds.** `set_hold` stops a line in place, for belts switched off by a circuit. Its items
stay, nothing enters, the lanes behind fill up and sleep. Machines can still take from it and
insert.

**Watches.** `watch(lines, token)` reports when the set of items on some lines changes, but not
movement within them; `changed` and `arrived` are read after the tick. `run_of` lists the lines
between two junctions, for reading a whole belt.

**Edits** are collected and applied by one `commit` per tick, which rebuilds only the segments
around them and returns items that lost their place.

**Loaders** (`tp-sim/src/belts.rs`) move at most one item per lane and tick between their belt
half and the entity in front, lanes taking turns.

**Open differences**

- Queues at splitters: in recorded motion a queue sometimes moves up one tick later than here.
  The same splitter does it at some times and not at others, so no rule of place explains it
  (`tp-belt/tests/motion.rs`, which allows 3 % of line states to differ and learns the initial
  turns, because the game does not export them).
- Linked belts and lane splitters are treated as plain belts (`tp-sim/src/belts.rs`,
  `piece_kind`).

## 8. Inserters (`tp-sim/src/inserter.rs`)

States: `ToPickup | AtPickup | ToDrop | AtDrop`. A swing is a job; its timer only puts the arm
on the wake queue, so arms act in stage 5, after the belts of that tick have moved.

Targets are resolved when the arm is built, turned, or when anything appears or disappears on
its pickup or drop tile: two lanes of a belt piece, an entity (a berthed carriage included), or
nothing. An arm with nothing to drop to does not pick up.
Ground that swallows what is dropped (`TileProto::swallows`: lava, and the void round a platform)
is a target too, `PIT`: it takes anything, the whole hand in the tick it arrives, and never fills.
Such an arm rests like any other while there is nothing to take. What it throws away counts
nowhere in the statistics, as in the game. When tiles change so that this changes, the arms there
look again. Belts that end over such ground keep their items; dropping by hand and chests taken
away over it are not there yet (the imported save has no case of them).

- **Pick from storage or a machine:** the last item, from the last slot backwards, that the
  filters pass and the target wants. Labs give packs only to other labs.
- **Pick from a belt** (`inserter/hunt.rs`)**:** the hand goes after one item at a time, the lane
  nearer the base first, and takes it when it has caught up with it. It starts on the way back,
  once it is near enough (`HUNT_FROM`). A part-filled hand with nothing to go after leaves
  `FILL_WAIT` ticks after its last pickup.
- **How many:** the hand size, or what a store has room for. A machine that wants any is brought
  a whole hand, and takes all of it, whatever it keeps or a stack holds: of 741 loaded arms at
  machines in the reference save not one stands there with a rest. One with a few crafts' worth of a
  product in it wants none (§9).
- **What is begun is brought** (`port_takes`)**:** a machine may get its fill of an item from elsewhere
  while an arm has part of a hand of it. The arm takes no more of that, but after `FILL_WAIT` it leaves
  and delivers. Only a full output holds it. An arm that kept its hand would never fetch the
  machine what else it lacks, and both would stand for good.
- **A full hand** (`wait_for_full_hand`, the stack arm)**:** it leaves with a full hand only, between
  machines and chests, from a belt and onto one; what does not fill it stays in it (three plates after
  2,600 ticks). For a belt with piles it takes as many whole piles as it holds; measured with a hand of
  five and piles of four, a guess for others (VERIFY). Over bare ground it goes like any other arm,
  and it also waits for a machine that has its fill by now (both VERIFY).
- **Swing:** the longer of turning and extending, less the last tick: a hand is there when at
  most `ARRIVE` steps are left. A half turn goes on the way the hand turned last, and the hand
  comes back the same side: between chests the sides alternate, after an item on a belt it depends
  on where that lay.
- **Power:** a swing takes `energy_per_rotation` for each whole turn and `energy_per_movement` for
  each tile it reaches, counted for the ticks it lasts, so the bit of turn it is spared at the end is
  free (five kinds of arm over ten minutes, to a part in ten thousand). It is spread evenly over the
  swing and set once, when it begins; at rest, or while it lays and gathers items standing still, an
  arm draws only its idle part. Over a belt it draws as on the way home, whatever the hand does; what
  its moves took more or less than that goes on its next swing (`Hunt::owed`).
- **Drop:** into a store what fits, then wait for room. Onto a belt, up to the researched stack per slot, one
  item a tick, on the lane the drop point lies on, right if it lies in the middle. The item
  lines up behind the one ahead, up to 61 units before the drop point; one behind it may be
  closer than `SPACING` (`BeltNet::drop_near`). At the entry of an underground belt an item
  dropped past the mouth comes to lie right at the mouth, however near the next one inside is; only
  an item that lies at the mouth itself is in the way.

**Fuel** (`inserter/fire.rs`), measured on 13 small scenes and tick by tick. An arm whose prototype
burns something has a row beside the others with its fuel slot and the heat of what is lit.

- Only movement costs, by the law above divided by the burner's effectivity; waiting is free. A swing
  is paid for when it starts. A new one comes with what its prototype gives it (`initial_fuel`).
- The next piece is lit when less than 16/15 of one tick's heaviest movement would be left.
- With nothing left to burn it stops where it is, in mid-swing, on the frozen clock, and costs
  nothing. It goes on from there as soon as something is put into its slot.
- With its slot empty (what burns does not count) it brings the first fuel it comes by to itself:
  from a chest the last there is, a hand full, before anything else; from a belt off either lane.
  The hand goes in to its base and out again.
- It gives fuel to whatever takes it, and other arms give it some, by the same rules as for drills.

**New arms.** The hand of one that a player has built stands 0.3 tiles short of its pickup point and
is reached out at once (`tune::NEW_ARM_SHORT`); one that comes with an import does not do this.

**Over bare ground** (`ground.rs`, `inserter/ground.rs`), measured on 2,656 pickups at 1,737 spots
and on 28 spots where something was then built:

- An arm lays one item at its drop point and waits while an item lies in its way, whatever its hand
  size. When the last one is taken it lays the next in the same tick. An item is in the way within
  `ITEM_WIDTH` units on both axes, so two arms can lay side by side on one tile.
- An arm whose pickup tile is bare takes one item a tick, in the tick it is laid if it was waiting;
  of two waiting, the one built last. A part-filled hand leaves after `FILL_WAIT` like over a belt.
- A machine, chest or pole built there: the items go to who builds, or with the robot to storage. A
  belt: they go onto it where they lie. The ground turned into water or lava: they are gone. Over
  lava an arm throws its whole hand; over water, or anything else no item can lie on, it waits. An
  arm taken away leaves its item lying.

A tile has a *pile* only while something lies there or an arm ends there. Piles sit in a table with
free slots, are found through their chunk, and hold an inventory only to wake arms: both arms of a
resting pair sleep and nothing visits the pile. Whether a tile can hold an item is its prototype's
(`TileProto::holds`, from the collision mask). `World::lying_in` lists a chunk's items for a view;
nothing tells a view yet that a list has changed.

A blocked arm waits on up to three things: source (link 0), target (link 1) and its lanes. An
arrival within `ARRIVAL_TIMER` ticks uses the wheel, a later one a lane waiter. Hand size is
`1 + prototype + research`, capped by the player's limit and by a signal. An arm stopped by its
circuit condition still delivers what it holds. The numbers are in `tune.rs`, each marked as
measured on recorded ticks or as a guess (VERIFY). Rendering reads the pose from the swing's
progress between where it began and the point it goes to.

**Open differences**

- Labs and burners with their fill are not brought a hand that was begun: no recording shows the case.
- An export does not say when a part-filled hand last took something, nor which way an arm made its
  last half turn. It is restored as if it had just taken it (`inserter_restore`).
- On bare ground a taker with several items on its tile takes from the last slot, and of two
  givers for one spot the one whose turn comes first lays; neither is recorded. Players cannot drop or pick up yet.

## 9. Machines (`tp-sim`)

**Crafters** (assemblers, furnaces, chemical plants and kin) are
`NoRecipe | WaitIngredients | Crafting | OutputFull | NoPower`, the last meaning out of fuel; an
electric machine without power stays `Crafting` on a clock that stands still. The recipe is
chosen, fixed, or picked from the input. To start, the ingredients must be there, the fluid stock
suffice, and a burner have or light the heat for the whole craft; whether the products will fit
does not matter. Ingredients are consumed at the start; the finish delivers the products and
starts the next craft in the same step. The tick in which a craft ends is paid for in full, power
and pollution: a machine that begins nothing after it goes down to its idle draw one tick later
(`World::crafters_rest`, recorded). `OutputFull` is a machine with a finished craft inside
that does not fit: slots fill to a stack, fluids to `FLUID_OUTPUT_CRAFTS` crafts. The bonus bar
runs along with the craft and pays out a tick after it is full, which may be in mid-craft; if that
does not fit, the craft is `PAUSED`. A rocket silo with all the parts it can use starts nothing
and only shows as full (`crafter/silo.rs`). Long before a machine is full, at as many crafts'
worth of product as it stocks of ingredients, arms bring it nothing more (`crafter_backed_up`).
A machine that picks its recipe from the input is fed longer, until the next craft would not fit.
Output slots grow when a new quality appears. Modules, beacons, quality, research and recipe are
folded into the job length, draw, productivity and quality chance when one of them changes, never
per tick; no effect takes speed or consumption below a fifth. Automation stocks
`Prototypes::tuning`'s overload of each ingredient.

**Drills** mine the tiles they cover in turn, `DRILL_STAY` cycles on each, one job per ore. They
hand over a tick after the cycle ends; one that cannot stands still with the ore inside and the
next cycle paused. Quality makes them wear the ore less, not mine faster.
What is mined has the plain quality before modules. Infinite ore never falls below a fifth of what
it began with, nor below its kind's minimum (`ResourceProto::least`); a chunk keeps what each of
its wells began with (`Surface::well`). Quality modules in a drill improve pieces as in a machine;
without them every piece is plain. At rest a drill draws nothing, where a crafter always draws a
thirtieth of its rate on top. Some ores need a fluid; some yield one, an infinite ore in proportion to what is left.

**Outlets** (`outlet.rs`). Drills give their goods away by themselves, and so does every crafter
whose prototype says where (`CrafterProto::outlet`, from the prototype's place for results; in the
reference save only recyclers have one). An outlet leads onto a belt, into a chest or machine, or onto
bare ground, turns with its machine, and is looked up when something changes in front of it. On a
belt a piece goes onto the lane on whose side the point lies, by the same rule as a drill's or an
arm's; crafters lay piles as high as research allows, always of one kind. The ground takes one piece,
and the next when that is gone. An arm fills a machine up to what it stocks, an outlet to a stack and
four of the largest hands (`port_pour`, `OUTLET_HANDS`). A blocked outlet sleeps on the gap in the
belt, on the store or on the pile, and costs nothing.
Measured on 26 recorded scenes (`crafter/outlet.rs`): what was left inside goes first, the first slot
first, and while that is stuck nothing else of it moves. A craft that ends then offers each kind it
made at once, so a machine gets the kind it wants past an older one that is stuck. This begins only
when the machine has once begun a tick with something inside; until then a store gets all of a craft a
tick after its end, and a belt one piece at its end and the rest from the next tick on.

**Labs** wear down an opened pack of each kind at its own pace; a job runs until the next one is
used up, and the force is credited at its end. What is left of opened packs is kept in 1/2^30.

**Beacons** tell the machines they reach what they add up to, when a beacon or machine comes or
goes, modules change, or power starts or stops. Each gives its modules' sum times its efficiency
times the profile entry for the number of beacons; `extra.own_kind_beacons` count only their own
kind.

**Forces** hold research levels, progress, queue and the bonuses that follow. A player belongs
to a default force unless told otherwise. Actions for another force are refused, and so are
recipes that are not researched. What a machine offers is the same rule, listed by the core in its
detail (`PART_RECIPES`); a screen never works it out from the prototypes.

A machine stopped by a circuit condition keeps the craft it is in, on the frozen clock, and
draws its idle power.

**Open differences**

- Which tile a drill goes to next is not known; here it is the next in row order.
- Whether a new recipe or a new neighbour makes the game look again at what is in front of an outlet is
  not recorded; here a new neighbour does. An export does not say whether a machine has looked.
- Beacons count towards the number on a machine even when empty or without power; the constant
  is in `beacon.rs`, not `tune.rs`.

## 10. Power (`tp-power`)

Networks are connected components of poles. Every pole and member stores its network directly
and a merge relabels the lighter side; a removal re-walks. Each network keeps running totals
that change only on events. All energy is integer micro-joules, rounded once on input, so totals
are exact and independent of update order.

**Classes.** Consumers are `Primary`, `Secondary` (the default) or `Tertiary`
(`extra.priority`). Per tick and network: supply is solar, then generators by priority, then
accumulators. Classes are served in order, and once one goes short nothing is left for those
after it. Tertiary demand is served from generation only, never from accumulators. What is left
charges accumulators, and generators do run to charge them. Satisfaction is
`min(CLOCK_ONE, supply * CLOCK_ONE / demand)` as an integer.

**Clocks.** A network has one clock per class, which advances by that class's satisfaction. The
world gives each an entry in its clock table when it gets a consumer. No machine is visited,
whatever the satisfaction does, and a network whose inputs did not change *rests*: a tick costs
one read.

**Several networks.** A member covered by poles of `k` networks is divided equally between them,
to the micro-joule. Its clock is the mean of theirs, kept once per set of networks and class.

**Wires that make themselves** (`tp-sim/src/power.rs`). A new pole looks at the poles in reach,
the shorter of the two reaches counting, from the nearest outwards. It leaves out one that has
five wires, and one that is wired to a pole it has chosen already; it stops at five. Of two
equally far away the one in the upper cell of 2 x 2 tiles comes first, then the one further left,
in one cell the newer. `World::wires_for` answers this for a pole that is not there yet.
When a pole goes, those it was wired to are taken in pairs, the closest pair first, and wired if
they are in reach of each other, not wired yet, not both wired to a third, and neither has five
wires; copper, red and green each for themselves. This is done before the pole is taken off, so
the network stays the one it is. Nothing but a pole leaves such wires behind. Both rules were read
off recordings of the real game and are held against them (`tp-import/tests/poles.rs`): 7,350 new
poles and 2,660 removals the same wire for wire; with combinators and switches 2,119 of 2,128,
the rest being ties between two sides of one of them. A level of quality gives a pole two tiles of
wire and one tile of area to each side. Wires reach from middle to middle between poles, else from
edge to edge of the tiles.

**Who is supplied.** Whoever has a part of its tiles inside the square round the middle of a pole;
touching it is not enough. The same as in the game in all of 73,648 recorded placements.

**Re-homing.** After a merge, split or pole change the world puts every affected consumer on the
clock it belongs on and shifts its jobs by the difference between the two clocks. It works from
the clock table, not from `Power::drain_rehomed`, which reports only members whose clock *value*
changed and would miss a move to a clock that reads the same.

**Accumulators** of one spec in one network share a pool and so have equal charge. To restore an
export, the builder takes all of them out and puts them back with their charges, so none leaves
with a share of another's.

**Generators.** Ones that use fluid or fuel are run by the fluid stage, which tells the network
what each could give in the next tick and afterwards pays for what was taken. `free_power` on a
surface runs its electric machines on the world clock, without a network.

**Open differences**

- All generators have the same priority (`tp-sim/src/power.rs`, `add_generator(1)`), so the
  crate's tiers are unused.
- Agricultural towers, fusion reactors and their generators, lightning rods and collectors, and
  railgun turrets take no part in a network.
- The game joins the two sides of a switch if both hung on a pole that goes; here they stay apart.
- A pole cannot be put in the place of another, which in the game keeps the wires.

**Meters.** A network adds up what it wanted, got, could have given, stored and gave, exactly,
with a change in constant time and nothing to do while it rests. A member may carry a *tag*, its
kind of machine; per tag the network keeps the rate asked for or offered. What was used by a kind
is worked out only when somebody asks: a shortage is shared alike within a class. `meter` leaves
out what a merge brought in, and `serial` tells a new network from an old one with its number.

**Cost.** Every pole starts a network of its own, so a grown grid leaves far more ended networks,
and clocks that belonged to them, than there are networks. Nothing walks over those rows in a
tick: `Power` keeps the set of networks in use, and those who care for a clock's pace
(`Follower`, `job.rs`) are told of the clocks whose step changed.

## 11. Actions, events, snapshots

`Action { tick, player, seq, kind }` and `Event` have a little-endian encoding, a `u8` tag and
the fields, defined in `tp-sim/src/action.rs` and used unchanged by the FFI and, later, the
network. Pushing refuses an action for a tick that has run, or a sequence number used twice;
everything else is answered by events. A refused action gives `ActionRejected`. `GiveItems`
carries the sequence number of the action it answers, or `NO_SEQ`.

Actions of one tick run by player number, then sequence number, except that those of the host
itself (`HOST`, 65535) come first. With them the host tells what is so in its world and no player
did: `SetObstacles` names tiles on which something stands that the core knows nothing of, or no
longer does, and `OpenSurface` makes a surface by name unless there is one. `OpenLand` and `OpenChunks` are for land that
is made up as one goes (§24). Nothing new is placed
over an obstacle (`Blocked`), by robots neither; they wait until it is gone. What stands there
already stays. Both may be said twice without harm.

*Taken from the land.* What comes of an entity when it is mined is a list of products with a least and a most, like that of a
recipe. `World::give_mined` draws the number with the world's own random numbers, every number of the span as often as the other
(measured, 2000 rocks of two kinds each: both ends come up as often as the middle), so all players see the same.

*Gathering.* `Gather` hands a player all that lies on belts within so far of a place, each piece once: `gather.rs` collects what is
there in whole numbers, takes it from the back of each piece of belt to the front, and gives it as `GiveItems`. A piece on a bend
counts as in the middle of its tile. What is under the ground or inside a splitter's hidden part stays. Only the host sends
it, for it alone knows where a player stands; a player's own game may not.

*Hands and deeds.* A player's hands are outside the core, like their bags. `Handmade` tells it that a recipe was done by
hand so many times; it counts that as made and used, and knows nothing else of it. Some technologies are not for labs but
for something done: so many of a thing made, an ore mined, a machine built (`TechProto::trigger`). `deeds.rs` keeps the
open ones of each force in a list that follows from the research and is not saved. Building and mining look into it when
they happen, what is made is compared with the counters once a second, and a force with none open costs one look at an
empty list.

Tags are allotted by subsystem. The same ranges hold for actions, events, reject reasons,
`EntityData`, `TechEffect` and inventory roles:

| Tags | Subsystem | In use |
|---|---|---|
| 0..39 | world | actions 0..24, events 0..9, rejects 1..6 |
| 40..49 | circuits, copied settings | actions 40..46, event 40 |
| 50..59 | fluids | actions 50 and 51, reject 50 |
| 60..69 | robots | actions 60..65, events 60..63, roles 60 and 61 |
| 70..79 | rail | actions 70..76, events 70..73 |
| 80..89 | world fixes, players' hands | actions 80 to 82, rejects 80 and 81 |
| 90..99 | combat | actions 90..96 (92 to 96 are debug actions), events 90..95, role 90 |
| 100..109 | space | actions 100..109, events 100..107, rejects 100..103, `EntityData` 100..102, role 100 |
| 240, 241 | rejects raised by `tp-ffi` (late, duplicate) | both |

**What a side has seen** (`tp-sim/src/seen.rs`). The core keeps a bit for each chunk, force and surface, and nothing for
land nobody saw. Radars set it inside the tick. Of players the core knows no place, so the host tells it (`See`), and only
the host may: when a player comes into another chunk, never by the tick, and from where the server has them, not from what
a client says. A player sees two chunks beyond their own on each side; measured in the original on an empty surface, where
it made no difference where in the chunk they stood. Spectators see nothing for their side. An import takes what was seen
from `charted.jsonl`; a bundle without it counts all its land as seen by the side of its first player. Nothing in the tick
asks for any of this. Sides that are friends do not share it yet; `Seen::of` is where they would. In an ordinary world
nothing is told: the core knows no land there, and a map has to take it from Minecraft.

**Snapshots.** `World::save` writes a magic number, the number of the stored form, the prototype
tables, every hashed field, pending actions and undrained events, and a hash of all of it. Only the
newest form is ever written. `World::checksum` hashes every sim-visible field in a fixed order.
Pending actions, undrained events and the prototype tables are saved but not in the checksum.
`state_struct!` and `state_enum!` derive save, load and hash from one field list, so a new column
cannot be left out.

**Older worlds.** A world of form 50 (the fourth demo) or any later one opens for ever, with all that
is in it. What a file of an older form lacks is said in a note beside the field's declaration
(`tp_base::form`). The prototype tables of an older world are filled up by `tp-sim/src/older.rs`: a
younger field comes from the rules kept on the computer that opens the world, from the thing of the
same name, never by number; where they do not have it, from the note. The cores of fights, robots and
space then take their copies of the specs from the tables. Whoever has the world decides this for
everybody who plays in it; the log says what came from where, and the next save has it, so it is
never decided again. Files below form 50, newer ones and damaged ones are refused, and stay as they are.

If your branch changes what is stored:

1. Add a name at the end of `forms!` in `tp-base/src/form.rs`. That line is the only place with a
   number, and it only counts once it is on `main`: a line that is there never moves, and yours goes
   behind it when you merge. One name for each branch that lands.
2. Note the change after the field's type, or after the column's name in a list of columns:
   `[since form::X, else v]` for a new field (without `else` in a column list),
   `[was Old, before form::X, |old| ..]` for a changed one, `[gone Old, before form::X]` in front of
   the field that followed one you removed, `[anew, before form::X]` for a value of the rules that was
   wrong. Leave the `VERSION` of the crates alone; `Reader::form()` is there for what is written by hand.
3. Structs of the prototype tables are `rule_struct!` and `rule_enum!`. Their younger fields are
   filled from the kept rules. Two kinds cannot be translated by name if the kept rules have other
   things: bits of a category mask, and places in lists that have no names, such as the specs of
   `tp-combat`, `tp-logi` and `tp-space`. The latter are only taken from rules with the same things.
   A new field in one of those specs gets its note, and its column in `CombatProtos` or `SpaceProtos`
   an `[anew, before form::X]`.
4. If something that stands in the world has to be put right, add a step to `mend` in `older.rs`, by
   the functions an action uses.
5. `TP_BLESS=1 cargo test --profile quick -p tp-ffi` stores the test scenes in your form, in
   `crates/tp-ffi/older/<name>/`: commit them. If your line moved behind others in a merge, delete that
   folder and store it anew. Folders of forms on `main` never change (`verify.sh` looks), for they stand
   for the worlds of players. `every_older_form_opens` fails if a form has no worlds, if its number
   moved, or if one no longer opens, and says which line to change. If a scene comes out different from
   what older forms stored and that is meant, name it in `DIFFERENT` in `older_tests.rs`, with the reason.

A change to the tick alone needs no form, only its line in `DIFFERENT`: with `form::X + 1` if the
files of X, the newest form, come out different too.

Fields, and the chunks of large maps, are serialised side by side on up to eight threads and put
together in their order (`World::copy`), so the bytes are the same whatever the number of threads.

Player inventories stay in Minecraft. Moving items is always: the server takes from the MC
inventory, pushes `PutStack`; or pushes `TakeStack` and applies the resulting `GiveItems` event.
The GUI never writes sim state.

**Sorting.** `Sort` (24) puts the slots of a chest, hub, landing pad (`MAIN`, `TRASH`) or cargo wagon
(`MAIN`) in order. Stacks of one item and quality become full ones and at most one that is not, and
stand by the order of display, then by quality, the plain ones first (`SignalProtos::sort_key`; table 21
has the same order, so that a host can sort what is its own, such as a player's bag). The red limit parts
the slots, and each side is put in order by itself: nothing crosses it. An item goes to slots with a filter
for it before free ones. Only if a filter was set over something else, and nothing else is free, does an item
end up under a filter for another. All this is measured. Nothing is lost or made. Arms that wait for a free
slot look again. A train at a stop does not take it for loading.

## 12. C ABI (`tp-ffi`, version 83)

The core is a passive library. The host owns the clock and calls `tp_tick` 60 times a second
from one dedicated thread. No callbacks into the host. All integers little-endian and packed,
all strings UTF-8 with explicit length. `include/throughput.h` is the contract for threads,
locks and pointers; `src/layout.rs` holds every byte layout. A test compares both, and the mod's
`Layout.java`, constant by constant. Two worlds stand behind the ABI: a `tp_sim::World`, and a
small invented demo world for the bundle path `demo`.

```
u32  tp_abi_version(void)
i32  tp_last_error(u8* buf, u32 cap)
i32  tp_world_from_bundle(const u8* path, u32 len, void** out)
i32  tp_export_assemble(raw, script_output, bundle, u32* watch) // the bundle, from the mod's raw output
i32  tp_world_load(const u8* path, u32 len, void** out)
i32  tp_world_form(const u8* path, u32 len)               // 0: today's, else an older one that opens
i32  tp_world_open(const u8* path, u32 len, void* rules, void** out) // rules: for what an older one lacks
i32  tp_world_told(void* w, u8* buf, u32 cap)             // what it got from them, for the log
i32  tp_world_fresh(void* w, u32 open, void** out)        // its prototypes, nothing built
void tp_world_free(void* w)
i32  tp_world_copy(void* w, void** out)           // what a save holds, now; the caller's own
i32  tp_copy_write(void* copy, const u8* path, u32 len)
void tp_copy_free(void* copy)
i32  tp_tick(void* w)                                   // one tick, then one frame per view
u64  tp_now(void* w)
u64  tp_checksum(void* w)
i32  tp_action_push(void* w, const u8* buf, u32 len)
i32  tp_events_drain(void* w, u8* buf, u32 cap)
i32  tp_view_set(void* w, u32 view, u16 surface, i32 cx, i32 cz, u16 near_radius, u16 item_radius)
i32  tp_frame_acquire(void* w, u32 view, const u8** ptr, u32* len)
i32  tp_query_chunk(void* w, u16 surface, i32 cx, i32 cz, u8* buf, u32 cap)
i32  tp_query_planned(void* w, u16 surface, i32 cx, i32 cz, u8* buf, u32 cap)  // ghosts and marks for removal
i32  tp_query_entity(void* w, u32 entity, u8* buf, u32 cap)
i32  tp_query_force(void* w, u32 force, u8* buf, u32 cap)  // research, recipes open to its hands
i32  tp_query_marks(void* w, u16 surface, i32 cx, i32 cz, u8* buf, u32 cap)
i32  tp_query_marks_of(void* w, const u32* ids, u32 n, u8* buf, u32 cap)
i32  tp_query_wiring(void* w, u32 kind, u32 from, u32 to, u8* buf, u32 cap)  // where `to` takes a wire, and what one from `from` would do there
i32  tp_query_copying(void* w, u32 from, u32 to)  // 1 if what is set on `from` gives `to` anything, 0 if not, negative if one is gone
i32  tp_proto_table(void* w, u32 kind, u8* buf, u32 cap)
i32  tp_player_force(void* w, u16 player)
i32  tp_query_seen(void* w, u8 force, u16 surface, u8* buf, u32 cap)
i32  tp_stats(void* w, u8* buf, u32 cap)
```

**Threads.** `tp_tick` holds the world's write lock for the whole tick, frames included.
`tp_query_*`, `tp_proto_table`, `tp_stats` and `tp_checksum` take the read lock and can wait for
a whole tick. So does `tp_world_copy`, which is all of a save that the world waits for: a copy is
written on any thread, needs no lock and outlives the world. **A render thread calls
`tp_view_set`, `tp_frame_acquire` and `tp_now` and nothing else.** Actions and events have queues of
their own, so neither side waits for a tick. An action stamped tick 0 runs in the next tick.

**Errors.** Zero or more is success, usually a byte count. `TP_E_ARG` -1, `TP_E_SMALL` -2 (pass
a null buffer to ask for the size), `TP_E_NOT_FOUND` -3, `TP_E_IO` -4, `TP_E_FORMAT` -5,
`TP_E_POISONED` -6, `TP_E_STOPPED` -7 (only `tp_export_assemble`, when asked to). A panic never
crosses the boundary. The world it happened in is poisoned: every later call on it returns -6, the
message is kept, and it can only be freed, not saved.

**Frames.** Up to 4 views, each a triple buffer; the acquired pointer stays valid until the next
acquire on that view. A frame is a header, a directory of one *section* per 32x32 chunk in view
(`(2 * near + 1)` squared, empty ones included), and the records:

| Kind | Bytes | Records |
|---|---|---|
| 0 items | 16 | belt items, only within `item_radius`; buried runs are not sent |
| 1 arms | 24 | base, rotation, extension, hand, state |
| 2 anims | 8 | machines: working, progress, status, power |
| 3 robots | 32 | position, end of the leg, movement, cargo, state |
| 4 carriages | 36 | middle, orientation, speed, height, bogies, tilt, colour |
| 5 signals | 8 | state |
| 6 stalls | 8 | belt pieces whose lanes have stood for 30 ticks; within `item_radius` |
| 7 creatures | 28 | body and life, prototype, force, position, movement, facing, state, health, next blow |
| 8 shots | 32 | projectiles in the air: both ends, the ticks they leave and land |
| 9 beams | 24 | shots that hit at once: both ends, the tick they were fired; listed for 15 ticks |
| 10 asteroids, 11 effects | - | places kept free; no records yet |

`near_radius` is cut to 16 chunks and `item_radius` to `near_radius`. A section gives each kind
a version: the low half of the tick in which its records last changed, or in which the chunk
came into view. Equal surface, chunk and version mean equal records, so a renderer rebuilds only
sections whose version moved. The low sixteen flag bits say which kinds will change in the next
tick; flag 65536 says the section is within the item radius. An entity is in the section of its
north-west tile; what flies or rolls is in that of its position. The core reads a lane again
only if its segment is awake or was when last read, and writes only what changed since each of
the three buffers was last written. Velocities are units moved in the last tick, for
extrapolation. The core knows no belt height: an item's `y` is a nominal deck.

*Creatures.* The combat crate notes the chunks inside a view in which a creature came, went,
moved or changed (`Combat::seen`), and only those are read again, so a nest at rest costs nothing.
The notes are a view: they are in no snapshot and no checksum. Health that comes back by itself is
brought up to date every 30 ticks. A body number is used again after a death; the pair of body and
life is not. While one strikes, its record names the tick of its next blow and the ticks from one
to the next, so nothing is written between blows. A shot is in the section it was fired from, or if that is out of view, in the one it
flies to. A reader may skip frames: beams stay listed long enough for it to see each once, by
their tick. The core keeps no trail for creatures of several rings; a reader that wants one lays
the rings along the places it has seen the creature at. Table 22 says of each kind of shot what it
is to look like (`LOOK_*`: a bullet, a ray, a flash, spit, flame, a shell, a rocket, or nothing for
a bite); the importer works that out from what the shot does.

**Chunk query.** 1024 tile ids, then five counted lists: entities (18 bytes, with a `shape` code
for belt curve, underground end, joined sides, or the way a cliff runs), ore, wires (copper, red,
green), track (both ends, their directions and layers, kind), and the colours of the train stops that
were painted; painting one is an `EntityChanged`. Wires and track that touch
several chunks are listed by each. The chunk with the older end of a wire draws it. When a wire
comes or goes with a pole or anything else that has wires, those it led to in other chunks are
told as changed (`World::rewired`), so a host that reads a chunk again only when something in it is
named is never left with a wire that is gone. Positions are those of the footprint on its tiles, except for
trees and all that is inert: trees, rocks and the rims of craters stand off the grid, and are told
as they stand. The world keeps the ways of its cliffs in a table of their own (`World::cliffs`), read when a chunk is asked for and by nothing
in the tick. The code of a cliff also says at which of its ends no other carries on: looked up then, too, and
when one is taken away, which is told as a change of the two beside it.

**Entity query.** A head (class, state, progress, a class-independent status), the inventories
with their slots, and a list of facts `{key, unit, value i64}`. The unit says how to print a
value, so one generic screen can show any class and a new fact does not change the layout. Then
come *parts* `{tag, length, bytes}` for settings and state too rich for a fact; a reader skips
tags it does not know (`parts.rs`).

**What was seen.** `tp_query_seen` gives the chunks of a surface that a force has seen, all that a map may
show it: a bit for each, in regions of 32 by 32 chunks, those without any left out (136 bytes a region).
**Marks query.** What the Alt view shows (section 15) of the machines whose north-west tile lies in a chunk, eight bytes
a mark: where it goes, what it is, its quality. Trains are asked for by id. A tick waits for readers that are inside, and
this is asked again and again, so a chunk is read in goes of at most `BUDGET`, with the lock let go in between, and under
it things are only copied. In every chunk of the big imported factory (28,366, on a busy ten-core machine, the best of five) half the goes took under
1.2 us, 99.9 % under 18 and the longest 42; the fullest chunk took 14 goes and 93 us in all. The answer begins with a sum
over the rest, so a reader knows one that has not changed before it looks into it. It is a view: nothing of it is in a
snapshot or a checksum, and nothing in the tick keeps it.

**Open differences**

- Nothing announces that a circuit stopped or released a belt; its shape bit `0x8000` is seen
  only when the chunk is read again (`layout.rs`, `SHAPE_STOPPED`).

## 13. Export bundle

Written by `exporter/` through the game's scripting API into `local/export/<name>/`: `.json`
documents and `.jsonl` files with one object per line. **`exporter/FORMAT.md` is the only
description of the fields.** What the rest of the system relies on:

- Positions are integers in 1/256 tile. Energy is joules, speeds tiles per tick.
- Belt pieces write every transport line with its length and items, positions counted from the
  exit end. The reported links describe merged runs; `belt_neighbours` is piece to piece.
- Entities are ordered by unit number; those without one come last, by position.
- All state is read at the start of one tick.

Format 3 only adds to format 2: combat numbers (`combat.json`), space numbers (`space.json`),
cargo pods, platform requests, unit groups, and more in `forces.jsonl` and `platforms.jsonl`.
The importer and `check_bundle.py` read both. The space half goes into the world (§21).

A trace (`run_export.sh --trace`) records chosen entities tick by tick instead, for comparing
behaviour.

**Importing** is general: `tp-import` turns any bundle into a world through the `Sink` trait and
`WorldBuilder`, and nothing is specific to one save. It reports every entity, item and piece of
state it could not place. `tp-cli check-world` then compares the world with the bundle and tests
replay, snapshots, item conservation, robots, trains and space travel. An imported world starts at tick 0 and
takes the export's tick as its random seed. Live after import: belts, inserters, crafters,
drills, labs, chests, poles, accumulators, research, robots with their requests and ghosts,
railways, and space: platforms and what is on and around them, silos, landing pads and pods.

**Open differences**

- Not imported yet, though the world supports them: fluid contents and heat, mirrored machines,
  reactor fuel, signal wires, combinators and circuit settings, power switches, circuit wait
  conditions of trains (`tp-import/src/load.rs`, the calls to `wait`).
- Every surface is imported with `free_power`, so imported networks supply nobody. The note it
  prints, that generators are not simulated, is out of date.

## 14. Art

One Python generator (`art/`, standard library plus Pillow) builds every model
and texture from code, so the look stays coherent and nothing is hand-copied.

- **Mood:** heavy industry after years of hard use. Dieselpunk, not
  steampunk: desolate, dark, rusted iron, oil and soot. Machines are hard,
  heavy and plausible: bolted plate, cast housings, I-beams, pipe runs,
  exhaust stacks, grilles, cable looms, poured footings. Nothing whimsical,
  nothing shiny, no brass ornament, no oversized gears, no toy proportions.
- **Density:** 16 px per block, the same as Minecraft. Boxes on a 1/16 grid.
- **Palette (ours):** dark cast iron and oiled gunmetal for structure; rust in
  three depths; weathered, chipped industrial paint for panels in drab olive,
  dull ochre and grey-green; soot black around anything that burns; stained
  concrete; dull, dirty glass. Low saturation and a dark value range, so the
  only bright points are fire, molten metal and small amber indicator lamps.
- **Weathering is part of every material**, painted deterministically: rust
  streaks under bolts and seams, oil stains at the base and under moving
  parts, chipped edges on paint, soot above exhausts and fireboxes, dust on
  flat tops. Surfaces get their texture from plate seams, rivet rows and wear,
  never from flat fills or clean outlines.
- **Shading:** light from the top-left, darker lower courses, one restrained
  highlight tone on edges (never white), no gradients, no anti-aliasing.
- **Tiers** are marked by a band of chipped enamel in a fixed place on the
  machine. The tier colours are the mod's own code and live in exactly one
  table in the generator's palette module; nothing else names a tier hue.
- **Ground:** dry and desolate: cracked earth, sparse dead grass, dust,
  oil-stained concrete. Trees and rocks are drab and sparse-looking.
- **Readable by function:** a drill is an auger in an open steel gantry; a
  first-tier furnace is a squat, soot-blackened brick kiln with a glowing
  firebox; an assembler is an enclosed press with access hatches and a drive
  housing; an inserter is a jointed hydraulic arm on a turntable; a belt is a
  slatted conveyor between steel rails. The shape says what it does, the band
  says which tier.
- **Format:** `tpmodel` JSON per entity: footprint in tiles, texture reference,
  and parts. Each part is a list of boxes `{from, to, faces{dir: [u0,v0,u1,v1]}}`
  in pixels from the footprint's north-west bottom corner, and is either static
  (baked into the chunk mesh) or animated `{kind: spin|swing|slide, pivot,
  axis, driver}` (drawn per frame from the frame's `Arm` and `Anim` records).
- Items get a 16x16 icon each.
- An item that can be put down is, wherever it is not a picture in a menu, a small one of what
  it becomes (`HeldModel`): in either hand, in the hands of others, lying on the ground, in a
  frame. It is made of the same drawing, at rest, once for each item, and goes through
  Minecraft's own drawing of items, so shader packs have it too. It takes no more of the view
  than one of Minecraft's blocks; what is long lies across. On the ground only its
  120 largest faces are left, and from eight blocks off it is its picture again; in a frame it
  has those 120 from five blocks off. A guest's game knows nothing of the factory, and there the item's name says what it
  becomes. Menus never make one. Seeds and floors stay pictures.
- All pictures of blocks, the game's and ours, share one sheet on the graphics chip. It stays within
  8192 by 8192 (340 MB with the smaller copies for what is far off), and `BlockSheetTest` fails when
  a drawing takes it over: the next step is twice that. `art/build.py` cuts off what no face of a
  model looks at, in steps of 16 texels. A wider rim round every picture, for smoothing at a slant,
  comes with the game's own settings: with "Fabulous" the sheet is 16384 by 8192 and takes 680 MB.
  Where a graphics chip takes no sheet as large as a setting asks for, as one that takes 8192 at most
  with "Fabulous", the rims get narrower and the log says so (`SheetSize`); without that the game would not start. It narrows rims and nothing
  else: if the pictures do not fit even then, as with a large texture pack on a small chip, it does not.
- Creatures have a sheet of their own, `textures/creature`, 4096 by 2048 with every setting (`CreatureSheet`):
  they are drawn by `Herd` and never as part of the ground, and so leave the blocks their room. Creatures
  are what walks, what has others in a row behind it, and the last of a row; `art/build.py` puts their
  pictures there. Worms, nests and what is left of the dead stand on the ground and stay with the blocks.
  Nothing but `Herd` can draw a creature, in the gallery too.

## 15. Mod

Nothing in Minecraft holds factory state. Everything it stores about the factory can be made
again from the core.

**Blocks.** One block (`throughput:part`) stands wherever a machine is solid. `Volume` takes
this from the boxes of the machine's model, in quarters of a block, up to ten blocks high; parts
that swing out do not count. Every tile of the footprint has at least a quarter block, so it
answers to the machine. The block state holds only that fill and a colour tone for maps and
distant terrain. Its block model asks the client's static cache what covers the tile and emits
that tile's slice of the machine's mesh, so static geometry rides the normal chunk mesher (and
Sodium). Ore is a block of its own, and so is ground that people have laid.

**Items.** One item (`throughput:item`) with components naming the sim item and its quality.
Nothing is registered per item. Display names come from the export's `locale.json`, are kept
beside the save, and never ship.

**Surfaces.** Sim surface `n` is the dimension `throughput:surface_n`, from a fixed pool of 16.
`WorldSync` has one operation: compare a Minecraft chunk with the sim and fix what differs.
Entity events mark chunks, and so does loading one. `throughput:gallery` shows every model
without a core.

**Natural ground.** Water, lava, soil and rock are Minecraft's own blocks. They follow from the
core's tiles by rule and are never stored in the core, so a chunk comes out the same whichever is
made first, on any machine:

- `Ground` says what each kind of tile is made of: a mix of blocks, what lies under it, what grows
  on it, its biome. A tile whose name it does not know goes by the core's ground code. The code
  alone decides what is wet, so a name can never make land of a lake. What people lay (`Laid`) is
  the one block of ours, drawn by the rule for floors, and has the sky of its planet. In a mix the
  shares lie in the order given, like heights on a map: the first and last kinds in patches, those
  between them in thin bands. So one kind can carry the ground and another drift across it.
- `Planet` is the character of a surface: its rock, its shores and beds, its wild land.
- `Relief` works out, once per sim chunk and from it and its eight neighbours, how far each tile is
  from the shore and so how deep a lake is. It is immutable and cached in `SimHost`; an action that
  changes tiles drops nine of them.
- `Terrain` turns that into blocks and lays whole sections at a time. Below y=48 every section is a
  single block, which costs next to nothing to keep, send and light. The height maps are the
  game's own work: writing them along with the blocks was tried, came out wrong in some chunks
  after digging and building, and was taken out. In two runs each a view took 4.8 to 6.9 s with
  it and 5.9 to 9.3 s without, so there may be a second or two to win.

*Cost*, in the game as a player has it, view of 32 chunks, huel, on a shared ten-core machine
(`scripts/README.md`, "Loading times"). Until all is drawn: over the base 6.1 to 9.3 s, where the
one-block sheet before it took 10.5 to 12.5 s; over wild land 5.9 to 8.6 s against 13.5 to 15.9 s.
Laying a chunk takes 0.1 to 0.3 ms, its light 0.27 ms at the base and 0.65 ms over wild land, where half
the view is lake: the game lights water block by block. On the disk a chunk takes about 650 bytes
packed, never over 1.8 KB in what was looked at, so it stays within the 4 KB the game gives each.

*Height.* Everything the core knows is flat, because all of it can be built on. Beyond the edge of
what the core knows, hills up to 32 blocks and seas begin; building there is refused by the mod.

*Lakes* are 1 to 14 blocks deep (lava 3), and their level is y=64, the ground's. Shores wander by at
most half a tile, always to the side of the land: a tile the core calls land never holds water.
Nothing flows: water is laid without ticks. A block of water that a bucket, a sponge or a
broken block leaves empty is noted where the server changes it (`ServerLevelMixin`) and filled
again within the tick. What a player builds in a lake stays. Along laid ground a shore runs
straight, as at a quay.

*What was laid.* Each chunk remembers the tile ids it was laid by (`GroundMark`, an attachment). When the
core changes a tile, only the ground of that tile is laid again, so digging and building elsewhere
in the chunk stays. A chunk without that mark, or from other rules (`Terrain.VERSION`), is laid
anew as a whole. Above the ground, `WorldSync` removes only its own blocks.

*Sky.* Each surface has a dimension type, a clock and a timeline of its own, written by
`scripts/worlds.py`. `Clocks` keeps the clock at the core's time of day, so solar panels and the sun
agree. Light, fog, water colour, rain and sound come from the biomes. No creature of the game's
appears by itself.

*Far land.* Distant Horizons makes land far away in two passes. The first never asks our generator: it takes
the height from the density in the level's `RandomState`, and fills with water what lies below
`getSeaLevel`. The game gives a generator without noise a density of 0, so every planet began as a sea down
to the bedrock, and the furthest pieces stay as the first pass left them. `FarLand` answers for our levels, and
only if that mod is there: solid up to the ground, air above, one biome for the planet; in space no sea. What
is far away is then level ground, without its lakes and hills, until the second pass, which does ask us. None
of that mod's code is called; `RandomStateMixin` changes what the game makes for a `SimChunkGenerator` and
nothing else. `FarLandClientTest` (`-Pfar=`) looks at it, with that mod (`-Pmods=<jar>`) and without.

*Far colours.* That mod, and every map, sees only blocks, so a block of a machine or a tree carries one of 48 tones (`Look`).
The art build measures what each model shows from above, a crown from the side, over all the looks it has, and writes the tones and
who has which to `tones.json` (`art/tones.py`). It fails if a model is far from the nearest tone; then `--gather` finds new ones.

*Under water* far ground fades into the picture of the sky. Iris, while no shader pack is on, cancels that
picture before it is cleared, so the far bed of a lake was black. `UnderWater` has the game fill it with the
fog's colour, as it does itself inside lava, on our planets and only in that case (`LevelRendererMixin`).

*Weather* is one for the whole server, and the game has every level under a sky move it on by a
tick. Ours do not (`Weather`, `ServerLevelMixin`): they follow it, with light rain on the green
planets and in the fens, none elsewhere, and no thunder, whose dark hides a factory. Everything
else the server has only one of, time and traders among them, is moved on by the overworld alone.

*Fish* have their place in the core on the surface of the water, where their block stands; it has no
body. The mesh is drawn from there, a block and a half down or just off the bed (`Swimmer`).

**Blocks of the player's in a factory world.** Any block can be put beside, around and over the
factory, and the ground can be dug. All of it is the world's own and is saved with it; the core only
hears where a tile is no longer free (`SetObstacles`).

- `Obstacles` says what stands in the way: a block with a body, no higher ones than the two above the
  ground for the core. Grass, water, torches and carpets give way, and fall as items if they would.
  A player's machine also needs room up to its top. Client and server ask the same function, so the
  outline turns red where the server would refuse.
- The core is told when such a block comes or goes, by the hook that sees every change, and once more
  about the footprint just before each build. A chunk that loads tells what stands in it, so the two
  agree again after a crash. Where nobody builds with blocks nothing is told, and nothing polls.
- `WorldSync` puts a machine's blocks right if something takes them (a command, an explosion), and
  leaves alone what is not its own. If a machine comes where a block stands all the same, the two lowest
  levels give way and drop; what is higher, a roof, stays. Ore under a block comes back with the
  ground. A machine built over a hole closes it at the top.

**The start of a world.** The rules (prototypes) are the player's own, from their own game, and none come with the mod.
When a factory file is opened or started, `RuleBook` keeps its rules beside the game (`throughput/rules`): as a world
with nothing built, and if it was an export, as an export with nothing in it, which later versions can read too. The file
opened last counts. From then on every new world, of either kind, begins by them with nothing built, before anybody joins.

- *Asleep.* Such a core does nothing until the first action reaches it: its thread is parked, the server's part returns at
  once, and nothing is saved. A world in which nobody builds holds nothing of the mod.
- *Its own rules.* With the first save a world has its rules for good, and in `rules.json` where they are from. Others
  opened on the same computer later count for new worlds only. Whoever joins a server plays by the server's.
- *What is known.* Nothing in a Survival world. In a Creative one every technology that opens something (`TechProto::opens`),
  whether the file knows it or not, and none that only makes things faster or richer: all can be built, and runs at its plain
  speed. The copy of a save knows exactly what the save does.
  The original's own `research_all_technologies` gives bonuses too, one level of each technology that has no last one. Measured in 2.1.28
  on a new side: mining +30 %, laboratories +250 % speed and +10 % productivity, robots +370 % speed and 3 more to carry, hands of
  ordinary arms 3 and of bulk arms 11 more, belts 3 more to a stack, 10 % on 18 recipes. Ours leaves those out on purpose; the
  cheat console and the map editor were not tried.
- *Without rules* no core runs. The first time on a computer the player is told what to do, and `/throughput` says it
  again. That command is open to everybody and tells in a few lines what one can do here. The owner of a world may
  `start` and `open` without cheats as long as nothing has been built. `SimHost.file` says in plain words why a name is
  not that of a factory file.

**Survival.** Nobody is given anything. Six things are made at a crafting table (`data/throughput/recipe`): the first drill,
furnace, belts, arm, chest and assembler. The rest comes from hands and machines.

- *Goods of both worlds* (`Exchange`): iron and copper ingots are plates, cobblestone is stone, logs are wood, coal is coal,
  one for one. They are taken wherever the factory's own are. Out of the factory, in an ordinary world, a player gets
  Minecraft's. A stack that carries anything of its own (a name, an enchantment) is left alone.
- *By hand* (`Handiwork`, `HandScreen`, key H or the gear in the inventory). The server makes it, at the speed of the
  factory's clock, out of what the player carries; parts that are missing are made first. A job takes everything when it
  is begun and holds it, gives each thing when it is done and the rest at the end or when it is left. What is held is in
  the save as a debt to the player (`Ledger`), so neither leaving nor a crash loses it. `Handiwork` knows nothing of
  Minecraft and is tested by itself; the client uses the same plan to show what there is enough for.
- *Research without a lab*: see "Hands and deeds", §11. The screen of the hands names the next two.

**The flat world.** A kind of world of its own among those Minecraft offers ("Factorio Flat"): level, without an edge, the ore,
water, woods, cliffs, rocks and nests made up by the core (§24), nothing built.

- *Whose it is.* `FactoryLand`. The overworld itself is the core's first surface, with the core's day. Its generator
  (`SimChunkGenerator` with `land`) holds what was set on the screen for it (`LandScreen`, behind "Customize"); the seed is
  the world's. Without rules it is a meadow until `/throughput start`. Minecraft would call an overworld that is not its own
  experimental and ask for a backup at every opening; `WorldDimensionsMixin` answers for ours, as Fabric does for levels that mods add.
- *How it opens.* Minecraft asks for its chunks as in any factory world. What the core has not opened yet it still
  tells as it will be, on the thread that asks, and `WorldSync` has it opened (`OpenChunks`) once the chunk is there. So nobody waits
  for a tick, and no tick for the land.
- *What one begins with* (`FactoryLand.OUTFIT`): 4 burner drills, 4 stone furnaces, 10 burner arms, 100 belts, 2 wooden
  chests, 50 coal, 50 iron plates, once for each player, not in Creative.
- *Living there*. Goods that Minecraft has too are Minecraft's in the hand (`Exchange`): seven pairs, among them logs, stone and raw ore, so there is a
  crafting table, a pickaxe and a torch. No animals come and nothing to eat grows, so nobody gets hungry (`FactoryLand.feed`), as in the original.
- *Digging by hand* (`Dig`, `BlockStateMixin`): ore lies on the ground, so one digs at the ground under it; a bare hand has a piece in two
  seconds, a pickaxe is quicker, whatever block the ground is made of. The core has it counted (`SetOre`); the ground stays until the
  tile is used up. Not uranium or oil, and not in Creative. So it is in every land of the core's own, imported ones too.
- *Finding ore* is left to the eye and the map, as in the original: nobody is told of it unasked. `Sites.fields` answers here as in Minecraft's own hills, from the same generator that
  the core opens the land with (`FactoryLand`). What lies in a lake is left out, and so is, on the way to the nearest, what is mined out.

**Machines in an ordinary world.** A factory needs no world of its own.

- *Sheets.* The core is flat, the overworld is not. So a level of an ordinary dimension on which
  something was built is a surface of the core, a sheet, named `<dimension>@<y>`, y being where its machines
  stand. `minecraft:overworld@71` and `@72` are two surfaces that know nothing of each other. A sheet is
  opened by the first build on it (`OpenSurface`), and which there are follows from the core's names
  alone; nothing else is saved. Tiles are where they are in a factory world: two blocks each, counted from 0, 0.
- *Uneven ground.* A machine stands level, on what the player points at. Every block of its footprint must
  be free up to its top; what is below may have gaps. Belts, wires and pipes stay on their sheet. Slopes
  that carry a belt from one to the next come later, as data of the core.
- *Who is told what.* The core knows an ordinary world only where somebody builds: the footprint, before
  each build, and changes at the level of a sheet. It has no tiles there. One sheet's tall machine is an
  obstacle to the sheet above it.
- *Unloaded chunks.* The core runs on, as everywhere: a factory nobody is near still works. Its blocks are put
  right when the chunk loads.
- *Bodies.* Nobody is built over (`Bodies`), in any world. Where another player stands a build is refused, and the outline
  is red; belts and track, which one walks onto, are in nobody's way. The builder is set out beside the machine: it lies
  about the block they point at, so a refusal would meet anyone who looks down. The same is done for whoever stands where
  a robot builds, animals too, when the core says that something was built. Robots do not wait for a player as they do
  for a block: the core would have to be told of every step anybody takes.
- *Sun.* Here Minecraft's clock leads: the sheet's day is set to it (`SetDay`), at first and whenever
  it is off by a hundredth, as after a night slept through. Without a sky there is no sun, and none in the end.
- *Fields of ore* lie at the surface of the overworld, as in a factory world, in land that is made from now
  on; explored land stays as it is, and so do Minecraft's own veins. Where they are, their shape and amounts come
  from the generator of the core (`tp-land`, `nat.Land`), counted from where a player starts. `Sites` fits
  them into Minecraft's land: a patch lies at the place nearest to its own, up to 62 tiles off, that is dry,
  fairly even (most of it within 14 blocks of one height) and not close to a structure on the ground; if there is
  none it is not there. Fields do not touch. Of two kinds the one that comes later in `Land.Ore` gives way, and two
  of one kind each keep to their side of the middle between them. So a place depends on few others and
  on the seed alone, whatever is explored first and by whomever. The four of the start are always
  there, moved as far as they must be. `SitesTest` holds that, and at least 80 % of the generator's density on land.
- *A field's ground* is laid by a feature (`FieldFeature`), chunk by chunk, in a step that Minecraft leaves empty,
  so nothing else comes out in other places. The ore and 5 tiles round it are level; from there the land goes
  back to what it was within 32 blocks. Rivers stay.
- *A field's blocks* (`FieldBlock`) are the ground itself: what it looks like below, which ore, how much, in 32 steps.
  They need no core. A drill's area is told from them (`SetOre`), each tile with its own ore and amount, for a well its
  share of the usual yield, and `Lode` looks further down only where there is no field. From then on the core counts; a
  tile used up (`OreGone`, which says what ore it was) becomes the bare ground, or when its chunk loads next (`Spent`). Uranium and oil take a drill.
- *Wells of oil* lie in a ring of gravel, on which no tree grows: there is room for a pumpjack, and one sees them from above.
- *Finding one* is left to the eye and the map, as in the original: no message names ore, its direction or how far it is. `/throughput field`,
  which only a development environment has, tells our tests where the nearest iron, copper, coal and stone lie, past
  those that are mined out as far as loaded land shows it. Uranium and oil take cheats: they are to be found. Land nobody has
  asked about takes some milliseconds a field to look into, so that is done on a background thread. `Sites.fields` gives the
  fields of an area with kind, middle, size and amount, for a map; which of them somebody has been near is for the map to know.
  Who comes into such land in Survival for the first time is told in one line which key makes machines by hand.
- *Digging a field by hand* (`Dig`) puts a piece into the bag and takes one unit from the tile; the block stays, and with the last unit
  the whole tile becomes bare ground. If the core has the tile, it counts (`SetOre`). If not, the blocks do, without anything
  saved: a tile goes down a step with the chance of one in the units between the two steps, so on the whole it gives
  what it holds. With the wrong tool nothing is gained or lost. In Creative a block goes at once, and its share with it: that is
  how one clears ground. Blasts, pistons, endermen, the wither and the dragon leave a field alone.
  All four blocks of a tile have ore or none has: a river's bank does not cut one, and trunks put no dirt under
  themselves there (`cannot_replace_below_tree_trunk`).
- *Drills* off a field mine what lies below them. When one is built, the server looks down its area to the bottom of the
  world, takes the ore there is most of (iron, copper or coal), and tells the core (`SetOre`), 60 to a block. A
  tile worked out turns its ore blocks to stone. Where there is no ore a drill brings up stone.
- *Pumps* draw from Minecraft's water. Before a pump is built or turned, the server looks at the tile it draws
  from (`Shore`): still water from edge to edge, at most three blocks down, nothing solid above it. It tells the
  core of that one tile (`SetTiles`), all the core ever knows of tiles there; the client looks the same way for
  its outline. The water is not used up, and a pump goes on if somebody takes it away later.
- *Drawing.* Chunk meshes ask for the sheet at their own height. Belts, arms and other moving things are
  drawn for the sheet nearest to the player only.
- *Multiplayer.* Nothing of this is known to a client alone, and all of it reaches the core as actions of
  the host with a tick, so a replica stays the same.
- *Cost without use.* The hook on a changed block is one look at a table that is empty. No sheet, no work.
  Whoever builds up a mountain opens many sheets, so what runs every tick (sun, belts, lamps) visits only
  surfaces with an entity on them (`Entities::surfaces_in_use`, which follows from the entities and is not
  saved). One left empty again costs under a nanosecond a tick. The time of its belts stands still until
  something is built there.
- *Beginning.* `/throughput start` is refused where a factory stands already, for it would throw that away, and
  like `open` in a world whose factory could not be read.
- *Creative inventory.* `Goods` is what a player can pick from: the groups, rows and order of the player's own
  Factorio (`Protos.places`, made at import; what the original hides or only a cursor holds is not in it), and
  the qualities. Each group is a tab in Minecraft's creative screen. Tabs must exist before a world is open, so
  nine are registered (`CreativeTab`) and named, given a picture and filled when a factory begins; empty ones
  the game hides itself. More groups than that end up in the last. Without groups in the rules all is one tab,
  what can be placed first. Our own tabs start a new row for each kind, have the field of the game's search tab
  (click, the chat key, or Ctrl+F; it looks through all groups) and, where there are several qualities, a
  button for each left of the plate (`Shelf`, `CreativeModeInventoryScreenMixin`). The game's tabs and those of
  other mods stay as they are, and the game's own search finds our things too. Better qualities carry their
  marks in every slot. The list on key B takes from the same `Goods`. Whoever plays from another computer is
  sent `Goods` with its names on joining (`GoodsPayload`), and forgets it on leaving.

**`SimHost`** (server) owns the native world, its tick thread and the action queue. It drains
events once per server tick, checks reach and force, stamps player and sequence, and saves the core
beside the Minecraft world. If the core fails, its clock stops, items on their way are refunded, and
the last good save is kept. A save that this version cannot read is left alone: no factory runs,
whoever joins is told why, and none can be opened in that world, for it would be saved over the old
one.

**A world of an older version** (`SimHost.resume`, `Keeping`). It is opened with the rules of `RuleBook`, made
anew from the export beside them if they are of an older form themselves. Before the first save in today's form
all files beside the factory are copied to `throughput/form-<number>`, first under another name and then in one
step; if that cannot be done, or the disk has no room for it, nothing is saved and whoever plays is told. There is
one such folder for each form: another takes its place only if the world went back to the older version in between.
Whoever joins is told once where it lies and that it may be deleted. A `players.json` or `names.json` that cannot
be read is copied to `<name>.damaged` and told of, as the next save writes a new one.

**The mod's first name** (`OldName`; the word stands there and in `scripts/rename.py`, nowhere else). Until the fifth demo
the mod was called otherwise, and worlds, settings and hosts from then still say so.
- *Names in a world* (blocks, items, lands, biomes, clocks, recipes) are read under both names in one place, where Minecraft
  makes any `a:b` (`IdentifierMixin`), and written under today's as the game saves them. Nothing is gone through on opening.
- *Folders in a world* get today's name when it is opened, once it is locked and before anything of its lands is read
  (`WorldOpenFlowsMixin`; on a server at `SERVER_STARTING`), after `Keeping` has copied an older factory. Each is one step of
  the disk, and what is left to do is seen from the folders themselves, so a game that is killed in between goes on at the
  next opening. If one cannot be renamed the world stays shut and says why. If both are there today's counts and the other
  is left alone.
- *Files beside the game* (`config`, the rules, where Factorio is) are copied, not moved, if there are none of today's name yet.
  Keys in `options.txt` are read under the old name where there is none under the new, and the old lines are written again.
- *Both jars at once*: the game does not start and names the file to take out (`BesideOld`), for both would register the same.
  Not by `breaks` in `fabric.mod.json`: the loader then advises to replace the new one (seen with 0.20.1).
- *Host and guest* tell each other the interface's number before the game compares blocks (`VersionPayload`, `Meeting`). If
  they differ, or one says nothing because it is from before, the guest reads who has to change which file.
- There is no way back: a world saved by a version with the new name does not open rightly in one with the old.

**Saving.** On the server thread a save only takes a copy, in the same moment as Minecraft saves the
players. `Saver` writes it on a thread of its own: core, names and players beside the good files,
flushed to the disk, and renamed once all three are there. One save at a time and one copy in
memory: the next one waits. Leaving the world and `/save-all flush` wait for the disk. If it fails
(a full disk), what was written is taken away, the last good save stays, and whoever plays is told:
in the chat and, for those who have left, by a toast.
How long the copy takes hangs on free processors: on a crowded Mac (load 62 to 120) 544 ms in the middle and 996 at worst with
one thread, 168 and 348 with two, 70 and 201 with four, 56 and 240 with eight, so it uses eight. One save of 332 ms in a measured
game was likely that; it is not proven. A save never skips its turn: the players' bags would be newer than the factory.

**Ledger.** Items a player puts in are taken before the action is pushed and held under its
sequence number. A rejection returns them, what did not fit comes back as `GiveItems`, and
silence once the tick has run means accepted. Nothing else gives a player items.

**`SimClient`** is the only thing rendering and screens talk to. In single-player it reads the
same native world; in multiplayer it will read a replica fed by the action stream. No client
thread that draws waits for the core: entity details are fetched by a reader thread for entities
somebody looks at, statistics are published by the tick thread, and chunk reads happen on
meshing threads or in the background.

**Screens.** All machines have one frame, `SimScreen`: what the player carries on a plate at the
left, the machine at its right, or below each other where the window is narrow. At the top of the
machine's plate stand its name, small buttons for its other pages and the cross; below them the
state as a dot and a word, the same as in the line one sees when looking at it (`Interaction.hud`),
and a live picture of the machine (`MachinePicture`, drawn as in the world). A screen only lays
out what is special (`main`, with `Ui`): the frame measures it, grows with the window, makes the
picture smaller, and scrolls what is still too much. An inventory a screen forgets is put below
the rest, so that no slot can vanish; `ScreensClientTest` holds the slots on the screen of one
machine of each kind against the core's (`tp-cli showroom` builds that field). The look is
Minecraft's: `Grey` draws plates, slots and buttons. `Facts` turns facts into words; the core's
numbers for networks, tracks and places are never shown.

A screen shows the sim as it is, and nothing moves until the sim has moved it. A setting is sent
as an action made from the newest answer of the core, one at a time (`edit`, `change`), and
`SimHost.push` lets through what the player may touch. Every class without a screen of its own
gets `MachineScreen`, built from status, inventories and facts; a new one is one more case in
`SimScreens`. Requests are laid out by `Wanted`, for chests and hubs, orders by `OrdersPage`,
for trains and platforms, and whatever is chosen from a list by `Picker`, with the groups and rows
of the prototypes (`TABLE_PLACES`) and the names of the player's own export.

**The toolbar** is Minecraft's own and part of the bag; ours are only wishes laid over it (`docs/TOOLBAR.md`).
A player has ten rows of nine places, kept with them on the server (`Rows`) and sent to nobody else; the server
lays the bag out when a row is taken in hand, by changing places two at a time (`Bag`). Whoever takes an item from
a player's hand does it through `PlayerPurse`, which tells the toolbar when a slot is used up. The core knows nothing of it.

**Before one builds** (`Beyond`, `Hologram`, `OreLabel`). What reaches beyond a machine's own ground is in the machine table that
the core hands out at the start (`Protos.Around`): the tiles an arm takes from and puts down on, how far a piece goes under the
ground, and grounds, each with a kind (`AREA_*`: supplied with power, robots carry, robots build, a beacon's, a gun's, a drill's) and a
reach. The client shows them for what is in hand and for what is looked at, and with a pole or something that needs power in hand
those of the poles round about too, put together so that no tile counts twice (`Cells`). That is found anew only when the player
comes into another chunk of the core, another thing is in hand or something was built, and aside, as is the shape of a thing first taken in hand:
in a large factory it takes milliseconds, and no tick or picture waits for it. Such grounds fill the picture, so where several kinds lie over
one another one sheet is drawn, in the colour they have together (`Beyond.sheet`). With nothing of ours in hand and none
looked at, all of it is one comparison a tick. Which two ends under the ground belong together, `Dive` asks by the core's rule. The second end
of a pipe turns to a first that has none yet (`Dive.toward`), until one turns it by hand. All
of it is the client's own and reaches the server in no way.
- *How much is to be seen* of what is in hand (`Placing.presence`): all while one looks for a place, less of something large
  while one walks, nothing while one digs or runs.
- *Nobody is built in.* `Bodies` finds who stands where something is to go, oneself included. The client says so; the server decides.
- *Reach.* To machines a player's arm is half as long again as twice Minecraft's (`Reach`), for both sides the same.

**Gathering by hand** (`Gathering`, `GatherPayload`). The key that picks blocks picks when it is let go within 4 ticks and gathers while
it is held longer. The client then says every second tick that it is; the server, which knows where the player is, tells the
core (`Gather`, §11), once a tick at most, and lets them pick up what lies on the ground as far round. With no free slot nothing is
gathered. Where there is no factory the key is Minecraft's alone.
Measured in the original: all that is within one tile of the character's middle, on both lanes of a belt and on the ground, comes in a
single tick, and again every tick; nothing from further off; nothing at all with a full bag. So it is a circle of one tile here too. Six
of the core's ticks from one time to the next let nothing pass on the fastest belt, which goes less than a tile meanwhile.

**The small map** (`client/map`) lies at the top right, north up, a dot to a tile and every tile the same whole number of the
window's pixels. Beside it Minecraft's own marks of effects move to the left, and its notices come in below. It is the client's own and reaches the server in no way.

- *What it shows.* Of the factory's own worlds only chunks that the player's side has seen (`SimClient.seen`): ground, ore and machines in
  colours of ours, made from the blocks of the ground, darker and greyer, and the tones of the models, lighter: never more than 256 of them.
  An ore has the colour its drawing on the ground is known by, stronger (`Colours.ORES`): the mean of the drawing was brown for iron and for copper.
  Round each field runs a darker rim one tile wide, lighter only for coal. `ColoursTest` holds every ore against every ground and every other ore, also
  as eyes without red or green see them. An ore of another mod keeps the mean of its model and has no rim. A well is one tile, so
  a mark of five tiles is drawn there, with a ring (`Colours.WELLS`), as long as nothing is built on it. Rocks,
  cliffs and ruins keep their tone, and a tree is a green crown three tiles wide, so that a wood shows as one. Other land stays dark, whatever is there. In an ordinary world it takes what the game has loaded, in the colours of the game's own maps, and
  keeps it for the session. The player is a white arrow, others a blue one, if they are not hidden from sight.
- *What it costs.* A thread of its own asks for a chunk when an event told of a change, else once a minute, four a tick at most and
  none before the last four are answered; what was seen is asked for once a second. In an ordinary world nothing tells of a change:
  one sim chunk a tick, the oldest first, on the client's thread. One texture of 384 by 384 dots holds the chunks round the player, each where
  its number falls, so walking writes only the chunks that come into sight and a frame draws one picture.
- *When it is there.* Not under a screen, with the game's own figures (F3) or without its interface (F1); switched by a key that is free at first; off
  from the start beside another mod with such a map. In a very small window only the buttons are left.
- *What a guest does not have.* A guest's game holds no core, so whatever is read from it is missing: research, its page, its button and the strip.
  Statistics are asked of the server and are the same for all.
- *Buttons* (`Buttons`) stand below it in one ordered list. A button presses its key, and one whose key does not exist is left out.
  The order is from memory of the original, not checked.
- *Research* (`ResearchScreen`, on Y, for T is the game's chat) is the page a lab has on a plate of its own, from anywhere. A strip below the
  map (`Strip`) says what is being researched and how far it is, asked for once a second, and leads there too.
- `FreeMouse`, on the key left of the 1, frees the mouse for map and buttons while the game goes on; the wheel then brings the map closer.
- *Ore of ordinary worlds* needs nothing of its own: fields are blocks at the surface with a colour on maps, so they show where the
  game has loaded them and nobody learns of others.
- *Open:* other players on a server are known only as far as the game tells of them.

**The big map** (`BigMap`, on M; `docs/MAP.md` has the plan) shows all that one's side has seen, over the whole window.

- *One store for both maps* (`Chart`), a byte a tile, one for each world. What is in the window is read first, from the middle outwards, then
  the rest of that world; between two chunks the reader rests, for a tick of the core waits for whoever reads.
- *The picture* (`Pages`) is cut into squares of 256 by 256 dots. A dot is a tile, or from further away a square of up to 32 by 32, in which what was
  built weighs three times as much as the land. The last 128 squares are kept.
- *What the pointer is on* (`Pointed`): a machine with what it makes and does, in the words of its menu; ore with this tile and the whole field.
- *The world behind it* is not drawn while it is open (`GameRendererMixin`).
- *A guest* has no core to ask: they see the land they have been near, and a sentence that says so.

**Trees, rocks, ore and wells** are laid by rule as `art/field/README.md` says. A tree is a few whole faces in the
mesh of the chunk its trunk stands in, turned and sized by its place (`WildModel`). The art's simpler tree for
far off is not used: in the densest forest it saved 5% of the vertices and nothing measurable on the
graphics chip, and cost ten meshes a second in flight. Ore is a drawing on the ground in six steps, joined within a
game chunk (`OreField`). Lumps stand on it up to 32 blocks from the player (`Distance`), and not where something is built.
A rock is drawn like a tree and wears one of a few looks by its place (`Wild`, which both sides read). One bumps into
what is drawn: `art/build.py` works out from model and texture how high each look stands over every quarter of a block
(`heights`), and a block of the footprint is as high as the rock over it if that covers a third of it (`Volume`).
Of a tree the same goes for its trunk, whose boxes are enough to tell. A tree stands where the core has it, up to half a tile
off the middle of its tiles, only held back so far that its trunk stays on them, as no other blocks are its own
(`Wild.stray`). A rock goes half the way.

**Cliffs and what others left.** Which piece a cliff takes and how it is turned is one rule for both sides (`Cliff`), tested
against the art's own answers. A piece fills 4 by 4 tiles where the core knows of 2 by 1, so a cliff also gets those tiles
of its cell that nothing else has (`Tiles.cliffs`): one bumps into them, and pointing at any of them means the cliff. A piece
of a crater's rim lies off the grid and may reach into the next chunk of the core, so on a planet with craters the server
asks for the rims of the eight chunks around too. Ruins and the crashed ship stand like trees, by quarters or halves of a turn.
For all of these the art gives the blocks as a table (`Solid`), roofs too: under one the ground is left as it is, and one
walks through. The drawn rock of a cliff hangs over further than its table where two pieces meet, so the art build closes the
blocks from which somebody on foot would look into it (`art/standing.py`). No far version is used for any of them. A chunk's mesh keeps positions up to 8 blocks outside of the chunk,
so what stands in several of the game's chunks is drawn by each of them as far as it lies over it (`WildModel.share`).

*Ore that dwindles.* The core sends an event when a tile is used up, none when it has less: every
drill at work would send them without end. So the client looks at its cached chunks with ore again in turn, one every
five ticks, in the background (`StaticCache.dwindle`), and meshes a game chunk again only if a tile in it is
drawn a step poorer. It reads the amounts through `SimClient.fresh`, like all else. A replica for
multiplayer has them itself; a client without a replica would have to be sent them by its server.

**Moving things** are drawn by `DynamicRenderer` from the frame, near the camera only, in two
batches (item sprites and moving parts). `SectionFrame` mirrors the core's sections and copies
only records that changed.

**Creatures and shots** move on the graphics chip. `Herd` keeps one record for each creature and
writes a chunk's again only when its version moved; legs, jaws and the turn of the body follow from
the record and the clock in `herd.vsh`. Each sort has a near and a far mesh, switched for whole
chunks at 56 blocks, so all of a sort are one or two draws. What the core does not say the client
remembers for each creature in view (`Herd.Walkers`): how far it is through its stride, and which
way it is seen to face, as it turns at once in the core. `Shots` writes a shot once, with the tick
it leaves and the ticks it takes; `shot.vsh` flies it and hides it when it is over. A shot leaves
from the `muzzle` of the turret that stands where it starts, or else from the face of the foremost end of what aims, after its tilt and
about the point it turns on; one that does not aim shoots from the rim of what it has on top. What is as large as a nest is hit on its near side.
Its picture is `textures/block/effect/<name>.png` (without one it is a plain stripe); `<name>-muzzle.png` is shown
where it leaves, `<name>-hit.png` where it lands, `<name>-cloud.png` flies with it and swells, and `death.png` where a creature dies. The frame forgets a shot
when it lands, so `Shots.Volley` keeps these until they are over. How wide, how long, how many ticks to a moment and
which give their own light are the tables at the top of `Shots`, as `art/field/README.md` ("Effects") states them.
A creature that dies (`CreatureDied`) leaves one record that
`herd.vsh` plays for 30 ticks: its legs give way, then the ground takes it.
The core stops a creature's box at a wall, and that box is far smaller than the model. So each model is
set back by a length of its own (`HerdMesh.MOUTH`): the mouth is about in the middle of the piece it
bites, not the head behind it. It turns about its place, and its legs walk as it does. The meshes of all creatures are
made as the models are read, and the first frame of a world draws one of each and one shot, unseen, so
that no pipeline is made in the middle of a first fight.

**Wires by hand** (`client/Wiring.java`). A key (J) takes a wire in hand, copper first, and each further press the next kind; Q or another
slot puts it away. It is no item and lies over what is in the slot, as something held for as long as one uses it; the three wire items do the same
while they are held. What is behind it is then not in the hand for anybody (`Placing.held`, `Flooring.held`): no shape before one builds, no areas, no
arms, no ore's name, nothing turned or built. What one picks takes the wire's place. A click begins at the end pointed at, the next lays a wire there and goes on from it, or cuts the one
that is there and lets go, as the original does. Copper laid to a switch lets go too. The same end again and empty ground do nothing; Q lets go of the end,
and of the wire the next time. What can be where is asked of the core for the pair of ends looked at (`SimClient.wiring`), on the thread
that reads details, and a click made before the answer waits for it. `WireGuide` draws the ends, the wires of that kind that hang at them,
the new one, and how far it goes. `Wiring` knows of the camera in one method only (`aim`), so that a map can point at things in
its own way. What takes red and green was measured for everything one can put down (`World::wire_sides`, `tests/wires.rs` of `tp-import`). Two
differences are left: a gate has an end of its own, where the wall beside it would have it there, and some twenty rare things take a wire
that take none there. Wires end where the art says (`attach`: `in_red`, `out_green`, `wire_west` and so on), each colour at its own clamp.

**Settings from one machine to others** (`tp-sim/settings.rs`, `client/CopySettings.java`). `World::settings(id)` reads what a player has set on
an entity as a list of `Setting`, and `give_setting` puts one of these on another through the same setters as the menus. Whatever has to
carry settings goes by these two; a copy is the first of them. The action names both machines and not the settings
(`CopySettings { from, to }`), so what counts is how the first is set at the tick this is done, and two players who copy at once end the
same everywhere. `World::goes_over` alone says what goes from which kind to which; `tp_query_copying` asks it beforehand, so that one sees
it before the click. Measured from every kind to every other (`tests/copying.rs` of `tp-import`):

- what both have goes over whole: recipe where the other can make it, bar, filters, requests, priorities, a stop's name and limit;
- of circuit settings the one condition that switches on and off goes to everything that has one, the rest only to its like;
- a machine's recipe becomes an arm's list, and in a requester or buffer chest an order for half a minute of its work (or as many
  seconds as the recipe says, `RecipeProto::order_seconds`), at least one piece's worth, cut to what the chest holds;
- modules do not go over, nor what is inside.

While the key is held (V alone) a right click takes the settings and the left button gives them, to every machine the crosshair passes
while it is down. Neither button does anything else meanwhile. `WireGuide` draws the outlines.

**Three wires side by side** (`Wires.java`). On a pole copper hangs at the tip, red at the arm below it and green lower still, each at an insulator that
is drawn there; `assets/throughput/wires.json` names these points for the poles, the substation and the switch, in the model's pixels. A pole
that has a kind's insulators on two opposite sides uses the one that faces the other pole, unless the wire passes the mast anyhow. Red sags deeper than copper and green deeper
than red, so that from the top they are always in this order: one can tell them apart by the place alone. The colours differ in how light they are,
green being the lightest. At a machine without clamps red and green end on top of it, a little apart. It is as many corners as before.

**The Alt view.** A key of ours (left Alt, Option on a Mac, to be changed in Minecraft's controls) lays what machines are set
to over the picture, and takes it away again. It is the client's own and reaches the server in no way.

- *When it asks* (`AltView`). Off, nothing is asked, kept or drawn. On, a thread of its own asks for the 7 by 7 sim chunks
  round the camera: at once when an event told of a change in one, else the nearest nine twice a second and the rest every
  four seconds, as nothing announces what comes and goes in chests, tanks and turrets. At most a hundred a second, five at
  a time, and none before the last five are answered: on a slow computer the marks get older, not the belts slower.
- *What it draws* (`AltMarks`, `AltIcons`). One buffer and one draw to a chunk, written again only when its answer changed.
  The graphics chip turns the pictures to the camera, sizes them and lets them fade, so a frame costs the draws and
  nothing by machine. Carriages are the exception: their few marks are copied each frame to where the renderer draws them.
- *Size.* A machine's icon is about 0.6 of its shorter side, for a large one less, and is held between 2 and 13 % of the
  picture's height. Each picture goes by its own size: it fades from 1.1 % and is gone at 0.6 %. So modules, arms and belts
  vanish long before what a foundry makes, and a dense base seen from far off has no carpet over it.
- *What hides it.* The marks are drawn when the world is finished, before the hand (`GameRendererMixin`), and are tested
  against the world's depth as if they were on the near side of their machine: it does not hide them, and what stands
  before it does.
- *What it shows.* Recipes with their quality, and modules in a row below; what a drill digs; filters of arms (struck
  through if they name what is left alone), splitters, pumps, storage chests, wagons and asteroid collectors; the side a
  splitter prefers; the way of buried belts, loaders and arms; what is in chests, wagons, tanks and at the ends of buried pipes, of
  many things the four there is most of; what requesting and buffer chests ask for, instead of what is in them; ammunition; what a
  combinator reckons, and with what; where pipes join a machine, the fluid that its recipe has there and a blue arrow in or out; icon and text of display panels; the names of train stops; better quality of any of these as
  violet diamonds at the picture's lower left, one for each step and as in the menus, and a machine's own beside its icon. Not
  as bars: by those the item icons themselves tell a fast belt from a slow one.
- *Joints of pipes* lie on the edge of the machine, low, and unlike its other marks it hides those on its far side: else nobody
  could tell which side they are on. A drill shows them only where a fluid is wanted, pipes, tanks and pumps never.
- *Not sure.* Taken from memory of the original, not looked up: whether it shows the ore under a drill, the arrows of
  arms without being told to in its settings, science packs in labs, fuel in boilers, reactors and engines, the requests of hubs and landing pads, the
  item in a rocket, and a requester's contents beside its requests. Of these we show the ore and
  the arrows of arms and leave the rest out. It has one mark for the quality of anything placed; we have it only on
  machines that show something else too. The core keeps no filters of loaders, so none are shown.

**Track** is laid by `TrackKit` as `art/field/TRACK.md` says: each kind of piece is made once for each
turn and height when the models are bound, and a chunk's mesh only takes those with an offset. The
tiles under a piece (`TrackPath.mark`) are worked out once for each shape. A carriage is drawn on the
chord between its joints, its frames turned to the line; the core sends the angles and the tilt.

**Open differences**

- The renderer does not use sections yet. It reads through `nat/Frame.java`, a stopgap that lays
  all sections end to end each time, and rebuilds everything every frame.
- `SimHost.forceOf` puts every player on force 0, saying the core does not name its forces;
  table 20 now does. Force 0 is right for the present save.
- `SimHost.push` accepts world actions only, none of the tags from 40 up.
- Of what people lay, the lab floors and the tutorial grid have no art and are the plain ground
  block (`Ground.MADE`); coloured refined concrete is drawn without its colour.
- Liquid under foundation and ice platform is not one block lower, as their art would like
  (`art/field/README.md`): a lake has one level, and a bank a block high could not be climbed.
- In an ordinary world: no steps between sheets, no way yet to turn Minecraft's items into the factory's
  or back, and an ore block of Minecraft's dug by hand under a drill is still counted, as is water taken from a pump.
- Lake beds next to land made later keep their depth, so they meet it in a wall, not a slope.

## 16. Fluids (`tp-fluid`)

A **segment** is a maximal set of connected nodes sharing one volume: `amount`, `capacity`, one
fluid id (none when empty) and one temperature. Nothing flows inside it, so pipes cost nothing
per tick. Every fluid box of an entity is a node. Segments merge on build and are re-walked on
removal. Connecting two segments with different fluids or filters is refused. A split divides
contents by capacity, rounded down, with leftovers handed out one each in a fixed order;
removing a node takes its share out. A segment longer than the extent limit neither gives nor
accepts.

A machine's fluid port is a **tap** on a node. `take` and `put` act at once. A tap that cannot
proceed waits for an amount (`rise`) or for room (`fall`). Each list keeps the smallest
requirement of its waiters, so a trickle does not wake everyone.

**What passes between a machine and a pipe** (`share.rs`, measured on recorded machines). For
each connection and tick, 0.8 of the box's size times how full the pipe is, but no more than 0.8
of the room in the box; the other way round for a box that empties; never less than 0.1. A machine
says with `set_stock` how large its box is: `FLUID_INPUT_CRAFTS` = 4 crafts for what it uses, three
crafts or its own volume for what it makes. While there is enough it fills up at every craft, with
as much as would have passed since it last did, or since the pipe last stood empty (full, for one that
empties), whichever is later; and nothing runs per tick. (It has to be every craft. Filled up only when
a craft was lacking, the refineries of the reference save that need of what they make ran in fits, and
made a tenth less in ten minutes.) When a pipe runs short, or full, the machines at it get their parts in
**rounds**:

- A segment has its round when `now % 8 == id % 8`, for the eight ticks together. Nothing about it
  is saved: which segments are due follows from who waits, and a world loaded in the middle of a
  round goes on the same.
- If all may draw more than there is, each gets the same part of what it may draw, in whole
  numbers; what rounding leaves goes one each to the lowest ids.
- What comes into an empty pipe is divided from the tick it came: a round two ticks later gives two
  ticks' worth. The first to ask would otherwise take a burst that all of them should live on.
- A segment without waiters, or with nothing to divide, has no round. A dry pipe sleeps until
  something comes.
- Eight ticks at once could make a small pipe swing. The smallest that both shares and flows in
  the real save holds 2,000 with one machine at it, and moves by a thousandth. So there is one
  length for all.

Some machines have boxes that are themselves a piece of the pipe (`NodePlan::through`: those of an
electromagnetic plant, whose connections let fluid pass). Such a box keeps nothing apart
(`Stock::pipe`): a craft takes its fluid out of the pipe at once, and starts only if all of it is there,
wherever in the pipe that is; it ends only when the pipe has room for all it makes. The importer
leaves what the save shows in such a box where it is, in the pipe.

Machines that touch without a pipe between them share a segment as large as one craft
(`opening_volume`), since the game passes a craft's worth in three ticks there.
What an offshore pump draws counts as made.

A machine that uses two fluids asks for both at once, so that it does not stand in line for the one
while the other goes to its neighbours.

**A pump** (`narrowed`) moves no more in a tick than its rate, than 0.8 of its box (400) times how full the
pipe is that it draws from, and than the same times how empty the pipe is that it fills; at least 0.1.
Measured on ten that ran in the reference save. At a berthed fluid wagon its rate is the only limit: in
a recording wagons empty and fill at full rate to the end. The 0.1 is taken over from machines (VERIFY).

Pumps, sources and sinks are visited per tick, only while active: sources, then pumps, then
sinks, each by ascending id. Pumps follow their power clock. The temperature is kept with an
exact remainder, so inflows mix the same in any order.

**Heat** is a separate graph of nodes that store energy. Only connections that carried
something, or whose ends changed, are visited. Transfer is bounded so that the graph always
comes to rest.

**In the world** (`plumbing.rs`, `steam.rs`, `heat.rs`): `plumb` makes an entity's nodes, joins
what its connection points face, and hands out taps; `lift` undoes it. Building, removing,
turning, mirroring and changing a recipe are made of these two. A crafter's boxes exist only
while its recipe uses them, and it works from a small stock of its own. A boiler burns fuel only
for the fluid it makes. Boilers on one pipe run get equal parts for equal needs before any of
them runs. A generator offers what its own part of the segment allows, and rests at full offer
while its network needs none. A reactor's fuel item is a job on the world clock; its output
changes when it or a neighbour starts or stops. A berthed fluid wagon is a node joined to the
pumps that face it.

**Flushing.** `Flush` (51) throws the fluid of a box away, or with `all` that of everything it is
joined to; box 255 is every box of the entity. The box is numbered as in the entity query. What a
crafter or drill keeps behind the box goes with it, or it would pour out again. The filter of a pipe
stays. The statistics do not count it. A box the recipe has no use for does not exist:
`NotSupported`.

**Cost.** Boilers, turbines and heat connections at work are visited in every tick, since each
moves something in each; there is nothing about them that could rest. So their visit is kept
cheap: neighbours in a bank share the answer to the same question (`Bank`), what the boilers of
a pipe want together is summed up by segment and not sorted, a machine reads its segment through
`Fluids::level`, which never measures it, and 128-bit divisions are taken only for numbers that
need them. A change of temperature looks for sleeping connections only at a node that has one.
Rounds cost by the machines that wait at a pipe with something to divide, an eighth of them a tick.

**Open differences**

- 134 of 2,386 recorded input boxes are larger than four crafts: some recipes multiply theirs, and
  one machine's own volume is larger. Ours are four crafts for all.

## 17. Circuits (`tp-circuit`)

A **connector** is a place on an entity that takes red and green wires. Connectors joined by one
colour form a network. Values are sparse vectors of `(SignalId, i32)` sorted by id, with
wrapping sums. Signal ids are dense, in display order times quality rank
(`tp-sim/src/signals.rs`), so every peer has the same ones.

**Timing.** Outputs set before the tick's circuit stage, and combinator outputs computed in the
previous tick, are what networks show in this tick. Combinators whose inputs changed compute
from that; their output shows one tick later. Conditions are tested on this tick's values. So
each combinator adds one tick.

**Cost.** Only networks whose sum changed are touched, and only what depends on a changed signal
is woken. Readers are told only when a condition's truth or a watched value changes.

**In the world** (`circuits.rs`): an entity gets an `Attach` row when it is first wired or given
settings. Settings count only while it has a wire. Emitters are sampled only when something
touched them: storage waits on its own inventory, an arm reports after its own step, belts
through watches, accumulators once per grid when their percentage changes, roboports and
logistic chests when their network's contents change. A condition that flips acts from the next
tick. It can stop arms, crafters, drills, pumps, belts, lamps, speakers, switches, train stops
and rail signals. Signals can also set an arm's filters and hand size and a splitter's
priorities.

**By hand** (`wire_view.rs`). `World::wire_places` says at which part of its tiles an entity takes a wire of a kind: a combinator
takes in at its back half and gives out at its front, a power switch has a left and a right for copper, everything else is one
place. `World::wire_between` says of two such ends whether a wire can be there, is there or would be too long. It is the rule
the actions go by, asked and not done, so what a player is shown is what happens; a test puts every end to every other. Wires are asked
for as laid or as cut, never as the other way round, and saying what is so already is no error: two players who click the same ends
in one tick end with the same wire. A wire that is refused leaves nothing behind.

**Open differences**

- Settings that are kept but not acted on (`tp-sim/src/control.rs`): machines reporting
  contents, fuel, ingredients, work or finished crafts; drills reporting ore; signals that set a
  recipe or requests.
- A train stop puts nothing on its wires and does not take its limit or priority from them
  (`rail_links.rs`, `SEAM`).

## 18. Rail (`tp-rail`)

**Track.** Pieces are edges between joints; the crate knows a length and two joint positions, no
geometry (that is `tp-sim/src/rail_geom.rs`). A joint has two sides, and an end continues only
to the opposite side. Runs without a junction or signal form a **section**; a section seen in
one direction is the node of the routing graph. Sections not separated by a signal form a
**block**. Track crossing at grade is declared by the caller and joins blocks. A signal facing
one way makes its joint one-way. Edits wait for `commit`, which the tick calls first.

**Motion.** Only moving trains are visited. A train knows how far it may go (its *authority*),
pulls while it need not brake for the end of it, claims more when it would have to, and otherwise
brakes. In a tick of pulling, friction and air act on the speed it has, then the pull is added. It
brakes when no more is left than `v² / 2b` and a 32nd of a tile, `b` being its brakes and its
friction (research counts for the brakes only); before a signal one tick's way earlier. From then
on it loses `v² / 2d` in every tick, `d` being what is left, until it is there or the end moves. So
it stops exactly at the signal or stop. One that leaves its place finds its way in one tick and
moves from the next. Measured tick by tick on 39 runs of the real game.

**Claims.** A block may be claimed when empty and unclaimed. A normal signal needs the next
block; a chain signal every block up to and including the one behind the next normal signal. A
train may claim a block it is still in only if its tail will be out first. A refused train waits
on that block, longest-waiting first. Signal states follow from this and are recomputed only
near a change.

**Routing** is A* over sections: length plus penalties, every open stop of the name being a
goal. Searches are budgeted by nodes per tick. Trains re-path on departure, when a stop closes
or fills, and at intervals while held at a signal. Penalties come from the prototype data.

**Schedules** have records, wait conditions (an "or" of "and" groups) and interrupts. The crate
answers conditions about time and stops; the world answers those about cargo, fuel and circuits.
Trains that are not moving sleep on a block, a stop name, a timer or a `touch`.

**Held trains.** A train whose wait is over but whose next stop has no place stays where it is.
From then on arms and pumps leave its wagons alone, and those in mid-swing keep what they hold
(measured: `train-no-room-*`). When a place becomes free, the held train nearest to that stop gets
it, one tick later. A train that has set off keeps its place at the stop until its end is off the
track there (six stops of the reference save: 316 to 318 ticks). Near is meant in a straight line: a train 48 tiles away with 424 tiles of
track before it goes before one with 284 tiles of track. How long they have waited and which was
built first does not matter (measured on 21 set-ups of two or three trains with one engine; for
long trains we measure from the head, which is a guess).

**In the world** (`rail*.rs`): one `Rail` per surface. While a train stands at a stop, or at
rest in manual mode, its carriages on ground-level track are *berthed*: their tiles name them,
so arms, drills, loaders and pumps find them like chests. An engine burns its full power while the
train gets faster, at top speed the share that holds it there, and nothing in braking, at rest or
facing backwards; all that pull give the same share (measured on 9 trains). Trains can be parted behind a carriage and joined with those that touch their ends. The
rail crate's clock runs `EPOCH` (2^32) ticks ahead of the world's, so that restored trains can
have been waiting since before tick 0.

**Colour.** A stop and each carriage may have a colour of their own, `0xRRGGBB` or none, set by
`SetColour` (76). It is state (saved and in the checksum) and decides nothing.

**Two lines.** The state follows `point_on`, a cubic with the measured ends and lengths. A carriage
is *shown* on the line the track is drawn along, `shown_on`: integers taken from
`art/field/track.json`, read by share of the distance, at most 18/256 tile beside the other. Only
`World::carriage` and `visit_carriages` use it, so no state, checksum or snapshot depends on it.
A view also has the track's angle at both joints, for the bogies, and the carriage's tilt.
Berths, coupling, snapping a placed carriage, level crossings and the tiles under track keep
`point_on`. Measured on the real factory, giving them the shown line too would change none of its
18,648 berth tiles and 124 crossings, and one to three tiles under 841 of its 28,078 pieces, which
decides what may be built beside a curve; it would need a new snapshot version for that.

**Open differences**

- The importer leaves the colours of stops and locomotives behind, and a train does not take the
  colour of the stop it goes to.
- The importer rounds a carriage's air resistance to 1/65536, a thousandth too much for a
  locomotive: up to 0.1 % of speed, seen only on fuels too weak for the top speed.
- A block is free once a train's last joint and 3 tiles are out of it. In the game that was 3 ticks
  sooner at 25 tiles per second; one place measured.
- A researched braking bonus applies to every train of the world, not to those of the force
  (`rail.rs`, `set_braking`).
- Nobody can ride or drive yet: passenger and damage conditions have fixed answers (`rail.rs`,
  `Conditions::check`).

## 19. Logistic robots (`tp-logi`)

A network is the set of active roboports of a force whose logistic areas touch. Points (chests,
trash) report absolute contents; requesters post an **order** when contents plus what is on the
way fall short.

**Dispatch.** Each tick each network serves a bounded number of orders, oldest first. One that
was served goes to the end of the line, so chests that ask take turns; buffer chests come after
all others. An order that lacks a source or storage waits in a heap per item and costs nothing.
The source is chosen by class, then distance; the robot among all without
work: at home, on their way there or to charge, or at the pads, when it fills up first. Of those
nearer than the nearest port with a robot at home the one that is out longest goes, else one of
that port; with nobody at home, the nearest. One that carries is never booked ahead. A robot books a full load at the chest that gives even where less
lies, and takes what has come in by then. Every choice is the minimum of a total order ending in
an id, so wake order never matters. All of this is measured in the original (`bench/`, the scenes
`robots-*`).

**Doors.** A roboport's door takes 17 ticks to open and stays open for 15 after the last robot
asked for it; a robot takes 17 to rise out of it or to sink in. A robot that sets out from home
is off after 34 ticks, or after 17 through an open door. The port holds two times for that and
nothing ticks; a robot at the door is on a leg of no length.

**Robots are records, not entities.** A leg is one timer and the renderer interpolates. Energy
is charged per leg in closed form. Robots below a fifth of their battery divert to charge, however
near the goal is, queue at an approach distance, which uses what staying up uses, and take pads
first in first out; a charge is a deadline on the roboport's clock. A delivery uses
the space actually free on arrival and carries leftovers to storage.

The crate owns no timers and no inventories. It returns `Wake` requests and `Effect`s; the world
applies all item movements of a stage first, then what may add or remove entities.

**In the world** (`robots.rs`, `construct.rs`, `extras.rs`): a logistic chest sleeps on its own
inventory and reports what changed when woken. Ghosts, entities marked for removal and loose
items at sites are jobs; a finished one runs the same `build` or `mine` a player action does. A
roboport with an energy store lives off it and starts with a tenth of it: an empty store takes the port out of its network
until it holds the restart level, and robots charge at full speed while it is active. A port
without a store follows its power clock and leaves its network on the frozen one.

**What is planned** (`construct.rs`, `carried.rs`, `client/Plans.java`, `client/PlanHand.java`). A ghost belongs to a side, not to a
player. Beside its place and kind it brings along whether it is mirrored, its settings as a list of `Setting` (section 15) and its wires
(`Carried`). `ghost_settled` hands these over to whatever is built there of its kind, by a robot or by a player, through the same setters
as the menus; what cannot be had any more is left out. A wire between two ghosts is noted at both. When one is built, the other's note names
what stands there now, and the wire is laid once both stand; a ghost that is taken back takes its notes with it. A pole built from a ghost has
the copper wires it had and does not look for others. What was destroyed leaves all this to its ghost, if its side has that
researched (`SetRebuild`); an older world gets it for its turrets, of which it was known before.

`tp_query_planned` tells the ghosts and marks that touch a chunk, and the event `PlansChanged` that there are others, once for a chunk and
tick however many they are. A ghost without material is no work for anyone: neither tick nor frame looks at it. The client asks for a chunk
when it comes near and after that event, writes its shapes into one buffer aside, and draws it over the finished picture in two draws, the first
of which only finds the nearest faces (`PlanMesh`). By hand one builds from the bag what one points at, with the ordinary `Build`: the
core sees by itself that it was planned. What is planned on the tiles along the line of sight is all that is looked at for that.

**Open differences**

- Repair and upgrades fit the job model and are never posted (`construct.rs`, `SEAMS`).

## 20. Combat and pollution (`tp-combat`)

Live in the world through `combat*.rs`. The importer fills `Prototypes::combat` from bundles of
format 3 on (`tp-import`: `protos/combat.rs`, `load/combat.rs`, checked by `verify/combat.rs`); a
world from an older bundle has none of it.

**The glue.** World tick `t` is the crate's tick `t + 1`, so that both world clocks read the same
and a shot due at a time goes off in the world's tick of that time; `file_wakes` alone converts.
`crate_clock` alone translates clock names. An entity becomes a body of the crate when it is a wall,
gate, turret or nest, when it is first damaged, or when a fight may reach it: creatures that set off
or enter a chunk awaken the chunks around them, and a hostile turret those it covers. Emission
changes where power draw does; boilers report theirs in eighths. Repair is a construction job
that uses a kit from a roboport, else from the network. Creatures are records, nests entities. A
thing built from the ghost of a lost one is what the lost one was (section 19, `Fight::carried`).
An import ends with `combat_settle`: turrets that see nobody go to sleep and the ground under dirty
air is surveyed, or the first tick would do that for all of them at once.

**The importer's choices**, all marked `VERIFY` in `protos/combat.rs`: triggers become a flat list
of hits, a sticker and a patch; a projectile that speeds up flies at its mean speed over 20 tiles;
fire covers one tile for its first lifetime; a force has one evolution, the highest of its surfaces;
settlers build bigger worms from evolutions the export does not tell. Raids under way go on with
their members, place and goal; one that gathered starts its waiting time again.

**Pollution** is an integer per chunk. A machine changes its chunk's emission rate when it
starts or stops (`change_emission`), so cost follows polluted chunks, not machines. A polluted
chunk is visited once per `PERIOD` (64 ticks): emission of the period and inflow are added,
nests, then trees, then tiles absorb, and a share of the rest goes to the four neighbours. A
visit uses only what was there when the period began, so visiting order does not matter. The
surfaces of platforms and of planets that have no pollutant stay clean.

*Trees*, all measured (`tree_suffers`, `tune::TREE_*`): from 60 units on, each visit harms a tree
about as often as one of the chunk's 1024 tiles picked at random has one that can still suffer, in
thin air as in thick, and takes ten units out of the air. A harmed tree turns a step greyer, one
time in five it loses a stage of leaves instead, and after about nine steps nothing harms it any
more. So old forests change no more and take up next to nothing. An export that does not tell how
grey a tree is (before 2026-12-28) has trees without all their leaves in air above 100 taken for
spent. The trees of a chunk that can still suffer are listed when one first does (`groves`, not state).

**Enemies.** Nests store absorbed pollution and spend it on raiders, who gather, travel as a
group, and hunt at the target. Evolution rises with time, pollution produced and nests
destroyed, each scaled by the square of what is left to one. Expansion parties settle new nests.
A creature at rest costs nothing; only those on the move are advanced. Paths run over chunks and
are canonical, so the cache is not state. A search over the whole radius takes 2.4 ms, so one
group a tick may set off or turn back, and the others wait for theirs.
Each member of a group has a place of its own, drawn once when it joins: the cells of a square spiral,
2.7 tiles apart, each up to 0.75 off. Whoever sees something armed on the way leaves the group for it, and
nobody waits for those who fight. A creature strikes as soon as its target is in range, measured
from box to box; until then it walks, and what its own box runs into it attacks instead. So all
of them, spitters too, press against a wall when nothing else is in range. Whoever has broken a
piece of it goes for what is armed within 12 tiles, else on along the wall, 7 tiles to either side of where he
came to it. At its goal a raid goes for what is armed first, then for whatever is near, but walls and
gates (`class::BARRIER`), which nobody seeks. This is as recorded:
`exporter/record_raids.sh` lets ten groups march on a wall in the real game, and
`tp-import/tests/raids.rs` plays the same scene here.

**Turrets** sleep until a moving enemy could be in range, by a coverage list per chunk. An
engaged one sleeps until its next shot is due on its clock. The crate's index of bodies keeps a
bit for each cell in use, by blocks of 8 by 8 cells, so a look over a long range costs what is
there and not the area. It asks for rounds with
`NeedRounds`, or reports its draw while firing. Projectiles are records with an arrival tick;
fire and acid are patches that pulse.

**Artillery** (a turret that has no eyes for creatures) has to do with targets that are ten seconds
away. A gun leaves alone what the shells of its side in the air will take off, blast on neighbours
included, once that is a twentieth of the target's full health more than the target has left. The
sum is made of the shells themselves when a gun looks for a target, so nothing more is stored. It
searches the chunks around its own ring by ring, each ring row by row from the north, and takes the
newest in the first chunk that has one. It does not ask whether its side has seen the ground. A gun
that leaves everything to shells sleeps until one lands beside something that still stands, or until
a target has healed so far that they are not enough. All this is measured in the original: 40 scenes
for the sum, and ten minutes of a save. Two things are known to differ. A gun of the original takes
time to find a target (ten chunks a tick), to unfold (32 ticks) and to begin to turn after a shot (30
ticks), so ours fire a few seconds earlier. And its nests have ten times the health at full
evolution (350 times 10 to the power of evolution), ours always the same.

A turret counts the enemies it finished off and the health it took off enemies, in `hurt`, through
which all damage goes; no more is counted than was left. Fire counts for whoever fed it last, a shell
that lands after its turret is gone for nobody. The tally goes with the turret. The importer starts
it at zero.

**Damage** is integer health with typed resistances: a flat reduction, then a percentage. Health
is stored only for damaged bodies and heals in closed form. Death is an effect; the caller
removes the entity and leaves what the spec names. Gates open when told something approaches
(`approach_gate`) and close on a timer. Terrain is asked through `Query`.

## 21. Space (`tp-space`)

Tested on its own and against the platforms of a real export. In the world, `space.rs` is the
glue and `space_docks.rs` the entities:

- A platform is a surface bound to a `PlatformId`; a surface on the ground is bound to a
  `LocationId`. Property 0 of a location is the solar strength of platforms there. A platform
  has one electric network of its own, without poles. It weighs its tiles and its hub.
- **Hubs and landing pads** are chests with a row that says what they ask for. **Silos** are
  crafters with a row that counts rocket parts, raises the rocket and holds its cargo. So arms,
  robots, wires, modules and beacons treat them like any other chest and crafter. Cargo bays add
  slots to the hub or pad they touch. Cargo that finds no room waits in the row; none is lost.
- An automatic silo is told what platforms overhead lack; any other takes what arms bring.
- **Thrusters** are two taps, read each tick only while their platform travels. **Collectors**
  tell the crate which chunks they have the filter, power and room for.
- `space_guard.rs` joins space to combat. An asteroid damages the entity on the tile it hits, by
  the health it has left (`World::asteroid_damage`); a platform dies with its hub. Asteroids
  that a turret of the platform could reach are bodies of force 62, which every side is hostile
  to: turrets shoot them like creatures, and what is taken off the body comes off the asteroid.
  Combat runs before space, so one that is shot down in a tick no longer hits in that tick.

**Platforms** wait at a location or travel a route. Waiting ones sleep. Travelling ones are
visited every tick: thrust (asked of the caller, who burns the fuel for what was used), drag by
speed and mass, the pull of both ends, position in Q32 distance units. Surface properties change
in steps along the way (`Property`). Schedules, wait conditions and interrupts have the shape of
train schedules. A platform whose conditions are met still waits for pods on their way to it.

**Asteroids** are records in the platform's frame, spawned from the route's or location's table.
In flight each moves every tick; at rest they move in straight lines, so the field asks for one
wake-up at the next event. Collector arms catch chunks in reach. One that touches a tile is used
up and reported as `Impact` with its health left; damaging the tile is the caller's business.
One shot to pieces splits.

**Rockets and pods.** Hubs, silos and landing pads are nodes at a location, and a market per
location, force and item matches what is wanted with what is there. The crate decides *that*
something is sent; the caller builds rocket parts, says when a rocket stands ready, and moves
the items. A pod is a record with an arrival tick.

**Import** (`tp-import`: `protos/space.rs`, `load/space.rs`, `verify/space.rs`). Platforms are read
ahead of everything else, because an entity needs to know whether its surface is one. Cargo
waits until all bays stand. The numbers of motion are taken out of the text of the game's own
formula; `check-world` fails if that text has another form. `check-world` also runs 3,600 ticks
for platforms that stall, and then fills all thrusters and sends every platform off, since most
saves catch them at rest.

**An impact** does `damage_per_hp` points per point of health the asteroid has left, times a part
that rises evenly from `asteroid_min_damage_modifier` at rest to 1 at
`asteroid_spawning_with_random_orientation_max_speed` (`SpaceProtos::impact`). Those three numbers
are the game's. Not known: the damage type, which the dump does not name (taken: `impact`, which
hubs and silos resist); that an asteroid spends all its health on the first tile it meets; and
that only the platform's speed counts, not the asteroid's own.

**Asteroids at rest** come at a third of the rate that a location states, whatever the width of
the platform (`Tuning::rest_scale_q16`). That is measured, not read: with it four of
the seven platforms at rest in one real save keep the number of chunks the save shows, two keep
fewer (35 for 43, 32 for 45), and one far fewer (12 for 39, perhaps pieces of shot asteroids). The rate under way is not checked.

**Not carried over:** items adrift around a platform, damaged tiles, the exact arrival of a pod
in flight (it is worked out from its state), and that a hub goes on asking for what its ghosts
lack (its requests are those of the moment of export).

## 22. Where the unverified rules live

Behaviour we chose and could not read from data is kept in these places, marked `VERIFY`, so
that a comparison with the game changes one line. "Checked" means compared with what the real
game did, not merely tested.

| Module | What it holds | Checked against the game? |
|---|---|---|
| `tp-sim/src/tune.rs` | arms (arrival, lanes, fill wait, overfill), stocks of fuel and packs, drills, loaders, auto-wiring, fluid stocks, pump and heat rules, circuit reach, stopped arms, lamps, thrust per unit burnt, which quality comes first in sorting | arms, crafters, drills and labs yes, tick by tick on recorded boxes (`tp-import/tests/machines.rs` holds the shares that agree); each entry says "Measured" or "VERIFY". Burner arms, moving chest-to-chest swings, loaders and most fluid and circuit entries no |
| `tp-belt/src/geom.rs` | line lengths, side and splitter entry points | yes, partly. Lengths on 180 709 exported pieces; entry points and motion on recorded traces; the splitter queue difference of §7 is open |
| `tp-rail/src/tuning.rs` | path penalties, re-path interval, search budget, braking factor | no. Penalties are replaced by the player's prototype data; the rest are placeholders |
| `tp-sim/src/rail.rs`, `mod rule` | overhang, platform footprint, coupling distance, manual trains served, activity rules | only the overhang (73 platforms) |
| `tp-sim/src/rail_geom.rs` | ends, lengths and signal places of track | mostly, against an export; the directions marked VERIFY had few or no examples |
| `tp-logi/src/rules.rs` | source order, assignments per tick, charging and follow-up rules | no |
| `tp-fluid/src/share.rs` | what passes between a box and a pipe, how a short pipe is divided | the amounts yes, on recorded boxes tick by tick; the order among machines at one pipe no |
| the factory as a whole | what every surface makes in ten minutes | yes: `scripts/ten_minutes.py` holds what is reached (§16, `scripts/README.md`) |
| `tp-fluid`: `heat.rs`, `tick.rs`, `topology.rs` | heat transfer, the share lost with a pipe; how a pump slows (`share.rs`, `narrowed`) | the pumps on ten that ran in the save, not yet in a scene of their own; the rest no |
| `tp-combat/src/rules.rs` | pollution period, raids, expansion, targeting, what a turret is credited with | march, stand-off and range on recorded raids (`tp-import/tests/raids.rs`); the rest no |
| `tp-import/src/protos/combat.rs` | how triggers, projectiles, fire and spawn tables are read | no |
| `tp-space/src/rules.rs` | thrust and drag, asteroid field, pod times | the number of chunks around platforms at rest. Motion, field and pod times are replaced by the game's data on import |
| `tp-sim`: `beacon.rs`, `robots.rs` | whether idle beacons count; arms fill a roboport to the brim | no (empty beacons counting is seen in an export) |

**Conventions that differ between crates.** Wiring combat and space into the world has to
translate these:

- **Clock ids.** In `tp-sim` the world clock is 0 and the frozen one 1. In `tp-combat` world
  time is `u32::MAX` (`WORLD_CLOCK`), "no network" is `u32::MAX - 1` (`NO_CLOCK`), and only
  other ids index the clock table it is given. It reckons world time as `now * CLOCK_ONE`, while
  the world's clock 0 already reads `(now + 1) * CLOCK_ONE` in the stages after power.
- **The first tick.** The world's first tick is 0, for an import too. World tick `t` is tick
  `t + EPOCH` of `tp-space` (`space.rs`), which is made with the tick before the first.
  `tp-combat` accepts 0. `tp-rail` counts its own ticks and starts at `EPOCH` (§18).
- **Rocket capacity.** `Prototypes::rocket_load` is the one source: for signals, silos and what
  `tp-space` is told per item.
- **Signal states.** The core counts from closed (0) to open (4), the art's `signal` shape codes
  from clear (0) to stop (2) (`art/TPMODEL.md`).

## 23. Statistics (`tp-sim/src/stats`)

**Counting** is one addition, at the place where the thing happens. A counter only grows; it
belongs to a surface and a force (`StatRow`) and to a sort (`Count`): items made and used by
quality, fluids made and used, entities built, removed, killed and lost, units of research,
pollution given off by kind of machine and taken in by ground, trees and nests. Counters of a sort
get their place when a row first needs them. Pollution and electricity are not counted where they
happen but read at the end of the tick from totals that are kept as a rate and the time of its last
change (`tp_base::Rate`, `tp-power` meters), so a machine that goes on as before costs nothing.

**What counts**, as measured in the game: fuel is used when it is lit, by every burner; what is
left of it is made when it falls out. An ingredient that a recipe hands back
(`ignored_by_stats`) counts for as much as was *not* handed back; a bonus cycle hands none of it
back and counts whole. Barrels count neither for the fluid put in nor for the fluid let out. A magazine is used when a turret begins it. Science packs
are used when a lab begins one. What spoils counts nowhere. What an import put down was not built.

**History.** Eight rings of 300 points (`rings.rs`): 5 s, 1 min, 10 min, 1 h, 10 h, 50 h, 250 h and
1000 h. A ring takes a point when its step is over, by the clock alone, so all computers have the
same; the slower rings each a few ticks beside the others, so that no tick has two of them to
fill. A point is what was added since the last one, in 32 bits; from 2^26 on the last digits are
dropped, and the sum of a span is right to one part in 67 million. A counter gets a history when it
first moves, a network when it has both somebody who gives and somebody who wants, at most 64 of
them at a time. What a world had counted before it came here (`Before`) goes into "all" only.

**Asking.** `World::ask` takes a `Question` and changes nothing. `text.rs` reads one from
`kind=items&span=1h&top=10` and writes the answer as JSON or a table; `tp-cli stats`,
`tp_statistics` and the mod's screen are all this one. Points do not all stand for the same time: the
last is still growing, and the first a ring ever got came after a few ticks and is therefore taken
together with the next. The answer says how many ticks the first, the last and the others have
(`first_point_ticks`, `last_point_ticks`, `point_ticks`), and a point is a rate only when divided by
its own; so the list, the course and the bare count agree from the first tick on. "All" has the course
of the finest ring that still holds the whole of it, or the 1000 h. A network says where one of its
machines stands (`example`). `World::idle` goes through all machines and
says how many stand still for want of what; only when asked.

**In the mod** a client sends the text (`AskPayload`), a thread of its own at the server asks the
core and packs the JSON (`AnswerPayload`), so a guest sees what the host sees and no tick or frame
waits. The screen asks twice a second while it is open, and not at all when it is not. The figures
are those of the player's own force. Everything stands where the original has it: tabs above, spans
in a row, production left and consumption right, rows that switch lines on and off, P to open it.
Minecraft has Other Players on P: while both are on one key it opens ours, and Shift with it
Minecraft's. Other screens open it with `StatisticsScreen.at(tab)`, `.network(net)` or
`.find(tab, words)`, and then `.show()`. P works from a machine's menu as well, unless somebody types
there, and closing the statistics leads back to it. What was typed into the search is gone the next
time. Under "All" the list says how much and not how fast. On the electricity page red words beside the
title say how many networks get less than they want, and lead from one to the next, the worst off
first; pointing at a network says where to find it, and one that nobody feeds says what it wants. A line
has the same colour each time. A level of one of Minecraft's own worlds is called what a player calls that
world (`Names.surface`), and its height is added only when there are machines at several. The server adds
the player's force to each question by its number (`force_id`), for names need not be there or be unique.

The panel is drawn in pixels of its own: as large as the menu's, or smaller by whole steps until eight
rows of a list fit, but never smaller than can be read. The box beside the pointer keeps the game's
size.

`Graph` draws the lines, there and wherever else a course is to be seen: in pixels of the window
and not of the menu, as slanting pieces with soft edges, equally thick at every scale. The shape is
made only for a new answer, size or scale; between answers it glides on with the clock. Where
several points fall on one pixel the lowest and the highest are kept.

Its highest point lies at the upper edge, whatever it is; the round numbers below are the lines of the
grid, with their figures in a strip on the left, and the unit stands above. The scale grows at once. It
shrinks only when the highest point has sunk below 85 % of the height, or when another line is now the
highest, and then glides for a quarter of a second.

**Not to be had:** electricity on a surface with free power is not metered, and the answer says so
(`free_power`). Of the time before an import only the totals of items and fluids are known.

## 24. Land made up from a seed (`tp-land`)

Pure functions of settings and place, integers only: the same place comes out the same in whatever order, on whatever
thread and machine it is asked for. Method and numbers are our own, fitted to maps the original made and we measured
(`exporter/survey_maps.sh`, `exporter/survey.py`). Of the original's files it has the names of ores, grounds, trees, rocks and
nests, to find them among the prototypes, and no number.

- **Height** is a sum of eight waves of hills, 1300 to 9 tiles wide; what is below zero is water. Around the start it is raised,
  as high as far as 220 tiles, and from there to 530 less and less; no lake comes nearer than 220. A pond is put 74 to 81 tiles off.
- **Ore**: at most one patch of a kind to a square of 300 tiles, uranium 816. A patch is a cone, as steep everywhere up to 2150
  tiles from the start and steeper with the distance from there on, with a ragged rim; its width grows with `r / (r + 130)`. One
  each of iron, copper, coal and stone near the start, rounder than the others: its middle 40 tiles off or more, mostly little more
  and seldom over 100 (the nearer of two throws). `chunk` and `patches` know nothing of water; whoever uses them does.
  **Wells** are strewn over their field: one anywhere in so many of the squares of 4 tiles, and where two pumpjacks, 3 tiles wide,
  would stand in each other, one of the two.
- **Ground** by two more fields: how wet it is, and red or sand where it is dry. **Woods** by one of their own and how wet it is.
- **Cliffs** run where the height crosses certain lines, on a grid of 4 tiles. Whether a line crosses a side of a square follows from its two
  corners alone, so pieces always meet, from chunk to chunk too. A field of its own leaves gaps. None within 310 tiles.
- **Rocks** lie in groups, one at most to 4 by 4 tiles. **Nests** stand in camps, on a grid that all camps share; none within 150 tiles.
- **Settings** (`Settings`): frequency, size and richness, in 1/256 of the usual, of each ore, and of water, trees, cliffs and nests.

In the core (`tp-sim/src/land.rs`) a surface has land from `OpenLand` on. A chunk is opened once somebody has a use for
it: a player comes near (`OpenChunks`), dirty air drifts in, a radar looks. Those wanted wait in a list, two are opened a tick. All of it is
actions and saved state, so a replica opens the same. A world is as large as what was seen of it. Nobody built what opens, so the
statistics count none of it, nests neither. Its day is that of the player's own rules (`Extras::day`): the length as the
prototypes say of the home planet, and when it gets dark as the export found it on a surface nobody had touched (`daylight` in the
manifest). Without them it is our own: twenty minutes, dusk 27 % after noon, dark from 43 to 57 %, full sun from 73 %
(`Day::default`). An imported surface keeps the times it came with.

**Measured** (ten usual maps of 3200 by 3200 tiles of the original against 24 of ours): 134 of 187 figures within a tenth; 13
are further off than chance explains, among them fewer (0.85) and more even lakes, more copper and oil between 600 and 1000 tiles, and
now and then a second field of stone near the start. Halved and doubled settings change ours as they change the original's, but for cliffs, which
follow the water less. `much_the_same_as_measured` holds the main ones.

**The start, measured** (60 usual maps of the original against 400 of ours, `examples/starts.rs`; tiles, the mean and how much single maps differ):

| | middle, original | ours | tiles, original | ours | thousand ore, original | ours |
|---|---|---|---|---|---|---|
| iron | 61 ± 14 | 59 ± 16 | 741 ± 127 | 721 ± 114 | 391 ± 103 | 378 ± 97 |
| copper | 61 ± 17 | 61 ± 16 | 408 ± 75 | 402 ± 68 | 299 ± 83 | 297 ± 83 |
| coal | 59 ± 17 | 57 ± 13 | 332 ± 53 | 330 ± 58 | 294 ± 87 | 284 ± 92 |
| stone | 64 ± 18 | 64 ± 18 | 201 ± 40 | 201 ± 44 | 139 ± 42 | 138 ± 52 |
| the pond | 75 ± 4 | 76 ± 3 | 1896 ± 352 | 1952 ± 224 | | |

The nearest edge of any of the four lies 34 ± 6 tiles off in the original, the nearest water 50 ± 5. `one_begins_as_measured` holds this.
Around it, ring by ring (`examples/rings.rs`, 200 of ours; the original as far as 400 tiles from the 60 maps, water and what lies beyond from 30):

| tiles from the start | 150 to 250 | to 350 | to 450 | to 600 | to 800 | to 1000 | to 1300 | to 1536 |
|---|---|---|---|---|---|---|---|---|
| under water, original | 0.2 % | 1.1 | 6.7 | 21.7 | 27.7 | 25.5 | 28.1 | 25.9 |
| ours | 0.2 % | 1.9 | 7.2 | 21.2 | 25.4 | 26.3 | 26.5 | 26.6 |

| nearer than | 200 tiles | 250 | 300 | 350 | 400 |
|---|---|---|---|---|---|
| uranium, of 100 maps, original | 5 | 12 | 27 | 38 | 43 |
| ours | 4 | 14 | 22 | 34 | 50 |
| oil, original | 13 | 23 | 47 | 62 | 73 |
| ours | 6 | 24 | 42 | 58 | 72 |

Fields there are as many as further out, or more, and smaller the nearer they are. A chunk of 32 by 32 tiles takes 0.15 to 0.2 ms.

**Generations.** Land made with other numbers does not fit what is there already: a lake half opened would go on with another shore.
So each set of numbers is kept, a row for each in the tables of `ore.rs`, `water.rs` and `ground.rs`, and a world goes on with those it
was begun with (`Settings::generation`, up to `NEWEST`). Flat land keeps it with its generator (`FactoryLand.Plenty`), the core with each
surface's settings, and a world with fields of ore in Minecraft's own land in its `world.json` (`WorldKind.land`); each that does not say
is of generation 0. Whoever changes a number adds a row, raises `NEWEST`, `LAND_NEWEST` and the one in `factory.json`, and writes
down its checksums in `tests/generations.rs`: a row that worlds were made with never changes again. A world of a generation yet to come is not opened. Stored worlds have it
from the form `LAND` on; an older one is read as generation 0, and `older/survival/meadow.tps`, which the fourth demo wrote, shows that its land goes on.

## 25. Floors and made ground (`tp-sim/src/floors.rs`)

There are two sorts. *Made ground*, such as a filled lake, lies on what the map had there. A *floor*, such as
paving, lies on that or on made ground. So under a tile there are at most two more; they are kept per chunk, only
where something was laid. What an item lays, on what, what one gets back and which way round comes next are read
from the prototypes (`FloorProtos`).

- `LayFloor` (21) names an item and up to 1,024 tiles. The host has taken one item for each. Tiles it does not go on
  are left out and their items given back; it is refused only if it goes on none. A new floor takes the place of the
  old one, whose item goes back to whoever laid the new.
- `TakeFloor` (22) takes the uppermost thing laid off each tile and gives its item. Ground of the map never comes up.
- Both are refused where something stands or lies that the other ground would not bear. Fish give way: they are gone
  when their water is filled.
- A tile does not remember the quality of its item: it comes back in the ordinary one.

**In the mod** (`Flooring`) the button that uses lays and the one that breaks takes up, both tile by tile without gaps
while they are held, however fast the mouse goes. To take up one needs a floor or a pickaxe in hand. R leans stripes the other
way, and the pick key gives the item of the floor pointed at. The outline shows what a click does, and nothing where it would do nothing.
In Creative laying is free. The reach is that for machines.
In space there is no block to point at beside a platform, so the crosshair goes by the platform's own level; a tile must touch the platform.

Ground made in a lake stands on firm ground, and the bed slopes off from it under the water (`Bed`), as deep as the way to the
shore is far. Dug out again the lake is as deep as before. A column of the bed that is not just what the land was made with
has been built or dug in by somebody and stays as it is.

Only on the core's own ground. In an ordinary world the ground is Minecraft's, and the item says so.
