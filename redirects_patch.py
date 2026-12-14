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
]


def main():
    path = os.path.join(SITE, "_redirects")
    if not os.path.isfile(path):
        print("redirects: no _redirects, skipped")
        return
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    add = []
    for src_path, target, code in RULES:
        line = "%s %s %d" % (src_path, target, code)
        if line not in src:
            add.append(line)
    if not add:
        print("redirects: all %d rules already present" % len(RULES))
        return
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(add) + "\n" + src)
    print("redirects: added %d rule(s) at the top of _redirects" % len(add))


if __name__ == "__main__":
    main()
