"""Makes the textures of the approved models as small as they can be.

Their light comes as a second image the size of the first, nearly all of it empty: half of
all texels in the set. `lights` keeps the rectangles that hold any and packs those.

And their sheets are 256, 512 or 1024 a side, whatever is on them: a quarter of all texels in
the set is margin that no face looks at. `margins` cuts it off, and moves nothing."""
from PIL import Image


# These keep their margins. The game makes smaller copies of every sheet for what is far off, and sets how solid a soft
# edge is there by what the sheet as a whole shows: without its margin each of these would come out up to a sixteenth more
# or less solid. All others are, by the game's own code, the same to the last texel at all five sizes.
UNCUT = frozenset("""
    artillery-wagon ashland-lichen-tree ashland-lichen-tree-flaming beacon behemoth-biter big-biter
    big-demolisher big-spitter biochamber calcite carbonic-asteroid-chunk copper-ore crash-site-chest-2
    crash-site-spaceship crash-site-spaceship-wreck-medium-1 crash-site-spaceship-wreck-medium-3 cuttlepop
    dead-grey-trunk dead-tree-desert decider-combinator dry-tree electric-furnace electric-mining-drill
    fulgoran-ruin-huge fulgurite hairyclubnub heat-pipe huge-promethium-asteroid huge-volcanic-rock kit-slag
    medium-demolisher-tail medium-electric-pole medium-promethium-asteroid power-switch rail-chain-signal
    small-demolisher-segment steam-engine steel-furnace substation tree-02-red tree-03 tree-08 tree-09
    tree-09-brown tree-09-red tree-seed tungsten-ore uranium-ore yumako-tree
""".split())


def sixteens(n):
    """A sheet whose sides are not whole sixteens would cost the block atlas its smaller pictures."""
    return -(-n // 16) * 16


def margins(j, pics):
    """Cuts the sheet of a model, and that of its glass, at the last face and its gutter."""
    if j["name"] in UNCUT:
        return
    ends = [(max(f[0], f[2]), max(f[1], f[3])) for p in j["parts"] for b in p["boxes"] for f in b["faces"].values()]
    w, h = j["texture_size"]
    size = min(w, sixteens(max(x for x, _ in ends) + 1)), min(h, sixteens(max(y for _, y in ends) + 1))
    for sheet in {j["texture"], j.get("glass", j["texture"])}:
        key = sheet.split(":block/")[1]
        if pics[key].size != (w, h):
            raise ValueError("%s is %s, its model says %s" % (key, pics[key].size, (w, h)))
        pics[key] = pics[key].crop((0, 0, *size))
    j["texture_size"] = list(size)


def _pot(n, least=16):
    while least < n:
        least *= 2
    return least


def _shelves(sizes, width):
    """Where rectangles go in a sheet `width` wide, the tallest first; and its height."""
    at, x, y, row = {}, 0, 0, 0
    for w, h in sorted(sizes, key=lambda s: (-s[1], -s[0], s)):
        for n in range(len(sizes[w, h])):
            if x + w > width:
                x, y, row = 0, y + row, 0
            at[w, h, n] = x, y
            x, row = x + w, max(row, h)
    return at, y + row


def lights(j, pics):
    """Replaces a box's `emissive: [face]` with `lights: {face: [x0, y0, x1, y1, u, v]}`: the lit
    texels of the face, counted from its top left, are at (u, v) of a sheet of their own."""
    if "emissive" not in j:
        return
    key = "machine/%s_e" % j["name"]
    lit, found = pics.pop(key), {}
    for p in j["parts"]:
        for b in p["boxes"]:
            faces = b.pop("emissive", ()) if not p.get("strip") else ()
            for d in faces:
                u0, v0, u1, v1 = b["faces"][d]
                cut = lit.crop((u0, v0, u1, v1))
                box = cut.getchannel("A").getbbox()
                if box:
                    cut = cut.crop(box)
                    found.setdefault((cut.width, cut.height, cut.tobytes()), []).append((b, d, box))
    if not found:
        del j["emissive"]
        return
    sizes = {}
    for w, h, px in found:
        sizes.setdefault((w + 2, h + 2), []).append(px)         # a clear texel all round, so none bleeds in from afar
    best = None
    width = _pot(max(w for w, _ in sizes))
    while best is None or width <= 1024:
        at, height = _shelves(sizes, width)
        size = width, _pot(height)
        if best is None or size[0] * size[1] < best[0][0] * best[0][1]:
            best = size, at
        width *= 2
    size, at = best
    sheet = Image.new("RGBA", size)
    for (w, h), all_ in sizes.items():
        for n, px in enumerate(all_):
            x, y = at[w, h, n]
            sheet.paste(Image.frombytes("RGBA", (w - 2, h - 2), px), (x + 1, y + 1))
            for b, d, box in found[w - 2, h - 2, px]:
                b.setdefault("lights", {})[d] = [*box, x + 1, y + 1]
    j["emissive_size"] = list(size)
    pics[key] = sheet
