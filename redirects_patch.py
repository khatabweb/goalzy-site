#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""301 only where an exact replacement exists.

Google still asks for /reports/<code>-<id>/ pages the build stopped writing.
Sending those to the matches index is a soft 404, not a fix, so this step
writes a rule only when the same match has its own page in this build:

  /reports/ksa.1-401900859/  ->  /matches/saudi-league-401900859/   301
  /en/reports/ksa.1-401900859/ -> /en/matches/saudi-league-401900859/ 301

Anything without a matching match page is left alone: it keeps its 404 and the
site's own 404 page (search plus the latest news). Removed articles stay 404
on purpose, for the same reason.

Exact rules go at the top of _redirects: Cloudflare Pages reads the file
top-down and the build's catch-all swallows anything added below it.

Usage (from work/):  python3 ../redirects_patch.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "dead_reports.txt")
ID_RE = re.compile(r"(\d{6,})/?$")


def wanted():
    out = []
    if not os.path.isfile(LIST):
        return out
    with io.open(LIST, encoding="utf-8") as fh:
        for line in fh:
            path = line.strip()
            if path.startswith("/reports/") or path.startswith("/en/reports/"):
                out.append(path)
    return out


def match_pages(lang):
    """event id -> /matches/<slug>-<id>/ for the pages this build wrote."""
    found = {}
    folder = os.path.join(SITE, "en" if lang == "en" else "", "matches")
    if not os.path.isdir(folder):
        return found
    for name in sorted(os.listdir(folder)):
        if not os.path.isfile(os.path.join(folder, name, "index.html")):
            continue
        m = ID_RE.search(name)
        if not m:
            continue
        prefix = "/en/matches/" if lang == "en" else "/matches/"
        found.setdefault(m.group(1), prefix + name + "/")
    return found


def main():
    path = os.path.join(SITE, "_redirects")
    if not os.path.isfile(path):
        print("redirects: no _redirects, skipped")
        return
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    maps = {"ar": match_pages("ar"), "en": match_pages("en")}
    add = []
    exact = 0
    for dead in wanted():
        lang = "en" if dead.startswith("/en/") else "ar"
        m = ID_RE.search(dead)
        if not m:
            continue
        target = maps[lang].get(m.group(1))
        if not target:
            continue
        rule = "%s %s 301" % (dead, target)
        if rule not in src:
            add.append(rule)
            exact += 1
    if not add:
        print("redirects: no new exact rules (%d wanted, %d already present or without a match page)"
              % (len(wanted()), len(wanted())))
        return
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(add) + "\n" + src)
    print("redirects: added %d exact rule(s) at the top of _redirects, %d dead report path(s) left as 404"
          % (exact, len(wanted()) - exact))


if __name__ == "__main__":
    main()
