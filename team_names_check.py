# -*- coding: utf-8 -*-
"""Repair and report pages that still show a team name in Latin script.

Pages written by an older build keep their old team names, so checking alone
would leave them there. This rewrites every known English team name on those
pages with the Arabic name the generator wrote for this build
(assets/teams-ar.json), then reports what is left. Names shorter than four
characters are skipped so a short word cannot rewrite unrelated text.

Usage: python3 team_names_check.py site
"""
import io
import json
import os
import re
import sys

TITLE = re.compile(r"<title>(.*?)</title>", re.S)
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
TAG = re.compile(r"<[^>]+>")
LATIN = re.compile(r"[A-Za-z]{3,}")


def scan(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    t = TITLE.search(src)
    h = H1.search(src)
    text = " ".join(x.group(1) for x in (t, h) if x)
    text = TAG.sub(" ", text).replace("Goalzy", " ")
    words = LATIN.findall(text)
    return words


def team_map(root):
    p = os.path.join(root, "assets", "teams-ar.json")
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def repair(path, tmap):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    out = src
    hits = 0
    for en, ar in sorted(tmap.items(), key=lambda kv: -len(kv[0])):
        if len(en) < 4 or not ar:
            continue
        pat = re.compile(r"(?<![\w-])" + re.escape(en) + r"(?![\w-])")
        if pat.search(out):
            out = pat.sub(ar, out)
            hits += 1
    if out != src:
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(out)
        return hits
    return 0


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    tmap = team_map(root)
    checked = 0
    repaired = 0
    bad = []
    for base in (os.path.join(root, "matches"), os.path.join(root, "news")):
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if base.endswith("news") and not name.startswith("match-"):
                continue
            p = os.path.join(base, name, "index.html")
            if not os.path.isfile(p):
                continue
            checked += 1
            words = scan(p)
            if words and tmap:
                if repair(p, tmap):
                    repaired += 1
                    words = scan(p)
            if words:
                bad.append((p.replace(root + os.sep, ""), sorted(set(words))[:3]))
    print("team names check: %d pages, %d repaired, %d still latin" % (checked, repaired, len(bad)))
    for p, w in bad[:20]:
        print("  latin in " + p + ": " + ", ".join(w))


if __name__ == "__main__":
    main()
