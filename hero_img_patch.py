#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: a homepage hero that is ours, sharp and shift-free.

Rules:
  * the hero photo is served from our domain, never hotlinked;
  * a source image narrower than 1200px is not blown up on the page: we draw a
    1200x675 cover from the headline instead (same look as the article covers),
    and keep the downloaded photo only as a fallback if drawing fails;
  * width/height carry the real pixel size, the image is eager + high priority,
    and it is preloaded in <head>;
  * the live-results panel gets its height reserved so it cannot shift the page
    when the feed fills in.

Usage (in work/): python3 ../hero_img_patch.py site .
"""
import hashlib
import html
import io
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import cover1200_patch as cv
except Exception:  # pragma: no cover - the cover patch is optional
    cv = None

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif"}
MIN_WIDTH = 1200
LIVE_MIN_HEIGHT = 400
COVER_VERSION = "r2"   # bump when the cover renderer changes, so the file name changes too
CAIRO = timezone(timedelta(hours=2))
AR_MONTHS = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}
AR_DAYS = {0: "الاثنين", 1: "الثلاثاء", 2: "الأربعاء", 3: "الخميس", 4: "الجمعة", 5: "السبت", 6: "الأحد"}


def hex_rgb(txt, fallback):
    m = re.match(r"#([0-9a-fA-F]{6})", (txt or "").strip())
    if not m:
        return fallback
    v = int(m.group(1), 16)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def shade(rgb, f):
    return tuple(max(0, min(255, int(round(c * f)))) for c in rgb)


def wrap(text, font, draw, max_w, max_lines):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    return lines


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


def render_hero(headline, badge, c1, c2, out_path, when=""):
    if cv is None:
        raise RuntimeError("cover renderer unavailable")
    if not cv.ensure_cairo():
        raise RuntimeError("cairo unavailable")
    if not cv.ensure_readex():
        raise RuntimeError("readex unavailable")
    W, H = cv.W, cv.H
    stops = [(0.0, shade(c1, 0.95)), (0.55, shade(c2, 0.55)), (1.0, (10, 15, 24))]
    img = cv.vgrad((W, H), stops).convert("RGB")
    img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), cv.radial((W, H), 0.18, 0.12, 0.75, 0.14))
    img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), cv.stripes((W, H), 96, 21, 11))
    fade = Image.new("L", (1, 260))
    for y in range(260):
        fade.putpixel((0, y), int(round(255 * 0.62 * (y / 259.0))))
    img.paste(Image.new("RGB", (W, 260), (0, 0, 0)), (0, H - 260), fade.resize((W, 260), Image.BICUBIC))

    d = ImageDraw.Draw(img, "RGBA")
    lb = cv.latin_bold()
    if lb:
        d.text((72, 92), "Goalzy", font=ImageFont.truetype(lb, 47), fill=(255, 255, 255, 255), anchor="ls")
    d.text((72, 134), "جولزي", font=cv.arabic_font(400, 26), fill=(255, 255, 255, 140), anchor="ls")

    if badge:
        bf = cv.arabic_font(700, 24)
        bw = d.textlength(badge, font=bf) + 56
        d.rounded_rectangle([1128 - bw, 48, 1128, 96], radius=24, fill=(255, 255, 255, 40))
        d.text((1128 - bw / 2.0, 81), badge, font=bf, fill=(255, 255, 255, 255), anchor="ms")

    headline = cv.latin_digits(headline)
    cv.font_probe(lambda s: cv.readex_font("SemiBold", s))
    size, f, lines = fit_headline(headline, lambda s: cv.readex_font("SemiBold", s), d, 1040,
                                  max_lines=3, start=66, floor=42, step=4)
    if not lines:
        lines = [headline]
    lh = int(size * 1.32)
    y = 540 - (len(lines) - 1) * lh
    for line in lines:
        cv.check_line(d, line, f, y, 1128, box=(60, 24, 1128, 640))
        d.text((1128, y), line, font=f, fill=(255, 255, 255, 255), anchor="rs")
        y += lh

    if when:
        when = cv.latin_digits(when)
        df = cv.arabic_font(400, 25)
        d.text((1128, baseline_for_bottom(d, when, df, H, 52)), when, font=df,
               fill=(232, 238, 241, 205), anchor="rs")
    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)
    return out_path


def article_when(block):
    """The article's own publish date, taken from its story link, never today's date."""
    m = re.search(r'href="([^"]*/(20\d{2})/(\d{1,2})/(\d{1,2})/[^"]*)"', block or "")
    if not m:
        return ""
    try:
        dt = datetime(int(m.group(2)), int(m.group(3)), int(m.group(4)))
    except ValueError:
        return ""
    return "%s %d %s %d" % (AR_DAYS[dt.weekday()], dt.day, AR_MONTHS[dt.month], dt.year)


def hero_block(html_text):
    i = html_text.find('hm-box-hero')
    if i < 0:
        return None
    m = re.search(r'<div class="hm-box[ "]', html_text[i + 20:])
    end = i + 20 + m.start() if m else len(html_text)
    return html_text[i:end]


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": url.split("/", 3)[0] + "//" + url.split("/")[2] + "/",
        "Accept": "image/avif,image/webp,image/jpeg,image/*,*/*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(8 * 1024 * 1024)
    im = Image.open(io.BytesIO(data))
    im.verify()
    im = Image.open(io.BytesIO(data))
    return data, im.size, EXT.get((im.format or "").upper(), ".jpg")


def localise(page, html_text):
    block = hero_block(html_text)
    if not block:
        return html_text, 0
    m = re.search(r"<img\b[^>]*>", block, re.S)
    if not m:
        return html_text, 0
    tag = m.group(0)
    src = re.search(r'src="([^"]+)"', tag)
    if not src:
        return html_text, 0
    url = src.group(1)
    digest = hashlib.sha1(url.encode()).hexdigest()[:16]
    out_dir = os.path.join(ROOT, "assets", "news")
    os.makedirs(out_dir, exist_ok=True)

    headline = ""
    hm = (re.search(r'class="cap".*?<h2[^>]*>(.*?)</h2>', block, re.S)
          or re.search(r'<h2[^>]*>(.*?)</h2>', block, re.S))
    if hm:
        headline = html.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
    badge = ""
    bm = re.search(r'class="hm-cover-n"[^>]*>(.*?)<', block, re.S)
    if bm:
        badge = html.unescape(bm.group(1)).strip()
    c1 = hex_rgb((re.search(r"--c1:([^;\"]+)", block) or [None, ""])[1], (26, 60, 110))
    c2 = hex_rgb((re.search(r"--c2:([^;\"]+)", block) or [None, ""])[1], (18, 34, 66))

    data, size, ext = (None, (0, 0), ".jpg")
    if url.startswith("http"):
        try:
            data, size, ext = fetch(url)
        except Exception as exc:
            print("hero: download failed (%s): %s" % (page, exc))

    name = None
    src_w = size[0]
    if headline and src_w < MIN_WIDTH:
        name = "hero-%s.jpg" % digest
        try:
            render_hero(headline, badge, c1, c2, os.path.join(out_dir, name), article_when(block))
            size = (1200, 675)
            print("hero: source %dpx wide, drew our own 1200x675 cover" % src_w)
        except Exception as exc:
            print("hero: cover render failed (%s), falling back to the source" % exc)
            name = None
    if name is None and data:
        name = "hero-%s%s" % (digest, ext)
        with open(os.path.join(out_dir, name), "wb") as fh:
            fh.write(data)
    if name is None:
        return html_text, 0

    new = re.sub(r'src="[^"]*"', 'src="/assets/news/%s"' % name, tag, count=1)
    for attr, val in (("width", size[0]), ("height", size[1])):
        if re.search(attr + r'="\d+"', new):
            new = re.sub(attr + r'="\d+"', '%s="%d"' % (attr, val), new, count=1)
        else:
            new = new[:-1].rstrip() + ' %s="%d">' % (attr, val)
    new = new.replace('loading="lazy"', 'loading="eager"')
    if "fetchpriority" not in new:
        new = new[:-1].rstrip() + ' fetchpriority="high">'

    out = html_text.replace(tag, new, 1)
    if 'rel="preload"' not in out:
        pre = '<link rel="preload" as="image" href="/assets/news/%s" fetchpriority="high">' % name
        out = out.replace("</head>", pre + "\n</head>", 1)
    if 'as="font"' not in out:
        fonts = font_preloads(out)
        if fonts:
            out = out.replace("</head>", fonts + "\n</head>", 1)
            print("hero: preloaded the Arabic webfont subsets")
    return out, 1


FONT_CSS = re.compile(r'<link href="(https://fonts\.googleapis\.com/css2\?[^"]+)" rel="stylesheet">')


def font_preloads(html_text):
    """Preload the Arabic webfont subsets so the swap cannot reflow the page after paint."""
    m = FONT_CSS.search(html_text or "")
    if not m:
        return ""
    url = html.unescape(m.group(1))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            css = r.read().decode("utf-8", "replace")
    except Exception as exc:
        print("hero: font css fetch failed (%s)" % exc)
        return ""
    links = []
    for subset, body in re.findall(r"/\*\s*([a-z0-9-]+)\s*\*/\s*@font-face\s*{(.*?)}", css, re.S):
        if subset != "arabic":
            continue
        u = re.search(r"url\((https://[^)]+\.woff2)\)", body)
        if u:
            links.append('<link rel="preload" as="font" type="font/woff2" crossorigin href="%s">' % u.group(1))
    seen, uniq = set(), []
    for l in links:
        u = re.search(r'href="([^"]+)"', l).group(1)
        if u in seen:
            continue
        seen.add(u)
        uniq.append(l)
    if not uniq:
        return ""
    pre = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
           '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
    return pre + "".join(uniq[:3])


def reserve_live_height(html_text):
    if "#live-root{min-height" in html_text:
        return html_text, 0
    css = ("<style>#live-root{min-height:%dpx}</style>" % LIVE_MIN_HEIGHT)
    return html_text.replace("</head>", css + "\n</head>", 1), 1


def hero_text(block):
    """Headline, badge and the two cover colours of the lead story."""
    headline = ""
    hm = (re.search(r'class="cap".*?<h2[^>]*>(.*?)</h2>', block, re.S)
          or re.search(r'<h2[^>]*>(.*?)</h2>', block, re.S))
    if hm:
        headline = html.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
    badge = ""
    bm = re.search(r'class="hm-cover-n"[^>]*>(.*?)<', block, re.S)
    if bm:
        badge = html.unescape(bm.group(1)).strip()
    c1 = hex_rgb((re.search(r"--c1:([^;\"]+)", block) or [None, ""])[1], (26, 60, 110))
    c2 = hex_rgb((re.search(r"--c2:([^;\"]+)", block) or [None, ""])[1], (18, 34, 66))
    return headline, badge, c1, c2


def refresh_hero(page, html_text):
    """Re-draw a hero cover we already generated, so a renderer change reaches the site."""
    block = hero_block(html_text)
    if not block:
        return html_text, 0
    m = re.search(r'<img\b[^>]*src="/assets/news/hero-[^"]*"[^>]*>', block, re.S)
    if not m:
        return html_text, 0
    headline, badge, c1, c2 = hero_text(block)
    if not headline:
        return html_text, 0
    digest = hashlib.sha1((headline + COVER_VERSION).encode("utf-8")).hexdigest()[:16]
    name = "hero-%s.jpg" % digest
    out_dir = os.path.join(ROOT, "assets", "news")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, name)
    if not os.path.isfile(dest):
        try:
            render_hero(headline, badge, c1, c2, dest, article_when(block))
        except Exception as exc:
            print("hero: cover refresh failed (%s): %s" % (page, exc))
            return html_text, 0
    old = m.group(0)
    new = re.sub(r'src="[^"]*"', 'src="/assets/news/%s"' % name, old, count=1)
    out = html_text.replace(old, new, 1)
    out = re.sub(r'(<link rel="preload" as="image" href=")[^"]*(")',
                 r'\g<1>/assets/news/%s\g<2>' % name, out, count=1)
    if 'as="font"' not in out:
        fonts = font_preloads(out)
        if fonts:
            out = out.replace("</head>", fonts + "\n</head>", 1)
            print("hero: preloaded the Arabic webfont subsets")
    if new != old:
        print("hero: refreshed cover %s" % name)
    return out, 1


def main():
    done = 0
    for page in ("index.html",):
        path = os.path.join(ROOT, page)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            html_text = fh.read()
        if "/assets/news/hero-" in html_text:
            html_text, n = refresh_hero(page, html_text)
            html_text, css = reserve_live_height(html_text)
            if n or css:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(html_text)
            done += n
            continue
        out, n = localise(page, html_text)
        out, _ = reserve_live_height(out)
        if n:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(out)
            done += n
    print("hero_img: %d hero image(s) localised" % done)


if __name__ == "__main__":
    main()
