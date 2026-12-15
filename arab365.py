#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""arab365.py — wire the 365scores Arab-leagues adapter into the Goalzy build.

Reads arab-leagues.json (written by arab_leagues.py just before the build) and
adds, in place, on top of the pages the build already produced:

  * goalscorers under recent results on the Egyptian, Saudi, UAE, Kuwait, Qatar
    and both CAF league pages
  * a fixtures + results + top-scorers block on the three Gulf country pages
  * the Egyptian top-scorer table on /scorers/

Every block is wrapped in an HTML comment marker and replaced on each run, so
running twice never duplicates anything. Nothing is written when the adapter
produced no data for a competition: a page never gets an empty panel.
"""
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"

SRC_NOTE = ('<p class="meta">المصدر: 365scores (بيانات مفتوحة، أسماء اللاعبين والأندية بالعربية).</p>')
SRC_NOTE_EN = ('<p class="meta">Source: 365scores open data (club and player names in English).</p>')

TARGETS = [
    {"slug": "egypt-premier-league", "page": "leagues/egyptian-league",
     "goals": True, "scorers": True, "results_h2": "نتائج الدوري المصري الممتاز الأخيرة"},
    {"slug": "saudi-pro-league", "page": "leagues/saudi-league",
     "goals": True, "scorers": False, "results_h2": "نتائج دوري روشن السعودي الأخيرة"},
    {"slug": "uae-pro-league", "page": "countries/uae",
     "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "kuwait-premier-league", "page": "countries/kuwait",
     "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "qatar-stars-league", "page": "countries/qatar", "label": "دوري نجوم قطر",
     "en_page": "en/countries/qatar",
     "results": True, "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "iraq-stars-league", "page": "countries/iraq", "label": "الدوري العراقي الممتاز",
     "en_page": "en/countries/iraq",
     "results": True, "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "jordan-pro-league", "page": "countries/jordan", "label": "الدوري الأردني للمحترفين",
     "en_page": "en/countries/jordan",
     "results": True, "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "caf-champions-league", "page": "leagues/caf-champions-league",
     "goals": True, "results_h2": "نتائج"},
    {"slug": "caf-confederation-cup", "page": "leagues/caf-confederation-cup",
     "goals": True, "results_h2": "نتائج"},
]


# 365scores spells a few clubs differently from the table on the same page; keep one spelling.
TEAM_FIX = {"نوروز": "نيروز", "الحسين إربد": "الحسين", "الحسين اربد": "الحسين"}


# 365scores' English spellings versus the English table on the same page.
EN_FIX = {
    "Al Garaf": "Al-Gharraf", "Al Julan": "Al-Jolan", "Al Kahrabaa": "Al-Kahrabaa",
    "Al Karma": "Al-Karma", "Al Mosoul": "Al-Mosul", "Al Naft": "Al-Naft",
    "Al Shorta Baghdad": "Al-Shorta", "Al Talaba Baghdad": "Al-Talaba",
    "Al Zawraa Baghdad": "Al-Zawraa", "Erbil FC": "Erbil", "Gas Alshimal": "Ghaz Al-Shamal",
    "Karbalaa": "Karbala", "Karkh SC": "Al-Karkh", "Mina'a Basra": "Al-Minaa",
    "Quwa Al Jawiya": "Al-Quwa Al-Jawiya",
    "Al Arabi Doha": "Al-Arabi", "Al Gharafa": "Al-Gharafa", "Al Rayyan": "Al-Rayyan",
    "Al Sailiya": "Al-Sailiya", "Al Shamal": "Al-Shamal", "Al Wakrah": "Al-Wakrah",
    "Al-Ahli Doha": "Al Ahli", "Lusail Sports Club": "Lusail", "Shahaniya SC": "Al Shahaniya",
    "Al Arabi": "Al-Arabi", "Al Buqa'a": "Al-Baqa'a", "Al Faisaly": "Al-Faisaly",
    "Al Hussein": "Al-Hussein", "Al Jazeera": "Al-Jazeera", "Al Ramtha": "Al-Ramtha",
    "Al Salt": "Al-Salt", "Al Wehdat": "Al-Wehdat", "Doqarah": "Doqara",
    "Shabab Al Urdon": "Shabab Al-Ordon",
}


def tname_en(name):
    name = (name or "").strip()
    return EN_FIX.get(name, name)


def tname(name):
    name = (name or "").strip()
    return TEAM_FIX.get(name, name)


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace("&", "&amp;").replace(
        "<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def strip_marks(html, key):
    pat = re.compile(r"<!--a365:%s-->.*?<!--/a365:%s-->" % (re.escape(key), re.escape(key)), re.S)
    return pat.sub("", html)


def wrap(key, html):
    return "<!--a365:%s-->%s<!--/a365:%s-->" % (key, html, key)


def h2_index(html, text):
    """Index of the first <h2 ...> element whose text starts with `text`."""
    for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", html, re.S):
        plain = re.sub(r"<[^>]*>", "", m.group(1)).strip()
        if plain.startswith(text):
            return m.start()
    return -1


def block_bounds(html, idx, tag):
    """Start/end offsets of the <tag> element that contains offset `idx`."""
    if idx < 0:
        return None
    start = html.rfind("<" + tag, 0, idx)
    if start < 0:
        return None
    open_re = re.compile(r"<" + tag + r"\b", re.I)
    close_re = re.compile(r"</" + tag + r">", re.I)
    depth = 0
    pos = start
    while True:
        o = open_re.search(html, pos + 1)
        c = close_re.search(html, pos + 1)
        if not c:
            return None
        if o and o.start() < c.start():
            depth += 1
            pos = o.start()
        else:
            if depth == 0:
                return (start, c.end())
            depth -= 1
            pos = c.start()


def insert_after_idx(html, idx, tag, block):
    b = block_bounds(html, idx, tag)
    if not b:
        return None
    return html[:b[1]] + block + html[b[1]:]


def insert_before_idx(html, idx, tag, block):
    b = block_bounds(html, idx, tag)
    if not b:
        return None
    return html[:b[0]] + block + html[b[0]:]


def results_block(comp):
    done = [m for m in comp.get("matches") or [] if m.get("status") == "finished"
            and (m.get("home") or {}).get("score") is not None]
    done.sort(key=lambda m: (m.get("kickoff") or "", m.get("id") or ""))
    done = done[-10:]
    if not done:
        return None
    rows = "".join(
        '<li><span class="a365d">%s</span> %s <b>%s - %s</b> %s <span class="a365r">%s</span></li>'
        % (esc(m.get("date")), esc(tname((m.get("home") or {}).get("name"))),
           esc((m.get("home") or {}).get("score")), esc((m.get("away") or {}).get("score")),
           esc(tname((m.get("away") or {}).get("name"))), esc(m.get("round") or ""))
        for m in reversed(done))
    return ('<div class="panel a365"><h2>آخر النتائج</h2><ul class="a365f">%s</ul>%s</div>'
            % (rows, SRC_NOTE))


def results_block_en(en):
    done = [m for m in en.get("matches") or [] if m.get("status") == "finished"
            and (m.get("home") or {}).get("score") is not None]
    done.sort(key=lambda m: (m.get("kickoff") or "", m.get("id") or ""))
    done = done[-10:]
    if not done:
        return None
    rows = "".join(
        '<li><span class="a365d">%s</span> %s <b>%s - %s</b> %s <span class="a365r">%s</span></li>'
        % (esc(m.get("date")), esc(tname_en((m.get("home") or {}).get("name"))),
           esc((m.get("home") or {}).get("score")), esc((m.get("away") or {}).get("score")),
           esc(tname_en((m.get("away") or {}).get("name"))), esc(m.get("round") or ""))
        for m in reversed(done))
    return ('<div class="panel a365"><h2>Latest results</h2><ul class="a365f">%s</ul>%s</div>'
            % (rows, SRC_NOTE_EN))


def fixtures_block_en(en):
    nxt = [m for m in en.get("matches") or [] if m.get("status") == "scheduled"]
    nxt.sort(key=lambda m: (m.get("kickoff") or "", m.get("id") or ""))
    nxt = nxt[:10]
    if not nxt:
        return None
    rows = "".join(
        '<li><span class="a365d">%s %s</span> %s v %s <span class="a365r">%s</span></li>'
        % (esc(m.get("date")), esc(m.get("time")), esc(tname_en((m.get("home") or {}).get("name"))),
           esc(tname_en((m.get("away") or {}).get("name"))), esc(m.get("round") or ""))
        for m in nxt)
    return ('<div class="panel a365"><h2>Upcoming fixtures</h2><ul class="a365f">%s</ul>%s</div>'
            % (rows, SRC_NOTE_EN))


def scorers_block_en(en):
    sc = (en.get("top_scorers") or [])[:10]
    if not sc:
        return None
    rows = "".join(
        '<tr><td>%s</td><td class="a365p">%s</td><td>%s</td><td><b>%s</b></td></tr>'
        % (esc(x.get("rank")), esc(x.get("player")), esc(tname_en(x.get("team"))), esc(x.get("goals")))
        for x in sc)
    return ('<div class="panel a365"><h2>Top scorers</h2><div class="table-wrap">'
            '<table class="standings"><thead><tr><th>#</th><th>Player</th><th>Team</th>'
            '<th>Goals</th></tr></thead><tbody>%s</tbody></table></div>%s</div>'
            % (rows, SRC_NOTE_EN))


def goals_block(comp):
    done = [m for m in comp.get("matches") or []
            if m.get("status") == "finished" and (m.get("goals") or [])]
    done.sort(key=lambda m: (m.get("kickoff") or "", m.get("id") or ""))
    done = done[-10:]
    if not done:
        return None
    rows = []
    for m in reversed(done):
        home = m.get("home") or {}
        away = m.get("away") or {}
        goals = "".join(
            '<li><span class="a365min">%s</span> %s <span class="a365t">(%s)</span></li>'
            % (esc(g.get("minute")), esc(g.get("player")),
               esc(tname(home.get("name") if g.get("team") == "home" else away.get("name"))))
            for g in (m.get("goals") or []))
        rows.append(
            '<div class="a365m"><div class="a365s"><b>%s</b> <span>%s - %s</span> <b>%s</b>'
            ' <span class="a365d">%s</span></div><ul class="a365g">%s</ul></div>'
            % (esc(tname(home.get("name"))), esc(home.get("score")), esc(away.get("score")),
               esc(tname(away.get("name"))), esc(m.get("date") or ""), goals))
    return ('<div class="panel a365"><h2>أهداف آخر المباريات بالدقائق</h2>'
            '<p class="meta">%s — كل هدف بدقيقته وصاحبه.</p>%s%s</div>'
            % (esc(comp.get("name")), "".join(rows), SRC_NOTE))


def fixtures_block(comp):
    nxt = [m for m in comp.get("matches") or [] if m.get("status") == "scheduled"]
    nxt.sort(key=lambda m: (m.get("kickoff") or "", m.get("id") or ""))
    nxt = nxt[:10]
    if not nxt:
        return None
    rows = "".join(
        '<li><span class="a365d">%s %s</span> %s × %s <span class="a365r">%s</span></li>'
        % (esc(m.get("date")), esc(m.get("time")), esc(tname((m.get("home") or {}).get("name"))),
           esc(tname((m.get("away") or {}).get("name"))), esc(m.get("round") or ""))
        for m in nxt)
    return ('<div class="panel a365"><h2>المباريات القادمة</h2><ul class="a365f">%s</ul>%s</div>'
            % (rows, SRC_NOTE))


def scorers_block(comp, link=None):
    sc = (comp.get("top_scorers") or [])[:10]
    if not sc:
        return None
    head = ('<a href="%s">هدافو %s</a>' % (esc(link), esc(comp.get("name")))) if link \
        else ('هدافو %s' % esc(comp.get("name")))
    rows = "".join(
        '<tr><td>%s</td><td class="a365p">%s</td><td>%s</td><td><b>%s</b></td></tr>'
        % (esc(s.get("rank")), esc(s.get("player")), esc(tname(s.get("team"))), esc(s.get("goals")))
        for s in sc)
    return ('<div class="panel a365"><h2>%s</h2><div class="table-wrap"><table class="standings">'
            '<thead><tr><th>#</th><th>اللاعب</th><th>الفريق</th><th>أهداف</th></tr></thead>'
            '<tbody>%s</tbody></table></div>%s</div>' % (head, rows, SRC_NOTE))


def scorers_page_block(comp):
    sc = (comp.get("top_scorers") or [])[:10]
    if not sc:
        return None
    rows = "".join(
        '<tr><td>%s</td><td class="a365p">%s</td><td>%s</td><td><b>%s</b></td></tr>'
        % (esc(s.get("rank")), esc(s.get("player")), esc(s.get("team")), esc(s.get("goals")))
        for s in sc)
    return ('<section class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">'
            '<a href="/leagues/egyptian-league/">هدافو الدوري المصري الممتاز</a></h2>'
            '<div class="table-wrap"><table class="standings"><thead><tr><th>#</th>'
            '<th style="text-align:right">اللاعب</th><th style="text-align:right">الفريق</th>'
            '<th>أهداف</th></tr></thead><tbody>%s</tbody></table></div></section>' % rows)


def css(site):
    d = os.path.join(site, "assets")
    if not os.path.isdir(d):
        return
    io.open(os.path.join(d, "a365.css"), "w", encoding="utf-8").write(
        ".a365m{border-bottom:1px solid #e6e6e6;padding:8px 0}"
        ".a365m:last-child{border-bottom:0}"
        ".a365s{font-size:15px}.a365d{color:#777;font-size:12px;margin:0 6px}"
        ".a365g{margin:4px 18px 0 0;padding:0;list-style:none;font-size:13px;color:#333}"
        ".a365min{display:inline-block;min-width:34px;color:#0a7d3b;font-weight:700}"
        ".a365t{color:#777}.a365f{margin:0;padding:0 18px 0 0;font-size:14px}"
        ".a365f li{padding:4px 0}.a365r{color:#777;font-size:12px;margin:0 6px}"
        ".a365p{direction:rtl}")


def add_css_link(html, page_dir):
    if "assets/a365.css" in html:
        return html
    rel = "../" * (page_dir.count("/") + 1) + "assets/a365.css"
    i = html.find("</head>")
    return (html[:i] + '<link rel="stylesheet" href="%s">' % rel + html[i:]) if i > 0 else html


def render_en(t, comp, done):
    """Fill the English page for this competition. Safe to call when it is not built."""
    en = comp.get("en")
    epage = t.get("en_page")
    if not en or not epage:
        return
    epath = os.path.join(SITE, epage, "index.html")
    if not os.path.isfile(epath):
        print("arab365: %s not built, skipped" % epage)
        return
    ehtml = io.open(epath, encoding="utf-8").read()
    ebefore = ehtml
    eparts = []
    for key, fn in (("res", results_block_en), ("fix", fixtures_block_en),
                    ("sc", scorers_block_en)):
        blk = fn(en)
        if blk:
            ehtml = strip_marks(ehtml, key + "-en:" + t["slug"])
            eparts.append((key + "-en:" + t["slug"], blk))
    if eparts:
        eblock = "".join(wrap(k, v) for k, v in eparts)
        idx = h2_index(ehtml, "More Arab leagues")
        new_html = insert_before_idx(ehtml, idx, "section", eblock) if idx >= 0 else None
        if new_html is None:
            fi = ehtml.find("<footer")
            new_html = (ehtml[:fi] + eblock + ehtml[fi:]) if fi > 0 else None
        if new_html is not None:
            ehtml = new_html
    if ehtml != ebefore:
        ehtml = add_css_link(ehtml, epage)
        io.open(epath, "w", encoding="utf-8").write(ehtml)
        done.append(epage)
        print("arab365: %s updated (%d -> %d bytes)" % (epage, len(ebefore), len(ehtml)))


def main():
    if not os.path.isfile(DATA):
        print("arab365: %s not found, skipped" % DATA)
        return
    if not os.path.isdir(SITE):
        print("arab365: site/ not found, skipped")
        return
    data = json.load(io.open(DATA, encoding="utf-8"))
    comps = {c.get("slug"): c for c in data.get("competitions") or []}
    css(SITE)
    done = []
    for t in TARGETS:
        comp = comps.get(t["slug"])
        if not comp:
            print("arab365: %s missing from adapter output" % t["slug"])
            continue
        if t.get("label"):
            comp = dict(comp, name=t["label"])
        render_en(t, comp, done)
        path = os.path.join(SITE, t["page"], "index.html")
        if not os.path.isfile(path):
            print("arab365: %s not built, skipped" % t["page"])
            continue
        html = io.open(path, encoding="utf-8").read()
        before = html
        parts = []
        if t.get("results"):
            rb = results_block(comp)
            if rb:
                html = strip_marks(html, "res:" + t["slug"])
                parts.append(("res:" + t["slug"], rb))
        if t.get("goals"):
            gb = goals_block(comp)
            if gb:
                html = strip_marks(html, "goals:" + t["slug"])
                parts.append(("goals:" + t["slug"], gb))
        if t.get("fixtures"):
            fb = fixtures_block(comp)
            if fb:
                html = strip_marks(html, "fix:" + t["slug"])
                parts.append(("fix:" + t["slug"], fb))
        if t.get("scorers"):
            sb = scorers_block(comp, link="/" + t["page"] + "/")
            if sb:
                html = strip_marks(html, "sc:" + t["slug"])
                parts.append(("sc:" + t["slug"], sb))
        if parts:
            block = "".join(wrap(k, v) for k, v in parts)
            idx = h2_index(html, t["results_h2"]) if t.get("results_h2") else -1
            new_html = None
            if idx >= 0:
                new_html = insert_after_idx(html, idx, "div", block)
                if new_html is None:
                    new_html = insert_after_idx(html, idx, "section", block)
            if new_html is None and t.get("table_h2"):
                idx2 = h2_index(html, t["table_h2"])
                if idx2 >= 0:
                    new_html = insert_after_idx(html, idx2, "section", block)
                    if new_html is None:
                        new_html = insert_after_idx(html, idx2, "div", block)
            if new_html is None:
                # last resort: sit just before an already-injected block, else before the footer
                m = re.search(r"<!--a365:", html)
                if m:
                    new_html = html[:m.start()] + block + html[m.start():]
                else:
                    fi = html.find("<footer")
                    if fi > 0:
                        new_html = html[:fi] + block + html[fi:]
            if new_html is not None:
                html = new_html
        if html != before:
            html = add_css_link(html, t["page"])
            io.open(path, "w", encoding="utf-8").write(html)
            done.append(t["page"])
            print("arab365: %s updated (%d -> %d bytes)" % (t["page"], len(before), len(html)))

    # /scorers/: Egyptian table next to the Saudi one
    egypt = comps.get("egypt-premier-league")
    sp = os.path.join(SITE, "scorers", "index.html")
    if egypt and os.path.isfile(sp):
        block = scorers_page_block(egypt)
        if block:
            html = io.open(sp, encoding="utf-8").read()
            orig = html
            html = strip_marks(html, "scorers-page:egypt")
            idx = h2_index(html, "هدافو دوري روشن")
            new = insert_before_idx(html, idx, "section", wrap("scorers-page:egypt", block)) if idx >= 0 else None
            if new and new != orig:
                new = add_css_link(new, "scorers")
                io.open(sp, "w", encoding="utf-8").write(new)
                done.append("scorers")
                print("arab365: scorers page updated")
    print("arab365: pages updated %d (%s)" % (len(done), ", ".join(done)))

    try:
        import arab_match_pages
        arab_match_pages.main(SITE, DATA)
    except Exception as exc:  # noqa: BLE001
        print("arab match pages: skipped (%s)" % exc)

    try:
        import match_index_patch
        match_index_patch.main(SITE, DATA)
    except Exception as exc:  # noqa: BLE001
        print("match index: skipped (%s)" % exc)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("arab365: skipped (%s)" % exc)

