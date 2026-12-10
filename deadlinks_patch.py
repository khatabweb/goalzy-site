#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""301 the dead match URLs that Google reports as 404 back to their league page.

The feed only carries upcoming and recent matches, so a match page that drops
out of the feed stops being generated and Cloudflare Pages answers 404. Search
Console listed 11 such URLs on 10 Dec 2026. Each one is redirected (301) to the
league page of the same competition, in the same language.

Rules are appended to site/_redirects and never duplicated, so the step can run
on every build. Add a new pair to DEAD when Search Console reports another one.
A rule is skipped while the match page itself still exists, so a match that
comes back to the feed is never shadowed by its own redirect.

Usage (from work/):  python3 ../deadlinks_patch.py [site]
"""
import io
import os
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"

# (dead match URL, league page it belongs to), both with a trailing slash
DEAD = [
    ("/matches/brasileirao-401841338/", "/leagues/brasileirao/"),
    ("/matches/brasileirao-401841339/", "/leagues/brasileirao/"),
    ("/matches/brasileirao-401841344/", "/leagues/brasileirao/"),
    ("/matches/brasileirao-401841346/", "/leagues/brasileirao/"),
    ("/matches/brasileirao-401841347/", "/leagues/brasileirao/"),
    ("/matches/premier-league-401879231/", "/leagues/premier-league/"),
    ("/matches/super-lig-401888237/", "/leagues/super-lig/"),
    ("/en/matches/brasileirao-401841341/", "/en/leagues/brasileirao/"),
    ("/en/matches/brasileirao-401841346/", "/en/leagues/brasileirao/"),
    ("/en/matches/la-liga-401882700/", "/en/leagues/la-liga/"),
    ("/en/matches/super-lig-401888239/", "/en/leagues/super-lig/"),
]


def page_exists(url_path):
    rel = url_path.strip("/")
    for cand in (os.path.join(SITE, rel, "index.html"), os.path.join(SITE, rel + ".html")):
        if os.path.isfile(cand):
            return True
    return False


def main():
    rf = os.path.join(SITE, "_redirects")
    existing = ""
    if os.path.isfile(rf):
        existing = io.open(rf, encoding="utf-8").read()
    have = set()
    for line in existing.splitlines():
        parts = line.split()
        if len(parts) >= 2 and not parts[0].startswith("#"):
            have.add(parts[0])
    body = existing
    if body and not body.endswith("\n"):
        body += "\n"
    added = 0
    skipped = 0
    for src, dst in DEAD:
        if src in have:
            continue
        if page_exists(src):
            skipped += 1
            continue
        body += "%s %s 301\n" % (src, dst)
        have.add(src)
        added += 1
    if added:
        io.open(rf, "w", encoding="utf-8").write(body)
    print("deadlinks: %d rules, %d added, %d skipped (page still live), _redirects=%d bytes"
          % (len(DEAD), added, skipped, len(body.encode("utf-8"))))


if __name__ == "__main__":
    main()
