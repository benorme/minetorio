# Which Factorio, which saves, which computers

The mod holds no recipe, speed or cost of Factorio's. It asks the player's own copy of the game: Factorio is started
without a window and without sound, with a small mod of ours that writes down what is in the game and in the save. So the
numbers are those of the version, and of the parts of the game, that this player has. They are kept with each world; a
world that exists stays as it is when Factorio is updated later.

Factorio's own folders are only read. The save is copied first, and the game works on that copy, with a configuration and
a folder for its files that are ours.

"Tried" means with the real game, 2.1.28 from Steam, on a Mac with an Apple chip. "By test" means with a made-up Factorio.

## Factorio itself

| What | What happens | How we know |
|---|---|---|
| 2.1 from Steam, on a Mac | works | tried |
| Older than 2.1 | refused before it is started: "this Minetorio can read 2.1 only. Update Factorio" | by test |
| 2.2 or later | refused in the same way: "A newer Minetorio is needed" | by test |
| Not there, or somewhere unusual | the player is told, and can show the folder it is in | found in the usual places: by test. The window for choosing: by hand only |
| From Factorio's own site | looked for in the usual places; it should behave the same | not tried |
| The free demo | not known whether it takes mods and other saves | not tried |

Our mod names one version of Factorio, 2.1, and every other one leaves it out. A new version therefore needs a look at our
mod, and at whatever Factorio has changed in what mods can ask, before it is let in.

## Saves

| What | What happens | How we know |
|---|---|---|
| Written by 2.1, with Space Age | works | tried, with a large factory (51 MB) that was then played in, and a new small map |
| Written by 2.1 without Space Age | copied; the world was opened, left and opened again | tried, with a new small map |
| On a computer with the base game only | the same | tried, with a Factorio that was shown its base game only |
| None: only the machines, for a new world, base game only | fetched | tried |
| With Space Age, on a computer without it | refused: "played with Space Age, which the Factorio on this computer does not have" | by test, and tried with that same Factorio |
| Written by a newer Factorio than the one here | refused: "Update Factorio, then copy again" | by test |
| Written by 1.1.0, 1.1.2, 1.2.0, 1.2.19, 2.0.0, 2.0.7, 2.0.22, 2.0.69 | opens; Factorio brings the copy up to date by itself, as when a player opens it | tried up to the finished copy, one small save of each; not opened in Minecraft |
| Written by 1.0 | let through | not tried: there was no such save |
| Older than 1.0 | refused: "too old"; it has to be opened and saved with a version in between | Factorio's own refusal: tried with a save that only claims to be so old |
| With mods from the portal | refused, and the mods are named | tried, with a save made with a small mod of our own. Not tried with one from the portal |
| Damaged, or just being written | refused in plain words | tried, with a save cut in half |

Mods are refused because the mod would have to have a model and a rule for each of their machines. Copying such a save
without its mods would silently leave part of the factory out.

If Minecraft is closed by force while a save is being copied, Factorio reads on in the background and stops
by itself at the end. A copy that is started before that ends it first; it ends only the Factorio that we started, never
one the player has open. What is left over is cleared away then too. Tried with the real Factorio.

## Computers

| What | State |
|---|---|
| Mac with an Apple chip | works |
| Mac with an Intel chip | the core builds, and the tests of the core and of the mod pass, on a machine of GitHub's. The half of Factorio that is for Intel copied a small save on a Mac with an Apple chip, through Apple's translator. **Not tried: the game with a window, and the real Factorio on such a Mac** |
| Windows | the same, copying a save with a made-up Factorio included. **Not tried: the game with a window, and copying with the real Factorio.** Factorio is looked for where Steam and its own installer put it |
| Linux | our tests run there, those that play the game too, with a made-up Factorio. Never tried with the real one |

`scripts/try.sh <commit> "windows java" "windows rust" "intel-mac java" "intel-mac rust"` runs those tests again.

A built mod carries the core for the kind of computer it was built on, and no other. On another one it has no machines.

On Windows and Linux it is open whether a Factorio from Steam can be started by us, or insists on being started by Steam.

## Several players

Only the computer that has the world needs Factorio. Somebody who joins from another one needs none; but so far their game
knows little of the factory, see "guest" in `DESIGN.md`.
