# Working in the cloud

What one of Claude's cloud machines can do for this project, measured on 2026-12-28 on commit `bfe5fd9` with the
mends of this branch. Times are of one run each, with nothing else running, and with nothing built beforehand unless
it says so. Memory is the most that the whole machine used, about 0.4 GB of it before anything starts.

## Start here

    scripts/cloud_setup.sh

It took 138 seconds from nothing (no Java 25, empty Gradle and Cargo folders, a new clone), and may be run again. It
installs Java 25 and Mesa's software Vulkan, fetches the crates, Gradle, Fabric, the game and its assets, and compiles
the mod with its tests. It ends with a table, and says which hosts the network refuses. A new clone could then play the
in-game test without anything further.

Two things only the owner can allow, both once:

- **Hosts**, in the settings of the cloud environment. Allowed since 2026-12-28 in the environment these figures come
  from; another environment needs them again: `maven.fabricmc.net`, `libraries.minecraft.net`, `piston-meta.mojang.com`,
  `piston-data.mojang.com`, `resources.download.minecraft.net`.
- **Pushing.** Reading works because the repository is public. A push was refused with 403 until the owner had installed the
  Claude GitHub App on the repository (done on 2026-12-28): <https://github.com/apps/claude/installations/select_target>. What a session has not
  pushed is lost when its machine is put away.

## The machine

4 cores (Intel Xeon, 2.1 GHz), 15 GB of memory and no swap, 60 GB of free disk, no graphics chip; Ubuntu 24.04. Everything
here together takes about 3 GB of disk.

