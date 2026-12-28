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
- **Bridge** (`tp-ffi`), ABI 5: frames as versioned sections per chunk, an item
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

## The night of 2026-12-28 (owner asleep; read this first)

The owner, at about 00:43: "create the sheets for me to skim and save them to the
download folder, but go ahead with what you decide for everything after these
last 20 approvals, going to sleep soon so I expect you to work through the night
and get as much done as possible come morning ... we can use as many 5.6 opus
extra bots as we can."

- **Still his to approve:** the last 20 placed items (sheets 25 on). Send the
  sheets, keep going, never mark one approved without his word. A design he has
  not seen may go into the mod provisionally if it is marked so in items.json.
- **Mine to decide:** everything he does not place: icons, natural ground, ores,
  trees, rocks, cliffs, enemies, asteroids, effects, screens' look, sounds. Same
  rules as always (original, real ancestors, Field Plant, no game art, no game
  names in our branding). Save skim sheets to `~/Downloads/Throughput art review/`.
- **The limit is the processor** (10 cores), not the number of agents. Mostly
  Rust test builds: some 55 test programs, each linked with thin LTO, in six
  checkouts at once. So: tests built without LTO; at most three agents building
  Rust at a time; drawing and writing agents beside them.
- **Order for code:** `integrate` into `main` when its full check accepts; then
  machines, core screens part, combat importer, space importer, one at a time,
  each with a full check; then `mod-wave5b` (two blocks a tile, loader), then the
  production art set in the mod. After that, new work from the queue: importing a
  save from inside the game, blueprints and building by ghost, vehicles, the
  multiplayer transport, packaging.
- **In the morning** he should find: `main` green, a list of what was done and
  decided, skim sheets in Downloads, and a jar he can try, if it is safe to.
- Power: the Mac was on battery with 46 minutes left at 00:48. If work stopped in
  the night, that is why. Everything is committed as it lands.

## Resumed (2026-12-27, about 23:55)

The owner freed the machine and asked for all build work to continue alongside
the art review: "all the original building agents can resume, keeping in mind
the new scale change and the ongoing texturing." The six agents in the table
below were resumed with their own context (SendMessage to each agent id) and
told: merge `main` first; the scale decision; keep out of `art/explore`,
`art/review` and `local/art-*`; `nice`, at most three build jobs, own target
directory; commit to their own branch, no merge, no push.

- The verification-script agent was also asked to run the whole verification on
  main's content and report: that is the check of the fluids-and-circuits
  import merge (`977241c`) still owed.
- Both mod agents were told not to start the scale change: it is its own pass
  after their two branches are merged, by one agent, because it touches the
  mapping everywhere. Each is to list where the tile-to-block factor must go;
  the drawing agent also lists what the model loader needs for the new art.
- Merge order when they report: verification script; machines; combat; then
  space (it reconciles the class-field widening after combat); the two mod
  branches; then the scale pass and the new art loader.
- With six builds and about thirty art agents the load average passed 80 for
  some minutes on this 10-core machine, then fell. The owner said he does not
  mind while he is not playing.

**State at 00:27 on 2026-12-28.**

- `main` at 7919d27 was verified in full: 429 Rust and 33 Java tests pass,
  huel-v3 imports with 0 refused, two 600-tick runs give the same checksum.
  Everything pushed since is art and notes. The benchmark still needs an idle
  machine.
- `integrate` holds main plus combat wiring, mod drawing 5b, the verification
  script, space (774d3ae) and, since 00:35, the core fixes 34dfdf7. It is not in
  `main` yet. 34dfdf7 alone was checked in full: 450 Rust tests, check-world
  10 of 10, import 0 refused, determinism all pass; two Java tests fail
  (`laterEventsDecodeToo`, `framesFollowTheMachines`) because that branch lacks
  space, which fixes them. (An earlier note here said it contained space. It did
  not.) The combination is being checked; merge into `main` only on ACCEPT.
