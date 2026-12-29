# Checking a merge

    scripts/verify.sh [--quick] [--java] [--art] [--bundle <dir>] [--ticks N]

The parts run side by side, so their progress lines mix; the timing run comes last,
alone. Run it from inside the checkout to be judged; a path to another checkout's copy
works too. It ends with one table and `ACCEPT` or `REJECT`, and exits with 1 if
any step failed. Progress is printed above the table, full logs are in the
folder named below it.

- **PASS**: the check ran and holds. **FAIL**: it ran and does not, or broke.
- **WARN**: read the line, then decide. **SKIP**: it did not run, and why.

| Step | What it means |
| --- | --- |
| exports | Only shown if an export was still being written, or lacks its manifest, after waiting up to 4 minutes. Failing tests of the real save may be due to that. |
| rust tests | All workspace tests in release mode. A test binary that dies early counts as a failure. |
| determinism rules | Text search in the simulation crates, tests left out: walking a hash map, `unsafe`, `mul_add`, libm functions, clocks, floats kept in structs. Hits are only a warning. Float fields found harmless are listed under `REVIEWED` in `verify_report.py`. |
| stored worlds | `crates/tp-ffi/older/`: worlds as each form stored them. Those on `origin/main` must be unchanged; new ones may come. |
| check-world | `tp-cli check-world`: replay, snapshots, nothing lost. "Differ from the bundle" counts imported values unlike the export's; it is information, not a failure. |
| import | What became of the save. Refused entities, spilled items or ignored references give a warning. |
| determinism | The imported world run twice for `--ticks` ticks ends in the same state hash. |
| ten minutes | What every surface made in ten minutes, against the real game: no figure is further off than when the marks were set, neither below nor above. `ten-minutes.log` lists what moved. Skipped without a recording. |
| small scenes | Small factories built in the real game and here (`bench/README.md`): no figure that agreed differs now, none is further off than when the marks were set. `scenes.log` lists what differs. Skipped without recordings. |
| bench | Time of a whole tick. A warning if the load average is above half the cores: then do not compare the numbers. |
| java tests | The mod's unit tests, not the in-game ones. `--java` |
| art | Every design is what the owner approved or what was decided, by `art/field/approved.json` and the approved files; a changed one fails, by name. The generated art on disk is what `art/build.py` makes. `--art` |

Notes:

- `--quick` tests only the crates that differ from `origin/main`, not the crates
  that use them, and skips the save. It does not replace a full run.
- The save steps need an export under `local/export/` of this checkout, and take
  the newest format the reader supports. `--bundle` picks another one, for the
  tests as well.
- The tests also look in the folders above, so in a worktree they may read the
  main checkout's export while the save steps are skipped.
- Builds go to `CARGO_TARGET_DIR`, or `target/verify`. The imported world is a
  temporary file; nothing under `local/` is written.
- On a shared machine: `CARGO_BUILD_JOBS=3 RUST_TEST_THREADS=3 nice scripts/verify.sh`.

# Ten minutes against the real game

    scripts/ten_minutes.py <world.tps> [--cli <tp-cli>] [--set]

A short run hides a stall, because what lies on the belts feeds the machines for minutes.
This compares ten minutes, by surface and by what was made, with the game's own statistics.
The recording and the marks lie in `local/ten-minutes` and never enter the repository.
It also fails if an arm stands for the last 1,800 ticks with something in hand for a machine that
is not full of its own product. The game has none of these; each is a machine locked up for good.
When something came closer to the game, take the run as the new marks with `--set`, so that
it cannot be lost again. Run it before a merge that touches machines, arms, belts, pipes or trains.

# Whether the statistics are kept

    scripts/try.sh <commit> "run kept"                 on GitHub, with the test's own worlds
    cd mod && ./gradlew kept [-Pworld=<file.tps>]      here, and with a copied save beside them

