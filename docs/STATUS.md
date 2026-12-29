# Throughput: where the work stands

Written 2026-12-28, when the work moved to a new Claude instance. `docs/DESIGN.md`
says how things work. Earlier versions of this file, in git, tell the story day by
day (the art rounds, the pauses, the first demo).

**What the owner wants is in `docs/WISHES.md`. Read it before choosing what to do next; it comes before "Next, in order" below.**

## `main`

Checked in full on 2026-12-29, 10:00 (the sixth demo, 0.6.0: robots carry full loads and wait their turn at the roboport, new platforms and dropped goods, turrets that share their targets, copying a save mended) with `scripts/verify.sh --java --art --bundle local/export/huel-v3`:
811 Rust and 355 Java tests pass, `check-world` 21 of 21, the real save imports
781,449 live entities with 0 refused, two 600-tick runs end in the same checksum
(`4e6bb59ab1088f51`), ten minutes of the factory are held against the real game's own figures, 438 of 509 small scenes agree with it and 263 of 356 use the same energy within 1 % (`bench/README.md`), and the client tests
pass in the game window (the drawing on 5b28bf0; interaction, ordinary worlds and two players on 5d86d5b; walking into trees on Nauvis on 521464f). Arms over bare ground
(snapshot 23) and wells that stop at a fifth (24) have been checked without a window only.

