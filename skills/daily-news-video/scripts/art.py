"""Everything drawn by code: the brand mark, maps, number cards, quote cards, the ident and the thumbnail."""
import gzip, json, math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from common import ASSETS

W, H = 1920, 1080
INK, PAPER, SEA, LAND, LINE = "#0d1b2a", "#f4efe4", "#16293d", "#2b4259", "#0d1b2a"
SCALE = 1.5  # maps and cards are drawn larger than the frame so slow zooms stay sharp


@lru_cache(None)
def font(size, kind="text"):
    f = {"head": "BarlowCondensed-Bold", "kick": "BarlowCondensed-SemiBold", "text": "Barlow-Medium", "bold": "Barlow-SemiBold"}[kind]
    return ImageFont.truetype(str(ASSETS / f"fonts/{f}.ttf"), int(size))


def wrap(text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and f.getlength(t) > width:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])


def even(text, f, width):
    """Wrap to the same number of lines as usual, but with lines of similar length, so no word is left alone."""
    ls = wrap(text, f, width)
    while len(ls) > 1:
        width -= 12
        tighter = wrap(text, f, width)
        if len(tighter) > len(ls) or max(map(f.getlength, tighter)) > width:
            break
        ls = tighter
    return ls


def fit(text, kind, width, size, max_lines, smallest=30):
    while True:
        f = font(size, kind)
        ls = wrap(text, f, width)
        if len(ls) <= max_lines and all(f.getlength(l) <= width for l in ls) or size <= smallest:
            return f, even(text, f, width) if len(ls) > 1 else ls
        size -= 3


def mark(size, accent, color=PAPER):
    """A globe made of lines of text: the planet, in brief."""
    k = 4
    im = Image.new("RGBA", (size * k, size * k))
    d = ImageDraw.Draw(im)
    R, c, n = size * k / 2, size * k / 2, 7
    pitch = 2 * R / n
    bar = pitch * .62
    cuts = {1: .62, 2: .3, 4: .72, 5: .45}
    for i in range(n):
        y = c - R + pitch * (i + .5)
        half = math.sqrt(max(0, R * R - (y - c) ** 2)) * .985
        x0, x1 = c - half, c + half
        segs = [(x0, x1)]
        if i in cuts:
            m = x0 + (x1 - x0) * cuts[i]
            segs = [(x0, m - bar * .3), (m + bar * .3, x1)]
        for j, (a, b) in enumerate(segs):
            d.rounded_rectangle((a, y - bar / 2, b, y + bar / 2), bar / 2, fill=accent if (i, j) == (2, 1) else color)
    return im.resize((size, size), Image.LANCZOS)


@lru_cache(None)
def _countries():
    return json.loads(gzip.decompress((ASSETS / "countries.json.gz").read_bytes()))


