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

## 1. Repository

```
crates/tp-base     shared primitives (ids, fixed point, RNG, snapshot, hash)
crates/tp-belt     transport lanes
crates/tp-power    electric networks
crates/tp-fluid    pipe segments, pumps, heat
crates/tp-circuit  signal networks and combinators
crates/tp-rail     track graph, signals, routing, train motion
crates/tp-logi     logistic networks and robots
crates/tp-combat   pollution, enemies, turrets, damage
crates/tp-space    platforms, routes, rockets and cargo pods
crates/tp-sim      world, entities, inventories, machines, inserters, actions
crates/tp-import   export bundle -> World (serde lives here)
crates/tp-ffi      C ABI cdylib used by the mod (§12)
crates/tp-cli      headless: import, run, bench, checksum, compare
exporter/          runs inside the player's Factorio, writes the bundle (§13)
mod/               Fabric mod (Java 25)
art/               model + texture generator (original art, §14)
local/             git-ignored: save copy, exports, dumps
```

## 2. Units

| Thing | Representation |
|---|---|
| Time | `Tick = u64`, 60 per second |
| Position | `i32` fixed point, 256 units per tile (`Pos {x, y}`) |
| Tile / chunk | `i32` tile coords, chunk = 32 x 32 tiles |
| Direction | `Dir(u8)` 0..15, N=0, E=4, S=8, W=12 |
| Orientation | `u16`, 65536 per full turn |
| Energy / power | integer micro-joules: `u64` per-tick amounts, `u128` pooled stores. Floats only when parsing prototypes |
| Items | `ItemStack {item: ItemId(u16), quality: QualityId(u8), count: u32}` |

Sim (x, y) maps to Minecraft (x, z). One tile is one block. Ground is MC y=64.

## 3. Prototypes

`tp-import` parses the bundle's `prototypes.json` (the game's own data dump)
into `tp_sim::Prototypes`: plain structs in dense tables. Ids are assigned by
sorted name inside each category, so every peer derives the same ids. The sim
only reads the numeric fields it needs. Tests use small synthetic prototype sets
with invented names; a test that needs the real dump reads it from `local/` and
is skipped when absent.

## 4. World storage

- `EntityId(u32)`: stable, monotonic, never reused. An indirection table maps it
  to `(class, dense index)`. Each class (belt piece, inserter, crafter, drill,
  chest, pole, ...) is its own SoA with swap-remove and back-pointer fix-up.
- Per surface: chunk map (`BTreeMap<(i32, i32), Chunk>`), each chunk holding a
  32x32 occupancy grid of `EntityId` and the tile ids. This serves build
  collision, inserter target resolution, and the mod's chunk queries.
- Each class keeps a 64-byte hot row (what a wake or timer touches) and a cold
  row. Cold per-entity fields shared by all classes are indexed by entity id.
- Robots are not entities (§19); they have their own id space.
- Fluid amounts are integers in 1/65536 of a unit.
- Saves embed the prototype tables. Pending actions and undrained events are
  saved but not part of the checksum.
- Inventories live in one arena per world: `InvId(u32)` -> slot range. Each
  inventory has two waiter list heads: `on_add` and `on_remove` (§6).

## 5. Tick order

```
1  apply actions stamped for this tick, ordered by (player, sequence);
   after each action that changes power topology, shift the jobs of every
   member the power crate reports as moved to another clock, before anything
   else reads a clock
2  power: per network, satisfaction and clock advance (§10)
3  deadlines: fire the timing wheel slot (insertion order), then pop each
   clock's brownout queue while its head is due (§6)
4  (reserved)
5  belts: advance awake lanes downstream-first, hand items over (§7)
6  drain the wake queue (FIFO): woken entities run one state-machine step
7  later phases: fluids, circuits, trains, robots (each its own stage)
8  flush events, publish render frames, tick += 1
```

The order is fixed and part of the snapshot format version. Where the real
game's observable timing differs by a tick, we change the order here, in one
place, guided by the comparison harness.

