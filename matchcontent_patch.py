#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fill every match page with a real, data-only reading of the fixture.

The generated match page carries the score, the date and the venue, and nothing
else worth reading, so Google treats it as a thin page. This step reads the
league page that the same build already generated (standings, results, top
scorers and assists) and writes a section built only from those numbers:
where each team sits, its last results, any head-to-head meeting, the per-match
numbers and the top scorer. Nothing is invented and nothing is fetched: if a
source table is missing the matching block is left out.

It replaces the short "قراءة رقمية قبل المباراة" panel and does nothing on a
page it cannot parse.

Usage (from work/):  python3 ../matchcontent_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MIN_WORDS = 150

ROW_RE = re.compile(
    r'<tr(?: data-tid="[^"]*")?>\s*<td>(\d+)</td>\s*'
    r'<td class="tm"><a href="(?:/en)?/teams/([^"/]+)/">([^<]+)</a></td>\s*'
    r'<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*'
    r'<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*'
    r'<td>(?:<b>)?([^<]*)(?:</b>)?</td>', re.S)
SCORER_RE = re.compile(
    r'<td>\d+</td><td class="tm"[^>]*>([^<]+)</td><td[^>]*><a href="(?:/en)?/teams/([^"/]+)/">[^<]+</a></td>'
    r'<td>(\d+)</td><td><b>(\d+)</b></td>', re.S)
RESULT_RE = re.compile(
    r'<div class="match">\s*<a class="team home" href="(?:/en)?/teams/([^"/]+)/">.*?<span>([^<]+)</span></a>\s*'
    r'<div class="score"><div class="n">([^<]+)</div>.*?'
    r'<a class="team away" href="(?:/en)?/teams/([^"/]+)/">.*?<span>([^<]+)</span></a>', re.S)
TEAM_LINK_RE = re.compile(r'<a href="(?:/en)?/teams/([^"/]+)/">([^<]+)</a>')
LEAGUE_LINK_RE = re.compile(r'<a href="(?:/en)?/leagues/([^"/]+)/">([^<]+)</a>')

T = {
    "ar": {
        "h": "قراءة المباراة بالأرقام",
        "pos": "موقع الفريقين في الجدول",
        "pos_p": "قبل انطلاق المباراة، هذا ما يقوله جدول الترتيب عن الفريقين:",
        "row": "%s في المركز %s بـ%s نقطة من %s مباراة: %s فوز، %s تعادل، %s خسارة، سجّل %s واستقبل %s (فارق %s).",
        "res": "آخر النتائج",
        "res_p": "آخر ما لعبه كل فريق في البطولة، من الأحدث إلى الأقدم:",
        "res_line": "أمام %s: %s (%s)",
        "res_sum": "%s في آخر %s مباريات: %s فوز، %s تعادل، %s خسارة.",
        "h2h": "المواجهات المباشرة",
        "h2h_p": "سبق للفريقين أن تقابلا في هذه البطولة:",
        "h2h_line": "%s ضد %s بنتيجة %s.",
        "nums": "الأرقام البارزة",
        "num_line": "%s: %.2f هدف في المباراة، %.0f%% نسبة الفوز، فارق أهداف %.1f في المباراة.",
        "scorers": "الهدافون",
        "scorer_line": "هداف %s في البطولة: %s بـ%s هدف في %s مباراة.",
        "assists": "صناعة الأهداف",
        "assist_line": "أكثر من صنع أهدافًا لـ%s: %s بـ%s تمريرة حاسمة.",
        "end": "الخلاصة",
        "end_p": "المباراة تجمع %s (المركز %s، %s نقطة) مع %s (المركز %s، %s نقطة)، والفارق بينهما %s نقطة قبل انطلاقها.",
        "end_p2": "الأرقام أعلاه مأخوذة من جدول البطولة ونتائجها المنشورة على الموقع، وتتغيّر تلقائيًا مع تحديث البيانات.",
        "cmp": "مقارنة مباشرة بين الفريقين",
        "cmp_line": "%s: %s نقطة من %s مباراة (%s فوز)، سجّل %s واستقبل %s، بمعدل %s نقطة في المباراة.",
        "win": "فوز", "draw": "تعادل", "loss": "خسارة",
    },
    "en": {
        "h": "The match in numbers",
        "pos": "Where the two teams stand",
        "pos_p": "Before kick-off, this is what the table says about both teams:",
        "row": "%s are %s with %s points from %s matches: %s won, %s drawn, %s lost, %s scored and %s conceded (goal difference %s).",
        "res": "Recent results",
        "res_p": "The last matches each team played in this competition, newest first:",
        "res_line": "against %s: %s (%s)",
        "res_sum": "%s in their last %s matches: %s won, %s drawn, %s lost.",
        "h2h": "Head to head",
        "h2h_p": "The two teams have already met in this competition:",
        "h2h_line": "%s against %s, %s.",
        "nums": "The numbers",
        "num_line": "%s: %.2f goals per match, a %.0f%% win rate and a goal difference of %.1f per match.",
        "scorers": "Top scorers",
        "scorer_line": "%s top scorer: %s with %s goals in %s matches.",
        "assists": "Assists",
        "assist_line": "%s leading creator: %s with %s assists.",
        "end": "The short version",
        "end_p": "The match brings %s (%s, %s points) together with %s (%s, %s points), %s points apart before kick-off.",
        "end_p2": "Every number above comes from the competition table and results published on this site and updates with the data.",
        "cmp": "The two teams side by side",
        "cmp_line": "%s: %s points from %s matches (%s wins), %s scored and %s conceded, %s points per match.",
        "win": "won", "draw": "drew", "loss": "lost",
    },
}


