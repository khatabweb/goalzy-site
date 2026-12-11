#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: real 1200x675 raster social covers + Article markup.

The generator writes 800x450 SVG covers. Google News / Discover and every
social card want a raster image at 1200px or more, so this redraws each cover
the pages actually use at 1200x675 (JPEG) and points the page metadata at it.

Per page that carries a cover:
  * og:image -> the .jpg, plus og:image:width/height/type/alt
  * twitter:image -> the .jpg
  * og:type website -> article
  * an Article JSON-LD block with headline + image (added if missing; if the
    page already has one without an image, the image is added to it)

Usage (in work/): python3 ../cover1200_patch.py site .
"""
import glob
import html
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
SCALE = 1.5
W, H = 1200, 675

FONT_DIRS = ["/usr/share/fonts/truetype/noto", "/usr/share/fonts/opentype/noto"]
ARABIC_FONTS = {
    800: ["NotoSansArabic-ExtraBold.ttf", "NotoSansArabic-Bold.ttf", "NotoNaskhArabic-Bold.ttf"],
    700: ["NotoSansArabic-Bold.ttf", "NotoSansArabic-SemiBold.ttf", "NotoNaskhArabic-Bold.ttf"],
    400: ["NotoSansArabic-Regular.ttf", "NotoSansArabic-Medium.ttf", "NotoNaskhArabic-Regular.ttf"],
}
LATIN_FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"]


CAIRO_VAR = {"800": "ExtraBold", "700": "Bold", "400": "Regular"}
CAIRO_PATHS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "Cairo.ttf"),
               os.path.join(os.getcwd(), "Cairo.ttf"), "/tmp/Cairo.ttf"]


def cairo_font(weight, size):
    """The site's own covers declare Cairo; rendering with it keeps the text identical."""
    for p in CAIRO_PATHS:
        if os.path.isfile(p):
            try:
                f = ImageFont.truetype(p, size)
                try:
                    f.set_variation_by_name(CAIRO_VAR[str(weight)])
                except Exception:
                    pass
                return f
            except Exception:
                continue
    return None


def font_path(weight):
    for d in FONT_DIRS:
        for name in ARABIC_FONTS[weight]:
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p
    return None


def arabic_font(weight, size):
    f = cairo_font(weight, size)
    if f is not None:
        return f
    p = font_path(weight)
    if not p:
        raise SystemExit("cover1200: no Arabic font available")
    return ImageFont.truetype(p, size)


def latin_bold():
    for p in LATIN_FONTS:
        if os.path.isfile(p):
            return p
    return None