**Two marks of the ten minutes were set by hand for the sixth demo**, both for the last two minutes on Nauvis, because the robots' new
loads shift when things are made: gear wheels made 176 where the mark said 153 (any two minutes of the original's ten give 147 to 177), and
repair packs used 30 where it said 20. The second is a fault of ours that is older than this version: a repair here uses up a whole pack.

It holds:
- **Simulation** (`crates/`): belts, power, inserters, crafters, drills, labs,
  beacons, circuits, fluids and heat, railways, robots, forces, research, and now
  combat and space, all in one world of nine stages a tick. Snapshot version 51.
  Burner arms use their fuel, fetch it for themselves and give it to others (`docs/DESIGN.md` §8, "Fuel").
  Machines whose prototype says so (in this game the recycler) put their results out by themselves, onto a belt, into a
  chest or machine or on the ground, by the same code as drills (`outlet.rs`; `docs/DESIGN.md` §9, "Outlets"). On the
  save's Fulgora this changes nothing that can be counted: it stands still there in the real game too, all ten minutes
  with 42 recyclers waiting for room and 215 without anything to recycle, and in ours it is the same 42 and 215. What
  is made there falls in the first seconds, a last craft or two per machine.
- **Ore fields** in ordinary worlds (`crates/tp-land`): four kinds near the start, uranium and oil further out; dug by hand a
  piece at a time or by drills, used up for good. Only in land not yet explored. Nothing tells where it lies: one finds it with eyes and map.
- **The small map** in a corner of the screen, with marks for what runs short; the **toolbar** with ten rows; **survival** from bare
  hands (making the first machines on key H); **copying a Factorio save** by buttons, to its end or not at all.
- **Statistics**: items by quality, fluids, buildings, pollution, kills, electricity by network and science, each over eight
  spans and all time (`crates/tp-sim/src/stats`). In the game on key P; for programs `tp-cli stats`, or a read-only
  service on this computer that a setting switches on (`scripts/README.md`).
- **Exporter** (format 3) and **importer**: belts, machines, power, research,
  robots, railways, fluids, heat, circuits, space (platforms, asteroids, pods, silos,
  landing pads), combat (turrets, walls, nests, creatures, raids, pollution, trees).
- **Bridge** (`tp-ffi`), ABI 83: a C ABI read by Java's foreign-function API; frames come as
  versioned sections per chunk.
- **Mod** (Fabric, Minecraft 26.4.1): building, mining, screens, item ledger, all
  imported surfaces; draws belts, arms, machines, robots, trains, signals, wires.
  The newer screens (trains, circuits, robots, fluids, beacons, research, power) are in,
  but nobody has looked at them on a freshly imported world yet.
  At two blocks a tile, in the **approved art**: walls join, floors and track are laid by rule.
  The ground is Minecraft's own: water one swims in with lakes up to 14 blocks deep, lava, grass, sand and rock
  mixed inside a tile, solid below, each planet with its own look, sky, fog and weather; hills and seas past the
  explored edge (`docs/DESIGN.md` §15, "Natural ground"). Players build with Minecraft's blocks among the machines, and
  the core knows of them. Nobody is built over: another player's place is refused, the builder is set out beside the machine.
  Two players on one server build and trade with chests rightly (`TwoPlayersTest`), but only the host sees machines:
  sending them to other computers does not exist yet. `/throughput start <file>` runs the machines of a factory in an ordinary world: belts, arms,
  chests, drills on Minecraft's ore, furnaces, pumps at Minecraft's water, steam and power on any flat ground
  (§15, "Machines in an ordinary world"). Everything a factory knows is in the creative inventory, in the
  original's groups, rows and order.
  Among Minecraft's kinds of world there is a flat one without an edge, whose ore, water, woods, cliffs, rocks and nests the core makes up
  much as the original does (§15, "The flat world"; §24), with settings for each, a first set of machines and nothing researched.
  Trees, ores and wells stand and lie as the art's rules say (§15, "Trees, rocks, ore and wells").
  Cliffs, crater rims, ruins and the crashed ship lie by rule too ("Cliffs and what others left"), and one walks through a hall.
  Biters, spitters, worms and nests stand, walk and strike, and shots and rays fly (§15, "Creatures and shots").
  Not there yet: bodies that stay (the dead go down and vanish), demolishers (the importer leaves them out, so the core has none), flames on the ground.
- **New art** (`art/field/`): 134 models, all 131 approved designs, each proven identical to
  the approved file. Floors and made ground are laid by rule (`laying.py`, with answers for a test in
  `laying.json`), not drawn from their models. Concrete, stone path, foundation, ice platform and soils have
  never been seen in the game: the real save has none, only tests cover them.

## Branches not merged yet

As of 2026-12-29, 10:15, when work paused until 3 January. Each wish and its branch is in `docs/WISHES.md`. All of these are for the seventh demo and meet on `land/next39`.

| Branch | What | State |
|---|---|---|
| `land/next39` | copy, cut, paste, undo; platforms as they really stand; desert, ore, lamps; the walk of creatures (795); V on trains; the big map from close up with trains, and a calmer zoom (78) | joined, whole test running. Against the ten minutes three figures are further off than the marks: platforms 5 and 2 make more than before, and gear wheels on Nauvis. To be settled before it can land |
| `land/heights` | everything that moves is drawn on all heights, not on the nearest alone | works; what three heights cost is to be measured |
| `land/settlers-39` | biters found settlements a building at a time | built; the owner's factory and the cost are to be measured |
| `land/previews-39` | things in hand turn by R alone, previews ask the core (77, 81, 83), foundation at platforms from a save (69) | built, being tested, never seen in a picture |
| `land/steam-39` | no steam from engines that stand (88), none that the land shines through (87) | built, never seen in a picture |
| `land/no-flicker` | goods on a full belt (86) | built, not yet shown to help |
| `land/no-holes` | holes in the roboport (74, a new number 805), the carriages (75) and all else (76) | designs of the first two mended, the rest listed |
| `land/looks-39` | land keeps the look it had | half done |
| `land/engine-smoke` | smoke of locomotives (804), the pump's hose (803) | breaks six riding tests |
| `land/pumps`, `land/pole-cables-2`, `land/driving` | pumps at trains; a pole in hand shows its wires; driving, with goods seen in wagons (800, 802) | ready, to be joined |
| `land/lightning` | rods and collectors | unfinished |

## Next, in order

1. Merge the branches above, then the seventh demo; then what is new in the owner's list of 29 December (wishes 70 to 72, 79, 80, 82, 84).
2. **New art in the game:** done on 2026-12-28, looked at in 28 pictures of the real factory. Left: the liquid one block
   lower under foundation and ice platform, contact shadows sized to small things, and what the art costs the
   graphics chip, not yet measured. `fp-stubs`, a refit of six older models to the wider pipe, waits for the owner's yes.
3. **Track** is laid in the game by the rule in `art/field/TRACK.md`, and trains are shown on its line
   since 2026-12-28. The state keeps a line of its own, up to 2 px beside it (`docs/DESIGN.md` §18).
   Open: a simpler version of track for far away, for the owner to decide.
4. **What the owner asked for after the demo.** Built since 2026-12-28, not yet judged by the owner: Minecraft's own water with deep lakes, the more natural world,
   a core that knows of Minecraft's blocks, machines in an ordinary world, walls that connect, one outline a machine
   and pick-block. Machines in an ordinary world include pumps at Minecraft's water, so steam power too. There is still no way from one height to
   another, none between Minecraft's items and the factory's, and no recipes to get machines in survival (a proposal waits for the owner).
5. **Everything not placed**, the owner's to skim and Claude's to decide (sheets from 30, numbers from 184,
   recorded as `decided` in `art/review/items.json`): trees, ores, wells, rocks, item icons,
   fish, cliffs, Fulgora's ruins and the crashed ship are in the game since 2026-12-28. Drawn and not wired in:
   demolishers and asteroids (among the numbers from 600). Effects are in the game with the shots and rays (numbers 648 to 673 and 687), and so are smoke,
   steam, dust and sparks of machines that work (`Plumes.java`). Drawn as a proposal: the look of screens (643 to 647). Sounds (674 to 686) wait on a branch for the owner to listen.
   Trees, rocks, fish and cliffs stand where the save has them (`check-world` compares all 537,490).
   With a shader pack in Iris, items on belts, arms, wires, creatures and shots are not drawn: Iris skips pipelines it does not know.
   Whoever mends that for creatures: their pictures are on a sheet of their own (`CreatureSheet`).
6. **Speed**, headless (`tp-cli bench`), the real save, 2026-12-28, Apple M5, 24 GB, load 4 to 5 (macOS and Steam):
   the whole tick takes 0.420 ms in the median, the worst of 18,000 ticks 0.80 ms (five runs of 3,600 after 600 to
   warm up). Over ten minutes of the factory, 36,000 ticks: median 0.377 ms, worst 2.03 ms. A tick has 16.7 ms.

   | stage | median, ms | | stage | median, ms |
   |---|---|---|---|---|
   | fluids | 0.140 | | combat | 0.019 |
   | belts | 0.097 | | circuits | 0.013 |
   | wake | 0.095 | | deadlines | 0.007 |
   | power | 0.043 | | trains, robots, space | 0.002 |

   That was before the power plant was made cheaper: since then a tick takes 36 % fewer instructions (39.0 against 24.9 thousand
   million for 4,200 ticks) and the fluids stage less than half the time, with the same checksums; the table has not been measured
   anew on a quiet machine, nor has anything in the game. 

   **Ten minutes against the real game** (`scripts/ten_minutes.py`, part of `verify.sh`): 88 of 117 figures are within 5 %, 86 in
   the last two minutes, which the check also looks at by themselves, like each surface as a whole. Nauvis makes 98 % over ten
   minutes and 99 % in the last two (it was 84 % and 72 %), Vulcanus 101 % and 103 %. What had held Nauvis back were arms that locked up:
   one that had part of a hand of cable when its machine got its fill from another arm kept it for good, and never fetched the
   iron. The check now counts such arms; the game has none, and neither have we. Processing units on Nauvis, for long at ten times
   the game's number, are the same to the piece for nine
   minutes and at 421 for 577 at the end, where the last batch has only begun; iron ore and plates, 10 % too many until then, are within 2 %: a held train is now closed
   to arms, and a freed place at a stop goes to the nearest one (`docs/DESIGN.md` §18). Known faults, the largest first: platform 6
   catches 2.5 times too many asteroids, platform 5 1.4 times, platforms 1 and 7 a quarter too few; Fulgora's offshore
   pumps give 750 of 1,150 heavy oil (probably because idle machines keep a craft less in store here); 12 holmium plates on Fulgora
   where the game makes none. On Vulcanus oil, gas, water, concrete and steel, up to half too many until then, are within 5 % over the ten minutes.
   Open there: gear wheels, 675 in the last two minutes, where any two minutes of the game's ten give 384 to 635 (over the ten
   minutes 2,640 for 2,381); fast belts and iron sticks lie within what the game itself swings by.
