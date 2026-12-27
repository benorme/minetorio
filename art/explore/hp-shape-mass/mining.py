"""Mining: an auger rig reduced to one box mast, one great auger and one long
machine house. Ore leaves to the north."""
from kit import Model, anim
from kit.paint import Paint
from painters import T, bars, chequer, cyl, door, flat, grille, hazard, lamp, panel, px, seam, shift, weld


def drill():
    m = Model("electric-mining-drill", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    yel, dark = flat("yellow"), flat("charcoal")
    b.box((2, 0, 2), (94, 8, 94), dark, up=chequer("charcoal", -1))                 # one deck, sat on the ground
    b.box((4, 8, 28), (46, 14, 92), flat("charcoal", -1))                           # house sill
    east = yel + weld(v=(40,)) + door(7, 5) + bars(2, 46, 5, 5, 12)
    b.box((3, 14, 27), (47, 50, 93), yel, east=east, west=yel + weld(v=(24,)),
          up=yel + weld(h=(26,)) + Paint(lambda f: None) + panel(11, 34, 22, 24, -2) + bars(2, 5, -6 - 34, 5, 12))    # machine house
    b.boxes[-1].paint["south"] = yel + px(4, 5, "glass", 0, 36, 13) + shift(3, 4, 38, 1, -3) + px(4, 5, "glass", 2, 12, 2)  # one wide window
    b.box((12, 50, 62), (36, 55, 88), flat("charcoal"), up=flat("charcoal") + grille(3, 3, 18, 20))     # air intake
    skirt = flat("steel", -2)
    b.box((50, 8, 8), (84, 18, 38), skirt, side=skirt + hazard(0, 0, 99, 5), up=flat("graphite", -2) + px(0, 0, "steel", 0, 99, 3) + px(0, -3, "steel", 0, 99, 3) + px(0, 0, "steel", 0, 3, 99) + px(-3, 0, "steel", 0, 3, 99))    # collar
    b.box((54, 8, 0), (80, 14, 8), flat("steel", -1), up=flat("steel", 1))          # spoil lip
    b.box((52, 8, 40), (82, 24, 60), dark)                                          # mast foot
    mast = yel + weld(h=(34, 68))
    b.box((58, 24, 42), (76, 118, 57), mast, north=yel + px(0, 0, "steel", 1, 4, 99) + px(-4, 0, "steel", 1, 4, 99) + shift(4, 0, 10, 99, -2))     # one box mast with slideways
    b.box((54, 114, 14), (80, 126, 60), yel, south=yel + lamp(10, 8, "lamp", 0, 6, 2), up=yel + weld(h=(26,)))   # crown beam
    with b.rotated("x", -18, (67, 110, 56)):                                        # one raking stay
        b.box((63, 6, 54), (71, 110, 62), dark)
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=44, rate=.1, wave="tri"))
    head.box((53, 78, 13), (81, 100, 41), dark, east=dark + grille(6, 6, 16, 12))   # rotary head
    head.box((60, 100, 18), (74, 110, 34), flat("charcoal", 1))
    auger = m.part("auger", parent="head", anim=anim("spin", (67, 0, 27), (0, 1, 0), "work", scale=180))
    cyl(auger, (67, 12, 27), 10, 66, flat("steel"))
    for q in auger.boxes:
        q.flight = (67, 27)
    return m


def models():
    return [drill()]
