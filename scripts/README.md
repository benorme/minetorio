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
| check-world | `tp-cli check-world`: replay, snapshots, nothing lost. "Differ from the bundle" counts imported values unlike the export's; it is information, not a failure. |
| import | What became of the save. Refused entities, spilled items or ignored references give a warning. |
| determinism | The imported world run twice for `--ticks` ticks ends in the same state hash. |
| bench | Time of a whole tick. A warning if the load average is above half the cores: then do not compare the numbers. |
| java tests | The mod's unit tests, not the in-game ones. `--java` |
| art | The generated art on disk is what `art/build.py` makes. `--art` |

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

# Worlds

    scripts/worlds.py

Writes the mod's dimensions, dimension types, clocks, timelines and biomes: one of each per
surface, since every surface has a day of its own length. Change colours, fog, rain and the
length of dusk there, not in the files it writes.