- `scripts/verify.sh` runs its independent parts side by side, the timing last.
- 34dfdf7 fixes the rail corners (a chunk lists every piece that touches it),
  `out-of-map` ground, and the fluid books (0 unexplained over 600 ticks). The
  networks short of power are a demand fault: our assemblers craft on until the
  output slot is full. The machines branch (`agent-a78dcc195b126fe84`) already
  corrects that; both edit `drill.rs`. Rerun `check-world` after merging it.
- Screens are finished on `worktree-agent-a3fa4f2b8d3da0a65` (fb268fc) but need
  `docs/core-detail-parts.patch` in the core. The core agent (a2327608...) is
  doing that, with removal of queued research, a player's force over the C ABI,
  3,744 nauvis beacons whose modules import empty, and a pole that reads 0 W.
- The loader for the new art is finished on `mod-wave5b` (1933f3d). Its agent
  (a86ee63a...) is now making the **two-blocks-per-tile change** there, after
  merging `integrate` and the screens, with one hover outline per machine and
  pick-block. The loader needs two things from the art exporter: a `<name>_g.png`
  for see-through texels with `"glass"` on the model and its boxes, and
  `stopped` twins with `.mcmeta` for strips. Tell the production-set agent.
- Still running on their own branches: machines against the game's traces
  (a78dcc19...), combat importer (a4fda211...), space importer (a7d311d0...).
- Merge order: the core branch, machines, combat importer, space importer, then
  `mod-wave5b`; the full `scripts/verify.sh --java` before each push of code.

The text under the next heading describes the state at the pause.

## Paused (second pause, 2026-12-27 evening; over, see above)

`main` is at the merge of the fluids-and-circuits import (`977241c`) plus this
file. That merge was tested by its agent on its branch (all suites passing,
real save importing from `huel-v3` with 318,440 entities live) but the
coordinator's own run on `main` was interrupted by the pause: **re-run the
checks on `main` first when resuming** (all Rust suites with `--no-fail-fast`,
`tp-cli import local/export/huel-v3`, `check-world`, two `checksum` runs,
`bench`).

A playable demo of an earlier `main` is installed in the owner's Minecraft
(`throughput-0.1.0.jar`); the kit is in `local/demo/`. It predates the fluids
and circuits import and the drawing of trains and robots.

Branches stopped mid-work, each in its own checkout under `.claude/worktrees`
(all work committed; none pushed):

| Work | Checkout | Branch | Head | State when stopped |
|---|---|---|---|---|
| Machines against the game | `agent-a78dcc195b126fe84` | `worktree-agent-a78dcc195b126fe84` | WIP commit | Mid-work; 16 trace recordings in `local/export/trace-m-*`; output-full rule is its first priority |
| Combat wiring | `agent-a4fda211bb8e59fa9` | `worktree-agent-a4fda211bb8e59fa9` | `e26dae9` | About to run the full workspace and the real import |
| Space wiring | `agent-a7d311d02559fa5a1` | `worktree-agent-a7d311d02559fa5a1` | `defa242` | Fixtures blessed; was checking an importer test failure |
| Mod drawing | `mod-wave3` | `mod-wave5b` | `d5f3fb5` | Final four client runs were in progress |
| Mod screens | `agent-a3fa4f2b8d3da0a65` | `worktree-agent-a3fa4f2b8d3da0a65` | WIP commit | Most scenes passed; three failures being looked at |
| Verification script | `agent-a2327608c93c85dd2` | `worktree-agent-a2327608c93c85dd2` | `ad60573` | Script written; finishing its own checks |

None of these has reported, so none is reviewed. When resuming, continue each
agent if the session still has it, or brief a fresh one from this table and the
branch. Anything touching `tp-sim` merges one at a time: merge `main` into the
branch, re-run tests, re-bless `tp-ffi` fixtures last. Combat widens the class
field to six bits (ids 22 to 29, tags 90 to 99); space takes ids 30 to 39 and
tags 100 to 109 and makes the same widening, so reconcile the two.

