# -*- coding: utf-8 -*-
"""Make daily_patch.py print Arabic team names.

daily_patch.py writes the /news/match-* pages and the match cards straight from
the feed's own team strings, so teams outside the small built-in list came out
in Latin script. goalzy.py already writes the full Arabic table to
assets/teams-ar.json in the same build, so this teaches daily_patch.py to read
it and translate at the few places that produce visible text.

Usage: python3 daily_names_patch.py daily_patch.py
"""
import io
import sys

HELPER = '''

_TEAM_AR = {}


def load_team_ar(site):
    """Arabic team names the generator already wrote for this build."""
    global _TEAM_AR
    try:
        _TEAM_AR = json.load(io.open(os.path.join(site, "assets", "teams-ar.json"), encoding="utf-8"))
    except Exception:
        _TEAM_AR = {}


def ar(name):
    return _TEAM_AR.get((name or "").strip(), name)

'''

REPLACEMENTS = [
    ('title = u"%s %s-%s %s \u2014 %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"], m["league_ar"])',
     'title = u"%s %s-%s %s \u2014 %s" % (ar(m["home"]), m.get("home_score"), m.get("away_score"), ar(m["away"]), m["league_ar"])'),
    ('    home, away = m["home"], m["away"]',
     '    home, away = ar(m["home"]), ar(m["away"])'),
    ('title = u"%s %s-%s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])',
     'title = u"%s %s-%s %s" % (ar(m["home"]), m.get("home_score"), m.get("away_score"), ar(m["away"]))'),
    ('title = u"%s \u00d7 %s \u2014 %s | Goalzy" % (m["home"], m["away"], m["league_ar"])',
     'title = u"%s \u00d7 %s \u2014 %s | Goalzy" % (ar(m["home"]), ar(m["away"]), m["league_ar"])'),
    ('txt = u"%s %s-%s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])',
     'txt = u"%s %s-%s %s" % (ar(m["home"]), m.get("home_score"), m.get("away_score"), ar(m["away"]))'),
    ('txt = u"%s %s - %s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])',
     'txt = u"%s %s - %s %s" % (ar(m["home"]), m.get("home_score"), m.get("away_score"), ar(m["away"]))'),
    ('txt = u"%s \u00d7 %s" % (m["home"], m["away"])',
     'txt = u"%s \u00d7 %s" % (ar(m["home"]), ar(m["away"]))'),
    ('esc(m["home"])', 'esc(ar(m["home"]))'),
    ('esc(m["away"])', 'esc(ar(m["away"]))'),
]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "daily_patch.py"
    with io.open(path, encoding="utf-8") as f:
        src = f.read()
    if "_TEAM_AR" in src:
        print("daily names: already patched")
        return
    anchor = "from concurrent.futures import ThreadPoolExecutor\n"
    if anchor not in src:
        print("daily names: import anchor missing, skipped")
        return
    src = src.replace(anchor, anchor + HELPER, 1)
    counts = []
    for old, new in REPLACEMENTS:
        n = src.count(old)
        if n:
            src = src.replace(old, new)
        counts.append((old[:40], n))
    if "    matches = collect()\n" in src:
        src = src.replace("    matches = collect()\n", "    load_team_ar(site)\n    matches = collect()\n", 1)
    else:
        print("daily names: collect() anchor missing, translation will no-op")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(src)
    total = sum(n for _o, n in counts)
    print("daily names: %d replacements" % total)
    for frag, n in counts:
        print("  %2d x %s" % (n, frag))


if __name__ == "__main__":
    main()