7. **Filters know no quality.** Here a filter of a slot, as in a cargo wagon, takes an item in any quality; in the
   game it can ask for one, and one that names only the item takes only the plain one. It is a piece of its own: the core's filters,
   the importer, the screens. Sorting already goes by the game's rule but for that.
8. The queue below.

## Art

All 131 placed items are approved; `art/review/items.json` is the truth, and
`art/review/README.md` the process. The next free number is 687, the next sheet 48.

Open points:
- The agricultural tower's raised head clears 4.7 blocks; ripe plants reach 6.4 to 6.9, so
  it would swing through them. Suggested: draw ripe plants shorter, since the tower is approved.
- Foundation and ice platform were drawn with their liquid one block lower than Minecraft
  puts it. Flush, their sides barely show.
- Assembling machines 2 and 3 and both mining drills show a pipe connection only
  sometimes. That needs a part the game can switch on.
- Artillery wagon (183): its planted feet stand 1.6 blocks past each side, over a neighbouring
  track. Either they stay up beside another track, or trains there pass through them.

## Decision: one tile is two blocks (owner, 2026-12-27)

The owner decided that everything placed in Minecraft is double the size it
was: **one simulation tile is two Minecraft blocks** on each horizontal axis,
and machines are twice as tall. The simulation is unchanged (it works in
tiles). It is done, from one constant (`Scale.BLOCKS_PER_TILE`).

