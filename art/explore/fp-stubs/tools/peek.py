"""The underside of a stub from low down and close, before and after."""
import sys
import look as L


def models():
    return []


if __name__ == "__main__":
    ims, ts = [], []
    for key, at, to in (("chemical-plant", (1.2, 3.2), (2.5, 2.3)), ("oil-refinery", (1.2, 3.2), (2.5, 2.3)), ("steam-engine", (2.2, 3.4), (3.5, 2.3)), ("storage-tank", (1.3, 1.3), (2.6, 2.6)), ("boiler", (1.2, 4.6), (2.2, 3.5)), ("pumpjack", (5.6, 3.4), (4.5, 2.4))):
        for slug in (L.REG[key]["design"], L.SLUG):
            for up in (.5, 1.6):
                lib = L.library()
                L.borrow(lib, slug, key)
                pl = L.place(lib, key, key, 0, 2, slug)
                pl.items = pl.items[:1]
                ims.append(L.eye(pl, *at, L.aim(*at, *to), -2 if up < 1 else 18, 800, 520, 55, up))
                ts.append("%s %s, eye %.1f blocks" % (key, slug, up))
    L.sheet(ims, 4, L.OUT / "same" / "peek.png", ts)
