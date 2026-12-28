# minetorio

An original factory-automation mod for Minecraft (Fabric). It imports a factory
layout exported from your own Factorio install and runs it in a native
simulation core, with Minecraft as the renderer.

- `docs/DESIGN.md` is the contract all code is written against.
- `crates/` is the Rust simulation core, `mod/` the Fabric mod,
  `exporter/` the script that runs inside Factorio, `art/` the generator for
  the mod's own models and textures.

## Exporter: making the file the mod asks for

The mod knows no recipes or speeds by itself. They come from your own Factorio. In the game, "Create New World" and
"Factorio saves..." on the list of worlds do that by themselves; `docs/FACTORIO-VERSIONS.md` says which Factorio, saves and
computers that works with. The same by hand, for work on the mod:

1. Copy a save out of Factorio's folder, any save, to a place of its own.
2. In a terminal, in the folder of this repository: `exporter/run_export.sh <the copy> <a new folder>`.
   It starts Factorio without a window, reads the copy and changes nothing. If Factorio is not where Steam
   puts it on a Mac, say where: `FACTORIO=<path of the program> exporter/run_export.sh ...`.
3. In Minecraft, in any world: `/throughput start <the new folder>` to begin with nothing built, or
   `/throughput open <the new folder>` for the factory of that save.

From then on every new world has the machines at once. `/throughput` alone tells what one can do.

Throughput ships none of Factorio's assets, text or data. It is not affiliated
with or endorsed by Wube Software.
