# The version sheet: ready

Run from the repo root.

    python3 art/explore/_shared2/present.py <slug> version      about 30 s; writes sheets/version.png and sheets/version.jpg

It is drawn only when you name it, so run it after your last build. It draws from your models, not from your other sheets.

What it reads:

- `bible.md`: the first heading is the title, the first sentence the pitch.
- `card.json`, in `art/explore/<slug>/` or `local/art-directions/<slug>/` (the first is used if both exist):
  `tag`, `changes` (up to eight lines shown), and `captions` keyed by model name (add `steel-furnace` if you built one).
  Without it the sheet has no tag, changes or captions.
- `heroes.json`: the line-up, in your groups. A listed model you have not built is drawn as a hatched box marked "missing".

Know this about the pictures:

- In "Every machine" and "The machines that changed", the two mining drills are turned to direction 8 (south), so the
  side the ore leaves by faces the viewer, at the lower left. Author them as before: ore leaves by the north at direction 0.
- The train is `locomotive`, then `cargo-wagon`, heading east on `straight-rail`, one tile between them.
- The machines that changed are each drawn to fill their panel, not at one scale. The line-up is at one scale.
- A changed machine you lack is left out, and so is a yard view about it.
- Look at `version.png` at full size and shrunk to the width of a laptop screen before you hand in.
- The yard's cameras were adjusted, and two of its players moved, after round three began; the machines have not moved.
  Draw `scene-yard scene-yard-eye` again if yours are older than this file.
- Do not run it while your build is writing: it reads each model and its texture separately and would mix old with new.
- Changed since this file first appeared: the marks before the `changes` lines printed as empty boxes, and nine changed
  machines now sit three, then two to a row. If your version sheet shows either fault, draw it again.
