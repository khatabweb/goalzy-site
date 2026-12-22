#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give every match page a second, data-only block that is specific to its teams.

Why: match pages share most of their wording with each other, so Google crawls
them and leaves them out of the index ("Crawled - currently not indexed").
This step reads the league standings the same build already generated and adds
a block built only from that match's numbers: where each team's attack and
defence rank in the whole league, points per match, and the table gap between
the two teams. Every number differs per fixture, so the block differs too.

Nothing is invented: if the league table is missing or a team is not in it,
the block is left out. Idempotent through the gz-match-deep marker.

Usage (from work/): python3 ../match_depth_patch.py [site]
"""
import hashlib
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MARKER = 'id="gz-match-deep"'

ROW_RE = re.compile(
    r'<tr data-tid="[^"]*">\s*<td>(\d+)</td>\s*'
    r'<td class="tm"><a href="/teams/([^/"]+)/">([^<]+)</a></td>\s*'
    r'<td>(\d+)</td>\s*<td>(\d+)</td>\s*<td>(\d+)</td>\s*<td>(\d+)</td>\s*'
    r'<td>(\d+)</td>\s*<td>(\d+)</td>\s*<td>[^<]*</td>\s*<td><b>(\d+)</b></td>',
    re.S)
LG_RE = re.compile(r'data-live-standings="([^"]+)"')
MATCH_LG_RE = re.compile(r'id="lv-match"[^>]*data-lg="([^"]+)"')
TEAM_RE = re.compile(r'href="(?:/en)?/teams/([^/"]+)/"')

T = {
    "ar": {
        "h": "الهجوم والدفاع ومعدل النقاط",
        "intro": [
            "قبل المباراة، هذا موقع كل فريق داخل البطولة على مستوى الهجوم والدفاع، مأخوذ من جدول الترتيب في هذه الجولة:",
            "أرقام الفريقين في البطولة توضح الفرق بينهما قبل انطلاق المباراة:",
            "من جدول البطولة، هذا ترتيب هجوم كل فريق ودفاعه ومعدل نقاطه:",
        ],
        "team": "%s: هجومه رقم %s في البطولة بـ%s هدف في %s مباراة (%.2f هدف في المباراة)، ودفاعه رقم %s بـ%s هدف استقبلها (%.2f في المباراة).",
        "ppg": "%s يجمع %.2f نقطة في المباراة من %s مباراة.",
        "gap": "الفارق بين الفريقين في الجدول %s مركزًا و%s نقطة.",
        "gap0": "الفريقان متساويان في النقاط (%s لكل منهما) ويفصلهما %s مركزًا في الجدول.",
        "note": "هذه الأرقام محسوبة من جدول البطولة المنشور على الموقع وتتغيّر مع كل جولة.",
    },
    "en": {
        "h": "Attack, defence and points per match",
        "intro": [
            "Before kick-off, this is where each side ranks in the league for attack and defence, taken from the current table:",
            "The league table puts the two teams in this order going forward:",
            "From the league table, here is each team's attack, defence and points per match:",
        ],
        "team": "%s: attack ranked %s in the league with %s goals in %s matches (%.2f per match), defence ranked %s with %s conceded (%.2f per match).",
        "ppg": "%s averages %.2f points per match over %s matches.",
        "gap": "The two teams are %s places and %s points apart in the table.",
        "gap0": "Both teams are level on %s points, %s places apart in the table.",
        "note": "These figures come from the league table published on the site and change with every round.",
    },
}


def parse_table(path):
    """pos, name, played, won, drawn, lost, goals_for, goals_against, points by slug"""
    if not os.path.isfile(path):
        return None
    h = io.open(path, encoding="utf-8").read()
    rows = {}
    for m in ROW_RE.finditer(h):
        pos, slug, name, p, w, d, l, gf, ga, pts = m.groups()
        rows[slug] = dict(pos=int(pos), name=name.strip(), p=int(p), w=int(w),
                          d=int(d), l=int(l), gf=int(gf), ga=int(ga), pts=int(pts))
    return rows or None


def league_pages():
    """league feed code -> league page path"""
    out = {}
    base = os.path.join(SITE, "leagues")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name, "index.html")
        if not os.path.isfile(p):
            continue
        h = io.open(p, encoding="utf-8").read()
        m = LG_RE.search(h)
        if m and m.group(1) not in out:
            out[m.group(1)] = p
    return out


def ranks(rows):
    attack = {}
    defence = {}
    played = [r for r in rows.values() if r["p"] > 0]
    for i, r in enumerate(sorted(played, key=lambda r: (-r["gf"], -r["pts"], r["name"]))):
        attack[r["name"]] = i + 1
    for i, r in enumerate(sorted(played, key=lambda r: (r["ga"], -r["pts"], r["name"]))):
        defence[r["name"]] = i + 1
    return attack, defence


def build(lang, home, away, rows):
    t = T[lang]
    if home not in rows or away not in rows:
        return None
    hr, ar = rows[home], rows[away]
    if hr["p"] < 1 or ar["p"] < 1:
        return None
    attack, defence = ranks(rows)
    if hr["name"] not in attack or ar["name"] not in attack:
        return None
    pick = int(hashlib.md5((home + away).encode("utf-8")).hexdigest(), 16) % len(t["intro"])
    parts = ['<section %s><h2>%s</h2>' % (MARKER, t["h"])]
    parts.append("<p>%s</p><ul>" % t["intro"][pick])
    for r in (hr, ar):
        parts.append("<li>%s</li>" % (t["team"] % (
            r["name"], attack[r["name"]], r["gf"], r["p"], r["gf"] / float(r["p"]),
            defence[r["name"]], r["ga"], r["ga"] / float(r["p"]))))
    parts.append("</ul>")
    for r in (hr, ar):
        parts.append("<p>%s</p>" % (t["ppg"] % (r["name"], r["pts"] / float(r["p"]), r["p"])))
    gap_places = abs(hr["pos"] - ar["pos"])
    gap_pts = abs(hr["pts"] - ar["pts"])
    if gap_pts == 0:
        parts.append("<p>%s</p>" % (t["gap0"] % (hr["pts"], gap_places)))
    else:
        parts.append("<p>%s</p>" % (t["gap"] % (gap_places, gap_pts)))
    parts.append("<p>%s</p></section>" % t["note"])
    return "".join(parts)


def patch_page(path, lang, cache):
    h = io.open(path, encoding="utf-8").read()
    if MARKER in h:
        return 0
    m = MATCH_LG_RE.search(h)
    if not m:
        return 0
    code = m.group(1)
    if code not in cache:
        cache[code] = None
        page = LEAGUES.get(code)
        if page:
            rows = parse_table(page)
            if rows:
                cache[code] = rows
    rows = cache[code]
    if not rows:
        return 0
    cut = h.find('id="lv-match"')
    if cut < 0:
        return 0
    before = TEAM_RE.findall(h[:cut])
    after = TEAM_RE.findall(h[cut:])
    if not before or not after:
        return 0
    block = build(lang, before[-1], after[0], rows)
    if not block:
        return 0
    anchor = h.find('<div id="gz-match-read"')
    if anchor < 0:
        anchor = h.find("<footer")
    if anchor < 0:
        return 0
    h = h[:anchor] + block + h[anchor:]
    io.open(path, "w", encoding="utf-8").write(h)
    return len(re.sub(r"<[^>]+>", " ", block).split())


def main():
    global LEAGUES
    LEAGUES = league_pages()
    cache, done, total = {}, 0, 0
    for lang, folder in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        d = os.path.join(SITE, folder)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            try:
                w = patch_page(p, lang, cache)
            except Exception as e:
                print("matchdepth: skip %s (%s)" % (p, e))
                continue
            if w:
                done += 1
                total += w
    avg = int(total / done) if done else 0
    print("matchdepth: %d match pages got the attack/defence block, %d words per page on average" % (done, avg))


if __name__ == "__main__":
    LEAGUES = {}
    main()