## 6. Sleep and wake

An entity that cannot progress registers exactly one waiter on the thing it is
waiting for, then does nothing until woken:

- inventory `on_add` (something to take) or `on_remove` (room to put)
- a belt lane window (item arrives / space appears)
- a timer on the timing wheel

Waiter lists are intrusive singly linked lists through a `next_waiter: u32`
column, so registering never allocates. A source that changes moves its whole
list onto the world wake queue. Each entity has a `queued` bit so it is queued
once. A woken entity re-checks its condition and may sleep again.

**Timing wheel.** Anything whose finish time is computable schedules one event
instead of being visited every tick: a crafting cycle, an inserter swing, an
item reaching a watched belt window (see Jobs below). Wheel: 4096 one-tick slots plus a
`BTreeMap` overflow. Events carry `(EntityId, token: u32)`; the entity keeps its
current token, so cancelling is just bumping the token.

**Clocks.** A clock is a `u64` in Q20: `CLOCK_ONE = 1 << 20` per tick at full
speed. The world clock advances `CLOCK_ONE` every tick. Every power network has
one clock per consumer class, which advances by that class's satisfaction each
tick (§10). A brownout slows the clock, so every machine on it slows by the
same factor without any machine being visited.

**Jobs are deadlines on a clock.** Anything that takes time (a crafting cycle,
an inserter swing, a fuel burn) is `Job { clock, start, end }` with
`end = start + round(work_ticks * CLOCK_ONE)`. It is finished when
`clock >= end`. Progress for the GUI and renderer is
`(clock - start) / (end - start)`. The next job starts at the previous `end`,
not at the current clock value, so overshoot carries and a machine faster than
one cycle per tick simply completes several jobs in a loop. No float is stored.

**Where a deadline waits.** A deadline is a clock value, not a known tick.

- A job on a clock that is running at full speed goes on the timing wheel at
  the tick it will finish if nothing changes: `now + ceil((end - clock) /
  CLOCK_ONE)`. With steady power that is exactly one event per job.
- If that event fires and the clock is short of `end`, the network browned out
  in the meantime. The job moves to that clock's **brownout queue**, a binary
  heap ordered by `(end, entity)`. A job started while its clock is already
  slow goes straight there.
- Each tick, after clocks advance, every clock with a non-empty queue pops
  entries while `head.end <= clock`. Nothing is re-checked, a blackout costs
  nothing (the heap just waits), and completion ticks are exact whatever the
  satisfaction does.

Heap entries carry the entity's token like wheel events, so cancelling or
moving a job is a token bump and a fresh insert. The heap only allocates when a
network first browns out.

Only two things touch a running job: a change to that machine's own speed
(modules, beacons: rescale the remaining `end - clock`), and being moved to a
different clock when networks merge or split (shift `start` and `end` by the
clock difference reported by the power crate).

## 7. Belts (`tp-belt`)

A belt path is two lanes. A lane is cut into **segments**: runs with one speed,
one downstream target, and a length cap (`SEG_CAP = 8192` units, 32 tiles). The
cap bounds positional lookups; segment updates are O(1) so the extra segment
count is cheap.

Constants: straight lane length 256 per tile, `SPACING = 64` between items,
speed in units per tick. Exact line lengths per piece (curves, undergrounds,
splitter halves) come from the export, never from guesses.

**Storage.** Per segment a ring of items, front first:
`gap[i]: u16` = distance from item `i` to the item ahead of it, or to the
segment end for `i = 0`; `payload[i]: u32` = item id, quality, stack count.
Plus `len`, `speed`, `n`, `back_dist` (segment start to last item, `len` if
empty), `first_slack` (lowest `i >= 1` with `gap[i] > SPACING`, else `n`),
`next` (downstream segment and entry position), flags.

**Advance one awake segment by `s = speed`.**
1. Front limit: with downstream `T` entered at its start,
   `g_min = SPACING - T.back_dist` (may be negative); with no downstream,
   `g_min = 0`. New `gap[0] = max(gap[0] - s, g_min)`.
