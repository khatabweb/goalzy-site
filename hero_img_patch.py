#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: serve the homepage hero image from our own domain.

The homepage hero <img> points at the news source (youm7.com etc.) with
loading="lazy" and a made-up 800x450 size, so the LCP image waits and the page
shifts when it lands. This downloads the hero to site/assets/news/, keeps the
real pixel size in width/height, and marks it eager + high priority.

Nothing else is touched: every other news image stays lazy and hotlinked.
If the download fails the page is left exactly as it was.

Usage (in work/): python3 ../hero_img_patch.py site .
"""
import hashlib
import io
import os
import re
import sys
import urllib.request

from PIL import Image

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif"}


def hero_tag(html):
    """Return (match_start, match_end, tag) of the hero <img>, or None."""
    i = html.find('hm-box-hero')
    if i < 0:
        return None
    m = re.compile(r"<img\b[^>]*>", re.S).search(html, i)
    if not m:
        return None
    return m.start(), m.end(), m.group(0)


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": url.split("/", 3)[0] + "//" + url.split("/")[2] + "/",
        "Accept": "image/avif,image/webp,image/jpeg,image/*,*/*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(6 * 1024 * 1024)
    im = Image.open(io.BytesIO(data))
    im.verify()
    im = Image.open(io.BytesIO(data))
    ext = EXT.get((im.format or "").upper(), ".jpg")
    return data, im.size, ext


def localise(page, html):
    hit = hero_tag(html)
    if not hit:
        return html, 0
    start, end, tag = hit
    src = re.search(r'src="([^"]+)"', tag)
    if not src or not src.group(1).startswith("http"):
        return html, 0
    url = src.group(1)
    digest = hashlib.sha1(url.encode()).hexdigest()[:16]
    try:
        data, size, ext = fetch(url)
    except Exception as exc:
        print("hero: download failed (%s): %s" % (page, exc))
        return html, 0
    name = "hero-%s%s" % (digest, ext)
    out = os.path.join(ROOT, "assets", "news")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, name), "wb") as fh:
        fh.write(data)
    new = tag
    new = re.sub(r'src="[^"]*"', 'src="/assets/news/%s"' % name, new, count=1)
    if re.search(r'width="\d+"', new):
        new = re.sub(r'width="\d+"', 'width="%d"' % size[0], new, count=1)
    else:
        new = new[:-1] + ' width="%d">' % size[0]
    if re.search(r'height="\d+"', new):
        new = re.sub(r'height="\d+"', 'height="%d"' % size[1], new, count=1)
    else:
        new = new[:-1] + ' height="%d">' % size[1]
    new = new.replace('loading="lazy"', 'loading="eager"')
    if "fetchpriority" not in new:
        if new.endswith("/>"):
            new = new[:-2].rstrip() + ' fetchpriority="high" />'
        else:
            new = new[:-1].rstrip() + ' fetchpriority="high">'
    return html[:start] + new + html[end:], 1


def main():
    done = 0
    for page in ("index.html", os.path.join("en", "index.html")):
        path = os.path.join(ROOT, page)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        if "/assets/news/hero-" in html:
            continue
        html2, n = localise(page, html)
        if n:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(html2)
            done += n
    print("hero_img: %d hero image(s) localised" % done)


if __name__ == "__main__":
    main()