Limits agreed with the owner: ask how much of the machine is free before
fanning out; stop at once when asked.

## Owner feedback from the first demo (not acted on yet; work is paused)

Mechanics: "looking like it works really well". Rail corners are not drawn.

Art: rejected. Needs a ground-up redo, not a repaint. One weathered style was
applied to everything; machines have no distinct silhouette, colour or
design; inserters look wrong; late-game machines such as labs should look
clean and new; concrete walls were drawn as small bricks with capitals.

Minecraft-nativeness, all wanted:
- one hover outline per machine, not one per block;
- pick-block on machines;
- walls (and anything else that should) connect;
- Minecraft's own water, with lakes that are actually deep, and a more real
  world generally instead of purpose-made ground blocks;
- the mod's machines placeable in an ordinary Minecraft world, and vanilla
  blocks placeable in a factory world.

## Art exploration (done; waiting for the owner to choose)

After the demo feedback the owner asked for several art directions to choose
between. Six were built, each with a style bible and the same 19 hero machines
on identical sheets: `brutalist-works`, `precision-works`, `salvage-frontier`,
`heavy-plant`, `dark-foundry`, `block-native`.

- Brief and method: `art/explore/BRIEF.md`, `art/explore/PHASE2.md`.
- Shared kit, presenter, checker and comparison: `art/explore/_shared/`.
- Each direction's code: `art/explore/<slug>/`.
- Outputs (git-ignored): `local/art-directions/<slug>/` (bible, review log,
  models, sheets) and `local/art-directions/compare/index.html`.

Next: the owner picks a direction or a mix; that becomes the single bible; the
ten hero machines are taken into the game for sign-off before any scale-out.
The mod's loader needs the kit's additions (rotated boxes, emissive pixels)
before these models can be shown in game. The art under `art/models` and the
mod's current assets are the rejected second pass and are to be replaced.

## Decision: one tile is two blocks (owner, 2026-12-27)

The owner decided that everything placed in Minecraft is double the size it
was: **one simulation tile is two Minecraft blocks** on each horizontal axis,
and machines are twice as tall. The simulation is unchanged (it works in
tiles). Nothing below has been done yet; every agent working on the mod, the
bridge's consumers or the art must build to it from now on.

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
  Minecraft's own water and real depth, per the owner's demo feedback.
- **Art.** Models are authored at 32 pixels per tile so texel density stays at
  Minecraft's 16 pixels per block. Item sprites, robots and rolling stock
  scale with it.
- **Feel.** A belt is two blocks wide; an assembler is six by six blocks and
  about five tall. The same render distance shows a quarter of the factory
  area. Walking covers tiles at half the rate it did.
- **Not affected:** the simulation crates, the exporter and importer, the C
  ABI's units (still tiles and 1/256 tile).

## Art direction chosen: Heavy Plant (owner, 2026-12-27)

The owner picked **Heavy Plant** from the six directions as the base, with
this verdict on round one: "far too arcadey"; wants "much more realistic
textures and shapes" and a version that is "more dieselpunk and darker". Round
two (brief in `art/explore/VARIANTS.md`) explores variants of Heavy Plant at
the doubled scale with different amounts of freedom (texture only, colour
only, shape, full, and studies of inserters, the lab and the belt family),
plus an expanded hero set. Outputs go to `local/art-directions/hp-*/`. The
main build stays paused during this round.

### Round two: done, waiting for the owner to choose (2026-12-27, late)

All sixteen agents finished. Code is in `art/explore/hp-*` with the double-scale
presenter in `art/explore/_shared2`; sheets are under `local/art-directions/`
(not committed). Rebuild the comparison with
`python3 art/explore/_shared2/compare.py` (about two minutes), then open
`local/art-directions/compare2/index.html`; `by-machine/<name>.png` shows one
machine across every variant and `feet.png` shows every variant from the same
spot at ground level.

