# Alpha: the world mode "minetorio"

**Status: being talked through. Nothing of it is built, and nothing is to be begun before the owner says so (2026-12-30).** The owner's answers below stand above the first table and above Claude's thoughts.
"Alpha" is the code name; in the game the mode is called "minetorio". The owner's words come first and in full. What is Claude's is marked so and decides nothing.

## Two names, the owner's word

**Tile** is a square of Factorio's grid, **Block** is one of Minecraft's. Both are written with a capital letter, everywhere and always. One Tile is 2 x 2 Blocks, and 2 Blocks high.

## The owner's points

"Plan" is plan of record: the owner said that everything is, unless they made clear that it is open. "Open" is what they put as a question or a guess.

| # | Point | |
|---|---|---|
| A1 | A new way to create a world, called "minetorio": the default, or the only, mode that we make things for | plan; default or only: open |
| A2 | Factorio worlds can still be opened | plan |
| A3 | Nauvis is a mostly normal Minecraft world: full underground, villages, dungeons, strongholds, underground cities, deepslate, the same ore mechanics | plan |
| A4 | Factorio's ore patches and the rest lie in it as often as in Factorio, as today in an ordinary Minecraft world | plan |
| A5 | What differs is how land is made and how high it is: much less up and down than Minecraft's. Hillocks, valleys, streams; not massive plains, "not just featureless flat" | plan |
| A6 | The factory stands on one single level (Y). Land is cleared and valleys are filled for it ("sort of wedded to") | plan |
| A7 | All ore lies on that same level and is belted to the factory | plan |
| A8 | Landfill flattens: it fills up whatever lies too low, over water or not, always to the one level, that of the ore and the factory | plan |
| A9 | It is used up by volume. One landfill is a cube, as high as it is wide. Filling half a height uses half of one. The half is not shown; it is remembered, and the next half takes one from the bag. A whole one carries the half on | plan |
| A10 | Cliff explosives level what is too high down to exactly the same level | plan |
| A11 | Why A8 to A10: a player may by accident not build on the level of the ore. It needs A5 to work | reason |
| A12 | After a certain grace distance from the start: small and very high mountain ranges | plan |
| A13 | Biomes stay mostly as they are, scaled to what is needed | plan |
| A14 | Oceans exist, "potentially in the factorio shapes" | plan; the shapes: open |
| A15 | Machines on another level than the ore: "should also probably be a requirement but I'm not sure" | open |
| A16 | An idea for A15, everything else staying as it is: belts can go up and down. One tile long, one high, no other slope. For the core it is an ordinary belt that goes on in the same direction; no turns on the way up; a belt going up or down may feed into the side of one above or below. It is drawn as a supported ramp | open |
| A17 | Trains get from level to level by elevated rails | open, with A16 |
| A18 | **The guiding thought**: the two games are melded as far as possible, without new features or behaviour where possible. No new block for belts going up, no factories in several layers as in Satisfactory, wood of Minecraft's trees is Factorio's wood, landfill works on Minecraft's oceans | plan |
| A19 | One stack size for everything: Minecraft's. Trains, chests and the player get more room for it. "Let me know if there is some impact on production" | plan; the impact: asked |
| A20 | A list of what matters for melding the two | asked, below |
| A21 | Robots fly across levels without a seam, and **buildings block them** unless a hole is left for them | plan |
| A22 | Biters and the like appear by themselves and as often as in Factorio | plan |
| A23 | Cars and tanks go up and down blocks | "I guess" |
| A24 | Lakes lie on the one level too | asked |
| A25 | Biters do not attack animals, bees and so on | plan |
| A26 | Mobs do not appear at night | "I think" |
| A27 | The other planets are made in a like way, not perfectly flat, each with its own: Vulcanus with single, lone volcanoes instead of ranges; the ice planet almost totally flat; and so on | plan |
| A28 | Nothing is built yet, usage is low; think it through together first | order |

## Facts that bear on it

