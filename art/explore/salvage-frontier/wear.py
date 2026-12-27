"""The direction's last pass over every face. Wear follows the generation:
Wreck rusts and soots, Kit chips, Works stays clean. This is also where the
poured wall gets its board marks, laid by world position so that a run of any
length reads as one pour."""
from kit.paint import hash_

WRECK = {"inserter", "assembling-machine-1", "stone-furnace", "small-electric-pole"}
KIT = {"fast-inserter", "assembling-machine-2", "electric-mining-drill", "chemical-plant", "steel-chest", "storage-tank"}
PAINTS = {"blue", "yellow", "green", "orange", "drab"}
SIDES = ("north", "south", "east", "west")


def wall(face, d, pos):
    if d == "up":
        return
    for j in range(face.h):
        for i in range(face.w):
            t = face.get(i, j)
            if not t or t[0] != "concrete":
                continue
            x, y, z = pos(i, j)
            along = x if d in ("north", "south") else z
            if y < 4:                                               # kicker
                tone = 0 if y == 0 else 2 if y == 3 else 1
            elif y >= 19:                                           # arris
                tone = 2
            elif y == 11:                                           # the lift line between two pours
                tone = 0
            else:
                tone = 2 if (y // 3) % 2 else 1                     # board marks
                if y in (7, 15) and along % 8 == 3:                 # form-tie holes
                    tone = 0
            face.set(i, j, ("concrete", tone))


def furnace(face, d, pos):
    for j in range(face.h):
        for i in range(face.w):
            t = face.get(i, j)
            if not t or len(t) != 2:
                continue
            x, y, z = pos(i, j)
            if 10 <= x <= 21 and y < 10 and 27 <= z <= 29 and d in ("east", "west", "up"):
                face.set(i, j, ("soot", 0))                         # inside the mouth
            elif d == "south" and 13 <= x <= 18 and 10 <= y <= 12 + (x % 3) and t[0] in ("stone", "hull"):
                face.set(i, j, ("soot", 0))                         # soot licking up over the mouth


def rust(face, d, name):
    """Wreck: rust along the lower seam of plate and iron, and a short streak
    under some rivets. Never on a top face."""
    if d not in SIDES or face.h < 4:
        return
    n = 0
    for i in range(face.w):
        t = face.get(i, face.h - 1)
        if t and len(t) == 2 and t[0] in ("hull", "iron") and hash_(i // 3, face.w, face.h, len(name)) % 5 < 2:
            face.set(i, face.h - 1, ("rust", 1 if t[0] == "hull" else 0))
            n += 1
    for j in range(1, face.h - 2):
        for i in range(face.w):
            if face.get(i, j) == ("hull", 3) and face.get(i, j + 1) and face.get(i, j + 1)[0] == "hull" and hash_(i, j, face.w, 7) % 2:
                face.set(i, j + 1, ("rust", 2))
                if j + 2 < face.h - 1 and face.get(i, j + 2)[0] == "hull":
                    face.set(i, j + 2, ("rust", 1))


def chip(face, d, name):
    """Kit: sprayed paint knocked back to bare steel at the top corners of a panel."""
    if d not in SIDES or face.w < 6 or face.h < 4:
        return
    for i in (0, face.w - 1):
        t = face.get(i, 0)
        if t and len(t) == 2 and t[0] in PAINTS and hash_(i, face.w, face.h, len(name)) % 3:
            face.set(i, 0, ("zinc", 2))
    t = face.get(face.w // 3, face.h - 1)
    if t and len(t) == 2 and t[0] in PAINTS and hash_(face.w, face.h, len(name), 3) % 2:
        face.set(face.w // 3, face.h - 1, ("zinc", 1))


def drill_deck(face, d, pos):
    """Spoil trodden round the pit: the deck is a working floor."""
    if d != "up":
        return
    for j in range(face.h):
        for i in range(face.w):
            t = face.get(i, j)
            x, y, z = pos(i, j)
            if t and t[0] == "yellow" and y == 6 and max(abs(x - 23.5), abs(z - 23.5)) < 11.5:
                face.set(i, j, ("yellow", 0))


def finish(face, d, pos, model, box):
    name = model.name
    if name == "electric-mining-drill":
        drill_deck(face, d, pos)
    if name == "stone-wall":
        wall(face, d, pos)
    if name == "stone-furnace":
        furnace(face, d, pos)
    if name in WRECK:
        rust(face, d, name)
    elif name in KIT:
        chip(face, d, name)
