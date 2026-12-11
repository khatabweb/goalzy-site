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


def font_path(weight):
    for d in FONT_DIRS:
        for name in ARABIC_FONTS[weight]:
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p
    return None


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


def stripes(size, step, width, alpha):
    big = Image.new("L", (size[0] * 2, size[1] * 2), 0)
    d = ImageDraw.Draw(big)
    for y in range(0, big.size[1], step):
        d.rectangle([0, y, big.size[0], y + width - 1], fill=alpha)
    big = big.rotate(-21, resample=Image.BICUBIC, expand=False)
    left, top = (big.size[0] - size[0]) // 2, (big.size[1] - size[1]) // 2
    return big.crop([left, top, left + size[0], top + size[1]])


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

    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([1032, 312, 1116, 319], radius=4, fill=(255, 255, 255, 204))
    lb = latin_bold()
    if lb:
        d.text((72, 90), data["brand"], font=ImageFont.truetype(lb, 47), fill=(255, 255, 255, 255), anchor="ls")
    f_sub = ImageFont.truetype(font_path(400), 26)
    d.text((72, 132), data["sub"], font=f_sub, fill=(255, 255, 255, 140), anchor="ls")
    if data["badge"]:
        d.rounded_rectangle([954, 48, 1128, 96], radius=24, fill=(255, 255, 255, 36))
        d.text((1041, 81), data["badge"], font=ImageFont.truetype(font_path(700), 24),
               fill=(255, 255, 255, 255), anchor="ms")
    f_head = ImageFont.truetype(font_path(800), 69)
    for line, y in zip(data["heads"], (426, 516)):
        d.text((1116, y), line, font=f_head, fill=(255, 255, 255, 255), anchor="rs")
    if data["date"]:
        d.text((1116, 618), data["date"], font=ImageFont.truetype(font_path(400), 26),
               fill=(232, 238, 241, 204), anchor="rs")
    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)


OG_IMG = re.compile(r'<meta property="og:image" content="([^"]+)"')


def add_or_set_ld(h, img_url, title, lang):
    blocks = list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S))
    for b in blocks:
        try:
            obj = json.loads(b.group(1))
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "Article":
            if "image" in obj:
                return h, False
            obj["image"] = [img_url]
            new = '<script type="application/ld+json">%s</script>' % json.dumps(obj, ensure_ascii=False)
            return h[:b.start()] + new + h[b.end():], True
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
          "image": [img_url], "inLanguage": lang,
          "publisher": {"@type": "Organization", "name": "Goalzy"}}
    block = '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False)
    return h.replace("</head>", block + "</head>", 1), True


def patch_page(path, svg_url, jpg_url):
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    if 'property="og:image:width"' in h and jpg_url in h:
        return 0
    if svg_url not in h:
        return 0
    changes = 0
    if OG_IMG.search(h) and OG_IMG.search(h).group(1) == svg_url:
        h = h.replace('<meta property="og:image" content="%s">' % svg_url,
                      '<meta property="og:image" content="%s">\n'
                      '<meta property="og:image:width" content="1200">\n'
                      '<meta property="og:image:height" content="675">\n'
                      '<meta property="og:image:type" content="image/jpeg">' % jpg_url, 1)
        changes += 1
    if '<meta name="twitter:image"' not in h:
        h = h.replace("</head>", '<meta name="twitter:image" content="%s">\n</head>' % jpg_url, 1)
        changes += 1
    if '<meta property="og:type" content="website">' in h:
        h = h.replace('<meta property="og:type" content="website">',
                      '<meta property="og:type" content="article">', 1)
        changes += 1
    m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
    title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""
    lang = "en" if "/en/" in path.replace(os.sep, "/") else "ar"
    h, added = add_or_set_ld(h, jpg_url, html.unescape(title), lang)
    changes += 1 if added else 0
    if changes:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(h)
    return changes


def main():
    fp = font_path(800)
    if not fp:
        print("cover1200: no Arabic font on this runner, skipped (no boxes shipped)")
        return
    print("cover1200: font %s" % fp)
    pages = glob.glob(os.path.join(ROOT, "**", "index.html"), recursive=True)
    need = {}
    for p in pages:
        try:
            with open(p, encoding="utf-8") as fh:
                head = fh.read()
        except Exception:
            continue
        for url in re.findall(r'property="og:image" content="([^"]+\.svg)"', head):
            if "/assets/covers/" in url:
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
            render(svg, jpg)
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
        m = re.search(r'property="og:image" content="([^"]+\.svg)"', head)
        if not m or m.group(1) not in done:
            continue
        touched += 1 if patch_page(p, m.group(1), done[m.group(1)]) else 0
    print("cover1200: %d cover(s) rendered, %d page(s) updated" % (made, touched))


if __name__ == "__main__":
    main()