The game itself is started four times, as a player would: play, leave the world, open it again and end the game in the
middle; open them all, let the game save by itself (the five minutes are cut short), play on and kill it; look at what is
left, and kill it while it writes a save; open the save before that one. Each time every figure over every span has to be
the same as when it was saved. The log says how many seconds of play were lost (`mod/run/kept`, lines with `KEPT`).

# Asking what the factory does

    tp-cli stats <world.tps> [--ticks N] [--json] [kind=... name=value ...]...

Runs the world for so many ticks and answers questions about it; each `kind=` begins a new one.
Without `--json` a table for people, with it one line of JSON to a question. In a running game the mod's screen
(key P) asks the same.

| Word | Means |
| --- | --- |
| `kind` | `items`, `fluids`, `machines` (built and removed), `kills` (killed and lost), `science`, `pollution`, `power`, `idle` (machines that stand still, by cause), `world` (the names there are) |
| `span` | `5s`, `1m`, `10m` (if left out), `1h`, `10h`, `50h`, `250h`, `1000h`, `all` |
| `surface` | one planet or platform by name; all if left out |
| `sort` | `amount`, `used`, `falling`, `rising`, `name` |
| `top` | so many lines |
| `names` | only these, with commas between; for pollution also `tiles`, `trees`, `nests`, for power `accumulators` |
| `quality` | `sum` (if left out), `each`, or one by name |
| `points` | `1` for the course over time, at most 300 points; the last may be shorter, see `last_point_ticks` |
| `force` | whose figures: `player` for what the screen shows. All sides together if left out, so that a nest the player destroyed is both killed and lost |
| `net` | one electric network by its number |

`trend` is the last quarter of the span against the first: 0.5 is half as much. To find a fault:

- **Which item falls?** `tp-cli stats w.tps --ticks 36000 kind=items span=10m sort=falling top=20`. Do not
  trust the top of the list at once: what is made from a thing falls with it. Look at the raw
  materials among them, then at when it began, with `points=1 names=...`.
- **Which machines stand still, for want of what?** `kind=idle surface=nauvis top=20`. It gives a place
  (`example`, in tiles) for each cause.
- **Is there too little electricity?** `kind=power`: `worst_satisfaction` of each network over the span, and
  what each kind of machine wanted and got.

Items made and used in ten minutes against the real game: `scripts/ten_minutes.py`.

In a running game a program on the same computer can ask too, if `config/throughput.properties` in the
game's folder says `statistics-port=8157` (any port; without the line there is no such service):

    curl 'http://127.0.0.1:8157/statistics?kind=items&span=10m&sort=falling&top=20'

It only answers, one question at a time, and hears nobody but this computer.

# Worlds

    scripts/worlds.py

Writes the mod's dimensions, dimension types, clocks, timelines and biomes: one of each per
surface, since every surface has a day of its own length. Change colours, fog, rain and the
length of dusk there, not in the files it writes.

# Loading times

    cd mod && ./gradlew runTimes -Pworld=<file.tps> [-Pprofile=<file.jfr>]

Starts the game, opens the world in a new save under `mod/run/times`, and logs (`TIMES`) how
long a view of 32 chunks takes over the base, over wild land, and over the base again from the
disk: until the chunks are there, and until nothing is left to draw for a second. Use this, not
the client game tests, for loading: they hold server and client in step, and the server makes
chunks only in what is left of a tick, so they measure waiting. Times differ by half from run
to run on a busy machine. Compare two builds in turns, and note the load.

# Client game tests

    cd mod && ./gradlew runClientGameTest [-Ponly=<Test>,<Test>] [-Pland=<file.tps>]

Without a property the ordinary tests run. `-Ponly` names those that should; `-Pland` adds the
landscape test, which takes pictures of every planet and checks shores, buckets, landfill, a
pump, trees, and the height maps, also after digging and after loading the save again.

# On a cloud machine

    scripts/cloud_setup.sh

Brings a fresh Linux machine to where the tests, the mod's build and the game without a screen run, in two to three
minutes. What works there and what does not: `docs/CLOUD.md`.