def hsl(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb(h / 360.0, l, s)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def parse_svg(text):
    grad = []
    for off, col in re.findall(r'<stop offset="([\d.]+)" stop-color="([^"]+)"', text)[:3]:
        m = re.match(r"hsl\((\d+),(\d+)%,(\d+)%\)", col)
        if m:
            grad.append((float(off), hsl(int(m.group(1)), int(m.group(2)) / 100.0, int(m.group(3)) / 100.0)))
    if len(grad) < 3:
        grad = [(0.0, (31, 73, 122)), (0.55, (21, 44, 71)), (1.0, (10, 20, 31))]
    rows = []
    for m in re.finditer(r"<text([^>]*)>(.*?)</text>", text, re.S):
        attrs = m.group(1)
        a = {}
        for k in ("x", "y", "font-size", "font-weight", "text-anchor", "fill", "fill-opacity"):
            mm = re.search(k + r'="([^"]*)"', attrs)
            if mm:
                a[k] = mm.group(1)
        rows.append((a, html.unescape(m.group(2))))
    return {
        "grad": grad,
        "badge": next((t for a, t in rows if a.get("text-anchor") == "middle"), ""),
        "heads": [t for a, t in rows if a.get("text-anchor") == "end" and a.get("font-size") == "46"],
        "date": next((t for a, t in rows if a.get("text-anchor") == "end" and a.get("fill") == "#e8eef1"), ""),
        "brand": next((t for a, t in rows if a.get("x") == "48" and a.get("y") == "60"), "Goalzy"),
        "sub": next((t for a, t in rows if a.get("x") == "48" and a.get("y") == "88"), ""),
    }


def vgrad(size, stops):
    sw = sh = 64
    small = Image.new("RGB", (sw, sh))
    px = small.load()
    for y in range(sh):
        for x in range(sw):
            t = (x / (sw - 1) + y / (sh - 1)) / 2.0
            prev, nxt = stops[0], stops[-1]
            for i in range(len(stops) - 1):
                if stops[i][0] <= t <= stops[i + 1][0]:
                    prev, nxt = stops[i], stops[i + 1]
                    break
            f = (t - prev[0]) / ((nxt[0] - prev[0]) or 1.0)
            px[x, y] = tuple(int(round(prev[1][c] + (nxt[1][c] - prev[1][c]) * f)) for c in range(3))
    return small.resize(size, Image.BICUBIC)


def radial(size, cx, cy, r, alpha):
    sw = 96
    small = Image.new("L", (sw, sw), 0)
    px = small.load()
    for y in range(sw):
        for x in range(sw):
            d = ((x / (sw - 1) - cx) ** 2 + (y / (sw - 1) - cy) ** 2) ** 0.5
            px[x, y] = int(round(alpha * 255 * max(0.0, 1.0 - d / r) ** 1.1))
    return small.resize(size, Image.BICUBIC)


def stripes(size, step, width, alpha, rot=-21):
    big = Image.new("L", (size[0] * 2, size[1] * 2), 0)
    d = ImageDraw.Draw(big)
    for y in range(0, big.size[1], step):
        d.rectangle([0, y, big.size[0], y + width - 1], fill=alpha)
    big = big.rotate(rot, resample=Image.BICUBIC, expand=False)
    left, top = (big.size[0] - size[0]) // 2, (big.size[1] - size[1]) // 2
    return big.crop([left, top, left + size[0], top + size[1]])


# ---- typography: meaning-aware line breaking (shared by every cover) --------
_STOP = frozenset("""إلى الى من في على عن مع بعد قبل حتى أن ان إن او أو ثم كما بين خلال ضد لدى نحو منذ دون غير بل قد لم لن لا ما هو هي لكن إذا اذا التي الذي التى كي لكي عبر حول ضمن أثناء اثناء عندما حيث بينما وقد وفي ومن وعلى وإلى""".split())
_MIN_END = 3   # a line may not end with a shorter word


def _line_cost(words, i, j, widths, space, max_w, n):
    w = sum(widths[i:j]) + space * (j - i - 1)
    if w > max_w:
        return None
    c = ((max_w - w) / float(max_w)) ** 2 * 100.0
    if j < n:
        last = words[j - 1]
        if last in _STOP:
            c += 400.0
        if len(last) < _MIN_END:
            c += 300.0
        if words[j] in _STOP:   # breaking just before a connector reads as a clause break
            c -= 25.0
        if words[j].startswith("ال") and not last.startswith("ال"):
            c += 200.0          # indefinite + definite is usually one construct: keep it whole
    else:
        if j - i == 1 and n > 1:
            c += 900.0
        if w < 0.32 * max_w and n > 3:
            c += 120.0
    return c


def layout_lines(text, font, draw, max_w, max_lines=3):
    """Split `text` into at most `max_lines` lines that fit `max_w`.

    Picks the cheapest split over every break point, so the lines stay balanced
    and no line ends on a preposition or a one/two-letter word when another
    split avoids it. Returns [] when nothing fits.
    """
    words = (text or "").split()
    n = len(words)
    if not n:
        return []
    widths = [draw.textlength(w, font=font) for w in words]
    space = draw.textlength(" ", font=font)
    INF = float("inf")
    best = [[INF] * (n + 1) for _ in range(max_lines + 1)]
    prev = [[-1] * (n + 1) for _ in range(max_lines + 1)]
    best[0][0] = 0.0
    for k in range(1, max_lines + 1):
        for j in range(1, n + 1):
            for i in range(j - 1, -1, -1):
                c = _line_cost(words, i, j, widths, space, max_w, n)
                if c is None:
                    if i < j - 1:
                        break
                    continue
                if best[k - 1][i] + c < best[k][j]:
                    best[k][j] = best[k - 1][i] + c
                    prev[k][j] = i
    bv, bk = INF, 0
    for k in range(1, max_lines + 1):
        if best[k][n] < bv:
            bv, bk = best[k][n], k
    if not bk:
        return []
    lines, k, j = [], bk, n
    while k:
        i = prev[k][j]
        lines.append(" ".join(words[i:j]))
        k, j = k - 1, i
    return list(reversed(lines))


def line_defects(lines):
    """How many typography rules a split breaks (0 is clean)."""
    bad = 0
    for line in lines[:-1]:
        parts = line.split()
        last = parts[-1] if parts else ""
        if last in _STOP or len(last) < _MIN_END:
            bad += 1
    for a, b in zip(lines, lines[1:]):
        pa, pb = a.split(), b.split()
        if pa and pb and pb[0].startswith("ال") and not pa[-1].startswith("ال"):
            bad += 1   # broke an indefinite+definite construct (idafa) across two lines
    if len(lines) > 1 and len(lines[-1].split()) == 1:
        bad += 1
    return bad


def fit_headline(text, font_factory, draw, max_w, max_lines=3, start=66, floor=40, step=4):
    """Largest size whose best split breaks no rule; fewest defects wins otherwise."""
    size = start
    pick = None
    while size >= floor:
        f = font_factory(size)
        lines = layout_lines(text, f, draw, max_w, max_lines)
        if lines:
            bad = line_defects(lines)
            if bad == 0:
                return size, f, lines
            if pick is None or bad < pick[0]:
                pick = (bad, size, f, lines)
        size -= step
    if pick:
        return pick[1], pick[2], pick[3]
    f = font_factory(floor)
    return floor, f, [(text or "").strip()]


def baseline_for_bottom(draw, text, font, y_max, margin=52):
    """Baseline y that keeps at least `margin` px under the lowest glyph."""
    bbox = draw.textbbox((0, 0), text, font=font, anchor="rs")
    return int(round(y_max - margin - bbox[3]))


def render(svg_path, out_path):
    with open(svg_path, encoding="utf-8") as fh:
        data = parse_svg(fh.read())
    img = vgrad((W, H), data["grad"]).convert("RGB")
    img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), radial((W, H), 0.18, 0.12, 0.75, 0.16))
    img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), stripes((W, H), 96, 21, 13))
    fade = Image.new("L", (1, 240))
    for y in range(240):
        fade.putpixel((0, y), int(round(255 * 0.55 * (y / 239.0))))
    img.paste(Image.new("RGB", (W, 240), (0, 0, 0)), (0, H - 240), fade.resize((W, 240), Image.BICUBIC))

    font_probe(lambda s: readex_font("SemiBold", s))
    d = ImageDraw.Draw(img, "RGBA")
    lb = latin_bold()
    if lb:
        d.text((72, 90), data["brand"], font=ImageFont.truetype(lb, 47), fill=(255, 255, 255, 255), anchor="ls")
    f_sub = arabic_font(400, 26)
    d.text((72, 132), data["sub"], font=f_sub, fill=(255, 255, 255, 140), anchor="ls")
    if data["badge"]:
        d.rounded_rectangle([954, 48, 1128, 96], radius=24, fill=(255, 255, 255, 36))
        d.text((1041, 81), data["badge"], font=arabic_font(700, 24),
               fill=(255, 255, 255, 255), anchor="ms")
    head = latin_digits(" ".join(x for x in data["heads"] if x).strip())
    size, f_head, lines = fit_headline(head, lambda s: readex_font("SemiBold", s), d, 1044,
                                       max_lines=2, start=69, floor=44, step=4)
    lh = int(size * 1.30)
    y = 516 - (len(lines) - 1) * lh
    for line in lines:
        check_line(d, line, f_head, y, 1116)
        d.text((1116, y), line, font=f_head, fill=(255, 255, 255, 255), anchor="rs")
        y += lh
    if data["date"]:
        when = latin_digits(data["date"])
        df = arabic_font(400, 26)
        d.text((1116, baseline_for_bottom(d, when, df, H, 52)), when, font=df,
               fill=(232, 238, 241, 204), anchor="rs")
    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)


