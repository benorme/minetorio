# Field Plant

Black Works as plant that one engineer sets down on a frontier and bolts together: every machine arrives as a unit, on a skid or on jacks, with the eyes, pockets and stencils it was moved by. It keeps Black Works' dark working base, dulled family paints and real round vessels; it loses every foundation.

The review log is in `notes.md`.

## What makes it field plant
- **Nothing is poured.** Early machines stand on timber sleepers and planks, middle ones on a welded channel skid, late ones on graphite skids, jacking columns or a steel cross. Feet sit on bare ground.
- **It says how it was moved.** Lifting eyes on every heavy lid, fork pockets in the base with their doubler in the family paint, corner castings on the late modules, weights and unit numbers in stencil.
- **It is bolted from sections.** Flanges, hoops, split girders, tank staves, coupling plates on every belt length, precast wall panels with a joint at every tile.
- **The working part stands proud of the frame.** This is the guard against "the same box with a different sticker": no two families share a base type and an outline.

## Families
| Family | Real ancestor | Stands on | Outline | From above |
|---|---|---|---|---|
| Belts | sectional quarry conveyor | trestle feet | low strip | black, pinned joints |
| Inserters | loader crane | four outriggers | raised elbow, grab | orange stroke, hazard-striped feet |
| Assemblers | press: belt-driven, hydraulic, servo cell | plank sled; skid; ISO-cornered cell | waisted block | blue between roller tables |
| Furnaces | cupola; induction furnace | sleepers; skid | round pot, shoulder, open throat | oxide ring round a fire |
| Drill | rotary blast-hole rig | two runners, four jacks | mast over an open hole, power pack behind | black deck, ochre in a line, arrow to the ore side |
| Big drill | blind-shaft borer | four jacked towers | four raking legs to a thrust head | ochre X over a turning cutterhead |
| Lab | containment laboratory | jacking columns | raised glass gallery, stack | white, two ranks of canisters |
| Beacon | loading coil and capacity hat | steel cross, four jacks | wide wheel over a coil | pale wheel, eight spokes |
| Chemical, refinery | skid-mounted process units | green-framed skids | column and gallery; column in a strongback | green over black grating; two fans |
| Rail | field shunter, skeleton wagon, panel track | pressed steel sleepers | centre cab; three tubs | wine red, one cream roof |
| Power, tank, pipe, wall | transformer, bolted tank, coupled pipe, precast barrier | skid; skid; stands; ground | as Black Works | olive; grey |

## Tiers are eras of one idea
- **Furnaces:** a round pot in a square carrying frame, a shoulder, an open throat, a mouth on each of four sides. Stone in iron hoops; then all plate with a hot-blast main (`steel-furnace`, an extra); then a copper coil and a pool of melt between four power towers.
- **Drills:** power at the back, the hole in the middle, a conveyor over the front edge. One auger; then a cutterhead six blocks across.
- **Assemblers:** one, two and three stencilled bars, as Black Works, on three generations of base.

## Palette and paint
Black Works' ramps (`palette.py`), seven tones each. Quarry ochre is a shade darker (`#81622a`), lab white a shade cooler (`#a6acab`). Added: rail wine `#48212a`, cream `#8a836d`, canvas `#514b38`, crate timber `#5f4b33`, a see-through pane (lab only, `glass.json`), a pale room light.
Wear follows Black Works, with one more era: a late machine that works in dirt (electric furnace, big drill) chips less and hardly rusts. Lab, beacon and assembler 3 stay clean.

## Shapes added to Black Works' kit
`cone`, `boom`, `bar`, `annulus` (tapered shells, raking box legs, stays, flat rings) and the field fittings `skid`, `jack`, `lug`, `crate`, `stub_conveyor` in `shapes.py`; `pocket`, `castings`, `canvas`, `planks`, `rack` in `painters.py`.

## Known limits
- The lab's glass needs a translucent layer the game does not have yet.
- The refinery (881 quads) and big drill (647) use the allowance the brief gives them.
- Assemblers 1 and 2 are Black Works' presses on new bases; they changed least.
- A field of drills is dense from the side; the hole and conveyor read best from above and from the belt.
