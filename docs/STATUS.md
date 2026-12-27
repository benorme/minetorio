# Throughput: where the work stands

Paused on 2026-12-27 at the owner's request. Nothing is running. Do not start
builds, tests, agents or game runs until the owner says to resume.

## State of `main`

`main` is at `6a545d6` and is pushed to `github.com/benorme/minetorio`.

Merged and tested on `main` (295 tests pass across the world, belt, power,
fluid, circuit, robot, importer and bridge crates; the real save imports with
0 belt items spilled and 0 references ignored):

- Core primitives, design contract (`docs/DESIGN.md`).
- Six subsystem crates: `tp-belt`, `tp-power`, `tp-fluid`, `tp-circuit`,
  `tp-rail`, `tp-logi`.
- World crate `tp-sim` running in one tick: belts, power, inserters, crafters,
  drills, labs, circuits, fluids and heat, robots. World snapshot version 6.
- Exporter (format 2) and importer; `tp-cli import | run | bench | checksum |
  check-world`.
- Native bridge `tp-ffi` (ABI 3) and the Fabric mod: interaction, screens,
  surfaces, the real save opening in game.
- Art generator with 230 models and 375 icons in the dieselpunk style.

Not merged yet:

- **Rail wiring.** Branch `worktree-agent-a9331729b551a0044`, finished and
  tested on its own base, never rebased. `tp-rail` itself is on `main`, but
  trains do not run in the world on `main`.
- **Bridge part 3.** Branch `bridge-3`, stopped mid-work (see below).

## What was in flight when paused

1. **Bridge part 3** (`bridge-3`, checked out in
   `.claude/worktrees/agent-af47bc5f14f541450`). It has uncommitted edits in
   `crates/tp-belt/src/topo.rs` and `crates/tp-sim/src/view.rs`, and had only
   taken baseline measurements. Its brief:
   - Find the cause of the flaky test
     `tp-ffi tests::readers_do_not_disturb_a_powered_line` (a frame hash
     mismatch under load; passes alone).
   - Measure why the sim tick is 3.7 to 13.5 ms in game against about 0.3 ms
     headless. Suspected, not measured: filling the frame with every belt item
     in view each tick.
   - Rework frames into per-chunk sections with a version, rebuilt only when
     something in the chunk changed, plus a separate view radius for belt
     items. The mod's renderer then keeps vertex data per section.
2. **Rail merge round** (not started). The rail agent must merge `main` into
   its branch and then: class ids from 17 (they are packed in 5 bits and must
   be contiguous; 10 circuits, 11 to 15 fluids, 16 robots); action, event,
   reject and data tags in 70 to 79; world snapshot version 7; add its kinds
   to `tp-ffi` and re-bless fixtures (`TP_BLESS=1 cargo test -p tp-ffi`); put
   kinds Java cannot decode yet in `golden-wire-later.txt`. Seams to close
   now that circuits and fluids are on `main`: circuit wait conditions for
   trains, pumps at fluid wagons.

## Queue after that, in order

1. **Importer part 3.** Map the four new subsystems onto their builder
   methods (each wiring report lists them):
   - Fluids: mirrored machines (this closes the 140 open pipe joints in the
     real save), pooled segments, box contents, pump filters, heat, reactor
     fuel; fill `Prototypes.plumbing` and the fluid fields of `ResourceProto`.
   - Circuits: wires, combinator parameters, control behaviours, devices;
     fill `Prototypes.signals.virtuals` before `index()`.
   - Robots: roboports with docked robots, robots in flight, requests,
     storage filters, ghosts; fill `RoboportProto.kits`, `trash_slots`, the
     robot bonuses.
   - Rail: track with exported ends, crossings, signals, stops, trains; fill
     `Prototypes.rail`.
   Then stop using `free_power` on surfaces that have generators.
2. **World-crate fixes found by the import:** a drill cannot resume on its
   exported ore tile; a part-filled inserter hand leaves at once; burner
   inserters use no fuel; boilers on one pipe run do not share load; a
   roboport has no energy buffer; logistic-network contents are not available
   as a circuit signal.
3. **Accessors the bridge and mod asked for:** `arm_settings`, `arm_progress`,
   `splitter_config`, `loader_store`, `produced`, one combined view visitor;
   `GiveItems` with a sequence number; a forces table (the mod's `forceOf`
   returns 0, so building in the real save may use the wrong force); a
   belt-stalled signal for stopped-belt textures; connection masks for pipes,
   walls and heat pipes in `shape`; rail paths.
4. **Mod wave 5:** adopt sectioned frames; find the 130 to 210 ms worst
   frames; draw trains, robots, electric wires, connected pipes, and curved
   and diagonal rails from the track kit; tour the other surfaces; Distant
   Horizons slabs; Iris with a shader pack.
5. **Check against the real game** with recorded traces: inserters, crafters,
   fluids, trains, robots. Every unverified rule is in a table: `tp-sim`
   `tune.rs`, `tp-rail` `tuning.rs`, `tp-logi` `rules.rs`, `tp-belt`
   `geom.rs`. Known difference: a queued splitter sometimes moves one tick
   later in the game. Free-running drift is not measured.
6. **Benchmarks on an idle machine**, headless and in game. Every number so
   far was taken at a load average of 25 to 110.
7. **Packaging:** build the jar's library with `--profile dist`; natives for
   Windows and Linux.

## Not built at all

Enemies and combat, map generation beyond the explored area, blueprints,
space-platform mechanics, player driving and train coupling, multiplayer
transport (the core is ready for it: deterministic, action-only, snapshots,
checksums).

## Things to know before resuming

- **The save.** The owner's save is never touched. The working copy is
  `local/save/huel.zip` (sha256 starts `d1f706bc0a913213`). Factorio only runs
  headless with `local/factorio-run/config.ini`.
- **Data.** The export in use is `local/export/huel-v2` (format 2). The world
  file is `local/world/huel.tps`. Three trace recordings are kept for the
  belt motion test: `trace-blocked`, `trace-curves`, `trace-split`.
- **Disk.** The machine's disk was full once. Build profiles are slim now
  (thin LTO, no debug info). Use one `CARGO_TARGET_DIR` per checkout and
  delete it after committing. Agents' worktrees are under `.claude/worktrees`.
- **Load.** Many agents building at once pushed the load average past 100 and
  made the owner's machine unusable for anything else. Run fewer at a time,
  and ask before starting heavy work.
- **Art and identity.** The mod has its own name, models, palette and tier
  colours; the look is dark, weathered dieselpunk (`docs/DESIGN.md` §14).
  Nothing from the game's install goes in the repo; prototype data and names
  come from the owner's own install at export time and stay under `local/`.
- **Ignore rules.** `.gitignore` once hid a source folder named `build`. It
  is fixed; check `git status --ignored` before merging an agent's branch.