Read from the original's data and from our own code, 2026-12-30.

- **One tile is two blocks** here. So a landfill cube is 2 x 2 x 2 blocks, and a belt that climbs one tile climbs two blocks.
- **Landfill costs 50 stone.** A dip one block deep, as large as one of Factorio's chunks (64 x 64 blocks), takes 512 landfill, which is 25,600 stone. Water ten blocks deep takes five a tile where Factorio takes one.
- **Cliff explosives need calcite**, which is found on Vulcanus. Before that nobody can level a hill with them. One clears 1.5 tiles round it.
- **Rail ramps** are 16 tiles long (32 blocks); a support carries 11 tiles.
- **Stack sizes** of 292 things: 1 (31 of them), 5 (13), 10 (38), 20 (32), 50 (98), 100 (62), 200 (18). A wagon has 40 slots, a steel chest 48, the player 80.
- **Walking**: Factorio's player runs 9 tiles a second, 18 of our blocks. Minecraft's sprints 5.6. With patches as often as in Factorio, the way to the next one takes about three times as long on foot.
- **A day on Nauvis** is 7 minutes, Minecraft's 20. **Health** is 250 there, 20 here.
- **Heights today**: in ordinary worlds every level that is built on is a flat map of its own, and the maps know nothing of each other. No belt, wire or pipe goes from one to another.

## What Claude thought first (before the answers; 1, 2, 5 and 6 are overtaken)

1. **One map, and every spot has one height.** The owner's ramp is an ordinary belt "to the game's mind". That works if the core keeps one flat map and height is only a mark on each tile, not a second map. Then ramps,
   robots, power and trains cost nothing and behave as in Factorio to the tick. What it rules out: one machine above another, so also a factory in a cave under the factory. That is A18's own wish.
2. **Other levels are steps of two blocks**, since a ramp climbs exactly that. The land has to be made so: flat tops lie 2, 4, 6 blocks above the floor.
3. **The floor lies at Minecraft's sea level.** Lakes, streams, oceans, beaches and villages then fit by themselves (A24: yes).
4. **Most land lies exactly on the floor from the start**, about two thirds, and ground that is nearly right is made right. Otherwise the stone for landfill eats the early game. The start is flat for about 300 blocks round, Factorio's own size of it.
5. **Hills before Vulcanus** are dug away with shovel and pickaxe, which is Minecraft's own part in it. Cliff explosives are for the big ones later. Calcite also lies in Minecraft's underground (in geodes), so mining for it could open them earlier without a new rule.
6. **Water costs one landfill a tile, however deep**, as in Factorio. Only dry dips cost by volume.
7. **Stacks: shown as Minecraft's, counted as Factorio's.** With 64 everywhere a wagon of ore holds 28 % more, of plates 36 % less, of circuits 68 % less, and no number of slots puts all three right. Artillery shells would go from 40 a wagon to 2,560. It changes
   how many trains are needed, how much chests buffer, and orders in imported saves such as "leave at 4,000 plates". Belts, arms, machines and robots do not care. So: a chest or wagon is full when Factorio's would be, but one sees and takes stacks of 64. The player's bag is Minecraft's, with more rows.
8. **Robots and roofs.** To steer thousands round buildings costs time every tick, and it would part us from Factorio's numbers. The hole can be had for nothing: a roboport, and a chest that robots serve, must see the sky. Under a roof without a hole it does not work, and says so. On the way they fly over what is there.

## What matters for melding the two

