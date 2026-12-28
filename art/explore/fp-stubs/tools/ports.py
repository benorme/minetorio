"""Prints the connections of the refitted machines in all four facings."""
import look as L


def models():
    return []


if __name__ == "__main__":
    for k in L.REFIT + ["offshore-pump"]:
        lib = L.library()
        L.borrow(lib, L.REG[k]["design"], k)
        f = lib.footprint(k)
        for d in (0, 4, 8, 12):
            print(k, L.turned_foot(lib, k, d), d, [(p, a, w) for p, a, w in L.ports(k, f, d)])
