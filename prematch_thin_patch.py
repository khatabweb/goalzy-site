#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep match pages that have not been played out of the index and the sitemap.

Half of the generated match pages are fixtures that have not started, some of
them months away. They carry the same template text as every other fixture, so
Google crawls them and leaves them out ("Crawled - currently not indexed"), and
they dilute the crawl budget for the pages that do have a score, events and a
report.

Rule: a match page whose score element holds no result and whose status reads
"not started" gets <meta name="robots" content="noindex,follow"> and its URL is
removed from sitemap.xml. When the match is played the score appears, the rule
stops matching, and the page becomes indexable and returns to the sitemap on the
next build.

Idempotent: a page already carrying the right robots meta is left alone, and a
sitemap without the URL is left alone.

Usage (from work/): python3 ../prematch_thin_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
ROBOTS = '<meta name="robots" content="noindex,follow">'

SCORE_RE = re.compile(r'<div id="lv-score"[^>]*>(.*?)</div>', re.S)
STATUS_RE = re.compile(r'<span id="lv-status"[^>]*>(.*?)</span>', re.S)
RESULT_RE = re.compile(r'\d+\s*[-–]\s*\d+')
NOT_STARTED = ("لم تبدأ", "Not started", "Not Started", "لم تبدا")
ROBOTS_RE = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*>', re.I)


def is_prematch(html):
    score = SCORE_RE.search(html)
    status = STATUS_RE.search(html)
    if score and RESULT_RE.search(score.group(1)):
        return False
    if status:
        text = status.group(1)
        if any(marker in text for marker in NOT_STARTED):
            return True
        return False
    if score:
        return "VS" in score.group(1) or "vs" in score.group(1)
    return False


def patch_page(path):
    h = io.open(path, encoding="utf-8").read()
    if not is_prematch(h):
        return False
    if 'noindex' in h:
        return False
    old = ROBOTS_RE.search(h)
    if old:
        h = h[:old.start()] + ROBOTS + h[old.end():]
    else:
        head = h.find("<head>")
        if head < 0:
            return False
        h = h[:head + 6] + ROBOTS + h[head + 6:]
    io.open(path, "w", encoding="utf-8").write(h)
    return True


def page_url(site, path):
    rel = os.path.relpath(os.path.dirname(path), site).replace(os.sep, "/")
    if rel == ".":
        return "https://goalzy.kw4s.com/"
    return "https://goalzy.kw4s.com/%s/" % rel


def main():
    dropped, marked = set(), 0
    for folder in ("matches", os.path.join("en", "matches")):
        d = os.path.join(SITE, folder)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            try:
                if patch_page(p):
                    marked += 1
                    dropped.add(page_url(SITE, p))
            except Exception as e:
                print("prematch: skip %s (%s)" % (p, e))

    sm_path = os.path.join(SITE, "sitemap.xml")
    removed = 0
    if os.path.isfile(sm_path) and dropped:
        sm = io.open(sm_path, encoding="utf-8").read()
        def keep(m):
            nonlocal removed
            block = m.group(0)
            loc = re.search(r"<loc>([^<]+)</loc>", block)
            if loc and loc.group(1).strip() in dropped:
                removed += 1
                return ""
            return block
        new = re.sub(r"<url>.*?</url>", keep, sm, flags=re.S)
        if removed:
            io.open(sm_path, "w", encoding="utf-8").write(new)

    print("prematch: %d unplayed match pages set to noindex, %d removed from the sitemap"
          % (marked, removed))


if __name__ == "__main__":
    main()