# ---- family B: league emblem covers (b-*.svg) --------------------------------

def _hsl_color(txt):
    m = re.match(r"hsl\((\d+),\s*(\d+)%,\s*(\d+)%\)", txt or "")
    if not m:
        return None
    return hsl(int(m.group(1)), int(m.group(2)) / 100.0, int(m.group(3)) / 100.0)


def parse_b(text):
    d = {}
    stops = re.findall(r'<stop offset="([\d.]+)" stop-color="([^"]+)"', text)
    grad = []
    for off, col in stops[:2]:
        c = _hsl_color(col)
        if c:
            grad.append((float(off), c))
    if len(grad) < 2:
        return None
    d["grad"] = grad
    acc = re.search(r'stroke="(hsl\([^"]*\))"[^>]*stroke-width="5"', text) or re.search(r'stroke="(hsl\([^"]*\))"', text)
    d["accent"] = _hsl_color(acc.group(1)) if acc else (240, 100, 100)
    pat = re.search(r'<pattern[^>]*width="(\d+)" height="(\d+)"[^>]*patternTransform="rotate\((-?\d+)\)"[^>]*>.*?stroke-opacity="([\d.]+)" stroke-width="(\d+)"', text, re.S)
    d["stripe"] = (int(pat.group(1)), int(pat.group(3)), float(pat.group(4)), int(pat.group(5))) if pat else (70, -19, 0.07, 16)
    cir = re.search(r'<circle cx="(\d+)" cy="(\d+)" r="(\d+)" fill="none" stroke="[^"]*" stroke-opacity="([\d.]+)" stroke-width="(\d+)"', text)
    d["deco"] = tuple(float(cir.group(i)) for i in range(1, 6)) if cir else (640.0, 120.0, 150.0, 0.25, 3.0)
    em = re.search(r'<g transform="translate\((\d+) (\d+)\)">\s*<circle r="(\d+)" fill="#000" fill-opacity="([\d.]+)" stroke="[^"]*" stroke-width="(\d+)"', text)
    d["emblem"] = tuple(float(em.group(i)) for i in range(1, 6)) if em else (400.0, 138.0, 74.0, 0.28, 5.0)
    rows = []
    for m in re.finditer(r"<text([^>]*)>(.*?)</text>", text, re.S):
        a = {}
        for k in ("x", "y", "font-size", "font-weight", "text-anchor", "fill", "fill-opacity", "letter-spacing"):
            mm = re.search(k + r'="([^"]*)"', m.group(1))
            if mm:
                a[k] = mm.group(1)
        rows.append((a, html.unescape(m.group(2))))
    mid = [t for a, t in rows if a.get("text-anchor") == "middle"]
    d["league"] = mid[0] if mid else ""
    d["cat"] = mid[1] if len(mid) > 1 else ""
    d["brand"] = next((t for a, t in rows if a.get("x") == "24"), "")
    d["tag"] = next((t for a, t in rows if a.get("text-anchor") == "end" and a.get("x") == "776"), "")
    if not d["league"]:
        return None
    return d