| | |
|---|---|
| There already | Rust 1.100.1 (the repository asks for no version of its own), Python 3.13 with Pillow 13, Xvfb, Java 21, git, clang |
| Installed by the script | Java 25 (Ubuntu's `openjdk-25-jdk-headless`), `mesa-vulkan-drivers` |
| Hosts that answer without being allowed | `index.crates.io`, `static.crates.io`, `static.rust-lang.org`, `repo.maven.apache.org`, `repo1.maven.org`, `services.gradle.org`, `plugins.gradle.org`, `pypi.org`, Ubuntu's packages |
| Refused until allowed | the five above |
| Refused, and not needed | `meta.fabricmc.net`, `launchermeta.mojang.com`, `api.adoptium.net` |

## What was tried

| Step | Works | Time | Memory | |
|---|---|---|---|---|
| `cargo test --profile quick --workspace --no-fail-fast` | yes | 87 s to build, 132 s to run | 2.0 GB | 569 pass, none fail. 29 of them have nothing to look at without the owner's recordings and pass empty: 15 say `skipped`, 14 say nothing |
| `./gradlew build` in `mod/` | yes | 112 s, downloads and the native library included | 2.5 GB | 132 Java tests pass. `libtp_ffi.so` is built and loaded |
| `python3 art/field/build.py --check` | runs, and **fails** | 143 s | 4.2 GB | 233 of 276 as recorded, see below |
| `scripts/verify.sh --java --art` | runs, ends in **REJECT** | 356 s with nothing built (then without Java, which had no hosts yet); 175 s with Rust built, Java included | 4.6 GB | Rust, rules and Java pass; art alone fails, see below; the save's steps are skipped without a bundle |
| `runClientGameTest -Ponly=InteractionClientTest` | yes | 67 s, or 114 s with the native library still to build | 5.4 GB | passes; its 31 pictures were looked at and are right |
| `runClientGameTest -Ponly=FactoryClientTest` | yes | 115 s | 5.1 GB | passes; the approved art is drawn as it should be |
| `runClientGameTest -Ponly=ScreensClientTest` | yes | 93 s | 3.9 GB | passes; its 15 pictures are right. Circuits and power only: the other screens need the real factory (`-Pscreens`) |
| `runClientGameTest -Ponly=OrdinaryClientTest` | starts, and **fails** | 33 s; 77 s once mended | 4.6 GB | `refused for another reason: [80]`: a fault of the test, see below |
| `runClientGameTest -Ponly=TwoPlayersTest` | starts, and **fails** | 82 s; 43 s once mended | 4.2 GB | `did not happen: a robot builds where somebody stands`: the same fault |
| two games at once, each `InteractionClientTest` in a clone of its own | yes | 104 s for both, against 67 s for one | 8.3 GB | both pass, with the same pictures |
| `runView` with a small world | yes | 142 s for three places | 5.7 GB | for the pictures a second |

**Pictures a second**, in a window of 854 by 480: 16 at eye level over wild ground, 13 from afar and 12 from above
(`runView -Pherd=0 -Pdistance=12`, the game running freely). The game tests report 36 in the gallery and 22 with 7,479
items on belts, but they hold the game in step. That is enough for pictures and for tests, not for judging speed.

**Two tests fail because of the tests, not of the cloud.** Since `e3c2f22` the players' force in `yard.tps` is no longer number 0,
which is now the enemy's. Three lines still build for force 0 "as a robot would", and the core refuses that with 80, `REJECT_WRONG_FORCE`:
`OrdinaryClientTest.java:270` and `TwoPlayersTest.java:216` and `217`, on `main` of 2026-12-28 (`c6e04e1`) as well. With 255 (no force named, so the
sender's own) as the last number of `Action.build` both pass here; tried in a clone, not changed on this branch.

## How much at once

Two games side by side are fine, and a fifth faster than one after the other. Each needs a checkout of its own, since the test's folder is
emptied at every start; Gradle's folder can be shared. The four cores are then fully used (load 8) and the game's server falls up to 8 seconds
behind, which these tests bear. So: two agents that play the game, or one that plays and one that writes. A third game would come near 12 of
the 15 GB, by calculation, and only wait for the processor. Do not measure times with anything beside it.

## The game without a screen

    cd mod
    timeout 900 xvfb-run -a -s '-screen 0 1920x1080x24' ./gradlew runClientGameTest -Ponly=InteractionClientTest

- The pictures are in `mod/run/screenshots`.
- It needs no account and no licence to accept: the development client plays offline. Its log complains that Minecraft's
  services and a sound device are missing. Both are harmless.
- It draws with Vulkan on the processor (lavapipe). The game passes that over unless `renderpearl.vulkan.allowcpudevice`
  is set; `mod/build.gradle` sets it on Linux machines without a graphics chip.
- OpenGL does not work under Xvfb: the game wants a window that can do sRGB, and Xvfb has none
  (`Couldn't find matching GLX visual`).
- **Use `timeout`.** If the game finds nothing to draw with, it does not end: it hung until it was stopped.
- In the test's own world machines are plain coloured boxes. That is right: it uses made-up names, for which there is no model.

## The art cannot be checked here, nor built

`--check` compares to the last digit, and Linux rounds some sines and angles differently from the owner's Mac. The angle of
a lump of `iron-ore` comes out as 83.70707493814265, not 83.70707493814267, and in `pipe` a corner falls on 9 and not on 8.
Four designs were looked into (`iron-ore`, `stone`, `pipe`, `chemical-plant`, where 67 of 131,072 pixels differ); that the
others have the same cause is likely, not proven. These 43 always differ here:

agricultural-tower, asteroid-collector, behemoth-spitter, big-biter, big-demolisher, big-electric-pole, big-spitter,
biochamber, biolab, biter-spawner, burner-mining-drill, calcite, captive-biter-spawner, cargo-bay, cargo-pod,
chemical-plant, cryogenic-plant, electric-furnace, flamethrower-turret, foundry, fulgoran-ruin-stonehenge, fusion-reactor,
iron-ore, lightning-collector, medium-biter, medium-demolisher, medium-spitter, nuclear-reactor, pipe, recycler, roboport,
rocket-silo-rocket, small-demolisher, small-promethium-asteroid, small-spitter, space-platform-hub, spidertron,
spitter-spawner, stone, sulfuric-acid-geyser, tesla-turret, thruster, tungsten-ore.

`track` fails too, because the approved files are only on the owner's machine.

So, in the cloud: **never commit what `art/build.py` or `art/field/build.py` writes, and never `--accept` or `--replace`.**
Designs can be drawn and looked at here; what goes into the mod is built on the Mac. A design outside this list that
differs was really changed. The cure would be to round angles before they are used, which changes the record of
approved designs, so it is the owner's to decide.

## What a cloud session can do, and what it cannot

Can:
- write and test the core and the mod, with all 569 and 132 tests;
- start the game, play the in-game tests, take pictures and look at them;
- draw designs for the owner to see.

Cannot:
- end `scripts/verify.sh --java --art` in ACCEPT, because of the art. Of the parts that `scripts/verify.sh --java` runs none failed, but
  without the owner's export it checks neither the real save nor the ten minutes against the real game. It does not replace the check before `main`;
- anything with the real factory (`-Pfactory`, `-Pplaces`, `-Ptracks`, `-Pland`), until the save comes here by a way that is not this repository;
- measure speed: four slow cores and no graphics chip;
- build a library for Mac or Windows.

## Traps

- `JAVA_HOME` points to Java 21, even with 25 installed, and Loom then says `Dependency requires at least JVM runtime version 25`.
  The script writes `org.gradle.java.home` into `~/.gradle/gradle.properties`; nothing in the repository changes.
- `HandsOff` uses a library that the game brings along on a Mac only. Elsewhere `mod/build.gradle` adds it to compile against.
- `verify.sh` alone keeps all four cores busy. With a game beside it, it would need some 10 of the 15 GB; that was not tried.

## Not tried

The tours and `-Pordinary` (they need a real factory), a jar with `-Pship`, more than two games on a machine, larger windows, and the script as the environment's own setup script, which would run before a session begins.