| | Factorio | Minecraft | How it could be |
|---|---|---|---|
| Goods both have | plates, ore, coal, stone, wood, brick, concrete, ice, fish | ingots, raw ore, coal, cobblestone, logs, bricks, concrete, ice, cod | one thing, Minecraft's name and picture (wishes 92, 109) |
| Goods only Minecraft has | none | gold, redstone, diamond, lapis, emerald | stay Minecraft's, no part in the factory |
| Ore | patches | veins in the ground | both; drills work on patches, veins are for the pickaxe |
| Trees | take up pollution, do not grow back | can be planted | Minecraft's trees with Factorio's part in pollution (110); planting then helps against it |
| Making things | by hand, anywhere | crafting table | each keeps its own; the list by hand is beside the inventory (97) |
| Chests, furnaces, hoppers | arms fill and empty them | hoppers do | arms work at Minecraft's chests and furnaces too |
| Water and lava | pumps | buckets, sources without end | pumps at any water of the floor's level; lava on Vulcanus |
| Signals | circuits | redstone | a lever or lamp could be read and switched by a wire; later |
| Day and night | 7 minutes | 20 minutes, beds | one has to win: solar power and accumulators depend on it. A bed must not skip the factory's time |
| Health and weapons | 250, guns, armour | 20, swords, bows, armour | one scale for both, so that biters fear a sword as little as they should |
| Food | none | hunger | open |
| Monsters | biters | zombies and so on | biters above ground; what lives in caves and dungeons is open |
| Animals, villagers | none | everywhere | biters leave animals alone; villages are open: does pollution bring biters to them? |
| Explosions, fire | break machines, burn trees | break blocks | shells and creepers: what may they do to land and machines? |
| Getting about | cars, tanks, trains, spidertron, armour that flies | horses, boats, minecarts, elytra | all of it; cars climb one block; steep mountains stop cars and biters, as cliffs do |
| Rails | trains | minecarts | both exist; two things called "rail" need two names |
| Light | lamps | torches, lamps | lamps light up Minecraft's world |
| Other worlds | planets | Nether, End | planets by rocket; whether the portals stay is open |
| Death | a body with one's things | things lie on the ground | one of them |
| Map | radar, chart | maps in the hand | ours; it shows heights |

## The owner's answers (30 December 2026)

They stand above everything that Claude wrote further up. Where the two differ, the answer holds.

| # | Answer | |
|---|---|---|
| B1 | Minecraft's calcite is Factorio's calcite, in everything | decided |
| B2 | Everything shows its Minecraft picture everywhere. Only what Minecraft does not have gets one of ours, in Minecraft's style (wish 92) | decided |
| B3 | Landfill costs what it costs in Factorio's flat world, **less the share that blocks fill already**. "We could simplify it a bit to save performance but that's the basic idea" | decided. Read as: never more than one a tile, however deep; a tile half filled costs half |
| B4 | One sees and takes stacks of 64. A chest or wagon is full when Factorio's would be. Behind it every item has a "weight", a word no player ever sees. When it is full the game says **"overloaded"** | decided |
| B5 | Roboports must see the sky. **Robots only fly where the sky is open above them all the way**: they rise from the roboport until their whole path has it | decided |
| B6 | Distances are fine, because of the Nether (B16) | decided |
| B7 | A day is 7 minutes. Beds only set where one comes back to life | decided |
| B8 | No monsters above ground at night. In caves and in other dimensions there are monsters | decided |
| B9 | Biters do not attack villagers and keep away from them, unless they are roused by the player, a turret, artillery and so on | decided |
| B10 | One health bar, Minecraft's, with a finer value behind it. Every attack of either game takes exactly the share of health that it takes in its own | decided: 12.5 of Factorio's points are one of Minecraft's |
| B11 | Full iron armour equals Factorio's lowest armour, full diamond equals power armour, full netherite is better than power armour by as much as it is better than diamond | decided ("maybe" for netherite) |
| B12 | Hunger exists; one farms animals and wheat as usual | decided |
| B13 | Planted trees may take up pollution | decided |
| B14 | **The one level is that of landfill, ore and lakes.** It is the average height that makes one add and remove the least ground | decided. That average is the **median** |
| B15 | **Machines can stand on any level, also under another factory.** "The world is NOT flat, the idea is simply that the player should want to make it so." So A15 is a yes, and Claude's "one map with one height for every spot" is off | decided |
| B16 | A network of Nether portals makes travel faster, "as in minecraft, on vulcanus". One must be able to see where portals come in and go out, perhaps with the map of Nauvis laid over it, showing where one is in the overworld | decided; what it says about Vulcanus is open, see 1 below |
| B17 | The End behaves as normal | decided |