2. If the new `gap[0] < 0` the front item moves into `T` at position
   `-gap[0]`; pop it here, push it at `T`'s back, wake `T`.
3. If the front moved the full `s`, every gap behind is unchanged: done, O(1).
   Otherwise the remainder is absorbed by `gap[first_slack]` down to `SPACING`,
   moving `first_slack` back while remainder is left. Amortised O(1).
4. `back_dist += ` what the last item moved.
5. Nothing moved: clear the awake bit. An empty segment also sleeps.

A segment is woken when its downstream's `back_dist` grows, or an item is
inserted or removed. Awake segments are iterated from a bitset laid out in
reverse topological order (rebuilt only when topology changes), so each segment
sees its downstream already advanced and no gaps open at boundaries. A cycle is
cut at its lowest segment id; a pure cycle that is completely full must still
rotate, handled as a special case.

**Side entry** (a lane feeding the middle of another): the source's front item
enters at position `e` only if no item of the target is within `SPACING` of
`e`. The target has priority. The source stays awake while the target is awake.

**Splitters** are nodes between input and output segments, mirroring the eight
lines the game reports per splitter: per lane a toggle alternates outputs;
input/output priority and filter are honoured; a blocked output sends
everything to the other.

**Refinements from the implementation and the first export.**
- Positions are distances from the exit end of a line, the same convention the
  export uses.
- The front gap lives in the 32-byte segment struct; ring slots are 6 bytes.
- Exported items are sometimes closer than `SPACING` (0.24% of pairs in the
  first save). They are accepted as they are: a pair never closes below the
  gap it has, and opens normally.
- A cycle is cut at its lowest line that leaves by side entry or splitter,
  else its lowest line. The cut holds a one-item hand that is flushed after
  its target moves, so a full loop rotates without a special case.
- Order is depth-first upstream: straight feeder first, then side feeders by
  `(entry, line)`.
- A side entry lands in `[e, e + leftover]`, clamped behind the item ahead.
- Edits are staged and applied by one `commit()` per tick.
- Measured line lengths: straight 256; curve 295 outer and 106 inner;
  splitter 179 in and 128 out; underground half 128 plus the buried run on
  the input end.

**External access** (inserters, drills, loaders): `peek(seg, lo, hi)`,
`take(seg, index)`, `try_insert(seg, pos, payload)`, each a bounded scan of one
segment. `next_arrival(seg, pos) -> Option<ticks>` lets a waiting inserter
schedule a wheel event instead of polling. Each belt piece stores its
`(segment, offset)` per line so entity-local positions map both ways.

## 8. Inserters (`tp-sim`)

SoA columns: state, pickup target, drop target, hand stack, swing job plus
`(from, to)` pose, filter handle, waiter link, clock.

Targets are resolved when built and whenever an entity appears or disappears on
the pickup or drop tile: `None | Inventory(InvId, role) | Lane(seg, pos) |
Ground(tile)`.

