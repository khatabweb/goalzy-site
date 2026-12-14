#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Put every /live/ page the build wrote into sitemap.xml.

Usage (from work/):  python3 ../live_sitemap_patch.py site
"""
import io
import os
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"


def main():
    folder = os.path.join(SITE, "live")
    if not os.path.isdir(folder):
        print("live sitemap: no /live/ pages, skipped")
        return
    path = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(path):
        print("live sitemap: no sitemap.xml, skipped")
        return
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if "</urlset>" not in src:
        print("live sitemap: sitemap has no urlset, skipped")
        return
    add = []
    for name in sorted(os.listdir(folder)):
        if not os.path.isfile(os.path.join(folder, name, "index.html")):
            continue
        loc = "%s/live/%s/" % (BASE, name)
        if loc in src:
            continue
        add.append("<url><loc>%s</loc><changefreq>hourly</changefreq></url>\n" % loc)
    if not add:
        print("live sitemap: all pages already listed")
        return
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(src.replace("</urlset>", "".join(add) + "</urlset>", 1))
    print("live sitemap: added %d live page(s)" % len(add))


if __name__ == "__main__":
    main()