## What follows from the answers (Claude)

- **Levels.** Every level is a flat map of its own, as today in ordinary worlds, and gets links to others: ramps, elevated rails, wires. Within a level all is Factorio's to the tick. Pollution, biters, research and robots belong to the planet, not to a level.
  Proposal: arms, beacons and the reach of a pole work on their own level only; wires, and pipes on ramps like belts, go between levels.
- **A lower factory has no robots**, since it does not see the sky (B5). It is also dark, so monsters appear there unless it is lit (B8).
- **Robots' climbing takes no time in the core**, only in the picture. Otherwise every flight would differ from Factorio's. The height is that of the highest thing on the straight line, looked up once a flight.
- **Weight is counted in Factorio's slots**: each kind of item fills slots of its own, as there. Else a chest with many kinds would hold more than in Factorio. Limits on chests and filters in wagons of imported saves go on working.
- **Cliff explosives stay late.** Calcite from Minecraft (B1) is not enough: their research needs Vulcanus' science pack and that of space. Until then one digs. Elevated rails need the production pack, so trains change levels late as well.
- **Armour in between**: Factorio has light, heavy, modular, power, power 2 and mech armour. Only light and power have a partner so far.

## The owner's second answers (30 December 2026)

| # | Answer | |
|---|---|---|
| C1 | B3 was read rightly: landfill never costs more than one a Tile, however deep, and less by the share that is filled already | confirmed |
| C2 | The one level is the median, reckoned from the land that the world generation makes, **without mountain ranges and ocean floors** | decided |
| C3 | Lower factories without robots are fine for now. "Potentially we need to look into this a bit more" | decided for now |
| C4 | Robots climb in the picture only; it takes no time | confirmed |
| C5 | Trains change levels late, with elevated rails | confirmed |
| C6 | **Vulcanus and the Nether are totally different places** | decided |
| C7 | Factories stand on every second Block of height only, counted from the one level | decided |
| C8 | The other modes stay for now. "minetorio" is probably the only one for 1.0 | decided |
| C9 | Only items go through portals, no belts and no trains | decided |
| C10 | Explosions, creepers', shells' and nuclear, break machines and leave holes | decided |
| C11 | Death: one's things stay in a body, as in Factorio | decided |
| C12 | The bag is forgiving: about 50 % more slots than in Factorio, with every armour | decided |
| C13 | Against biters diamond equals power armour and netherite equals power armour MK2 (B11 is overtaken for netherite). Against Minecraft's mobs both are what they are in Minecraft | decided |
| C14 | Enchantments add to it in proportion, as in Minecraft, against the attacks of both games | decided |
| C15 | Factorio's armour takes modules as in Factorio; Minecraft's takes none | decided |
| C16 | Veins underground: by pickaxe only | decided |
| C17 | Oceans are Minecraft's in everything but frequency, size and shape, which are Factorio's | decided |

## The owner's third answers (30 December 2026)

| # | Answer | |
|---|---|---|
| D1 | B16 meant Nauvis: the network of Nether portals makes travel faster **on Nauvis**. On other planets portals do not work, for now | decided |
| D2 | Factorio's armour takes all four armour places | decided |
| D3 | Only Minecraft's armour can be enchanted | decided |
| D4 | Heavy, modular and mech armour keep Factorio's own values against biters. Against Minecraft's mobs heavy and modular lie between iron and diamond, mech above netherite | decided |
| D5 | Robots for lower factories are left for later | decided |

## Still open

