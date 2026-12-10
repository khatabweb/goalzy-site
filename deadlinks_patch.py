#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two late-build jobs for goalzy.kw4s.com: honest sitemap, no dead match pages.

1. Sitemap. Team pages are served with meta robots noindex,follow until their
   content is deep enough, so every /teams/ URL is dropped from sitemap.xml. A
   noindex URL inside the sitemap tells Google two opposite things at once and
   costs crawl budget that the 943 real pages need.

2. Dead match pages. The feed carries only upcoming and recent matches, so a
   match that drops out of it stops being generated and Cloudflare Pages
   answers 404. Each build writes the match URLs it generated to
   data/match_urls.json; the next build compares that list with what it just
   generated and writes a 301 to the league page of the same competition and
   language for every URL that went missing. The 11 URLs Search Console
   reported on 10 Dec 2026 are seeded in SEED because their build predates the
   state file.

The rules sit between two marker comments in site/_redirects and the block is
rewritten every build, so it never grows without bound and a match that comes
back to the feed is never shadowed by its own redirect.

Usage (from work/):  python3 ../deadlinks_patch.py [site]
"""
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
STATE = "data/match_urls.json"
MAX_RULES = 500

BEGIN = "# --- dead match redirects (auto) ---"
END = "# --- end dead match redirects ---"

# (dead match URL, league page it belongs to), both with a trailing slash
SEED = [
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


def match_paths():
    """Every match URL this build generated, as a site path."""
    out = set()
    for prefix, en in (("matches", False), (os.path.join("en", "matches"), True)):
        d = os.path.join(SITE, prefix)
        if not os.path.isdir(d):
            continue
        for name in os.listdir(d):
            if os.path.isfile(os.path.join(d, name, "index.html")):
                out.add(("/en/matches/" if en else "/matches/") + name + "/")
    return out


def league_target(path):
    """League page for a match URL, falling back to the match index."""
    en = path.startswith("/en/")
    slug = path.rstrip("/").split("/")[-1]
    m = re.match(r"^(.*)-\d+$", slug)
    league = m.group(1) if m else slug
    cand = ("/en/leagues/%s/" if en else "/leagues/%s/") % league
    if os.path.isfile(os.path.join(SITE, cand.strip("/"), "index.html")):
        return cand
    return "/en/matches/" if en else "/matches/"


def load_state():
    if os.path.isfile(STATE):
        try:
            d = json.load(io.open(STATE, encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def prune_sitemap():
    sm = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(sm):
        return 0, 0
    s = io.open(sm, encoding="utf-8").read()
    removed = len(re.findall(r"<url>\s*<loc>[^<]*/teams/[^<]*</loc>", s))

    def keep(m):
        return "" if "/teams/" in m.group(0) else m.group(0)

    new = re.sub(r"<url>\s*<loc>[^<]*</loc>.*?</url>", keep, s, flags=re.S)
    if new != s:
        io.open(sm, "w", encoding="utf-8").write(new)
    return removed, len(re.findall(r"<loc>", new))


def write_redirects(rules):
    rf = os.path.join(SITE, "_redirects")
    existing = io.open(rf, encoding="utf-8").read() if os.path.isfile(rf) else ""
    seeds = set(src for src, _dst in SEED)
    kept = []
    skip = False
    for line in existing.splitlines():
        t = line.strip()
        if t == BEGIN:
            skip = True
            continue
        if t == END:
            skip = False
            continue
        if skip or not t:
            continue
        if line.split()[0] in seeds:
            continue
        kept.append(line)
    body = "\n".join(kept)
    if body:
        body += "\n"
    body += BEGIN + "\n"
    for src in rules:
        body += "%s %s 301\n" % (src, rules[src])
    body += END + "\n"
    io.open(rf, "w", encoding="utf-8").write(body)
    return len(rules)


def main():
    st = load_state()
    prev = set(st.get("generated") or [])
    rules = dict(st.get("rules") or {})
    for src, dst in SEED:
        rules.setdefault(src, dst)

    current = match_paths()
    dead = sorted(prev - current)
    for p in dead:
        if p not in rules:
            rules[p] = league_target(p)
    for p in list(rules):
        if p in current:
            del rules[p]
    while len(rules) > MAX_RULES:
        rules.pop(next(iter(rules)))

    removed, locs = prune_sitemap()
    nrules = write_redirects(rules)

    d = os.path.dirname(STATE)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    st["generated"] = sorted(current)
    st["rules"] = rules
    io.open(STATE, "w", encoding="utf-8").write(json.dumps(st, ensure_ascii=False))

    print("deadlinks: %d match urls built, %d dead this build, %d redirect rules, "
          "%d team urls dropped from sitemap, sitemap now %d urls"
          % (len(current), len(dead), nrules, removed, locs))


if __name__ == "__main__":
    main()
