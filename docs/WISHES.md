# What the owner asked for

The owner's wishes, so that none is lost. A line leaves this file only when the owner has seen the thing in the game and is
content with it; "built" is not enough. Whoever picks one up writes the branch behind it. Newest list: 2026-12-28.

## First: statistics

| # | Wish | State |
|---|---|---|
| 1 | **Statistics screens in the style of Minecraft**, with everything the original game's have: production and consumption of items (by quality), fluids, machines built, kills, pollution, science; electricity by network (demand, supply, satisfaction, accumulators, by kind of machine). Time spans 5 s, 1 min, 10 min, 1 h, 10 h, 50 h, 250 h, 1000 h and all time; per planet or all together; graph, bars, search and filter by item | priority; `land/statistics` |
| 2 | **The same figures for programs**, so that faults can be found with them: headless from a world file, and from the running game (this computer only, read only, off unless switched on) | with 1 |

## Worlds and play

| # | Wish | State |
|---|---|---|
| 3 | Survival as agreed: six recipes at the crafting table, the exchange of five pairs through a chest, nothing researched, machines never lost | agreed, not begun |
| 4 | Ore fields in the worlds Minecraft makes | `land/ore-fields` |
| 5 | A flat factory world with a generator of our own that comes out like the original's: density, size, content, spacing and shape of ore, water, forests, cliffs, nests | `land/factory-map`: ore, oil and lakes are there (108 of 159 figures within 10 %); nests, ground, forests, cliffs next |
| 6 | **Map mode** (large, later): the whole factory from above, as in the original. Place, remove and rotate from the map, blueprints, open the inventories of machines from afar, what an ore field still holds when one points at it, and everything else that map does | not begun |
| 7 | **Get into trains**, with a proper cockpit view | not begun |
| 8 | Everything is tested from the basics against the real game: one machine in and out, two onto a belt, items a minute, for every item there is | `land/bench-basics`: 70 scenes of single machines, 56 agree to the piece; 40 of 115 kinds stand in a scene. Belts next |

## Polish

| # | Wish | State |
|---|---|---|
| 9 | Steam from steam engines and turbines, smoke from boilers, and the like wherever it fits (furnaces, refineries, drills' dust, welding sparks, rocket silo, locomotives) | `land/smoke`: engines, turbines, boilers, exchangers, furnaces, foundries, plants, drills, silo, locomotives. Later: the cloud of a rocket launch, smoking chimneys on Vulcanus |
| 10 | Arms do not clip into what stands beside them | the arm bends at its joints: cuts of 112 cm become 5 cm at most, by calculation; being built. Its sliding together waits for the owner's yes |
| 11 | What one bumps into fits what one sees, for every object | trees done; measured for the rest (solar panels, poles, signals, assemblers stop one too early); after the arms, from the drawn bodies |
| 12 | Pick-block takes the item of what one points at. Written once, and it does not work for the owner: find out why, in creative and in survival, for machines, belts, track, floors, trains | begun. By the code it works in creative for machines, belts and arms, not for trains, floors, ore and 1,817 pieces of track |
| 13 | Are trains too fast? **Measure against the real game first**; if they are right, leave them | **measured: speeds are right** (82.8 tiles a second at most in both). They stopped too late, 3 to 11 % more track: mended, in the main version |
| 14 | Better movement of biters | not begun |
| 15 | Placing shows the thing itself in faint glowing blue, with an arrow if it has a direction, and not only a mark on the highlight | begun, together with laying a row by holding the button (today a menu opens after the first piece) |
| 16 | A general round of polish: play it, look for what is unfinished, list it here | not begun |
| 17 | The name is **Minetorio**, everywhere (not Throughput) | by script, before the next jar |

Standing: it must run fast, the simulation above all; nothing may make multiplayer harder; nothing of the original game's in here.

## What the owner allows (2026-12-28)

- Every agent may push any branch to this repository whenever it is needed, unfinished ones too. Before each push: no personal details,
  no home-folder paths, nothing of the original game's, nothing of the owner's save. `main` still takes only what `scripts/verify.sh` accepts.
- Agents may work in Claude's cloud, as many as the plan can feed; never usage credits. The save may go there, but not through this public repository.
- One tester stays for good: plays the game and reports what clips, confuses or feels wrong.
