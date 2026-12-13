# -*- coding: utf-8 -*-
"""Report any page that still shows a team name in Latin script.

Runs late in the build so the log says, every time, whether every team that
appeared in this build's data got an Arabic name. It never edits a page.

Usage: python3 team_names_check.py site
"""
import io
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


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    checked = 0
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
            if words:
                bad.append((p.replace(root + os.sep, ""), sorted(set(words))[:3]))
    print("team names check: %d pages, %d with a latin team name" % (checked, len(bad)))
    for p, w in bad[:20]:
        print("  latin in " + p + ": " + ", ".join(w))


if __name__ == "__main__":
    main()