def clean_num(s):
    return re.sub(r"[^0-9]", "", s or "") or "0"


def clean_gd(s):
    v = re.sub(r"[^0-9+-]", "", s or "")
    try:
        n = int(v)
    except ValueError:
        return "0"
    return ("+%d" % n) if n > 0 else str(n)


def parse_league(path):
    """standings rows, scorers, assists and results from one league page."""
    if not os.path.isfile(path):
        return None
    h = io.open(path, encoding="utf-8").read()
    tables = re.findall(r"<table class=\"standings\"[^>]*>(.*?)</table>", h, re.S)
    rows = {}
    if tables:
        for m in ROW_RE.finditer(tables[0]):
            pos, slug, name, p, w, d, l, gf, ga, gd, pts = m.groups()
            rows[slug] = dict(pos=pos, name=name.strip(), p=p, w=w, d=d, l=l,
                              gf=gf, ga=ga, gd=gd, pts=pts)
    scorers, assists = {}, {}
    if len(tables) > 1:
        for m in SCORER_RE.finditer(tables[1]):
            player, slug, apps, goals = m.groups()
            if slug not in scorers:
                scorers[slug] = (player.strip(), goals, apps)
    if len(tables) > 2:
        for m in SCORER_RE.finditer(tables[2]):
            player, slug, apps, goals = m.groups()
            if slug not in assists:
                assists[slug] = (player.strip(), goals)
    results = []
    for m in RESULT_RE.finditer(h):
        hs, hn, sc, as_, an = m.groups()
        mm = re.match(r"\s*(\d+)\s*-\s*(\d+)", sc)
        if not mm:
            continue
        results.append((hs, hn.strip(), int(mm.group(1)), int(mm.group(2)), as_, an.strip()))
    return dict(rows=rows, scorers=scorers, assists=assists, results=results)


def team_form(results, slug, limit=8):
    out = []
    for hs, hn, sh, sa, as_, an in results:
        if hs == slug:
            out.append((an, "%d-%d" % (sh, sa), "w" if sh > sa else ("d" if sh == sa else "l")))
        elif as_ == slug:
            out.append((hn, "%d-%d" % (sh, sa), "w" if sa > sh else ("d" if sh == sa else "l")))
        if len(out) >= limit:
            break
    return out


def h2h(results, a, b, limit=3):
    out = []
    for hs, hn, sh, sa, as_, an in results:
        if {hs, as_} == {a, b}:
            out.append((hn, an, "%d-%d" % (sh, sa)))
        if len(out) >= limit:
            break
    return out


def words(html):
    txt = re.sub(r"<[^>]+>", " ", html)
    return len([w for w in re.split(r"\s+", txt) if w.strip()])