| Folder | Freedom | Result in one line |
|---|---|---|
| `hp-base2x` | control | round one's art at the new scale |
| `hp-tex-dark`, `hp-tex-real`, `hp-tex-worn` | texture only | paint alone removes much of the arcade look; thick slabs and stepped drums remain |
| `hp-col-iron`, `-drab`, `-dulled`, `-night`, `-two-tone` | colour only | my order: Iron, Drab, Dulled, Night, Two-tone; families stop reading below about Oklab lightness 0.35 |
| `hp-shape-mass`, `-diesel`, `-eng`, `-detail` | shape | Diesel Works and Full kit (`-detail`) are strongest from the ground; Full kit has true round vessels |
| `hp-free-dark` ("Black Works"), `hp-free-real` | full | Black Works is the closest single answer to "darker, more dieselpunk"; both overrun the 600-quad budget on the chemical plant |
| `hp-study-arms`, `-belts`, `-lab` | study | arms: A knuckle-boom; belts: A trough for early tiers, D covered gallery for late; lab: D vacuum test cell |
| `hp-reference` | reference | 40 machines (adds rail, power, refining, defence, robots) in one style, 12,018 quads |

Ideas worth carrying whichever set wins: age follows technology (`hp-tex-worn`:
early machines rusted, late ones clean), true round vessels built from turned
boxes, shading worked out from each model's own shape, human-size ladders,
rails and doors.

What the game must gain for any of these: rotated boxes drawn in bulk, a
translucent layer for glass, light-giving pixels, 32-pixel-per-tile models, and
the within-machine corner darkening the presenter adds (the game will not do it
by default). Every set's inserter and fast inserter look too alike; that needs
its own answer.

Next, once the owner chooses: merge the choices into one style bible, rebuild
about ten hero machines, put them in the game for sign-off, then scale out.

## Art round three: Black Works, varied (owner, 2026-12-27, late; done, waiting for the owner to choose)

The owner looked at round two and said "I like the full freedom ones the
most". He chose **Black Works** (`hp-free-dark`) with the lab replaced by the
lab study's design C, the containment gallery, and said the beacon "doesn't
look good", the furnaces "need a ground up redesign" and the mining drill is
"pretty mid". He asked for six more full-freedom variations plus a control
(Black Works with only those changes), each to include a train on rails, a
refinery and a large mining drill, and for the presentation to be "super
clear": one sheet per version showing every machine and the machines in the
world.

- Brief: `art/explore/ROUND3.md`. Versions: `bw-control`, `bw-pitch`
  (blacker), `bw-foundry` (older and heavier), `bw-welded` (later),
  `bw-field` (field plant), `bw-skyline` (outline first), `bw-real` (crossed
  with Heavy Plant, Real). Code in `art/explore/bw-*`, outputs in
  `local/art-directions/bw-*`.
- Presenter additions in `art/explore/_shared2`: `scene-yard` and
  `scene-yard-eye` (a mine, smelters, refinery, lab and beacon, and a train on
  rails); a `version` sheet per version and `round3.py` (overview, one sheet
  per changed machine, index) were being built by an agent when this was
  written; `READY3.md` appears there when they work.
- All seven versions finished at about 23:00, pass `check.py`, and are inside
  the budgets (refinery and big drill up to 900; inserters 150; chemical plant
  600). Sheets were sent to the owner.
- Rebuild: `present.py <slug> version` per version (one tall sheet each:
  what is different, every machine, the changed machines close up, in the
  world, at scale); `round3.py` (per-machine sheets in
  `local/art-directions/round3/changed/`, index, and a very tall overview);
  `round3_summary.py` (the one-page summary: the same yard in all seven).
