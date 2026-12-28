"""Before and after from very low, looking for faces that the refit left out."""
import look as L


def models():
    return []


if __name__ == "__main__":
    ims, ts = [], []
    for key in ("chemical-plant", "oil-refinery", "steam-engine"):
        for x, z in ((-.2, 1.2), (1.1, -.2)):
            for slug in (L.REG[key]["design"], L.SLUG):
                lib = L.library()
                L.borrow(lib, slug, key)
                pl = L.place(lib, key, key, 0, 2, slug)
                pl.items = pl.items[:1]
                w, h = pl.size
                ims.append(L.eye(pl, 2 + x - 1, 2 + z - 1, L.aim(1 + x, 1 + z, w / 2, h / 2), -12, 900, 520, 75, .35))
                ts.append("%s %s" % (key, slug))
    L.sheet(ims, 4, L.OUT / "same" / "low.png", ts)