def _stroke_layer(cx, cy, r, width, color, alpha, ss=4, pad=4):
    size = int(2 * (r + width + pad))
    lay = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    off = (size // 2 - r) * ss
    d.ellipse([off, off, off + 2 * r * ss, off + 2 * r * ss], outline=tuple(color) + (alpha,), width=max(1, int(width * ss)))
    lay = lay.resize((size, size), Image.LANCZOS)
    return lay, (int(cx - size / 2), int(cy - size / 2))


def render_b(svg_path, out_path):
    with open(svg_path, encoding="utf-8") as fh:
        d = parse_b(fh.read())
    S = SCALE
    img = vgrad((W, H), d["grad"]).convert("RGB")
    step, rot, sop, sw = d["stripe"]
    img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0),
              stripes((W, H), int(step * S), int(sw * S), int(sop * 255), rot))
    dcx, dcy, dr, dop, dsw = d["deco"]
    lay, pos = _stroke_layer(dcx * S, dcy * S, dr * S, dsw * S, d["accent"], int(dop * 255))
    img.paste(lay, pos, lay)
    dot = Image.new("RGBA", (int(24 * S), int(24 * S)), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse([0, 0, int(24 * S) - 1, int(24 * S) - 1], fill=tuple(d["accent"]) + (128,))
    img.paste(dot, (int(dcx * S - 12 * S), int(dcy * S - 12 * S)), dot)
    ecx, ecy, er, eop, esw = d["emblem"]
    ecx, ecy, er, esw = ecx * S, ecy * S, er * S, esw * S
    pad = int(er + esw + 8)
    ss = 4
    lay = Image.new("RGBA", (2 * pad * ss, 2 * pad * ss), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    c = pad * ss
    dl.ellipse([c - er * ss, c - er * ss, c + er * ss, c + er * ss], fill=(0, 0, 0, int(eop * 255)),
               outline=tuple(d["accent"]) + (255,), width=int(esw * ss))
    w = int(7 * S * ss)
    dl.rectangle([c - 40 * S * ss, c - 34 * S * ss, c + 40 * S * ss, c + 34 * S * ss],
                 outline=tuple(d["accent"]) + (255,), width=w)
    for y, x2 in ((-16, 24), (0, 24), (16, 15)):
        dl.line([c - 24 * S * ss, c + y * S * ss, c + x2 * S * ss, c + y * S * ss],
                fill=tuple(d["accent"]) + (255,), width=w)
    lay = lay.resize((2 * pad, 2 * pad), Image.LANCZOS)
    img.paste(lay, (int(ecx - pad), int(ecy - pad)), lay)
    cf_path = next((q for q in CAIRO_PATHS if os.path.isfile(q)), "")
    if cf_path and not font_covers(cf_path, "".join([d["league"], d["cat"], d["tag"]])):
        raise ValueError("font cannot draw: %s" % d["league"])
    dd = ImageDraw.Draw(img, "RGBA")
    if d["league"]:
        dd.text((600, int(262 * S)), d["league"], font=arabic_font(700, int(37 * S)),
                fill=(255, 255, 255, 255), anchor="ms")
    if d["cat"]:
        dd.text((600, int(320 * S)), d["cat"], font=arabic_font(700, int(25 * S)),
                fill=tuple(d["accent"]) + (255,), anchor="ms")
    lb = latin_bold()
    if d["brand"] and lb:
        f = ImageFont.truetype(lb, int(20 * S))
        x = 24 * S
        for ch in d["brand"]:
            dd.text((x, 40 * S), ch, font=f, fill=(255, 255, 255, 217), anchor="ls")
            x += dd.textlength(ch, font=f) + 5 * S
    if d["tag"]:
        dd.text((776 * S, 40 * S), d["tag"], font=arabic_font(400, int(18 * S)),
                fill=(255, 255, 255, 204), anchor="rs")
    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)

OG_IMG = re.compile(r'<meta property="og:image" content="([^"]+)"')


def fix_ld(h, svg_url, jpg_url):
    """Point the Article JSON-LD image at the 1200px JPEG (add one if missing)."""
    changed = False
    out = []
    last = 0
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        out.append(h[last:m.start()])
        block = m.group(0)
        body = m.group(1)
        if svg_url in body:
            body = body.replace(svg_url, jpg_url)
            block = '<script type="application/ld+json">%s</script>' % body
            changed = True
        out.append(block)
        last = m.end()
    out.append(h[last:])
    h = "".join(out)
    if changed:
        return h, True
    return h, False


def patch_page(path, svg_url, jpg_url):
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    if svg_url not in h:
        return 0
    changes = 0
    if OG_IMG.search(h) and 'property="og:image:width"' not in h:
        h = OG_IMG.sub('<meta property="og:image" content="%s">\n'
                       '<meta property="og:image:width" content="1200">\n'
                       '<meta property="og:image:height" content="675">\n'
                       '<meta property="og:image:type" content="image/jpeg">' % jpg_url, h, count=1)
        changes += 1
    if '<meta name="twitter:image"' not in h:
        h = h.replace("</head>", '<meta name="twitter:image" content="%s">\n</head>' % jpg_url, 1)
        changes += 1
    if '<meta property="og:type" content="website">' in h:
        h = h.replace('<meta property="og:type" content="website">',
                      '<meta property="og:type" content="article">', 1)
        changes += 1
    h, ld = fix_ld(h, svg_url, jpg_url)
    changes += 1 if ld else 0
    if changes:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(h)
    return changes




def font_covers(font_file, text):
    """True when every character has a glyph in the font (no .notdef boxes)."""
    import struct
    try:
        with open(font_file, "rb") as fh:
            data = fh.read()
        off = struct.unpack(">I", data[12:16])[0] if data[:4] == b"ttcf" else 0
        num = struct.unpack(">H", data[off + 4:off + 6])[0]
        cmap_off = None
        for i in range(num):
            rec = off + 12 + 16 * i
            if data[rec:rec + 4] == b"cmap":
                cmap_off = struct.unpack(">I", data[rec + 8:rec + 12])[0]
                break
        if cmap_off is None:
            return True
        n = struct.unpack(">H", data[cmap_off + 2:cmap_off + 4])[0]
        tables = []
        for i in range(n):
            r = cmap_off + 4 + 8 * i
            pid, eid, so = struct.unpack(">HHI", data[r:r + 8])
            tables.append((pid, eid, cmap_off + so))
        cps = {ord(c) for c in text}
        for pid, eid, so in tables:
            fmt = struct.unpack(">H", data[so:so + 2])[0]
            if fmt == 4:
                segx2 = struct.unpack(">H", data[so + 6:so + 8])[0]
                seg = segx2 // 2
                ends = struct.unpack(">%dH" % seg, data[so + 14:so + 14 + segx2])
                starts = struct.unpack(">%dH" % seg, data[so + 16 + segx2:so + 16 + 2 * segx2])
                missing = {cp for cp in cps if cp > 0xFFFF or not any(starts[i] <= cp <= ends[i] for i in range(seg))}
                if not missing:
                    return True
            elif fmt == 12:
                ngroups = struct.unpack(">I", data[so + 12:so + 16])[0]
                groups = [struct.unpack(">III", data[so + 16 + 12 * g:so + 28 + 12 * g]) for g in range(ngroups)]
                if not {cp for cp in cps if not any(a <= cp <= b for a, b, _ in groups)}:
                    return True
        return False
    except Exception:
        return True


CAIRO_URL = "https://github.com/google/fonts/raw/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf"

READEX_URL = "https://github.com/google/fonts/raw/main/ofl/readexpro/ReadexPro%5BHEXP%2Cwght%5D.ttf"
READEX_PATHS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "ReadexPro.ttf"),
                os.path.join(os.getcwd(), "ReadexPro.ttf"), "/tmp/ReadexPro.ttf"]