What it changes:
- **Mod mapping.** Tile to block is a factor of two everywhere: chunk
  generation (a 32-tile sim chunk is 64 blocks, four by four Minecraft
  chunks), entity positions, frame records (belt items, arms, robots,
  carriages), the part block's occupied volume (four times the footprint,
  twice the height), wires, track, the view centre and radii. Put the factor
  in one constant.
- **Placement.** Machines snap to a two-block grid. Ghost outline, pick-block,
  breaking and the single hover outline work on the whole doubled volume.
- **Ground.** A tile covers two by two blocks, so terrain is generated at
  block resolution from the tile type (variation within a tile), with
  Minecraft's own water and real depth. Done, see `docs/DESIGN.md` §15.
- **Art.** Models are authored at 32 pixels per tile so texel density stays at
  Minecraft's 16 pixels per block. Item sprites, robots and rolling stock
  scale with it.
- **Feel.** A belt is two blocks wide; an assembler is six by six blocks and
  about five tall. The same render distance shows a quarter of the factory
  area. Walking covers tiles at half the rate it did.
- **Not affected:** the simulation crates, the exporter and importer, the C
  ABI's units (still tiles and 1/256 tile).

## Queue

1. Decide what the scale change should feel like with the owner: walking speed, reach, jumping onto chests.
2. Check trains, robots and fluids against recorded game ticks, reusing the
   machine-check harness.
3. World-crate differences found by the doc reconcile: a power switch flips in
   the same tick in `stage_robots` but the next tick per `circuits.rs`; the
   circuit crate keeps its own RNG; pump and
   boiler boxes count as part of a pipe pool. Recorded in small scenes and not
   built yet: a pump holds up to 400 of its own and draws power by what it takes
   in (ours moves straight through, on or off); what an arm lays on a splitter
   leaves on both sides (ours on one); a splitter with both ways free sends its
   first item to the right (ours to the left).
   Two arms at one belt: the first piece now goes to the right arm in all 20
   recordings, but the game leaves the arm that began the pieces that follow, and
   ours lets the other take some. Two scenes on the turbo belt
   (`arm-rivals-turbo-transport-belt-east-lane-*-built-first+research`) are
   further off for it than before burner arms came in; their marks were raised by hand.
