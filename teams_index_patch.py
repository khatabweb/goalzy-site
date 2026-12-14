#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Open the first batch of team pages to indexing.

Team pages already carry a real standing position, the last six results, the
next six fixtures and a slice of the league table, but the build marks every
one of them noindex,follow and leaves them out of sitemap.xml. This step opens
only the clubs listed in teams_index.txt, and only when the page really holds
the content: a page without results and fixtures stays noindex.

Usage (from work/):  python3 ../teams_index_patch.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "teams_index.txt")
ROBOTS_RE = re.compile(r'<meta name="robots" content="noindex[^"]*">\s*')
MIN_MATCH_LINKS = 4


def wanted():
    out = []
    if not os.path.isfile(LIST):
        return out
    with io.open(LIST, encoding="utf-8") as fh:
        for line in fh:
            slug = line.strip()
            if slug and not slug.startswith("#"):
                out.append(slug)
    return out


def open_page(path):
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if 'content="noindex' not in src:
        return 0
    if src.count("/matches/") < MIN_MATCH_LINKS:
        return -1
    if u"آخر النتائج" not in src or u"المباريات القادمة" not in src:
        return -1
    out = ROBOTS_RE.sub("", src, count=1)
    if out == src:
        return -1
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1


def add_sitemap(slug):
    path = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(path):
        return 0
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    loc = "%s/teams/%s/" % (BASE, slug)
    if loc in src or "</urlset>" not in src:
        return 0
    block = "<url><loc>%s</loc><changefreq>daily</changefreq></url>\n" % loc
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(src.replace("</urlset>", block + "</urlset>", 1))
    return 1


def main():
    slugs = wanted()
    if not slugs:
        print("teams index: no list, skipped")
        return
    opened = skipped = in_map = 0
    for slug in slugs:
        page = os.path.join(SITE, "teams", slug, "index.html")
        if not os.path.isfile(page):
            skipped += 1
            continue
        state = open_page(page)
        if state == 1:
            opened += 1
        elif state == -1:
            skipped += 1
            continue
        in_map += add_sitemap(slug)
    print("teams index: %d wanted, %d opened for indexing, %d skipped (missing or thin), "
          "%d added to sitemap" % (len(slugs), opened, skipped, in_map))


if __name__ == "__main__":
    main()
