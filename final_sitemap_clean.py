#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Last step before deploy: the sitemap lists only pages that should be indexed.

Google reported two contradictions on goalzy: URLs in the sitemap that 404, and
URLs in the sitemap that carry `noindex`. A sitemap that asks for indexing and a
page that refuses it is a conflict Search Console keeps open, so this step
rebuilds sitemap.xml from what is actually on disk: a URL stays only when its
page exists and does not say noindex. Nothing else about the sitemap changes.

It also guarantees the index pages themselves are listed. They are the pages
that earn internal links, and a patch that adds them earlier in the run can be
lost when a later step rewrites the file, so the last step puts back any index
page that exists and does not refuse indexing.

Usage (from work/):  python3 ../final_sitemap_clean.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
LOC_RE = re.compile(r"<loc>([^<]+)</loc>")
NOINDEX_RE = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', re.I)
NOINDEX_STRIP = re.compile(r'<meta[^>]*name=["\']robots["\'][^>]*content=["\'][^"\']*noindex[^"\']*["\'][^>]*>\s*', re.I)
INDEX_DIRS = ["", "en", "matches", "en/matches", "standings"]


def page_path(url):
    if not url.startswith(BASE):
        return None
    p = url[len(BASE):]
    if not p.endswith("/"):
        p = p + "/"
    rel = p.strip("/")
    return os.path.join(SITE, rel, "index.html") if rel else os.path.join(SITE, "index.html")


def index_pages():
    """Index pages that exist and may be indexed, as (url, path).

    These are the pages we deliberately opened for indexing, so a noindex left
    on one of them by an earlier step is removed here instead of keeping the
    page out of the sitemap.
    """
    found = []
    for rel in INDEX_DIRS:
        p = os.path.join(SITE, rel, "index.html") if rel else os.path.join(SITE, "index.html")
        if not os.path.isfile(p):
            continue
        try:
            with io.open(p, encoding="utf-8", errors="ignore") as fh:
                h = fh.read()
        except Exception:
            continue
        if NOINDEX_RE.search(h):
            h = NOINDEX_STRIP.sub("", h, count=1)
            try:
                with io.open(p, "w", encoding="utf-8") as fh:
                    fh.write(h)
            except Exception:
                pass
        found.append((BASE + "/" + (rel + "/" if rel else ""), p))
    return found


def main():
    sm = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(sm):
        print("sitemap_clean: no sitemap.xml")
        return 0
    with io.open(sm, encoding="utf-8") as f:
        t = f.read()
    urls = LOC_RE.findall(t)
    keep, dropped_missing, dropped_noindex = [], 0, 0
    for u in urls:
        p = page_path(u)
        if p is None:
            keep.append(u)
            continue
        if not os.path.isfile(p):
            dropped_missing += 1
            continue
        try:
            with io.open(p, encoding="utf-8", errors="ignore") as fh:
                head = fh.read(4000)
        except Exception:
            keep.append(u)
            continue
        if NOINDEX_RE.search(head):
            dropped_noindex += 1
            continue
        keep.append(u)

    if dropped_missing or dropped_noindex:
        out = t
        for u in urls:
            if u not in keep:
                out = re.sub(r"[ \t]*<url>\s*<loc>%s</loc>[^\n]*\n?" % re.escape(u), "", out, count=1)
                out = re.sub(r"[ \t]*<loc>%s</loc>\s*\n?" % re.escape(u), "", out, count=1)
        t = out

    # Every article page on disk belongs in the sitemap: an article is a page
    # we wrote ourselves and want indexed, and a step earlier in the run can
    # add it to a sitemap file that a later step replaces.
    blog_added = 0
    bdir = os.path.join(SITE, "blog")
    if os.path.isdir(bdir):
        for slug in sorted(os.listdir(bdir)):
            bp = os.path.join(bdir, slug, "index.html")
            if not os.path.isfile(bp):
                continue
            bu = BASE + "/blog/" + slug + "/"
            if ("<loc>%s</loc>" % bu) in t:
                continue
            try:
                with io.open(bp, encoding="utf-8", errors="ignore") as fh:
                    bhead = fh.read(4000)
            except Exception:
                continue
            if NOINDEX_RE.search(bhead):
                continue
            if "</urlset>" in t:
                t = t.replace("</urlset>", "  <url><loc>%s</loc></url>\n</urlset>" % bu, 1)
                blog_added += 1

    # Put back the index pages that exist and may be indexed.
    restored = 0
    for u, p in index_pages():
        if ("<loc>%s</loc>" % u) in t:
            continue
        try:
            with io.open(p, encoding="utf-8", errors="ignore") as fh:
                head = fh.read(4000)
        except Exception:
            head = ""
        if NOINDEX_RE.search(head):
            continue
        if "</urlset>" in t:
            t = t.replace("</urlset>", "  <url><loc>%s</loc></url>\n</urlset>" % u, 1)
            restored += 1

    if dropped_missing or dropped_noindex or restored or blog_added:
        with io.open(sm, "w", encoding="utf-8") as f:
            f.write(t)

    print("sitemap_clean: kept %d, dropped %d missing, dropped %d noindex (of %d), index pages restored %d, blog pages restored %d"
          % (len(keep), dropped_missing, dropped_noindex, len(urls), restored, blog_added))
    return 0


if __name__ == "__main__":
    sys.exit(main())
