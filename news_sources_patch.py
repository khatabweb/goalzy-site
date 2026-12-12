#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add Arabic news sources that answer requests from a build server.

One of the three sources in the build (اليوم السابع) redirects a datacenter IP
in a loop, so every build loses it and the site runs on the other two. This
step appends a source that answers a plain server request with valid RSS, and
does nothing at all if it is already there or if the file is not where we
expect it.

Usage (from work/):  python3 ../news_sources_patch.py
"""
import io
import os
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"
ANCHOR = '"https://hihi2.com/feed"'
EXTRA = [
    '    {"id": "sport360", "name": "\u0633\u0628\u0648\u0631\u062a 360", '
    '"url": "https://arabic.sport360.com/feed", "img": True},',
]


def main():
    if not os.path.isfile(TARGET):
        print("news_sources: no %s, nothing to do" % TARGET)
        return
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "sport360" in src:
        print("news_sources: extra source already present")
        return
    i = src.find(ANCHOR)
    if i < 0:
        print("news_sources: anchor not found, leaving the file untouched")
        return
    j = src.find("\n", i)
    if j < 0:
        print("news_sources: anchor line has no end, leaving the file untouched")
        return
    add = "".join("\n" + line for line in EXTRA)
    out = src[:j] + add + src[j:]
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(out)
    print("news_sources: added %d source(s)" % len(EXTRA))


if __name__ == "__main__":
    main()
