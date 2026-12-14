#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""301 the dead old paths to the page that replaces them.

Google still asks for pages the build stopped writing. /reports/<league>-<id>/
used to hold one report per finished match; the build no longer writes those
files and the /reports/ index links to nothing, so every one of them answers
404. Cloudflare Pages reads _redirects top-down and the build's own catch-all
swallows anything added below it, so these rules go at the very top.

Usage (from work/):  python3 ../redirects_patch.py site
"""
import io
import os
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"

RULES = [
    ("/reports/*", "/matches/", 301),
    ("/en/reports/*", "/en/matches/", 301),
]

# Old article URLs Google still asks for. Each is 301'd to its section, but
# only when the build really did not write that page: a live page is never
# redirected away from itself.
DEAD_NEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dead_news.txt")
DEAD_NEWS_TARGET = "/news/"


def main():
    path = os.path.join(SITE, "_redirects")
    if not os.path.isfile(path):
        print("redirects: no _redirects, skipped")
        return
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    add = []
    dead = 0
    if os.path.isfile(DEAD_NEWS):
        with io.open(DEAD_NEWS, encoding="utf-8") as fh:
            for line in fh:
                page_path = line.strip()
                if not page_path.startswith("/news/"):
                    continue
                built = os.path.join(SITE, page_path.strip("/").replace("/", os.sep), "index.html")
                if os.path.isfile(built):
                    continue
                rule = "%s %s 301" % (page_path, DEAD_NEWS_TARGET)
                if rule not in src:
                    add.append(rule)
                    dead += 1
    for src_path, target, code in RULES:
        line = "%s %s %d" % (src_path, target, code)
        if line not in src:
            add.append(line)
    if not add:
        print("redirects: all %d rules already present" % len(RULES))
        return
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(add) + "\n" + src)
    print("redirects: added %d rule(s) at the top of _redirects (%d dead article paths)"
          % (len(add), dead))


if __name__ == "__main__":
    main()