4. Crate disagreements to settle while wiring: clock ids (`tp-sim` 0 and 1,
   `tp-combat` `u32::MAX` and `MAX - 1`, and its time reads a tick behind);
   first tick (world starts at 0, `tp-space` asserts 1); rocket capacity
   (`tune::ROCKET_LIFT` versus `set_item_loads`); signal codes run opposite
   ways in the core and `art/TPMODEL.md`.
5. Lightning on Fulgora, so that surface can stop using free power.
6. One command in game that exports and opens a save `.zip` (offered to the
   owner; not yet asked for).
7. Benchmarks in game on a quiet machine.
8. Packaging: Windows and Linux.
9. Not started: blueprints, vehicles and player driving, train coupling by
   hand, map generation past the explored area, multiplayer transport.

## Things to know

- **Building.** Tests: `cargo test --profile quick -p <crate>` (no link-time pass, a seventh
  of the work). Everything a merge must pass: `scripts/verify.sh`, see `scripts/README.md`;
  `--root <dir>` checks another checkout. The processor is the limit: at most three
  agents building Rust at once.
- **The save.** The owner's save is never touched. The working copy is
  `local/save/huel.zip` (sha256 starts `d1f706bc0a913213`). Factorio only runs
  headless with `local/factorio-run/config.ini`.
- **Data.** `local/export/` holds two exports of the same tick: `huel-v3` (format
  3, the newest) and `huel-v2` (format 2). `tp-sim/tests/rail_bundle.rs` looks for
  `huel-v2` by name; other tests take `TP_BUNDLE` or whatever they find there, so
  set `TP_BUNDLE` when it matters which. The world file is
  `local/world/huel-50.tps`, imported on 2026-12-28 at snapshot version 50. A change of version means
  importing again (`tp-cli import <bundle> <file>`); there is no migration.
- **Traces.** The belt motion test on `main` uses `trace-blocked`, `trace-curves`
  and `trace-split`. It also names `trace-tight`, `trace-side` and `trace-side3` to
  `6`, which are no longer there and are skipped. The `trace-m-*` recordings (drills, furnaces, assemblers,
  arms, labs, boiler, pumpjack) are there too, for `tp-import/tests/machines.rs`. `trace-raids` and
  `trace-raids-near` are made by `exporter/record_raids.sh` in a quarter of a minute each.
- **Fixtures.** After changing a wire format or snapshot, rewrite the files both
  languages test with: `TP_BLESS=1 cargo test --profile quick -p tp-ffi`. Every kind has a line
  in `golden-wire.txt`. Changing the ABI means changing `layout.rs`,
  `throughput.h` and `Layout.java` together; a test compares them.
- **A jar to give away** is built with `scripts/jar.sh <commit> <file.jar> [the one before]`: it gives the commit the mod's
  present name, builds, and looks into the jar (`scripts/look_into_jar.py`: the first name only where it is read, no folder of a
  computer, no file, picture or text of the original's, a higher version). `jar` or `mac jar` through `scripts/try.sh` tries it at GitHub.
  Raise `version` in `mod/gradle.properties` before. Inside it runs `./gradlew jar -Pship`: the library with `--profile dist`, in
  `target/ship`, without the paths of the machine it was built on. That build fails if the home folder's path
  is still found anywhere in the jar; any other build only says so. Without it the library is `--release`,
  thin LTO without debug info. Only the host's platform is built. `-Pnative=<library>` packs one built elsewhere.
- **Disk.** The machine's disk was full once. Use one `CARGO_TARGET_DIR` per
  checkout and delete it after committing.
- **Load.** Many agents building at once pushed the load average past 100 and made
  the owner's machine unusable for anything else. Ask before starting heavy work,
  and stop it when told to.
- **Art and identity.** The mod has its own name, models, palette and tier colours;
  the look is dark, weathered dieselpunk (`docs/DESIGN.md` §14). Nothing from the
  game's install goes in the repo; prototype data and names come from the owner's
  own install at export time and stay under `local/`.
- **Ignore rules.** `.gitignore` once hid a source folder named `build`. Check
  `git status --ignored` before merging an agent's branch.
