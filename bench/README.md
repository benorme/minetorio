# The bench: small scenes, in the real game and here

Each scene is a small factory: one machine between two chests, two machines onto one belt, one
arm over bare ground. It is described once, in `scenes.py`, and built twice: in the real game by a
script mod, without a window, and in our core by the same actions a player's building uses. Both
start cold and run one and ten minutes. Then their figures are compared.

    bench/bench.py run [pattern...]      build them in our core and compare; --all also lists what agrees
    bench/bench.py show <scene>          everything both sides wrote down about one scene
    bench/bench.py prove [pattern...]    spoil every scene on our side: each has to turn red
    bench/bench.py table                 write it all for people into `local/basics.md`
    bench/bench.py cover                 which kinds of entity stand in a scene, and which in none
    bench/bench.py record [pattern...]   build them in the real game and keep its figures; --missing: only new ones
    bench/bench.py marks [pattern...]    take today's differences as what must not get worse

A pattern is a scene's name with `*`, or `step:3`. `run` takes `tp-cli` from
`$CARGO_TARGET_DIR/quick`; build it with `cargo build --profile quick -p tp-cli`, or name another
with `--cli`.

**What the game wrote down never enters the repository.** It lies in `local/bench/game.json`, beside
the marks. Without it everything here says so and skips. `record` needs the game, starts it without
a window with the settings in `local/factorio-run`, and takes the same lock as the other recordings,
so it never runs beside them.

## What counts as equal

| Figure | Allowed |
|---|---|
| pieces made, used, arrived; by quality | 2, or 0.5 %; one armful where arms carry twelve at once |
| the same where chance decides | also 3.5 times what chance spreads |
| tick of the first piece; every change in the hand of an arm that is followed | 2 ticks |
| what lies on the ground | nothing |
| what a tank holds, every tick | 1 unit, or 0.5 %; beside a machine what this may keep for itself (`spare`), 8 ticks sooner or later (`late`) |
| what an engine burnt | one tick at full power, or 0.5 % |
| on belts and in hands at the moment of counting | 10 %, or 8, or an armful for each of the arms |
| trains: speed, way, time, braking | one tick's worth, or 0.5 % |
| energy | 1 %; judged apart, it turns nothing red |

`verify.sh` runs all scenes that have a recording. It fails when a figure that agreed no longer does,
or one that did not is off by a further hundredth: that is what the marks hold, figure by figure.
When something came closer to the game, set the marks anew, so that it cannot slip back.
For a branch that is not in `main` yet, keep them in a file of their own with `--marks <file>`.

## Adding a scene

A machine that puts out by itself what it makes, as recyclers and drills do, gets a scene that uses
this way (`outlets`): an arm that takes its goods away says nothing about it. For a belt's tile that
is looked at, the recording also has `spots`: tick, lane and place of every piece that came onto it.

Write it in `scenes.py`: `chest`, `arm`, `belt`, `feed`, `drain`, `put` and at the end `done`, which
adds power and refuses things that stand in each other. Tiles that have to stay empty go into
`bare`, or a pole may end up there. Give it `wrong`: the one change that has to
turn it red. Then `record --missing`, `run` and `prove`. A scene that `prove` leaves green says
nothing; one whose arms are slower than its machine says something about arms.

Fields of a thing, beside `is`, `at` (its upper left tile) and `dir`:

| Field | Meaning |
|---|---|
| `q`, `recipe`, `modules`, `filter`, `limit`, `bar`, `splitter`, `station`, `places` (how many trains a station takes) | set by hand at tick 30 |
| `holds`, `fuel`, `fluid`, `orders` | put in at tick 60, from which all ticks are counted |
| `later` | built so many ticks after that |
| `name`, `watch` | its contents are compared; each arrival is noted. `out0` and `out1` count together |
| `look` | what an arm holds, a machine has made and still has, a chest or a belt's tile holds, a tank contains or an engine has burnt, after every tick, for so many ticks |
| `mid`, `trace` | a carriage: its middle; its place and speed after every tick |
