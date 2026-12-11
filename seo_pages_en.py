#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: the five English keyword pages.

  /en/results/            football results today
  /en/fixtures/           football fixtures today
  /en/clubs/al-ahly/      Al Ahly matches, results and league position
  /en/clubs/al-hilal/     Al Hilal matches, results and league position
  /en/clubs/real-madrid/  Real Madrid matches, results and league position

Built only from what the build already produced:
  * site/en/matches/index.html  -> shell (head, nav, footer) + the match cards
  * site/en/leagues/<league>/   -> the club's league table row and position
  * site/sitemap.xml            -> five new <url> entries

Every sentence is written for this page; the scores, times, opponents and table
positions come from the build. An empty list says so instead of inventing games.
"""
import html
import json
import os
import re
import sys
from datetime import datetime

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
TODAY = datetime.now()

CARD_RE = re.compile(r'<a class="mc-m" data-state="(\w+)" href="([^"]*)" title="([^"]*)"[^>]*>(.*?)</a>', re.S)
SCORE_RE = re.compile(r'<span class="mc-sc">([^<]*)</span>')
TIME_RE = re.compile(r'<span class="mc-time">([^<]*)</span>')
LG_ROW_RE = re.compile(r'<tr data-tid="([^"]*)">(.*?)</tr>', re.S)
TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
LD_RE = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)

CLUBS = [
    ("al-ahly", "Al Ahly", "egyptian-league", "Al Ahly"),
    ("al-hilal", "Al Hilal", "saudi-league", "Al Hilal"),
    ("real-madrid", "Real Madrid", "la-liga", "Real Madrid"),
]


def esc(t):
    return html.escape(t or "", quote=True)


def strip_tags(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t or "")).strip()


def parse_hub(path):
    """[(day, league, state, href, home, away, score, time)] from the match centre."""
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    out = []
    for sec in h.split('<section class="mc-day-sec"')[1:]:
        m = re.search(r'data-day="([\d-]+)"', sec)
        if not m:
            continue
        day = m.group(1)
        for block in sec.split('<div class="mc-lg"')[1:]:
            nm = re.search(r"<h3>([^<]*)</h3>", block)
            league = strip_tags(nm.group(1)) if nm else ""
            for c in CARD_RE.finditer(block):
                state, href, title, inner = c.groups()
                parts = [p.strip() for p in title.split(" - ")]
                if len(parts) < 2:
                    continue
                sc = SCORE_RE.search(inner)
                tm = TIME_RE.search(inner)
                out.append({
                    "day": day, "league": league, "state": state, "href": href,
                    "home": strip_tags(parts[0]), "away": strip_tags(parts[-1]),
                    "score": strip_tags(sc.group(1)) if sc else "",
                    "time": strip_tags(tm.group(1)) if tm else "",
                })
    return out


def parse_table(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    rows = []
    for tid, body in LG_ROW_RE.findall(h):
        cells = [strip_tags(c) for c in TD_RE.findall(body)]
        if len(cells) < 10:
            continue
        rows.append({"team": cells[1], "pos": cells[0], "played": cells[2], "points": cells[9],
                     "gd": cells[8], "won": cells[3], "drawn": cells[4], "lost": cells[5]})
    return rows


def parse_league_matches(path, league):
    """The upcoming and recent matches a league page lists."""
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    out = []
    for block in re.findall(r'<div class="match">(.*?)</div>\s*(?=<div class="match">|</div>)', h, re.S):
        teams = re.findall(r'<a class="team (home|away)" href="([^"]*)">.*?<span>([^<]*)</span></a>', block, re.S)
        if len(teams) < 2:
            continue
        val = re.search(r'<div class="t">([^<]*)</div>', block)
        st = re.search(r'<span class="st">([^<]*)</span>', block)
        out.append({"league": league, "home": teams[0][2].strip(), "away": teams[1][2].strip(),
                    "href": teams[0][1], "right": val.group(1).strip() if val else "",
                    "sub": st.group(1).strip() if st else "",
                    "tbc": not (val or st)})
    return out


def ordinal(n):
    try:
        i = int(str(n).strip())
    except ValueError:
        return str(n)
    suf = "th" if 10 <= i % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(i % 10, "th")
    return "%d%s" % (i, suf)


def human_day(day):
    try:
        dt = datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return day
    return dt.strftime("%A %-d %B %Y")


class Shell:
    """The English match centre page is the template: same head, nav and footer."""

    def __init__(self, path):
        with open(path, encoding="utf-8") as fh:
            self.src = fh.read()

    def page(self, title, desc, path, main, ld):
        h = self.src
        head = h[h.index("<head>") + 6:h.index("</head>")]
        head = LD_RE.sub("", head)
        head = re.sub(r"<title>.*?</title>", "<title>%s</title>" % esc(title), head, flags=re.S)
        head = re.sub(r'<meta name="description" content="[^"]*">',
                      '<meta name="description" content="%s">' % esc(desc), head)
        head = re.sub(r'<link rel="canonical" href="[^"]*">',
                      '<link rel="canonical" href="%s%s">' % (BASE, path), head)
        head = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\s*', "", head)
        for prop, val in (("og:title", title), ("og:description", desc), ("og:url", BASE + path)):
            head = re.sub(r'<meta property="%s" content="[^"]*">' % prop,
                          '<meta property="%s" content="%s">' % (prop, esc(val)), head)
        head = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="index,follow">', head)
        lds = "".join('<script type="application/ld+json">%s</script>'
                      % json.dumps(x, ensure_ascii=False) for x in ld)
        body_open = h[h.index("<body"):h.index("<main>")]
        body_close = h[h.index("</main>"):]
        return ("<!DOCTYPE html>\n<html lang=\"en\" dir=\"ltr\"><head>" + head + lds + "</head>"
                + body_open + "<main><div class=\"wrap\">" + main + "</div></main>" + body_close)


def write_page(rel, text):
    p = os.path.join(ROOT, rel, "index.html")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u}
                                for i, (n, u) in enumerate(items)]}


def faq_ld(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def match_list(items):
    if not items:
        return ('<p class="muted">No matches are scheduled in the window we cover right now. '
                'The <a href="/en/matches/">match centre</a> updates as soon as the next round is set.</p>')
    out = ['<div class="kw-list">']
    for r in items:
        out.append(
            '<a class="kw-row" href="%s"><span class="kw-lg">%s</span>'
            '<span class="kw-teams">%s <b>%s</b> %s</span>'
            '<span class="kw-val">%s</span></a>'
            % (esc(r.get("href", "")), esc(r.get("league", "")), esc(r["home"]),
               esc(r.get("right", "") or "v"), esc(r["away"]), esc(r.get("sub", ""))))
    out.append("</div>")
    return "".join(out)


def hub_items(rows, show_score):
    return [{"league": r["league"], "home": r["home"], "away": r["away"], "href": r["href"],
             "right": (r["score"] if show_score and r["score"] else (r["time"] or "TBD")),
             "sub": human_day(r["day"])} for r in rows]


def faq_html(pairs):
    return ('<h2>Questions people ask</h2><div class="kw-faq">'
            + "".join("<details><summary>%s</summary><p>%s</p></details>" % (esc(q), esc(a))
                      for q, a in pairs) + "</div>")


CSS = ("<style>.kw-list{display:flex;flex-direction:column;gap:8px;margin:18px 0}"
       ".kw-row{display:grid;grid-template-columns:1fr 2fr auto;gap:12px;align-items:center;"
       "padding:12px 14px;border:1px solid #e5e8ec;border-radius:12px;text-decoration:none;color:inherit}"
       ".kw-row:hover{border-color:#0b6b3a}.kw-lg{font-size:13px;color:#667}.kw-teams{font-weight:600}"
       ".kw-val{font-variant-numeric:tabular-nums;color:#334}.kw-faq details{margin:8px 0}"
       ".kw-faq summary{cursor:pointer;font-weight:600}.muted{color:#667}</style>")


def main():
    hub_path = os.path.join(ROOT, "en", "matches", "index.html")
    if not os.path.isfile(hub_path):
        print("seo_pages_en: no English match centre, skipped")
        return
    rows = parse_hub(hub_path)
    shell = Shell(hub_path)
    made = []

    played = [r for r in rows if r["state"] == "post"]
    upcoming = [r for r in rows if r["state"] != "post"]
    played.sort(key=lambda r: (r["day"], r["league"]), reverse=True)
    upcoming.sort(key=lambda r: (r["day"], r["league"]))

    # 1) /en/results/
    title = "Football Results Today: Every Final Score"
    desc = ("Final scores from today's football, updated through the day across the leagues "
            "Goalzy covers, with a link to every match page.")
    main_html = (
        "<h1>Football results today</h1>"
        "<p>Every match that has finished in the leagues we cover, newest first. "
        "Scores come from the same feed that powers the <a href=\"/en/matches/\">match centre</a>, "
        "so a result appears here as soon as the final whistle is recorded.</p>"
        + match_list(hub_items(played[:40], True))
        + "<h2>What you get on this page</h2>"
          "<p>Final scores, the league each game belongs to and the day it was played. "
          "Open any row for the match page with the lineup, the goals and the table impact.</p>"
        + faq_html([
            ("How often are the results updated?",
             "The match centre refreshes continuously and this page is rebuilt from it, so a finished "
             "game shows up within minutes of the final whistle."),
            ("Do you cover lower divisions?",
             "No. Goalzy covers the top divisions and the continental competitions listed in the "
             "leagues menu; anything outside that is not published here."),
        ]))
    made.append(("/en/results/", title, desc, main_html, [
        breadcrumb([("Home", "/"), ("Football results", "/en/results/")]),
        faq_ld([("How often are the results updated?",
                 "The match centre refreshes continuously and this page is rebuilt from it.")]),
    ]))

    # 2) /en/fixtures/
    title = "Football Fixtures Today: Kick-off Times and Venues"
    desc = ("Today's football fixtures with kick-off times, in the order they are played, "
            "across every league Goalzy covers.")
    main_html = (
        "<h1>Football fixtures today</h1>"
        "<p>What is still to be played, earliest kick-off first. Times are shown as the feed "
        "publishes them; open a match for the venue, the lineups and the live score once it starts.</p>"
        + match_list(hub_items(upcoming[:40], False))
        + "<h2>Planning around kick-off</h2>"
          "<p>Use the <a href=\"/en/live/\">live scores</a> page while a game is running and the "
          "<a href=\"/en/standings/\">tables</a> to see what a result would change.</p>"
        + faq_html([
            ("Which time zone are the kick-off times in?",
             "Times are shown exactly as the data feed publishes them for each competition."),
            ("Why is a fixture missing?",
             "Only competitions in our league list are covered, and a fixture appears once the "
             "feed has confirmed the date."),
        ]))
    made.append(("/en/fixtures/", title, desc, main_html, [
        breadcrumb([("Home", "/"), ("Football fixtures", "/en/fixtures/")]),
        faq_ld([("Which time zone are the kick-off times in?",
                 "Times are shown exactly as the data feed publishes them.")]),
    ]))

    # 3-5) club pages
    for slug, name, league_slug, match_name in CLUBS:
        mine = [r for r in rows if match_name.lower() in (r["home"] + " " + r["away"]).lower()]
        mine.sort(key=lambda r: r["day"], reverse=True)
        lg_path = os.path.join(ROOT, "en", "leagues", league_slug, "index.html")
        lg_title = league_slug.replace("-", " ").title()
        seen = set((r["home"].lower(), r["away"].lower()) for r in mine)
        extra = []
        for r in parse_league_matches(lg_path, lg_title):
            if match_name.lower() not in (r["home"] + " " + r["away"]).lower():
                continue
            if (r["home"].lower(), r["away"].lower()) in seen:
                continue
            # A league-page block with no kick-off time and no status is a fixture the
            # feed has not dated yet: label it instead of drawing an empty cell.
            extra.append(dict(r, right="v", sub="Date to be confirmed") if r.get("tbc") else r)
        if not mine and not extra:
            print("seo_pages_en: skipped /en/clubs/%s/ (no matches in the data)" % slug)
            continue
        items = hub_items(mine[:30], True) + extra[:20]
        table = parse_table(os.path.join(ROOT, "en", "leagues", league_slug, "index.html"))
        pos = next((t for t in table if match_name.lower() in t["team"].lower()), None)
        line = ""
        if pos:
            line = ("<p><b>%s</b> sit %s in the <a href=\"/en/leagues/%s/\">%s</a> table with %s points "
                    "from %s matches (goal difference %s).</p>"
                    % (esc(name), esc(ordinal(pos["pos"])), league_slug,
                       esc(league_slug.replace("-", " ").title()),
                       esc(pos["points"]), esc(pos["played"]), esc(pos["gd"])))
        title = "%s Fixtures, Results and League Position" % name
        desc = ("%s matches in one place: the latest results, the next fixtures and where %s sit "
                "in the table, updated with every round." % (name, name))
        main_html = (
            "<h1>%s fixtures and results</h1>" % esc(name)
            + "<p>Every %s match in the competitions we cover, newest first, with fixtures the "
              "feed has not dated yet at the end. A row with a kick-off time opens the match page "
              "with the score and the scorers.</p>" % esc(name)
            + line
            + match_list(items)
            + faq_html([
                ("Where can I see %s's next match?" % name,
                 "The next fixture is the top row of the list above as soon as the feed confirms the date."),
                ("Does this page show every competition %s play in?" % name,
                 "It covers the leagues and continental competitions in the Goalzy league list; "
                 "domestic cups outside that list are not included."),
            ]))
        made.append(("/en/clubs/%s/" % slug, title, desc, main_html, [
            breadcrumb([("Home", "/"), ("Clubs", "/en/leagues/"), (name, "/en/clubs/%s/" % slug)]),
            {"@context": "https://schema.org", "@type": "SportsTeam", "name": name,
             "url": BASE + "/en/clubs/%s/" % slug, "sport": "Soccer"},
            faq_ld([("Where can I see %s's next match?" % name,
                     "The next fixture is the top row of the list on this page.")]),
        ]))

    sitemap_path = os.path.join(ROOT, "sitemap.xml")
    sm = ""
    if os.path.isfile(sitemap_path):
        with open(sitemap_path, encoding="utf-8") as fh:
            sm = fh.read()

    for path, title, desc, main_html, ld in made:
        rel = path.strip("/")
        write_page(rel, shell.page(title, desc, path, CSS + main_html, ld))
        if sm and ("<loc>%s%s</loc>" % (BASE, path)) not in sm:
            entry = ('<url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>hourly</changefreq>'
                     '<priority>0.7</priority></url>' % (BASE, path, TODAY.strftime("%Y-%m-%d")))
            sm = sm.replace("</urlset>", entry + "</urlset>")
        print("seo_pages_en: %s" % path)

    if sm:
        with open(sitemap_path, "w", encoding="utf-8") as fh:
            fh.write(sm)
    print("seo_pages_en: %d page(s)" % len(made))


if __name__ == "__main__":
    main()
