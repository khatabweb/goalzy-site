#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One canonical table-analysis article per league, not one per day.

The build writes /blog/<league>-table-analysis-<date>/ on every run. Google
sees that as a pile of near-duplicate dated pages, so this step keeps the
newest dated page as the single canonical article at
/blog/<league>-table-analysis/, removes the dated copies, rewrites every
link that pointed at them, and 301s every dated URL (past and future) to
the canonical one.

Usage (from work/):  python3 ../blog_consolidate.py [site]
"""
import io
import os
import re
import shutil
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
PREFIXES = ("blog", "en/blog")
# every league that has ever had a dated page, so old URLs keep resolving
# even on a day when the build produces no new page for that league
LEAGUES = ("ligue-1", "bundesliga", "serie-a", "saudi-league", "premier-league", "la-liga")
PAT = re.compile(r"^(.+)-table-analysis-(\d{4}-\d{2}-\d{2})$")


def main():
    if not os.path.isdir(SITE):
        print("consolidate: site/ not found, skipped")
        return 0
    kept, dropped, rules = [], [], []
    for pre in PREFIXES:
        d = os.path.join(SITE, *pre.split("/"))
        if not os.path.isdir(d):
            continue
        groups = {}
        for name in os.listdir(d):
            m = PAT.match(name)
            if m and os.path.isdir(os.path.join(d, name)):
                groups.setdefault(m.group(1), []).append((m.group(2), name))
        for league in sorted(groups):
            items = sorted(groups[league])
            date, newest = items[-1]
            src = os.path.join(d, newest, "index.html")
            if not os.path.isfile(src):
                continue
            slug = league + "-table-analysis"
            html = io.open(src, encoding="utf-8").read()
            html = html.replace("%s/%s/%s/" % (BASE, pre, newest), "%s/%s/%s/" % (BASE, pre, slug))
            out_dir = os.path.join(d, slug)
            if not os.path.isdir(out_dir):
                os.makedirs(out_dir)
            io.open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8").write(html)
            kept.append("/%s/%s/" % (pre, slug))
            for _dt, name in items:
                shutil.rmtree(os.path.join(d, name), ignore_errors=True)
                dropped.append("/%s/%s/" % (pre, name))
    have = set(kept)
    for pre in PREFIXES:
        for league in LEAGUES:
            if "/%s/%s-table-analysis/" % (pre, league) not in have:
                continue  # no canonical page this build, so no 301 into a 404
            rules.append("/%s/%s-table-analysis-* /%s/%s-table-analysis 301"
                         % (pre, league, pre, league))

    # every link that pointed at a dated page now points at the canonical one
    rewrites = {}
    for path in dropped:
        m = PAT.search(path.rstrip("/").split("/")[-1])
        if not m:
            continue
        pre = path.rstrip("/").rsplit("/", 1)[0].lstrip("/")
        rewrites[path] = "/%s/%s-table-analysis/" % (pre, m.group(1))
    fixed_files = 0
    for root, _dirs, files in os.walk(SITE):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(root, fn)
            try:
                s = io.open(fp, encoding="utf-8").read()
            except Exception:
                continue
            new = s
            for old, new_path in rewrites.items():
                if old in new:
                    new = new.replace(old, new_path)
                    new = new.replace(BASE + old, BASE + new_path)
            if new != s:
                io.open(fp, "w", encoding="utf-8").write(new)
                fixed_files += 1

    # redirects: one splat rule per league per language
    rf = os.path.join(SITE, "_redirects")
    existing = ""
    if os.path.isfile(rf):
        existing = io.open(rf, encoding="utf-8").read()
    lines = [l for l in existing.splitlines() if l.strip() and "table-analysis-" not in l]
    body = "\n".join(lines + rules)
    if body.strip():
        body += "\n"
    if body and body != existing:
        io.open(rf, "w", encoding="utf-8").write(body)

    # sitemap: canonical in, dated out
    sm = os.path.join(SITE, "sitemap.xml")
    if os.path.isfile(sm):
        s = io.open(sm, encoding="utf-8").read()
        for path in dropped:
            s = s.replace("<url><loc>%s%s</loc><changefreq>daily</changefreq></url>" % (BASE, path), "")
            s = s.replace("<url><loc>%s%s</loc></url>" % (BASE, path), "")
            s = re.sub(r"<url>\s*<loc>%s%s</loc>.*?</url>" % (re.escape(BASE), re.escape(path)), "", s, flags=re.S)
        add = []
        for path in kept:
            u = BASE + path
            if u + "<" not in s:
                add.append("<url><loc>%s</loc><changefreq>daily</changefreq></url>" % u)
        if add:
            s = s.replace("</urlset>", "".join(add) + "</urlset>", 1)
        io.open(sm, "w", encoding="utf-8").write(s)

    print("consolidate: %d canonical pages, %d dated pages removed, %d redirect rules, %d files relinked"
          % (len(kept), len(dropped), len(rules), fixed_files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
