"""Makes the textures of the approved models as small as they can be.

Their light comes as a second image the size of the first, nearly all of it empty: half of
all texels in the set. `lights` keeps the rectangles that hold any and packs those."""
from PIL import Image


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