def build_block(lang, league_name, home, away, data, home_name, away_name):
    t = T[lang]
    rows, scorers, assists, results = data["rows"], data["scorers"], data["assists"], data["results"]
    parts = ['<div class="panel" id="gz-match-read"><h3>%s</h3>' % t["h"]]

    if home in rows and away in rows:
        hr, ar = rows[home], rows[away]
        parts.append("<h4>%s</h4><p>%s</p><ul>" % (t["pos"], t["pos_p"]))
        for r in (hr, ar):
            parts.append("<li>%s</li>" % (t["row"] % (
                r["name"], r["pos"], r["pts"], r["p"], r["w"], r["d"], r["l"], r["gf"], r["ga"],
                clean_gd(r["gd"]))))
        parts.append("</ul>")
        parts.append("<h4>%s</h4><ul>" % t["cmp"])
        for r in (hr, ar):
            p = max(1, int(clean_num(r["p"])))
            parts.append("<li>%s</li>" % (t["cmp_line"] % (
                r["name"], r["pts"], r["p"], r["w"], r["gf"], r["ga"], "%.2f" % (int(clean_num(r["pts"])) / float(p)))))
        parts.append("</ul>")

    lines = []
    for slug, nm in ((home, home_name), (away, away_name)):
        form = team_form(results, slug)
        if not form:
            continue
        w = sum(1 for f in form if f[2] == "w")
        d = sum(1 for f in form if f[2] == "d")
        l = sum(1 for f in form if f[2] == "l")
        lines.append("<li><b>%s</b><ul>" % nm)
        for opp, sc, kind in form:
            lines.append("<li>%s</li>" % (t["res_line"] % (opp, sc, t[{"w": "win", "d": "draw", "l": "loss"}[kind]])))
        lines.append("</ul>%s</li>" % (t["res_sum"] % (nm, len(form), w, d, l)))
    if lines:
        parts.append("<h4>%s</h4><p>%s</p><ul>%s</ul>" % (t["res"], t["res_p"], "".join(lines)))

    meetings = h2h(results, home, away)
    if meetings:
        parts.append("<h4>%s</h4><p>%s</p><ul>" % (t["h2h"], t["h2h_p"]))
        for hn, an, sc in meetings:
            parts.append("<li>%s</li>" % (t["h2h_line"] % (hn, an, sc)))
        parts.append("</ul>")

    if home in rows and away in rows:
        parts.append("<h4>%s</h4><ul>" % t["nums"])
        for r in (rows[home], rows[away]):
            p = max(1, int(clean_num(r["p"])))
            gf, ga = int(clean_num(r["gf"])), int(clean_num(r["ga"]))
            w = int(clean_num(r["w"]))
            parts.append("<li>%s</li>" % (t["num_line"] % (
                r["name"], gf / float(p), 100.0 * w / p, (gf - ga) / float(p))))
        parts.append("</ul>")

    sl = []
    for slug, nm in ((home, home_name), (away, away_name)):
        if slug in scorers:
            player, goals, apps = scorers[slug]
            sl.append("<li>%s</li>" % (t["scorer_line"] % (nm, player, goals, apps)))
        if slug in assists:
            player, n = assists[slug]
            sl.append("<li>%s</li>" % (t["assist_line"] % (nm, player, n)))
    if sl:
        parts.append("<h4>%s / %s</h4><ul>%s</ul>" % (t["scorers"], t["assists"], "".join(sl)))

    if home in rows and away in rows:
        hr, ar = rows[home], rows[away]
        gap = abs(int(clean_num(hr["pts"])) - int(clean_num(ar["pts"])))
        parts.append("<h4>%s</h4><p>%s</p><p>%s</p>" % (
            t["end"],
            t["end_p"] % (hr["name"], hr["pos"], hr["pts"], ar["name"], ar["pos"], ar["pts"], gap),
            t["end_p2"]))

    parts.append("</div>")
    return "".join(parts)


def patch_page(path, lang, league_cache):
    h = io.open(path, encoding="utf-8").read()
    if 'id="gz-match-read"' in h:
        return 0
    lm = LEAGUE_LINK_RE.search(h)
    if not lm:
        return 0
    league_slug, league_name = lm.group(1), lm.group(2).strip()
    key = (lang, league_slug)
    if key not in league_cache:
        league_cache[key] = parse_league(os.path.join(
            SITE, "en" if lang == "en" else "", "leagues", league_slug, "index.html"))
    data = league_cache[key]
    if not data or not data["rows"]:
        return 0
    mark = h.find('id="lv-match"')
    if mark < 0:
        return 0
    before = TEAM_LINK_RE.findall(h[:mark])[-1:]
    after = TEAM_LINK_RE.findall(h[mark:])[:1]
    picked = [(s2, n2.strip()) for s2, n2 in before + after]
    if len(picked) < 2:
        return 0
    (home, home_name), (away, away_name) = picked[0], picked[1]
    block = build_block(lang, league_name, home, away, data, home_name, away_name)
    if words(block) < MIN_WORDS:
        return 0
    old = re.search(r'<div class="panel"><h3>(?:قراءة رقمية قبل المباراة|Reading the numbers before kick-off|Standings before the match)</h3>.*?</div>', h, re.S)
    if old:
        h = h[:old.start()] + block + h[old.end():]
    else:
        anchor = -1
        for marker in ('<div class="panel"><h3>معلومات المباراة</h3>',
                       '<div class="panel"><h3>Match info</h3>',
                       '<section class="panel"',
                       '<div class="grid">'):
            anchor = h.find(marker)
            if anchor >= 0:
                break
        if anchor < 0:
            return 0
        h = h[:anchor] + block + h[anchor:]
    io.open(path, "w", encoding="utf-8").write(h)
    return words(block)


def main():
    cache, done, total_words = {}, 0, 0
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
                print("matchcontent: skip %s (%s)" % (p, e))
                continue
            if w:
                done += 1
                total_words += w
    avg = int(total_words / done) if done else 0
    print("matchcontent: %d match pages got the numbers section, %d words per page on average" % (done, avg))


if __name__ == "__main__":
    main()
