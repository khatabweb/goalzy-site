#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Last step before deploy: the sitemap lists only pages that should be indexed.

Google reported two contradictions on goalzy: URLs in the sitemap that 404, and
URLs in the sitemap that carry `noindex`. A sitemap that asks for indexing and a
page that refuses it is a conflict Search Console keeps open, so this step
rebuilds sitemap.xml from what is actually on disk: a URL stays only when its
page exists and does not say noindex. Nothing else about the sitemap changes.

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


def page_path(url):
    if not url.startswith(BASE):
        return None
    p = url[len(BASE):]
    if not p.endswith("/"):
        p = p + "/"
    rel = p.strip("/")
    return os.path.join(SITE, rel, "index.html") if rel else os.path.join(SITE, "index.html")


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
        with io.open(sm, "w", encoding="utf-8") as f:
            f.write(out)

    print("sitemap_clean: kept %d, dropped %d missing, dropped %d noindex (of %d)"
          % (len(keep), dropped_missing, dropped_noindex, len(urls)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