def _merc(lat):
    lat = max(-82, min(84, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def place_map(spec, accent):
    """spec: {"lat","lon","label","span" (degrees across), "countries": ["UKR"]}. Returns picture and marker position."""
    w, h = int(W * SCALE), int(H * SCALE)
    span, lon0, y0 = float(spec.get("span", 30)), float(spec["lon"]), _merc(float(spec["lat"]))
    s = w / span
    cy = h * .42  # keep the marker clear of the caption band
    im = Image.new("RGB", (w, h), SEA)
    d = ImageDraw.Draw(im)
    hot = set(spec.get("countries", []))
    step = 5 if span < 40 else 10 if span < 90 else 20
    for lon in range(-360, 361, step):
        x = w / 2 + (lon - lon0) * s
        d.line((x, 0, x, h), fill="#1c3249", width=2)
    for lat in range(-80, 81, step):
        y = cy - (_merc(lat) - y0) * s
        d.line((0, y, w, y), fill="#1c3249", width=2)
    names = []
    for c in sorted(_countries(), key=lambda c: c["a3"] in hot):
        on, boxes = c["a3"] in hot, []
        for ring in c["p"]:
            for off in (-360, 0, 360):
                pts = [(w / 2 + (x + off - lon0) * s, cy - (_merc(y) - y0) * s) for x, y in ring]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                if max(xs) < 0 or min(xs) > w or max(ys) < 0 or min(ys) > h:
                    continue
                d.polygon(pts, fill=accent if on else LAND)
                d.line(pts + pts[:1], fill=LINE, width=4, joint="curve")
                boxes.append(((max(xs) - min(xs)) * (max(ys) - min(ys)), pts))
        if boxes:
            pts = max(boxes)[1]
            a = cx = cyy = 0
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                k = x1 * y2 - x2 * y1
                a += k; cx += (x1 + x2) * k; cyy += (y1 + y2) * k
            if abs(a) > 1:
                names.append((c["n"], cx / (3 * a), cyy / (3 * a), max(p[0] for p in pts) - min(p[0] for p in pts), on))
    mx, my = w / 2, cy
    label = spec.get("label", "")
    lf = font(66, "head")
    taken = [(mx - 50, my - 60, mx + 90 + lf.getlength(label), my + 60)]
    for n, x, y, width, on in sorted(names, key=lambda n: (not n[4], -n[3])):
        f = font(38, "kick")
        tw = f.getlength(n.upper())
        box = (x - tw / 2 - 8, y - 26, x + tw / 2 + 8, y + 26)
        if tw > width * .9 or box[0] < 90 or box[2] > w - 90 or box[1] < 190 or box[3] > h * .53:
            continue
        if any(box[0] < t[2] and box[2] > t[0] and box[1] < t[3] and box[3] > t[1] for t in taken):
            continue
        taken.append(box)
        d.text((x, y), n.upper(), PAPER if on else "#93a7ba", f, anchor="mm")
    if label:
        tw = lf.getlength(label)
        d.rounded_rectangle((mx + 44, my - 46, mx + 84 + tw, my + 46), 10, fill=PAPER)
        d.text((mx + 64, my + 2), label, INK, lf, anchor="lm")
    d.ellipse((mx - 20, my - 20, mx + 20, my + 20), fill=PAPER, outline=INK, width=6)
    return im, (mx / SCALE, my / SCALE)


def temps_map(cities, accent, unit="both"):
    """World map with tomorrow's highs. cities come from the collected forecast."""
    w, h = int(W * SCALE), int(H * SCALE)
    im = Image.new("RGB", (w, h), SEA)
    d = ImageDraw.Draw(im)
    s, top = w / 360, 78
    X, Y = (lambda lon: w / 2 + lon * s), (lambda lat: (top - lat) * s * 1.12 + 60)
    for c in _countries():
        for r in c["p"]:
            if len(r) > 3:
                d.polygon([(X(a), Y(b)) for a, b in r], fill=LAND)
                d.line([(X(a), Y(b)) for a, b in r + r[:1]], fill=SEA, width=2)
    used = []
    nf, tf = font(40, "kick"), font(62, "head")
    for c in cities:
        t = f"{c['high_c']}°C"
        bw, bh = max(nf.getlength(c["name"]), tf.getlength(t)) + 36, 118
        x, y = X(c["lon"]), Y(c["lat"])
        spots = [(x + 20, y - bh / 2), (x - bw - 20, y - bh / 2), (x - bw / 2, y - bh - 22), (x - bw / 2, y + 22),
                 (x + 20, y + 20), (x - bw - 20, y + 20), (x + 20, y - bh - 20), (x - bw - 20, y - bh - 20)]
        for bx, by in spots:
            if 70 < bx and bx + bw < w - 70 and 150 < by and by + bh < h * .8 and \
                    not any(bx < u[2] + 8 and bx + bw > u[0] - 8 and by < u[3] + 8 and by + bh > u[1] - 8 for u in used):
                break
        else:
            continue
        used.append((bx, by, bx + bw, by + bh))
        hot = c["high_c"]
        col = "#8fc7ff" if hot <= 0 else "#cfe6f5" if hot < 12 else PAPER if hot < 24 else "#ffd08a" if hot < 33 else "#ff9d73"
        d.rounded_rectangle((bx, by, bx + bw, by + bh), 12, fill=col)
        d.text((bx + 18, by + 30), c["name"], INK, nf, anchor="lm")
        d.text((bx + 18, by + 80), t, INK, tf, anchor="lm")
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=accent, outline=PAPER, width=3)
    return im


def backdrop(accent):
    im = Image.new("RGB", (int(W * SCALE), int(H * SCALE)), INK)
    g = mark(int(1500), accent, "#16293d")
    solid = Image.new("RGBA", g.size, "#16293d")
    solid.putalpha(g.getchannel("A"))
    im.paste(solid, (im.width - 1150, -60), solid)
    return im


def stat_card(spec, accent):
    im = backdrop(accent)
    d = ImageDraw.Draw(im)
    f, ls = fit(str(spec["stat"]), "head", 2300, 460, 1, 120)
    d.text((220, 620), ls[0], accent, f, anchor="ls")
    f2, ls = fit(spec.get("label", ""), "text", 1900, 92, 3, 48)
    for i, l in enumerate(ls):
        d.text((228, 700 + i * f2.size * 1.25), l, PAPER, f2, anchor="lt")
    return im


def quote_card(spec, accent):
    im = backdrop(accent)
    d = ImageDraw.Draw(im)
    f, ls = fit("“" + spec["quote"].strip("“”\"") + "”", "bold", 2250, 130, 5, 56)
    y = 330
    d.rectangle((220, y, 232, y + len(ls) * f.size * 1.25), fill=accent)
    for l in ls:
        d.text((290, y), l, PAPER, f, anchor="lt"); y += f.size * 1.25
    d.text((290, y + 40), spec.get("by", ""), "#b9c6d2", font(64, "kick"), anchor="lt")
    return im


def ident(name, line, accent):
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    g = mark(300, accent)
    f = font(170, "head")
    total = 300 + 70 + f.getlength(name)
    x = (W - total) / 2
    im.paste(g, (int(x), 350), g)
    d.text((x + 370, 470), name, PAPER, f, anchor="lm")
    d.text((x + 376, 600), line, "#b9c6d2", font(54, "kick"), anchor="lm")
    return im


def endcard(name, lines, accent):
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    g = mark(150, accent)
    im.paste(g, (150, 150), g)
    d.text((330, 226), name, PAPER, font(96, "head"), anchor="lm")
    y = 400
    for l in lines:
        for s in wrap(l, font(48), 1500):
            d.text((150, y), s, PAPER, font(48)); y += 66
        y += 26
    return im


def thumbnail(pic, text, kicker, name, accent):
    tw, th = 1280, 720
    im = ImageOps.fit(pic.convert("RGB"), (tw, th), Image.LANCZOS, centering=(.5, .35))
    im = ImageEnhance.Contrast(im).enhance(1.08)
    shade = Image.linear_gradient("L").resize((tw, th)).point(lambda v: int(min(235, max(0, v - 50) * 1.35)))
    im = Image.composite(Image.new("RGB", (tw, th), INK), im, shade)
    d = ImageDraw.Draw(im)
    f, ls = fit(text, "head", tw - 120, 138, 2, 70)
    y = th - 56 - len(ls) * f.size * .98
    kf = font(44, "kick")
    d.rectangle((60, y - 74, 60 + kf.getlength(kicker.upper()) + 36, y - 14), fill=accent)
    d.text((78, y - 44), kicker.upper(), "#ffffff", kf, anchor="lm")
    for l in ls:
        d.text((58, y), l, "#ffffff", f, anchor="lt", stroke_width=2, stroke_fill=INK); y += f.size * .98
    g = mark(78, accent)
    d.rounded_rectangle((40, 32, 142, 134), 14, fill=INK)
    im.paste(g, (52, 44), g)
    return im


def channel_art(name, tagline, accents, out):
    """Profile picture (800 px) and banner (2560x1440, text inside the area every device shows)."""
    a = Image.new("RGB", (800, 800), INK)
    g = mark(500, accents[0])
    a.paste(g, (150, 150), g)
    a.save(out / "channel-avatar.png")
    b = Image.new("RGB", (2560, 1440), INK)
    big = mark(1900, accents[0], "#16293d")
    solid = Image.new("RGBA", big.size, "#16293d")
    solid.putalpha(big.getchannel("A"))
    b.paste(solid, (1880, -230), solid)
    d = ImageDraw.Draw(b)
    g = mark(210, accents[0])
    b.paste(g, (540, 570), g)
    d.text((800, 640), name, PAPER, font(190, "head"), anchor="lm")
    d.text((806, 752), tagline, "#d5dce2", font(50, "kick"), anchor="lm")
    for i, c in enumerate(accents):
        d.rectangle((806 + i * 130, 812, 806 + i * 130 + 118, 824), fill=c)
    b.save(out / "channel-banner.png")
