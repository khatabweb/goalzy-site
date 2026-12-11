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


def render_hero(headline, badge, c1, c2, out_path):
    if cv is None:
        raise RuntimeError("cover renderer unavailable")
    if not cv.ensure_cairo():
        raise RuntimeError("cairo unavailable")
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

    size = 66
    lines = []
    while size >= 42:
        f = cv.arabic_font(800, size)
        lines = wrap(headline, f, d, 1040, 3)
        if len(lines) <= 3:
            break
        size -= 4
    f = cv.arabic_font(800, size)
    y = 540 - (len(lines) - 1) * int(size * 1.32)
    for line in lines:
        d.text((1128, y), line, font=f, fill=(255, 255, 255, 255), anchor="rs")
        y += int(size * 1.32)

    now = datetime.now(CAIRO)
    when = "%s %d %s %d" % (AR_DAYS[now.weekday()], now.day, AR_MONTHS[now.month], now.year)
    d.text((1128, 630), when, font=cv.arabic_font(400, 25), fill=(232, 238, 241, 205), anchor="rs")
    img.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)
    return out_path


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
            render_hero(headline, badge, c1, c2, os.path.join(out_dir, name))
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
    return out, 1


def reserve_live_height(html_text):
    if "#live-root{min-height" in html_text:
        return html_text, 0
    css = ("<style>#live-root{min-height:%dpx}</style>" % LIVE_MIN_HEIGHT)
    return html_text.replace("</head>", css + "\n</head>", 1), 1


def main():
    done = 0
    for page in ("index.html",):
        path = os.path.join(ROOT, page)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            html_text = fh.read()
        if "/assets/news/hero-" in html_text:
            html_text, css = reserve_live_height(html_text)
            if css:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(html_text)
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
