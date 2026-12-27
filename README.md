# Throughput

An original factory-automation mod for Minecraft (Fabric). It imports a factory
layout exported from your own Factorio install and runs it in a native
simulation core, with Minecraft as the renderer.

- `docs/DESIGN.md` is the contract all code is written against.
- `crates/` is the Rust simulation core, `mod/` the Fabric mod,
  `exporter/` the script that runs inside Factorio, `art/` the generator for
  the mod's own models and textures.

Throughput ships none of Factorio's assets, text or data. It is not affiliated
with or endorsed by Wube Software.
