# Throughput: where the work stands

Current state of `main` at `1df6069` (2026-12-27), read from the code and the
git log. `docs/DESIGN.md` says how things work; each of its sections ends with
the places where code and intent differ. The two sections marked COORDINATOR
cannot be read from the repository.

## Merged on `main`

- **World** (`tp-sim`): nine stages per tick; belts, power, inserters, crafters,
  drills, labs, beacons, circuits, fluids and heat, railways, robots, forces and
  research. Snapshot version 8.
- **Subsystem crates** wired into it: `tp-belt`, `tp-power`, `tp-fluid`,
  `tp-circuit`, `tp-rail`, `tp-logi`.
- **`tp-combat` and `tp-space`**: built and tested alone. Nothing calls them.
- **Exporter**, format 3. **Importer** (`tp-import`), formats 2 and 3: belts,
  machines, power, research, robots, railways. `tp-cli census | check | protos |
  import | check-world | run | checksum | bench`.
- **Bridge** (`tp-ffi`), ABI 4: frames as versioned sections per chunk, an item
  radius, records for robots, carriages, signals and standing belts; wires and
  track in the chunk query.
- **Mod** (Fabric, Minecraft 26.4.1): building, mining, screens, item ledger, all
  imported surfaces, real names and icons. No client thread that draws waits for
  the core.
- **Art**: 242 models, 98 aliases, 18 effects, about 380 icons.

There are 413 Rust test functions. This file was written without running them.

## Known broken, missing or unverified

**Import.** The importer is general, not tied to one save. Still missing, though
the world supports them: fluid contents and heat, mirrored machines, reactor fuel,
signal wires, combinators and circuit settings, power switches, circuit wait
conditions of trains, beacon modules. The prototype tables for these (`extra`,
`plumbing`, `signals.virtuals`) are not filled either. All surfaces run on
`free_power`, so imported networks supply nobody. Combat, space, damage, pollution
and players are in the bundle and not imported.

**World.** Burner inserters use no fuel. A drill cannot resume on its exported ore
tile. A restored part-filled hand leaves at once. Machines and drills do not
report to circuits, and signals cannot set recipes or requests. Train stops do not
write to or read limits from wires. Repair and upgrade jobs are never posted.
Linked belts and lane splitters behave as plain belts.

**Mod.** The renderer rebuilds everything every frame through `nat/Frame.java`
instead of using sections. Robots, trains, signals, wires and connected track reach
Java and are not drawn. Players can send world actions only (no circuits, pump
filters, requests, ghosts or trains). Everybody is on force 0.

**Wiring combat and space in** has to translate clock ids, the first tick, the
source of random numbers and rocket capacity (DESIGN §0 and §22). Classes from 22;
tags 90 to 99 for combat, 100 to 109 for space.

**Behaviour against the real game.** Only belts are compared with recorded motion;
a queue at a splitter sometimes moves a tick later in the game. All other rules
are unverified; DESIGN §22 says where each lives. Long free-running drift is not
measured.

**Performance.** There are no trustworthy numbers: earlier ones were taken on a
loaded machine and before frames were sectioned. Measure headless with `tp-cli
bench`, and in game with the tour (`./gradlew runClientGameTest -Pfactory=...`),
on an idle machine.

**Not built at all:** map generation beyond the explored area, blueprints, riding
and driving, multiplayer transport (the core is ready for it: deterministic,
action-only, snapshots, checksums), natives for Windows and Linux.

## In flight

Each of these is a branch in its own checkout under `.claude/worktrees`, not
yet merged. Merge order for anything touching `tp-sim` is one at a time: the
branch merges `main`, re-runs the tests, re-blesses `tp-ffi` fixtures last.

- **Fluids and circuits import** (`import-3a-openings`): rebasing onto the
  robots-and-rail import; also filling beacons, forces, recipe locks, ground
  classes 8 (lava) and 9 (open space), and typed records for export format 3.
  Until it merges, `tp-import` test `report_is_clean` fails on `main`.
- **Machines against the game**: inserters, crafters, drills and labs compared
  with recorded game ticks (`local/export/trace-m-*`). First priority is the
  output-full rule: machines currently craft to a full stack.
