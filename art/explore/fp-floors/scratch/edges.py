"""edges.py: every edge close to, from above and from a player's eyes, with the inside corners and the cut face."""
from scene import *                                              # noqa: F403
G = """
............
.ssss.cccc..
.ssss.cccc..
.ss...cc....
.ss...cc.rrr
.sssscccrrrr
.sssshhhrRRr
.ssss.hhrRRr
......hh.rrr
............
""".split()
K = {".": None, "s": "stone-brick", "c": "concrete", "h": "hazard-concrete", "r": "refined-concrete", "R": "refined-hazard-concrete"}
at = lambda x, z: K[G[z][x]] if 0 <= z < 10 and 0 <= x < 12 else None           # noqa: E731
y = Yard("edges", (12, 10), at, [], [(4.2, 4.6)], lambda x, z: "grass")
a = y.top(6).image(P.BG)
b = y.eye(3.4, 1.6, 9.6, 30, -22, 1140, 640, step=1).image()
f = lambda n: Yard("cut" + n, (4, 4), lambda x, z: n, [], []).iso(3, 20, (0, 0, 4, 4)).image(P.BG)       # noqa: E731
c = grid([f(n).resize((567, 331), Image.LANCZOS) for n in FIVE], 2)
im = Image.new("RGB", (a.width + 10 + b.width, max(a.height, b.height + c.height)), P.BG)
im.paste(a, (0, 0)), im.paste(b, (a.width + 10, 0)), im.paste(c, (a.width + 10, b.height + 8))
P.save(im, SHEETS / "edges.png")
print(im.size)
