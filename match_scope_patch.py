#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Index the match pages that matter, and leave the rest out of Google.

The build writes a page for every match the feed carries. Most of those are
leagues nobody searches for here, and Search Console shows what Google did with
them: "crawled - currently not indexed" on 892 URLs and "discovered - currently
not indexed" on 240, while only 387 pages of the site are indexed at all.

This step keeps every match page that is already indexable inside the leagues
we cover, puts noindex,follow on the match pages outside them, and writes the
sitemap from pages that are actually indexable: it drops any URL whose page
carries noindex and adds the in-scope match pages that are missing.

It never deletes a page and never touches the design. Runs after the pages are
built and before the sitemap step.

Usage (from work/): python3 ../match_scope_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
MAX_ADD = 200

KEEP_EXACT = {
    "egyptian-league",
    "saudi-league",
    "iraq-stars-league",
    "premier-league",
    "la-liga",
    "serie-a",
    "bundesliga",
    "ligue-1",
    "champions-league",
}
KEEP_PREFIX = ("uae-", "qatar-", "kuwait-", "morocco-")

NOINDEX = '<meta name="robots" content="noindex,follow">'


def league_of(slug):
    m = re.match(r"^(.*)-\d+$", slug)
    return m.group(1) if m else slug


def in_scope(slug):
    lg = league_of(slug)
    return lg in KEEP_EXACT or lg.startswith(KEEP_PREFIX)


def read(p):
    return io.open(p, encoding="utf-8").read()


def write(p, s):
    io.open(p, "w", encoding="utf-8").write(s)


def has_noindex(h):
    m = re.search(r'<meta[^>]+name="robots"[^>]*>', h, re.I)
    return bool(m and "noindex" in m.group(0).lower())


def add_noindex(h):
    if has_noindex(h):
        return h
    m = re.search(r'<meta[^>]+name="robots"[^>]*>', h, re.I)
    if m:
        return h[:m.start()] + NOINDEX + h[m.end():]
    if "</head>" in h:
        return h.replace("</head>", NOINDEX + "</head>", 1)
    return h


def sitemap_drop_and_add(sm, add_urls):
    dropped = 0
    blocks = re.findall(r"<url>[\s\S]*?</url>", sm)
    for b in blocks:
        m = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", b)
        if not m:
            continue
        u = m.group(1)
        if not u.startswith(BASE + "/"):
            continue
        path = u[len(BASE):]
        fp = os.path.join(SITE, path.strip("/"), "index.html")
        if not os.path.isfile(fp):
            continue
        if has_noindex(read(fp)):
            sm = sm.replace(b, "")
            dropped += 1
    added = 0
    for u in add_urls:
        if added >= MAX_ADD:
            break
        if "<loc>%s</loc>" % u in sm:
            continue
        block = "  <url><loc>%s</loc></url>\n" % u
        sm = sm.replace("</urlset>", block + "</urlset>", 1)
        added += 1
    return sm, dropped, added


def main():
    md = os.path.join(SITE, "matches")
    if not os.path.isdir(md):
        print("matchscope: no matches directory, skipped")
        return 0
    marked = 0
    candidates = []
    for name in sorted(os.listdir(md)):
        p = os.path.join(md, name, "index.html")
        if not os.path.isfile(p):
            continue
        h = read(p)
        if not in_scope(name):
            h2 = add_noindex(h)
            if h2 != h:
                write(p, h2)
                marked += 1
        elif not has_noindex(h):
            candidates.append(BASE + "/matches/%s/" % name)
    sm_path = os.path.join(SITE, "sitemap.xml")
    dropped = added = 0
    if os.path.isfile(sm_path):
        sm, dropped, added = sitemap_drop_and_add(read(sm_path), candidates)
        write(sm_path, sm)
    print("matchscope: %d out-of-scope pages set to noindex, %d in-scope indexable "
          "match pages, sitemap -%d +%d" % (marked, len(candidates), dropped, added))
    return 0


if __name__ == "__main__":
    sys.exit(main())