Nothing that a plan for building would have to wait for. Robots in lower factories (D5) and portals on other planets (D1) may come up again.
**The big features come with Alpha** (the owner, 30 December): saves as in Factorio, the research screen, armour, spidertron and weapons, and what the owner still sends before 3 January. See "The order" in `docs/WISHES.md`.
Next: a plan for building, in steps, shown to the owner before anything is begun; not before 3 January 2027, when the week's usage is new.

## The owner's words, in full

> MAJOR - please make sure every point here is recorded. Don't start implementing now as we are still low on usage, but I'd like to brainstorm this a bit with you. Most of what I'm about to say is plan of record unless I make it clear it's up for discussion. I'm thinking about have a new world creation mode just called "minetorio" where the idea is that its our default (or only) game mode that we make stuff for. You should still be able to open factorio worlds though. I think the idea is that it's a mostly normal minecraft world for nauvis (full underground, villages, dungeons, strongholds, underground cities, deepslate, same ore mechanics, etc) but have factorio patches of ore and stuff in the factorio frequency, as we do in the current factorio in a minecraft world preset. The difference is the terrain gen and height levels of the minecraft world. I am sort of wedded to the idea that the factory should exist on a single Y level and you have to clear out the land/ infill valleys etc to allow this. The current plan I have is that all ore also exists on the same level and you just belt it around to your factory. I think we should do this with landfill - when you place landfill it does the thing where it fills in area and gets used up accordingly even if it's not over water - it just flattens everything up to the right level. This should use up a fraction of the landfill assuming a single landfill is a cube that occupies an up/down (what I'm calling Y) dimension in the same length as the z/x. So if you fill in something exactly half a landfill height it doesn't use up one (but obfuscates that you've lost a half a landfill and the next time you use a half it decreases by one or if you use a whole that gets tracked across). Also, landfill will always fill to the same height, that of the ore and your factory. In addition I think we use cliff explosives to level stuff to the exact same Y level too, but for stuff above that level. This is the way I thought of to deal with the fact that a player may accidentally not build their machines on the same Y level as the ore patches. This will only really work if our general terrain height is less volatile than in minecraft. I don't necessarily want massive plains but a few hillocks and valleys and streams etc are what we should have. Not just featureless flat. In addition, and only after a certain grace period from spawn, we should have small and very high mountain ranges to add some real features. I think we can keep biomes as they are mostly, but just scale them in line with what we're needing. Oceans should be present too, but potentially in the factorio shapes. Let me know what you think, because having machines able to be placed on a different Y level to ore should also probably be a requirement but I'm not sure. The other idea I had was to keep everything I just said the same (same ore Y level, same Y level for landfill, cliff explosive behaviour as mentioned, flatter landscape, etc) but in order to allow some machines to be placed at different Y levels, allow both rails and belts to have a way to travel up as well as down. For belts this would be I think a 1 across 1 high only permissible gradient that I think to the games mind should just be a regular belt placed facing in the same direction as another belt (no turns allowed going up, but we could have a perpendicular upwards/downwards belt feed into the side of the belt above/below it) and just behave normally but be displayed as a supported ramp. For trains we need elevated rails as the mechanism for moving trains between Y levels. The current philosophy for this major feature - let's codename it Alpha - is that we meld each game's features as much as possible without creating any new features or behaviours where possible (no new block for transport belts going up, no multi-layer satisfactory style factories, wood from minecraft trees is the same as factorio wood, landfill works on minecraft oceans etc). One issue I've come across is the differing stack sizes - I think we ought to standardise on one. The way I thought to do this was increase the inventory size of factorio trains and chests and the player to allow us to just use minecraft stack sizes everywhere. Let me know if there is some impact on production from using Minecraft stack sizes that I haven't thought about. Please also write out a list of stuff that is important to meld between the two. One that I thought of was making bots seamless across different levels, and blocked by buildings unless we leave a hole for them to route through. Stuff like biters should spawn naturally and in the same frequency as in factorio in an Alpha world. I guess factorio cars and tanks should be able to travel up and down blocks in the new version? Lakes should be on the universal Y level too? Animals and bees and stuff should not be attacked by biters either and I think mobs should not spawn at night. Other factorio planets should have similar terrain gen to nauvis, in that it's not perfectly flat, but stuff like Vulcanus would be cool to do stuff like single lone volcanoes instead of mountain ranges, the ice planet probably should be almost totally flat, etc. Let me know what you think of this any any ideas you have and anything I haven't thought of.