Cycle: at pickup, take what the drop target will accept (recipe ingredients up
to the target's cap, fuel, science, filter match) up to the hand size; if
nothing, sleep on the source. Swing: `ticks = ceil(angle / rotation_speed)`
with extension in parallel, scheduled as one wheel event under steady power. At
drop, put what fits; if nothing fits, sleep on the target's `on_remove`. Swing
back the same way.

Rendering reads the arm pose from the swing job's progress between `from`
and `to`.

## 9. Machines (`tp-sim`)

Crafters (assemblers, furnaces, chemical plants and kin): recipe, state
(`NoRecipe | WaitIngredients | Crafting | OutputFull | NoPower`), per-ingredient
counts, product counts, modules, productivity bar. Module and beacon effects are
folded into `speed, productivity, consumption, quality` when they change, never
per tick. Start: consume ingredients, wake `on_remove` waiters, add the working
draw to the network, schedule the finish. Finish: add products, wake `on_add`
waiters, count statistics, try to start the next cycle in the same tick.

Mining drills, labs and chests follow the same pattern: an inventory, a
progress line, waiters.

## 10. Power (`tp-power`)

Networks are connected components of poles (union-find on build, component
re-walk on removal). Each network keeps running totals that change only on
events: `demand` (sum of the draw of working consumers plus idle drain),
solar peak output, generator capacity per priority, and accumulator charge and
capacity pooled per spec.

All energy is integer micro-joules, rounded once on input, so totals are exact
and independent of update order.

Per tick per network, O(1): supply = solar(time of day) + generators +
accumulator discharge, served to consumer classes in priority order;
satisfaction per class is the integer `min(CLOCK_ONE, supply * CLOCK_ONE /
demand)` (zero demand counts as full); surplus charges accumulators. Each
class clock then advances by its satisfaction (§6). No machine is visited in
this pass, whatever the satisfaction does.

A member covered by poles of several networks draws an equal share from each,
and its clock is the mean of those networks' clocks. When a merge, split or
pole removal moves a member to a different clock, `drain_rehomed()` yields
`(member, delta)` so its jobs can be shifted (§5 step 1). A split keeps the old
clocks on both pieces; a merge re-homes the lighter side. A member with no
network has a frozen clock.

Solar and generator capacity are plain per-network sums kept up to date by
`add/remove/set_generator_max`; the caller reads back what each priority
actually produced to burn fuel.

## 11. Actions, events, snapshots

`Action { tick, player, seq, kind }` with kinds such as `Build`, `Mine`,
`Rotate`, `SetRecipe`, `PutStack`, `TakeStack`, `SetFilter`. `Event` kinds such
as `EntityBuilt`, `EntityRemoved`, `EntityChanged`, `GiveItems { player }`.
Both have a little-endian tagged binary encoding defined in `tp-sim`, used
unchanged by the FFI and, later, the network.

`World::save() -> Vec<u8>` and `World::load(&[u8])` are exact. `World::checksum()`
hashes every sim-visible field in a fixed order.

Player inventories stay in Minecraft. Moving items is always: the server takes
from the MC inventory, pushes `PutStack`; or pushes `TakeStack` and applies the
resulting `GiveItems` event. The GUI never writes sim state.

## 12. C ABI (`tp-ffi`)

The core is a passive library. The host owns the clock and calls `tp_tick` 60
times a second from one dedicated thread. No callbacks into the host. All
integers little-endian, all strings UTF-8 with explicit length. Negative return
values are errors. `include/throughput.h` holds the thread, lock and pointer
rules; `src/layout.rs` holds every byte layout.

Two worlds stand behind the ABI: a `tp_sim::World`, and a small invented demo
world for the bundle path `demo`, used to test the mod.

```
u32  tp_abi_version(void)
i32  tp_last_error(u8* buf, u32 cap)               // text of this thread's last error
i32  tp_world_from_bundle(const u8* path, u32 len, void** out)
i32  tp_world_load(const u8* path, u32 len, void** out)
i32  tp_world_save(void* w, const u8* path, u32 len)
void tp_world_free(void* w)

i32  tp_tick(void* w)                              // exactly one tick
u64  tp_now(void* w)
u64  tp_checksum(void* w)
i32  tp_action_push(void* w, const u8* buf, u32 len)   // any thread
i32  tp_events_drain(void* w, u8* buf, u32 cap)        // returns bytes written

i32  tp_view_set(void* w, u32 view, u16 surface, i32 cx, i32 cz, u16 near, u16 far)
i32  tp_frame_acquire(void* w, u32 view, const u8** ptr, u32* len)  // lock-free
i32  tp_query_chunk(void* w, u16 surface, i32 cx, i32 cz, u8* buf, u32 cap)
i32  tp_query_entity(void* w, u32 entity, u8* buf, u32 cap)
i32  tp_proto_table(void* w, u32 kind, u8* buf, u32 cap)
i32  tp_stats(void* w, u8* buf, u32 cap)
```

`tp_tick` takes the world write lock; `tp_query_*` take the read lock. Pushed
actions and undrained events wait in queues of their own, so neither side waits
for a tick. An action stamped tick 0 runs in the next tick.

**Panics** never cross the boundary. The world that panicked is poisoned: every
later call on it returns `TP_E_POISONED` (-6) and the message is kept. The host
logs it and stops its clock.

Frames use a triple buffer: the tick thread fills the back buffer and publishes
it atomically; `tp_frame_acquire` returns the latest complete frame and the
pointer stays valid until the next acquire on that view.

**Frame layout.** A header, a directory with one section per chunk in view, and
the records behind it; `layout.rs` has every offset. A section lists its belt
items, arms, machines, robots, carriages and signals, each kind with a version:
the tick in which it last changed. The core reads a lane again only if its
segment is awake or was when last read, writes only changed sections into the
three buffers, and a renderer rebuilds only sections whose version moved. Flags
say which kinds will move next tick. Belt items have a view radius of their own.

```
BeltItem  16 B   Arm  24 B   Anim  8 B   Robot  32 B   Carriage  24 B   Signal  8 B
```

Velocities are units moved in the last tick so the renderer extrapolates between
ticks. The core knows no belt height: `y` is one nominal deck, and the mod puts
items where its belt model says.

**Chunk query.** For one 32x32 sim chunk: 1024 tile ids (`u16`), then a count
and an array of static entity records `{entity u32, proto u16, x i32, z i32,
dir u8, quality u8, shape u16}` for every entity overlapping the chunk; `x, z`
is the centre of the footprint as snapped to tiles.
`shape` carries per-class static variation (belt curve, underground end, pipe
connection mask). The ore follows: a count and `{tile u16, resource u16, amount
u32}` for every tile that has some.

**Entity query.** A fixed head (class, state, progress, a class-independent
status), then every inventory with its slots, then a list of facts `{key, unit,
value i64}`. The unit says how to print a value, so one generic screen can show
any class, and a new fact does not change the layout.

## 13. Export bundle

Written by `exporter/` through the game's scripting API, into `local/export/<name>/`.
The exporter documents the exact fields in `exporter/FORMAT.md`; the shape is:

```
manifest.json            format version, game version, tick, surface list, counts
prototypes.json          the game's own data dump, copied as is
locale.json              display names for items, entities, recipes, fluids
forces.jsonl             research, bonuses, current research per force
surfaces/<i>-<name>/surface.json
surfaces/<i>-<name>/tiles.jsonl       one chunk per line: palette + 1024 indices
surfaces/<i>-<name>/entities.jsonl    one entity per line, ordered by unit number
surfaces/<i>-<name>/resources.jsonl   ore amounts per chunk
surfaces/<i>-<name>/fluids.jsonl      pooled fluid segments
trains.jsonl, logistics.jsonl, circuits.jsonl, electric.jsonl,
platforms.jsonl, players.jsonl, defines.json, census.json
```

Positions are written as integers in 1/256 tile so nothing is lost to float
formatting. Belt pieces write every transport line: its length in units, its
items as `[position, name, quality, count]`, and its input and output line
links, so import can reproduce lanes exactly and our own topology builder can
be tested against the game's. The reported links describe merged runs, so
each belt piece also lists its piece-to-piece `belt_neighbours`. Entities the
game gives no unit number (trees, rocks, ore) are written last, by position.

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

## 15. Mod

- One block (`throughput:part`) stands in every occupied tile for collision and
  interaction. Its model is dynamic: it asks the client's static cache which
  entity covers the block and emits that cell's slice of the entity mesh, so
  static geometry rides the normal chunk mesher (and Sodium).
- One item (`throughput:item`) with a data component naming the sim item, so
  content is data-driven and nothing is registered per item.
- Each sim surface is a dimension whose chunk generator reads tiles and
  footprints from the core. The core is the source of truth; blocks in loaded
  chunks are patched from `EntityBuilt/Removed` events.
- Moving things (belt items, arms, spinning parts) are drawn from the frame
  buffer, near the camera only, in one batched upload per layer.
- A `SimHost` (server side) owns the native world and the tick thread; a
  `SimClient` (client side) is the only thing rendering and GUIs talk to. In
  single-player it wraps the same native handle; in multiplayer it will wrap a
  local replica fed by the action stream.

## 16. Fluids (`tp-fluid`)

A **segment** is a maximal set of connected pipes, underground pipes and tanks.
It is one shared volume: `amount`, `capacity`, one fluid id (none when empty)
and a temperature kept as an amount-weighted integer. Segments merge on build
(union-find) and are re-walked on removal, like power networks. Connecting two
segments holding different fluids is refused at build time.

A machine's fluid port is a **tap** on a segment, not a buffer that is trickled
into every tick. `take(tap, amount)` and `put(tap, amount)` act at once on the
segment, limited by one per-tap rate rule that lives in a single function
(marked VERIFY until compared with the game). A segment has `on_rise` and
`on_fall` waiter lists exactly like an inventory, so a machine short of fluid
sleeps and costs nothing.

Only things that are inherently continuous are visited per tick, and only while
active: pumps (a directed, rate-limited link between two segments, on their
power clock), offshore pumps, boilers, generators. Each sleeps when its source
is empty or its sink is full.

Heat (reactors, heat pipes, exchangers) is a separate small graph, relaxed per
tick only while some node's temperature is still changing.

Refinements from the implementation: a wait carries the amount it needs and
each list keeps its minimum, so a trickle does not wake everyone. Tick order is
sources, pumps, sinks, each by ascending id, and node order never matters
within a tick. Temperature is kept in 1/100 degree with an exact remainder. A
split divides contents by capacity, rounded down, with leftovers handed out one
each in a fixed order. A segment over the extent limit neither gives nor
accepts.

## 17. Circuits (`tp-circuit`)

A network is a connected component of connectors of one wire colour. Values are
sparse vectors of `(SignalId, i32)` sorted by id, with wrapping arithmetic.

Evaluation is **change-driven**. A network's value is recomputed only in a tick
where one of its emitters changed output. A combinator is evaluated only when
one of its input networks changed in the previous tick, and its output takes
effect one tick later. A quiet circuit costs nothing; a clock costs its own
size.

The world pushes emitter deltas when the underlying thing changes (chest
contents, belt reads, tank levels, accumulator charge, train stops). Readers
(enable conditions on inserters, belts, pumps, machines, lamps, stops, power
switches) register a condition and are told only when its truth value flips.

## 18. Rail (`tp-rail`)

Track pieces are edges between connection points. Maximal runs with no junction
and no signal merge into **sections**, the node of the routing graph. Signals
partition sections into **blocks**.

Only moving trains are advanced each tick: integer speed from prototype
numbers, position as `(section, offset)` along a stored path, with enter and
leave events when either end crosses a section boundary. Those events are the
only thing that changes block occupancy. Signal states are derived and
recomputed only when a neighbouring block's occupancy or reservation changes. A
moving train reserves blocks ahead out to its braking distance.

Routing is A* over `(section, direction)`: cost is length plus penalties,
heuristic is straight-line distance to the nearest goal, and every stop
sharing the destination name is a goal of the same search. A train re-paths
only on events: departure, a reserved signal withdrawn, a wait threshold, its
destination closing or filling.

Stopped trains sleep. Wait conditions are timers and waiters. A wagon standing
at a stop exposes its inventory as a port for inserters and pumps.

Refinements from the implementation: a joint has two sides and an end
continues only to the opposite side; ends on the same side share a block.
At-grade crossings are declared by the caller and join blocks. A signal facing
one way makes its joint one-way. A train may re-enter a block it already
occupies only if its tail clears first. Refused trains retry longest-waiting
first. Route searches are budgeted by nodes per tick. Edits batch until
`commit`. Every behavioural number lives in `tuning.rs`; path penalties are
loaded from the prototype data at run time.

## 19. Logistic robots (`tp-logi`)

A network is the set of roboports whose logistic areas connect. Per network and
item it keeps provider lists by priority with available counts. A requester
posts an **order** when its contents drop below its request (an inventory
event), net of what is already on the way.

Dispatch handles a bounded number of orders per tick: choose the source by
priority then distance, choose the robot that can arrive soonest (idle in a
roboport, or about to finish nearby), reserve the items and the space.

**Robots are records, not world entities:** `(from, to, depart, arrive, cargo,
energy)`. A flight leg is one timing event at its arrival tick; the renderer
interpolates the position. There is no per-tick work per robot. Energy is
charged per leg in closed form; a leg that would run the robot flat is split
where it must divert to charge. Charging pads are a FIFO resource per roboport,
and a charge is a job on the roboport's power clock.

Construction work (ghosts, repair, deconstruction, upgrades) is the same
dispatch with other order kinds.

Refinements from the implementation: robots due in the same tick run in id
order, so wake order never matters. Orders are served oldest first, and
blocked ones wait per item. A robot on its last leg can book one follow-up
task. Robots queue at an approach distance before taking a pad. A delivery
uses the space actually free on arrival and carries leftovers to storage. The
crate owns no timers and no inventories: it returns wake requests and effects,
and the world applies them. Every behavioural number lives in `rules.rs`.

## 20. Combat and pollution (`tp-combat`)

**Pollution** is an integer per chunk. Machines do not emit per tick: each
chunk keeps a running emission rate that changes only when a machine in it
starts or stops working (like power draw). Chunks are visited in rotation, a
fixed fraction per tick, so each is handled once per period: add `rate *
period`, pass a share to the four neighbours, subtract what tiles and trees
absorb. Cost follows the number of polluted chunks, never the number of
machines.

**Enemies.** Nests absorb pollution from their chunk and turn it into attack
groups; an evolution value rises with time, pollution and nests destroyed; idle
groups settle new nests. A unit standing at a nest is asleep and costs nothing.
Only units in a moving group are advanced each tick. Groups path on a coarse
grid of chunks (A* with cached results per target), and units steer locally
toward the next waypoint.

**Turrets** sleep. A unit entering a chunk that some turret covers wakes those
turrets through a per-chunk coverage list. A woken turret picks a target by its
priority rules, and each shot is a job on its clock: gun turrets use ammunition
from their inventory, electric turrets raise their power draw while firing,
fluid turrets draw from their tap. Projectiles are records with an arrival
tick, like robots; beams apply at once.

**Damage** is integer health with typed resistances. Health is stored only for
damaged entities. Death is an ordinary removal with an event (and a corpse or
loot record). Repair is a robot order kind. Walls are inert; gates open on a
timer when a friendly train or vehicle approaches.

The crate owns no inventories, power or timers: like the robot crate it
returns effects and wake requests, and the world applies them.

## 21. Space (`tp-space`)

A **platform** is a surface with a position on a graph of locations joined by
routes of a given length. While it waits at a location it sleeps. While it
travels it is the only per-tick work in this crate: thrust from running
thrusters (which burn two fluids from their taps), mass from its tiles and
contents, drag by speed, position along the route in fixed point, arrival as
an event. Schedules and wait conditions use the same shape as train schedules.

**Asteroids** are records in the platform's frame, spawned from the route's
table by position and speed, drifting toward and past the platform. Collectors
take what enters their reach; anything that reaches a tile damages it through
the combat crate. A parked platform still gets its location's trickle.

**Rockets and pods.** A silo is a crafter that accumulates rocket parts; a
launch is a job, and the cargo travels as a pod record with an arrival tick,
into the hub of the platform that requested it. Platforms request items from
the planet below (the hub is a logistic point for silos); drops to a planet's
landing pad are pods going the other way. Nothing here runs per tick.

**Per-location effects** (solar strength, gravity, pressure) are surface
properties the world already reads; a travelling platform interpolates them
between the two ends of its route.
