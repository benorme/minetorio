"""The faces least often seen: where quads can be saved.   faint.py <slug> <key> [n]"""
import sys
import hidden as H


def models():
    return []


if __name__ == "__main__":
    slug, key, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    lib, fs, m = H.faces(slug, key)
    hit = H.seen(lib, fs, m)
    for i, f in sorted(enumerate(fs), key=lambda q: hit.get(q[0] + 1, 0))[:n]:
        print("%5d %-8s %-18s %-18s %-5s %s" % (hit.get(i + 1, 0), f[0], tuple(f[1]), tuple(f[2]), f[3], f[4] or ""))