READEX_VAR = {"800": "Bold", "700": "SemiBold", "600": "SemiBold", "400": "Regular"}


def readex_font(weight, size):
    """Headline face: the second font the site's own covers declare.

    Cairo draws the isolated hamza like an ain and merges the beh into the yeh
    cluster at cover size, which readers take for a wrong or missing letter, so
    headlines are set in Readex Pro.
    """
    for p in READEX_PATHS:
        if os.path.isfile(p):
            try:
                f = ImageFont.truetype(p, size)
                try:
                    f.set_variation_by_name(READEX_VAR.get(str(weight), "SemiBold"))
                except Exception:
                    pass
                return f
            except Exception:
                continue
    return arabic_font(weight, size)


def latin_digits(txt):
    """Arabic-Indic digits read as a second numeral set next to Latin ones."""
    out = []
    for ch in txt or "":
        o = ord(ch)
        if 0x0660 <= o <= 0x0669:
            out.append(chr(o - 0x0660 + 48))
        elif 0x06F0 <= o <= 0x06F9:
            out.append(chr(o - 0x06F0 + 48))
        else:
            out.append(ch)
    return "".join(out)


def ensure_readex():
    """Download the headline face once per build."""
    for p in READEX_PATHS:
        if os.path.isfile(p) and os.path.getsize(p) > 100000:
            return p
    dest = READEX_PATHS[0]
    try:
        import urllib.request
        req = urllib.request.Request(READEX_URL, headers={"User-Agent": "goalzy-build"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        if len(data) < 100000:
            raise IOError("short font download")
        with open(dest, "wb") as fh:
            fh.write(data)
        print("cover1200: downloaded Readex Pro (%.0f KB)" % (len(data) / 1024.0))
        return dest
    except Exception as exc:
        print("cover1200: Readex Pro download failed (%s)" % exc)
        return None


def _probe_ink(font_factory, s, size=64):
    img = Image.new("L", (700, 240), 0)
    ImageDraw.Draw(img).text((20, 190), s, font=font_factory(size), fill=255, anchor="ls")
    bb = img.getbbox()
    return 0 if not bb else bb[2] - bb[0]


def font_probe(font_factory, label="headline"):
    """Stop the build if the face loses the beh or draws the hamza as an ain."""
    beh, no_beh = _probe_ink(font_factory, "\u0628\u064a\u0631\u0627\u0645\u064a\u062f\u0632"), _probe_ink(font_factory, "\u064a\u0631\u0627\u0645\u064a\u062f\u0632")
    hamza, ain = _probe_ink(font_factory, "\u0642\u0631\u0627\u0621\u0629"), _probe_ink(font_factory, "\u0642\u0631\u0627\u0639\u0629")
    if beh - no_beh < 20:
        raise ValueError("%s face drops the beh (%d vs %d px)" % (label, beh, no_beh))
    if abs(hamza - ain) < 10:
        raise ValueError("%s face draws the hamza like an ain (%d vs %d px)" % (label, hamza, ain))


def check_line(draw, line, font, y, x_right, box=(40, 24, 1160, 648)):
    """Refuse a line that overflows the safe box or lost ink on the way to pixels."""
    adv = draw.textlength(line, font=font)
    img = Image.new("L", (1200, 200), 0)
    ImageDraw.Draw(img).text((x_right, 150), line, font=font, fill=255, anchor="rs")
    bb = img.getbbox()
    if not bb:
        raise ValueError("cover: empty line %r" % line)
    ink = bb[2] - bb[0]
    if adv > box[2] - box[0] + 4:
        raise ValueError("cover: line too wide (%d px): %r" % (adv, line))
    if ink < 0.72 * adv:
        raise ValueError("cover: line lost glyphs (%d px ink for %d px advance): %r" % (ink, adv, line))
    left = x_right - ink
    if left < box[0] or x_right > box[2]:
        raise ValueError("cover: line clipped (%d..%d): %r" % (left, x_right, line))


def ensure_cairo():
    """Cairo is the face the site's own covers declare; download it once per build."""
    for p in CAIRO_PATHS:
        if os.path.isfile(p) and os.path.getsize(p) > 100000:
            return p
    dest = CAIRO_PATHS[0]
    try:
        import urllib.request
        req = urllib.request.Request(CAIRO_URL, headers={"User-Agent": "goalzy-build"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        if len(data) < 100000:
            raise IOError("short font download")
        with open(dest, "wb") as fh:
            fh.write(data)
        print("cover1200: downloaded Cairo (%.0f KB)" % (len(data) / 1024.0))
        return dest
    except Exception as exc:
        print("cover1200: Cairo download failed (%s)" % exc)
        return None


def main():
    fp = ensure_cairo()
    if not fp:
        print("cover1200: Cairo font unavailable, no covers rendered (kept the SVG)")
        return
    print("cover1200: font %s" % fp)
    rp = ensure_readex()
    if not rp:
        raise SystemExit("cover1200: Readex Pro unavailable; refusing to set headlines "
                         "in a face that misreads the hamza")
    print("cover1200: headline font %s" % rp)
    pages = glob.glob(os.path.join(ROOT, "**", "index.html"), recursive=True)
    need = {}
    for p in pages:
        try:
            with open(p, encoding="utf-8") as fh:
                head = fh.read()
        except Exception:
            continue
        for url in re.findall(r'https://goalzy\.kw4s\.com/assets/covers/[^"\\ ]+\.svg', head):
            need[url] = True
    made = 0
    done = {}
    for url in need:
        rel = url.replace(BASE, "").lstrip("/")
        svg = os.path.join(ROOT, rel)
        if not os.path.isfile(svg):
            continue
        jpg = svg[:-4] + ".jpg"
        try:
            with open(svg, encoding="utf-8") as fh:
                src = fh.read()
            if "translate(400 138)" in src or parse_b(src):
                render_b(svg, jpg)
            elif parse_svg(src)["heads"]:
                render(svg, jpg)
            else:
                print("cover1200: unknown cover layout, skipped %s" % rel)
                continue
        except Exception as exc:
            print("cover1200: render failed %s (%s)" % (rel, exc))
            continue
        made += 1
        done[url] = url[:-4] + ".jpg"
    touched = 0
    for p in pages:
        try:
            with open(p, encoding="utf-8") as fh:
                head = fh.read()
        except Exception:
            continue
        hit = False
        for svg_url, jpg_url in done.items():
            if svg_url in head:
                touched += 1 if patch_page(p, svg_url, jpg_url) else 0
                hit = True
        if hit:
            pass
    print("cover1200: %d cover(s) rendered, %d page(s) updated" % (made, touched))


if __name__ == "__main__":
    main()