### Second message, the answers

> OK going to answer your questions, let me know what is still open once I have. Minecraft calcite should behave just as factorio calcite - I've got a big ol list of notes of stuff I want you to add/fix/change, I don't think I've mentioned this particular point already, but everything should use its minecraft icon everywhere unless it doesn't exist in miencrat, in which case we make our own in the minecraft style. Landfill costing 50 stone each - you misunderstand - placing landfill costs the same as if you were placing it in 2d, proportionally less the amount that is already filled in by minecraft blocks. We could simplify it a bit to save performance but that's the basic idea. On 64 everywhere, let's see and tack stacks of 64 but a chest or wagon is full when factorio's would be. This would require a "weight" value for each item (backend name btw, no user ever sees "weight" as its not in either game) that fills up according to what a factorio thing would carry. We just say "overloaded" when something is full of weight. I like your idea with roboports having to see the sky, let's do that, then have robots only fly in paths that allow them uninterrupted sky always above them - the idea being that they fly up and up out of a roboport until their path has sky for the whole route. Distance should be fine - see nether idea later. 7 minutes and beds are just for respawn on day length. The no monsters thing just applies to above ground at night. In caves and other dimensions there are still monsters. Biters don't attack villagers, they avoid them unless aggroed on the player or a turret or an artillery etc. On health bar - all attacks from both games take proportionally the exact same amount of health and use the miencraft healthbar (with a more granular health value behind the scenes). Full Iron armour is the equivalent of the lowest tier factorio armour, full diamond the same as power armour and full netherite maybe the netherite->diamond ratio better than factorio power armour. Hunger exists and you just farm animals / wheat to get food as normal. Planet trees may suck up pollution. On the single height - theres just the unified Y level (remember this also: the Y level should be the mathematically modal/median? or whatever average results in you having to add/remove the least amount of ground) for landfill, ore, and lakes. machines can be placed at any level, including under another factory. The world is NOT flat, the idea is simply that the player should want to make it so. The nether idea is that you can use a minecraft nether network to travel faster, as in minecraft, on vulcanus. We need a good system for visualising where your nether portals enter and exit when youre in the end (perhaps a nauvis map overlay that shows where you are in the overworld). The end behaves as normal

### Third message, the second answers

> landfill understanding is correct, I think 'Tile' for factorio voxels/pixels and 'Block' for minecraft voxels should be the names of record, but capitalised for my benefit. Don't forget this. The one level should be the median, but only set from the mathematical median of the world gen (not including mountains ranges or ocean floors). Lower factories not having robots is fine for now. Potentially we need to look into this a bit more. Robot's climing should only be visual and take no extra time, correct. Agreed on trains changing levels coming late. Still open answers: 1. Vulcanus and the nether are totally different 2. every second block 3. the other modes stay for now but minetorio is probably going to be the only one for 1.0 4. only items through portals, no belts or trains 5. Yes 6. Stay in a body 7. Your bag should be forgiving, it has maybe 50% more slots at every armour tier than in factorio. 8. I'd actually say power armour is the equivalent of diamond in terms of defense from biters (normal for minecraft mobs) and netherite is the equivalent of power armour MK2 (normal for minecraft mobs). Enchantments increase protection proportionally on top of that for both modes, same as minecraft. Factorio amour takes modules just as in factorio, but minecraft armour does not. 9. Pickaxe only. 10. Minecraft's in everything but actual shape, factorios in frequency, size and shape.

### Fourth message, the third answers

> 1. I meant on nauvis, portals do not work on other planets. For now. 2. Agreed 3. Only minecraft's 4. Agreed. 5. yup
