# The production art

The only source the mod's art is built from. Design work happens in `art/explore/`;
what the owner approves there is moved here and proven to be unchanged.

    python3 art/field/build.py [names]             build into local/field/
    python3 art/field/build.py --check [names]     compare with what was approved; writes nothing
    python3 art/field/build.py --accept [names]    the same, then record it in approved.json

Names may be patterns: `'*-belt'`. Python and Pillow are all it needs.

## What is here

| | |
|---|---|
| `palette.py` | every colour, and which materials are see-through |
| `painters.py` | what is drawn on faces; `finish`, the wear pass, is at the end |
| `shapes.py` | round, sloped and turned things made of boxes |
| `kit/` | boxes, parts, baking, packing, export. Knows nothing of this direction |
| `machines/` | one module per family. A section per design, its models in `MODELS` |
| `items.py` | the table: footprint, wear, shapes, moving parts, what to hide, notes |
| `adopt.py` | moves an approved design's code into its family's module |
| `regather.py` | every move made so far, with its options and hand edits; recreates `machines/` |
| `approved.json` | hash of each item as it was last accepted. Written by `--accept` only |

Nothing patches anything at import. A model gets its wear from its row in `items.py`,
not from its name.

## What comes out

`local/field/assets/throughput/` is laid out as the mod's own resources:
`tpmodels/<name>.json`, and under `textures/block/`

- `machine/<name>.png`, clear where the model is see-through;
- `machine/<name>_e.png`, the texels that give light;
- `machine/<name>_g.png`, the see-through texels at their real alpha, same UVs. The model
  names it as `glass`, and each box lists its faces that have any;
- `strip/<name>_<strip>.png` and `_e`, each with its `.mcmeta`, and `_stopped`, one frame.

`local/field/manifest.json` has the table with what follows from the models: parts and
their drivers, quads in all and per shape, parts with glass, files, and a hash that changes
when anything in the item does. `palette.json` and `glass.json` are for the review tools.

## Adding an approved item

1. The register (`art/review/items.json`) must say `approved` and name the design.
   `build.py --check` lists what is approved and not here.
2. `python3 art/field/adopt.py <design>/<file>.py <family>`. Read what it prints: names it
   changed because the family used them already, helpers it shared, and lines it left out.
   Its docstring has the options. A new family is a new name; give the module a docstring.
3. Bring what it left out into the shared files:
   - `paints.json`: into `palette.py`. If the name is taken by another colour, or the
     colour by another name, choose one name and adopt again with `--paint old=new`.
   - `PAINT.add` or `METAL.add`: into the sets at the top of `painters.py`. If only this
     model wears that material, use `worn` in the table instead.
   - `ERA` and `TILES`: `era` and `tiles` in the table.
   - `glass.json`: `SEE_THROUGH` in `palette.py`, or `opacity` in the table.
4. Add its row to `items.py`. The parts, notes and caption are in the design's `card.json`,
   `notes.md` and docstring. The build checks the row against the model.
5. `build.py --check <name>` must say `same`. It names the first thing that differs: the
   order of a set of strings, a helper shared that was not quite the same, a paint missing
   from `PAINT`. If shared code is the cause, give it an option; do not change the look.
6. `build.py --accept <name>`, then `build.py`. Add the call to the list in `regather.py`.

## Changing one

Change the design in its exploration folder and have it approved. Then adopt the file
again: its section is replaced, the others stay. Check and accept as above. Changes made
by hand inside a section are lost by that. Five files have such edits: `regather.py` holds
them, so make those modules with it and not from the command line.

If `--check` says an item is no longer the version that was recorded, both this set and
the approved files moved together: accept it only if the owner approved that.

Shared code (`painters.py`, `shapes.py`, `kit/`, `palette.py`) touches every item: run the
whole check after a change there. It uses about 90 seconds of processor time, in three
processes; on a busy machine it takes some minutes.

## Two things the mod may rely on

- Shape codes in the exported models are those of `art/TPMODEL.md` where that has a table
  for them. The designs of the lamp and the signals used others; `codes` in `items.py`
  translates, and the check translates back.
- Whatever the game must hide, dim or tint is a part of its own, listed under `states`.