- The reviewer's read: `bw-skyline` is the easiest to tell machines apart
  (furnace tiers as bottle kiln, blast furnace, electrode smelter; hook and T
  inserters; mast and A-frame drills); `bw-pitch` is the darkest and still
  reads from above (paint on roofs and bands, a lamp colour per family);
  `bw-welded` is the calmest; `bw-field` has the best electric furnace from
  above; `bw-foundry` has the weakest mine and its locomotive's side rods lean
  towards the steampunk the owner rejected; `bw-real` has the quietest
  surfaces. Recommended to the owner: Skyline's shapes with Pitch's darkness
  part-way. Not yet decided by the owner.
- Every version's lab glass needs a translucent render layer in the game, and
  round vessels are many turned boxes: both are work for the mod's renderer.

## Field Plant, item by item (owner, from 2026-12-27 about 23:20; running)

After round three the owner chose **Field Plant** (`art/explore/bw-field`) and
set the process: he approves every placed item by hand. `art/review/README.md`
is the process and the brief every art agent works to; `art/review/items.json`
is the register of all 113 placed items with status, the number each was shown
under and what he said; `art/review/sheet-NN.json` are the sheets sent.

- A sheet is made with `python3 art/explore/_shared2/review.py new "Title"
  [@Heading | @same Heading] slug:key:Label ...`. It takes the next numbers
  (they run on across sheets and are never reused), draws into
  `local/art-review/`, and copies the JPEG to the owner's
  `~/Downloads/Throughput art review/`, as he asked.
- He said: do not wait for his feedback before starting the next items; about
  ten agents on the next ten while he reviews; for anything he does not
  approve, three agents each make one new variation in line with what he said.
  A small correction goes back to the agent that drew it (SendMessage).
- Each task is one agent in `art/explore/fp-<task>/` (a copy of
  `art/explore/_task/`), output in `local/art-directions/fp-<task>/`. Single
  items take an agent four to eight minutes.
- He later asked to double the number of design agents. On 2026-12-28 at 00:27:
  sheets 1 to 23 sent (items 1 to 157), **109 of 113 approved**. Left: the pair
  of rail signals (third try, brief in `art/review/SIGNALS.md`, folders
  `fp-signals-d/e/f`), the fluid wagon (`fp-wagon-fluid`) and the artillery
  wagon (`fp-wagon-artillery`). `items.json` has the current truth.
- The approved train is `fp-loco-b` (151). The simulation couples every vehicle
  7 tiles centre to centre, so all wagons are 6 tiles long, not 5; that keeps
  the gaps he approved.
- The buffer chest's mark in item 64 and in the approved chests (139) was two
  opposed arrows that looked like a swastika from far off; it is now a pair of
  mirrored arrowheads.
- `fp-stubs` refits the older machines' pipe connections to the approved wider
  pipe; he is to see before and after pictures.
- The production set (`art/field/`, output `local/field/`) gathers the approved
  designs for the mod; every model must be identical to the approved one. It is
  being built by agent ab6ea252... and is not committed yet.
- Later work this creates for the mod: the solar panel tilts as one moving part;
  the accumulator shows charge by swapping textures; a wagon's `load` part is
  hidden when empty; the silo opens on `progress` and its rocket rises only at 1.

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
  `local/world/huel.tps`. The file of 27 December (snapshot version 8) is too old to load, and
  was made before beacons kept their modules and poles carried power: import again. A change of
  version always means that; there is no migration.
- **Traces.** The belt motion test on `main` uses `trace-blocked`, `trace-curves`
  and `trace-split`. It also names `trace-tight`, `trace-side` and `trace-side3` to
  `6`, which are no longer there and are skipped. The `trace-m-*` recordings (drills, furnaces, assemblers,
  arms, labs, boiler, pumpjack) are there too, and nothing on `main` reads them.
- **Fixtures.** After changing a wire format or snapshot, rewrite the files both
  languages test with: `TP_BLESS=1 cargo test -p tp-ffi`. Every kind has a line
  in `golden-wire.txt`. Changing the ABI means changing `layout.rs`,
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
