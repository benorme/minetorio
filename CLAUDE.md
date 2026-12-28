# Throughput: working notes for Claude

Throughput is an original factory mod for Minecraft (Fabric 26.4.1, Java 25) with a
deterministic Rust core. It imports a layout from the owner's own Factorio install.

Read, in this order:
1. `local/handoff/START-HERE.md`, if it exists: the full handoff (private, git-ignored).
2. `docs/STATUS.md`: where the work stands, the branches, what comes next.
3. `docs/DESIGN.md`: the contract all code follows.
4. `art/review/README.md` and `art/field/README.md`: how designs are approved and built.

Rules that never bend:
- The owner's save and their Factorio folder are never written to. Work on `local/save/huel.zip`,
  itself a copy. Factorio runs only headless, with `local/factorio-run/config.ini`.
- Never write to the owner's real Minecraft folder or touch their running game.
- Nothing of the game's (images, sounds, text, data) enters the repo or the jar; it stays under
  `local/`. Art is original, drawn from real machinery, never from the game's sprites or colours.
- This repository is public. No personal details, no unfinished branches pushed without a yes.
- Nothing may make multiplayer harder: the core changes only through actions.
- An item counts as approved only when the owner says so, by its number.

Before anything lands on `main`: `scripts/verify.sh --java --bundle local/export/huel-v3`
must end in ACCEPT. Own test runs: `cargo test --profile quick -p <crate>`.