- **Combat wiring** and **space wiring** into `tp-sim`. Combat widens the class
  field to six bits and takes ids 22 to 29 and tags 90 to 99; space takes ids
  30 to 39 and tags 100 to 109.
- **Mod drawing** (`mod-wave5b`): renderer onto frame sections; robots,
  trains, signals, track, wires, pipes, lava, platform sky.
- **Mod screens**: trains, stops, roboports, logistic requests, combinators,
  fluids, beacons, research, power graph; Java bindings for tags 40 and up.
- **Demo kit** in `local/demo/`: jar, steps, flythrough, stills.
- **Verification script** (`scripts/verify.sh`).

## Queue

1. Map export format 3 (combat and space) onto the two wirings once merged.
2. Check trains, robots and fluids against recorded game ticks, reusing the
   machine-check harness.
3. World-crate differences found by the doc reconcile: a power switch flips in
   the same tick in `stage_robots` but the next tick per `circuits.rs`; the
   circuit crate keeps its own RNG; burner inserters use no fuel; pump and
   boiler boxes count as part of a pipe pool.
4. Crate disagreements to settle while wiring: clock ids (`tp-sim` 0 and 1,
   `tp-combat` `u32::MAX` and `MAX - 1`, and its time reads a tick behind);
   first tick (world starts at 0, `tp-space` asserts 1); rocket capacity
   (`tune::ROCKET_LIFT` versus `set_item_loads`); signal codes run opposite
   ways in the core and `art/TPMODEL.md`.
5. Lightning on Fulgora, so that surface can stop using free power.
6. One command in game that exports and opens a save `.zip` (offered to the
   owner; not yet asked for).
7. Benchmarks on a quiet machine, headless and in game.
8. Packaging: `--profile dist` for the jar's library; Windows and Linux.
9. Not started: blueprints, vehicles and player driving, train coupling by
   hand, map generation past the explored area, multiplayer transport.

## Things to know before resuming

- **The save.** The owner's save is never touched. The working copy is
  `local/save/huel.zip` (sha256 starts `d1f706bc0a913213`). Factorio only runs
  headless with `local/factorio-run/config.ini`.
- **Data.** `local/export/` holds two exports of the same tick: `huel-v3` (format
  3, the newest) and `huel-v2` (format 2). `tp-sim/tests/rail_bundle.rs` looks for
  `huel-v2` by name; other tests take `TP_BUNDLE` or whatever they find there, so
  set `TP_BUNDLE` when it matters which. The world file is
  `local/world/huel.tps`, snapshot version 8. A change of version means importing
  again; there is no migration.
- **Traces.** The belt motion test on `main` uses `trace-blocked`, `trace-curves`
  and `trace-split`. It also names `trace-tight`, `trace-side` and `trace-side3` to
  `6`, which are no longer there and are skipped. The `trace-m-*` recordings (drills, furnaces, assemblers,
  arms, labs, boiler, pumpjack) are there too, and nothing on `main` reads them.
- **Fixtures.** After changing a wire format or snapshot, rewrite the files both
  languages test with: `TP_BLESS=1 cargo test -p tp-ffi`. Kinds from tag 40 up are in
  `golden-wire-later.txt`, the rest in `golden-wire.txt`. Changing the ABI means changing `layout.rs`,
  `throughput.h` and `Layout.java` together; a test compares them.
- **Build profiles.** `release` is thin LTO without debug info. The library for the
  jar should be built with `--profile dist`; `mod/build.gradle` still builds
  `--release` and only for the host platform. `-Pnative=<library>` packs one built
  elsewhere.
- **Disk.** The machine's disk was full once. Use one `CARGO_TARGET_DIR` per
  checkout and delete it after committing. Agents' worktrees are under
  `.claude/worktrees`.
- **Load.** Many agents building at once pushed the load average past 100 and made
  the owner's machine unusable for anything else. Ask before starting heavy work,
  and stop it when told to.
- **Art and identity.** The mod has its own name, models, palette and tier colours;
  the look is dark, weathered dieselpunk (`docs/DESIGN.md` §14). Nothing from the
  game's install goes in the repo; prototype data and names come from the owner's
  own install at export time and stay under `local/`.
- **Ignore rules.** `.gitignore` once hid a source folder named `build`. Check
  `git status --ignored` before merging an agent's branch.
