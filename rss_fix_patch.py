#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild every rss.xml item link from the news pages this build actually wrote.

The feed is assembled from a news list that outlives the pages themselves: a
build writes a page for the items it has at that moment, and yesterday's slugs
are gone from the deploy, so the feed slowly fills with 404s. A feed of dead
links is worse than a short feed.

This step reads the pages on disk, maps each item to the page whose headline
matches it, rewrites <link> and <guid>, and drops any item that has no live
page. Nothing is invented: a link is only written when the page exists in this
build, and an unmatched item leaves the feed instead of pointing at a 404.

Usage (from work/):  python3 ../rss_fix_patch.py [site]
"""
import html
import io
import os
import re
import sys
import urllib.parse

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
RSS = os.path.join(SITE, "rss.xml")
NEWS = os.path.join(SITE, "news")
BASE = "https://goalzy.kw4s.com"
MIN_ITEMS = 5   # below this the feed is not worth rewriting: leave it and say so

ITEM_RE = re.compile(r"<item>[\s\S]*?</item>")
LINK_RE = re.compile(r"<link>([^<]*)</link>")
GUID_RE = re.compile(r"<guid([^>]*)>([^<]*)</guid>")
TITLE_RE = re.compile(r"<title>([\s\S]*?)</title>")
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>")

AR_MAP = {ord("أ"): "ا", ord("إ"): "ا", ord("آ"): "ا", ord("ٱ"): "ا",
          ord("ى"): "ي", ord("ة"): "ه", ord("ؤ"): "و", ord("ئ"): "ي"}


def norm(text):
    s = html.unescape(text or "").translate(AR_MAP)
    s = re.sub(r"[\u064b-\u065f\u0670\u200e\u200f]", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"[^\w\u0600-\u06ff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def page_title(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    m = H1_RE.search(src)
    if m and clean(m.group(1)):
        return clean(m.group(1))
    m = TITLE_RE.search(src)
    if not m:
        return ""
    return re.split(r"\s+[|—–-]\s+", clean(m.group(1)))[0].strip()


def news_pages():
    """slug -> headline, for every news page this build wrote."""
    out = {}
    if not os.path.isdir(NEWS):
        return out
    for name in sorted(os.listdir(NEWS)):
        f = os.path.join(NEWS, name, "index.html")
        if os.path.isfile(f):
            out[name] = page_title(f)
    return out


def url_for(slug):
    return BASE + "/news/" + urllib.parse.quote(slug) + "/"


def live(link):
    """Is the item's current link a page that exists in this build?"""
    path = urllib.parse.urlsplit(link).path.strip("/")
    if not path.startswith("news/"):
        return False
    return os.path.isfile(os.path.join(SITE, path, "index.html"))


def main():
    if not os.path.isfile(RSS):
        print("rss_fix: no rss.xml, nothing to do")
        return
    pages = news_pages()
    by_norm = {}
    for slug, title in pages.items():
        n = norm(title)
        if n:
            by_norm.setdefault(n, slug)
    with io.open(RSS, encoding="utf-8") as fh:
        src = fh.read()
    spans = list(ITEM_RE.finditer(src))
    if not spans:
        print("rss_fix: no items in rss.xml")
        return
    edits, fixed, dropped = [], 0, 0
    for m in spans:
        item = m.group(0)
        link_m = LINK_RE.search(item)
        title_m = TITLE_RE.search(item)
        if not link_m:
            edits.append((m.start(), m.end(), ""))
            dropped += 1
            continue
        link = link_m.group(1).strip()
        if live(link):
            continue
        n = norm(clean(title_m.group(1))) if title_m else ""
        slug = by_norm.get(n)
        if slug is None and len(n) >= 12:
            for k, s2 in by_norm.items():
                if k and (k in n or n in k):
                    slug = s2
                    break
        if slug is None:
            edits.append((m.start(), m.end(), ""))
            dropped += 1
            continue
        new_url = url_for(slug)
        new_item = LINK_RE.sub("<link>%s</link>" % new_url, item, count=1)
        new_item = GUID_RE.sub(lambda g: "<guid%s>%s</guid>" % (g.group(1), new_url), new_item, count=1)
        edits.append((m.start(), m.end(), new_item))
        fixed += 1
    if len(spans) - dropped < MIN_ITEMS:
        print("rss_fix: only %d item(s) would survive, leaving the feed untouched"
              % (len(spans) - dropped))
        return
    out = src
    for a, b, rep in reversed(edits):
        out = out[:a] + rep + out[b:]
    if out != src:
        with io.open(RSS, "w", encoding="utf-8") as fh:
            fh.write(out)
    print("rss_fix: %d items, %d relinked, %d dropped, %d kept"
          % (len(spans), fixed, dropped, len(spans) - dropped))


if __name__ == "__main__":
    main()
