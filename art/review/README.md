# Item-by-item art review

The owner chose **Field Plant** (`art/explore/bw-field`, style bible in
`FIELD-PLANT.md` here) and now approves every placed item by hand, one by one.
"The idea is to get through every placed item."

## How it runs

- `items.json` is the register: every placed item, its family and its status
  (`todo`, `drawing`, `review`, `choices`, `redo`, `approved`), the number it
  was shown under, where its design lives, and what the owner said about it.
- The owner is sent numbered review sheets of about ten items
  (`art/explore/_shared2/review.py art/review/sheet-NN.json`, output in
  `local/art-review/`). He answers by number: yes, or what to change.
- Numbers are given once, whatever they are for. `next_number` in `items.json`
  is the next free one, but the register holds drawings only: sounds have
  numbers too, 674 to 686 so far, listed in `art/sound/README.md`. Whoever adds
  sounds raises `next_number` past them, and whoever draws after something else
  has taken numbers leaves a gap rather than take one twice.
- While he reviews one sheet, about ten agents draw the next ten items, one
  agent to an item.
- An item he does not approve goes to three agents, who each make one new
  variation in line with what he said. He is sent the three side by side,
  lettered A to C, and picks.
- Nothing is final until he says so. Expect to redo a lot.

## A task

You are given one item to draw, or one variation of an item to redraw. You are
one of many agents working at once, each in a folder of its own.

**Style.** Field Plant, exactly. Read `FIELD-PLANT.md`, then look at Field
Plant's own sheets in `local/art-directions/bw-field/sheets/` (`version.jpg`
first) and at the code of two or three machines in `art/explore/bw-field/`.
Its rules: nothing is poured (skids, jacks, sleepers, a steel cross); every
machine says how it was moved (lifting eyes, fork pockets, stencilled weights);
it is bolted from sections; the working part stands proud of its frame. One
dulled paint per family on a dark working base; tiers are eras of one idea,
marked with stencilled bars; late machines are clean and lit; belts are black
at every tier. One tile is two Minecraft blocks, 32 pixels; a player is 29
pixels tall. `art/explore/VARIANTS.md` explains the scale and what makes a
machine read as real rather than as a toy; `art/explore/ROUND3.md` says what
each machine does.

**The owner's standing complaints**, which every design must answer: machines
that are "implausible and totally unrecognisable", with "no unique silhouette,
colour, shape, design"; anything "arcadey" or "cartoonish"; steampunk. He wants
"hard dark realistic MACHINES", and a player "must be able to recognise what a
machine is and what type of that machine it is".

**What he has turned down in this review, and why** (read it as rules):
- "Too arcadey", "sell that it's a real thing and not a game object": colour
  over whole faces, big flat icons, heavy black outlines, glowing toy lamps.
  Put colour in bands, trims and lids; keep marks at stencil size; show how the
  thing opens, is lifted, is serviced.
- "Hard to tell what it is": the job must be visible at a glance.
- "Too old timey": no heritage railway, no lanterns, kiosks or ladders for show.
- "Silly": stubby proportions, soft round noses, toy stripes.
- "Weird ridges on the edges": no notches or saw-teeth along an outline.
- "Overall colour is wrong and too over the place": too many colours and too
  many equal parts. Two materials, one signature colour, one dominant shape.
- "More like a laser gun than a telescope": a weapon must look like that weapon.
- "Way too far the other way": a signal reinvented as a flat panel, a ground lamp
  and a light column. When an item has a shape everyone knows (a traffic light, a
  chest, a tap), keep that shape and spend the effort on making it look good.
- "The whole wagon should be military themed, not just the gun": an item belongs to
  one family from end to end. Do not bolt one family's part on another's body.
- He tends to pick the plainer, more literal design.

**Originality.** This is the mod's own artwork, drawn from real-world
machinery. Do not open or look at any game's images, do not search the web for
images, and do not reproduce any game's designs or colour schemes from memory.
Pick one real ancestor for the machine and commit to it.

**Set up.** Copy `art/explore/_task/` to `art/explore/<your slug>/`. Write
your model in a new `.py` file there with a `models()` function, using Field
Plant's `painters` and `shapes` (imported as in its own modules) and the kit
(`art/explore/_shared/README.md`, `art/explore/_shared2/README.md`). Do not
name a file `palette`, `painters` or `shapes`. If you truly need a colour
Field Plant lacks, put a `paints.json` in your folder (see `_task/build.py`);
otherwise use its paints. Field Plant's `finish` pass stamps some marks by
model name (panel marks on anything called `stone-wall`, for one): if it fights
your design, say so in your notes and skip it for that model. If your item is in
`art/explore/hp-reference/`, `bw-*` or another explore folder, you may start
from that module, but the result must be Field Plant.

    python3 art/explore/<slug>/build.py                          build (prints quads; ignore "still to do")
    python3 art/explore/_shared2/present.py <slug> --model <key> one model: all round, from above, beside a player
    python3 art/explore/_shared2/present.py <slug> scene-yard scene-iso scene-foot     in the world, among Field Plant's machines
    python3 art/explore/_shared2/check.py <slug>                 the rules

The build stands Field Plant's other machines beside yours, so the scenes show
your item in company. Your item appears in a scene only if that scene places it.

**What a good one has.**
- One real machine behind it, recognisable in black silhouette and from
  straight above, and unlike every other family.
- A place in its family: the same paint as its relatives, the same idea as its
  other tiers, with a difference you can see in the outline.
- Honest function: where things go in and come out is visible; if the machine
  has no facing it is the same on all sides; something on it can visibly move.
- Human scale: doors, ladders, rails, bolts and stencils at true size beside
  the 29-pixel player.
- A quad count inside the budget: 150 for one tile, 200 for two or three
  tiles, 350 for four, 600 for more, 900 only where your prompt says so.
  Items placed in thousands (belts, inserters, poles, pipes, rails, walls)
  must stay well inside it.

**Process.** Design it as a black shape from the south-east and as a plan from
above first. Build, look at your own PNG files beside the player and in a
scene, and revise: at least three passes, logged in
`local/art-directions/<slug>/notes.md`.

**Hand in.**
- The model, building cleanly, with the checker passing.
- `local/art-directions/<slug>/card.json`:
  `{"name": "Plain name", "ancestor": "the real machine", "caption": "under 70 characters: the ancestor and one thing to notice", "moves": "what turns or moves", "quads": 0}`
- `python3 art/explore/_shared2/present.py <slug> --model <key>` run last.

One Python process at a time, run with `nice`. Keep scratch scripts in your own
folder, not in the shared scratchpad: agents have overwritten each other's there. No git commits. Touch nothing
outside `art/explore/<slug>/` and `local/art-directions/<slug>/`; in
particular do not edit `art/explore/bw-field/` or `_shared*`.

**Report** in under 120 words: the ancestor, what the design is, what is
strongest and weakest about it, its quad count, and anything the tools could
not do.
