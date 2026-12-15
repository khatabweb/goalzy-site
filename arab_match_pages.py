#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Match pages for the Iraqi and Bahraini leagues, from our own feed.

The generator only builds match pages for the leagues it knows through ESPN and
OpenFoot. Iraq and Bahrain come from the 365scores feed, so their matches had a
table and a results list but no page of their own. This step writes one page per
match (Arabic and English), a live page for the ones coming up in the next few
days, links from the country page, and sitemap entries.

Usage (from work/):  python3 ../arab_match_pages.py site arab-leagues.json
"""
import html
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"
BASE = "https://goalzy.kw4s.com"
MARK = "gz-arab-matches"
EN_LEAGUE = {"iraq-stars-league": "Iraq Stars League",
             "bahrain-premier-league": "Bahraini Premier League"}

TARGETS = [
    {"slug": "iraq-stars-league", "country": "iraq", "live_days": 12},
    {"slug": "bahrain-premier-league", "country": "bahrain", "live_days": 12},
]

MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def read(path):
    try:
        with io.open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def write(path, text):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def clock(dt):
    return "%d:%02d %s" % (dt.hour % 12 or 12, dt.minute, "ص" if dt.hour < 12 else "م")


def kickoff_dt(iso):
    try:
        dt = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo("Africa/Cairo")) if ZoneInfo else dt
    return dt


def zones(dt, lang):
    """Cairo, Riyadh, Baghdad, Manama for the same instant."""
    if dt is None or ZoneInfo is None:
        return []
    out = []
    for tz, ar, en in (("Africa/Cairo", "القاهرة", "Cairo"),
                       ("Asia/Riyadh", "الرياض", "Riyadh"),
                       ("Asia/Baghdad", "بغداد", "Baghdad"),
                       ("Asia/Bahrain", "المنامة", "Manama")):
        local = dt.astimezone(ZoneInfo(tz))
        out.append((clock(local), ar, en))
    return out


def long_date(dt, lang):
    if dt is None:
        return ""
    d = dt.astimezone(ZoneInfo("Africa/Cairo")) if ZoneInfo else dt
    if lang == "en":
        return "%s %d %s %d" % (DAYS_EN[d.weekday()], d.day, MONTHS_EN[d.month - 1], d.year)
    return "%s %d %s %d" % (DAYS_AR[d.weekday()], d.day, MONTHS_AR[d.month - 1], d.year)


def num(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value if value not in (None, "") else 0
    return int(value) if value == int(value) else value


def esc(text):
    return html.escape(str(text or ""), quote=True)


def chrome(lang):
    """Head and footer of an existing page, so the new pages carry the site look."""
    page = os.path.join(SITE, "countries", "iraq", "index.html")
    if lang == "en":
        page = os.path.join(SITE, "en", "countries", "iraq", "index.html")
    src = read(page)
    if not src or "<main>" not in src or "</main>" not in src:
        return None, None
    head = src[:src.index("<main>")]
    tail = src[src.index("</main>") + len("</main>"):]
    return head, tail


def head_for(head, lang, title, desc, url, alt_url):
    out = head
    out = re.sub(r"(?is)<title>.*?</title>", "<title>%s</title>" % esc(title), out, count=1)
    out = re.sub(r'(?is)<meta name="description" content=".*?">',
                 '<meta name="description" content="%s">' % esc(desc), out, count=1)
    out = re.sub(r'(?is)<link rel="canonical" href=".*?">',
                 '<link rel="canonical" href="%s">' % url, out, count=1)
    out = re.sub(r'(?is)<meta property="og:title" content=".*?">',
                 '<meta property="og:title" content="%s">' % esc(title), out, count=1)
    out = re.sub(r'(?is)<meta property="og:description" content=".*?">',
                 '<meta property="og:description" content="%s">' % esc(desc), out, count=1)
    out = re.sub(r'(?is)<meta property="og:url" content=".*?">',
                 '<meta property="og:url" content="%s">' % url, out, count=1)
    for code in ("ar", "x-default"):
        out = re.sub(r'(?is)<link rel="alternate" hreflang="%s" href=".*?">' % code,
                     '<link rel="alternate" hreflang="%s" href="%s">' % (code, url), out, count=1)
    out = re.sub(r'(?is)<link rel="alternate" hreflang="en" href=".*?">',
                 '<link rel="alternate" hreflang="en" href="%s">' % alt_url, out, count=1)
    return out


def jsonld(name, start_iso, url, league, home, away):
    data = {
        "@context": "https://schema.org",
        "@type": "SportsEvent",
        "name": name,
        "startDate": start_iso,
        "eventStatus": "https://schema.org/EventScheduled",
        "url": url,
        "sport": "Association football",
        "superEvent": {"@type": "SportsOrganization", "name": league},
        "competitor": [
            {"@type": "SportsTeam", "name": home},
            {"@type": "SportsTeam", "name": away},
        ],
    }
    return ('<script type="application/ld+json">%s</script>'
            % json.dumps(data, ensure_ascii=False))


def team_link(name):
    return esc(name)


def standings_rows(entry, team_ids, lang):
    table = entry.get("table") or []
    rows = []
    for row in table:
        if row.get("team_id") not in team_ids:
            continue
        rows.append(
            "<tr><td>%s</td><td style='text-align:right'>%s</td><td>%s</td><td>%s</td>"
            "<td>%s</td><td>%s</td><td><b>%s</b></td></tr>"
            % (num(row.get("rank") or row.get("position") or ""), esc(row.get("team")),
               num(row.get("played")), num(row.get("won")), num(row.get("drawn")),
               num(row.get("lost")), num(row.get("points"))))
    return "".join(rows)


def last_results(entry, team_id, lang, limit=3):
    out = []
    for m in entry.get("matches") or []:
        if m.get("status") != "finished":
            continue
        if team_id not in (m["home"].get("id"), m["away"].get("id")):
            continue
        hs, as_ = m["home"].get("score"), m["away"].get("score")
        if hs is None or as_ is None:
            continue
        slug = "%s-%s" % (entry["slug"], m["id"])
        line = "%s %s - %s %s" % (esc(m["home"]["name"]), hs, as_, esc(m["away"]["name"]))
        out.append('<li><a href="/matches/%s/">%s</a> <span class="meta">%s</span></li>'
                   % (slug, line, long_date(kickoff_dt(m.get("kickoff")), lang)))
        if len(out) >= limit:
            break
    return "".join(out)


def form_line(entry, team_id, lang, limit=3):
    """'فوز، تعادل، خسارة' from the team's last results, most recent first."""
    seq = []
    for m in entry.get("matches") or []:
        if m.get("status") != "finished":
            continue
        hs, as_ = m["home"].get("score"), m["away"].get("score")
        if hs is None or as_ is None:
            continue
        if team_id == m["home"].get("id"):
            mine, theirs = hs, as_
        elif team_id == m["away"].get("id"):
            mine, theirs = as_, hs
        else:
            continue
        seq.append("W" if mine > theirs else ("D" if mine == theirs else "L"))
        if len(seq) >= limit:
            break
    if not seq:
        return ""
    if lang == "en":
        names = {"W": "win", "D": "draw", "L": "loss"}
        return ", ".join(names[x] for x in seq)
    names = {"W": "فوز", "D": "تعادل", "L": "خسارة"}
    return "، ".join(names[x] for x in seq)


def table_row(entry, team_id):
    for row in entry.get("table") or []:
        if row.get("team_id") == team_id:
            return row
    return None


def summary_text(entry, m, lang, home, away, league, score, finished):
    """Two honest sentences built only from the numbers on the page."""
    rh, ra = table_row(entry, m["home"].get("id")), table_row(entry, m["away"].get("id"))
    fh, fa = form_line(entry, m["home"].get("id"), lang), form_line(entry, m["away"].get("id"), lang)
    if lang == "en":
        parts = []
        if finished and score and score != "—":
            a, b = score.split(" - ")
            if a == b:
                parts.append("%s and %s drew %s in %s." % (home, away, score, league))
            else:
                winner, loser = (home, away) if int(a) > int(b) else (away, home)
                parts.append("%s beat %s %s in %s." % (winner, loser, score, league))
        else:
            parts.append("%s meet %s in %s." % (home, away, league))
        pos = []
        for team, row in ((home, rh), (away, ra)):
            if row:
                pos.append("%s are %s with %s points from %s games" % (
                    team, row.get("rank"), num(row.get("points")), num(row.get("played"))))
        if pos:
            parts.append("In the table, " + " and ".join(pos) + ".")
        if fh:
            parts.append("%s's last results: %s." % (home, fh))
        if fa:
            parts.append("%s's last results: %s." % (away, fa))
        return " ".join(parts[:4])
    parts = []
    if finished and score and score != "—":
        a, b = score.split(" - ")
        if a == b:
            parts.append("تعادل %s و%s %s في %s." % (home, away, score, league))
        else:
            winner, loser = (home, away) if int(a) > int(b) else (away, home)
            parts.append("فاز %s على %s %s في %s." % (winner, loser, score, league))
    else:
        parts.append("يلتقي %s و%s في %s." % (home, away, league))
    pos = []
    for team, row in ((home, rh), (away, ra)):
        if row:
            played = num(row.get("played"))
            pts = num(row.get("points"))
            unit = "مباريات" if isinstance(played, int) and played <= 10 else "مباراة"
            punit = "نقاط" if isinstance(pts, int) and pts <= 10 else "نقطة"
            pos.append("%s في المركز %s برصيد %s %s من %s %s" % (
                team, num(row.get("rank")), pts, punit, played, unit))
    if pos:
        parts.append("وفي الجدول " + " و".join(pos) + ".")
    if fh:
        parts.append("آخر نتائج %s: %s." % (home, fh))
    if fa:
        parts.append("آخر نتائج %s: %s." % (away, fa))
    return " ".join(parts[:4])


def build_page(entry, m, lang, en_names, head, tail, target_country="iraq", indexable=True):
    slug = "%s-%s" % (entry["slug"], m["id"])
    path = "/en/matches/%s/" if lang == "en" else "/matches/%s/"
    url = BASE + path % slug
    alt_url = BASE + (("/matches/%s/" if lang == "en" else "/en/matches/%s/") % slug)
    home = (en_names.get(m["id"], {}).get("home") if lang == "en" else None) or m["home"]["name"]
    away = (en_names.get(m["id"], {}).get("away") if lang == "en" else None) or m["away"]["name"]
    league = entry.get("name") or entry["slug"]
    if lang == "en":
        league = EN_LEAGUE.get(entry["slug"], league)
    dt = kickoff_dt(m.get("kickoff"))
    finished = m.get("status") == "finished"
    hs, as_ = m["home"].get("score"), m["away"].get("score")
    score = "%s - %s" % (int(hs), int(as_)) if (finished and hs is not None and as_ is not None) else "—"
    zl = zones(dt, lang)
    when = long_date(dt, lang)
    zone_line = " · ".join(["%s %s" % (t, (en if lang == "en" else ar)) for t, ar, en in zl])
    if lang == "en":
        zone_line = " · ".join(["%s %s time" % (t, en) for t, ar, en in zl])
    else:
        zone_line = " · ".join(["%s بتوقيت %s" % (t, ar) for t, ar, en in zl])

    if lang == "en":
        title = ("%s vs %s result — %s | Goalzy" % (home, away, league)) if finished else \
                ("%s vs %s kick-off time — %s | Goalzy" % (home, away, league))
        h1 = ("%s vs %s — %s" % (home, away, league))
        desc = ("%s against %s in %s: %s, kick-off %s, and both teams' table position and last results."
                % (home, away, league, ("final score " + score) if finished else "kick-off time",
                   zone_line))
    else:
        title = ("نتيجة مباراة %s و%s — %s | Goalzy" % (home, away, league)) if finished else \
                ("موعد مباراة %s و%s — %s | Goalzy" % (home, away, league))
        h1 = ("%s ضد %s — %s" % (home, away, league))
        desc = ("%s مع %s في %s: %s، والتوقيت %s، مع ترتيب الفريقين في الجدول وآخر نتائجهما."
                % (home, away, league, ("النتيجة النهائية " + score) if finished else "موعد المباراة",
                   zone_line))

    state = "انتهت" if finished else ("جارية" if m.get("status") == "live" else "لم تبدأ")
    if lang == "en":
        state = "Full time" if finished else ("In play" if m.get("status") == "live" else "Not started")
    venue = m.get("venue") or ("غير معلن" if lang != "en" else "Not announced")
    rnd = m.get("round") or "—"

    L = {
        "data": "Match details" if lang == "en" else "بيانات المباراة",
        "table": "Both teams in the table" if lang == "en" else "ترتيب الفريقين في الدوري",
        "last": "Last results" if lang == "en" else "آخر نتائج الفريقين",
        "comp": "Competition" if lang == "en" else "المسابقة",
        "round": "Round" if lang == "en" else "الجولة",
        "venue": "Venue" if lang == "en" else "الملعب",
        "state": "Status" if lang == "en" else "الحالة",
        "time": "Kick-off" if lang == "en" else "التوقيت",
        "team": "Team" if lang == "en" else "الفريق",
        "played": "P" if lang == "en" else "لعب",
        "won": "W" if lang == "en" else "فاز",
        "drawn": "D" if lang == "en" else "تعادل",
        "lost": "L" if lang == "en" else "خسر",
        "pts": "Pts" if lang == "en" else "نقاط",
        "back": "All matches" if lang == "en" else "كل المباريات",
        "country": "All %s matches" % league if lang == "en" else "كل مباريات %s" % league,
    }

    lede = summary_text(entry, m, lang, home, away, league, score, finished)
    rows = standings_rows(entry, {m["home"].get("id"), m["away"].get("id")}, lang)
    table_block = ""
    if rows:
        table_block = (
            '<div class="panel" style="margin-bottom:16px"><h2 style="font-size:18px">%s</h2>'
            '<div class="table-wrap"><table class="standings"><thead><tr><th>#</th>'
            '<th style="text-align:right">%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
            '<th>%s</th></tr></thead><tbody>%s</tbody></table></div></div>'
            % (L["table"], L["team"], L["played"], L["won"], L["drawn"], L["lost"], L["pts"], rows))

    home_last = last_results(entry, m["home"].get("id"), lang)
    away_last = last_results(entry, m["away"].get("id"), lang)
    last_block = ""
    if home_last or away_last:
        last_block = (
            '<div class="panel" style="margin-bottom:16px"><h2 style="font-size:18px">%s</h2>'
            '<h3 style="font-size:15px">%s</h3><ul>%s</ul>'
            '<h3 style="font-size:15px">%s</h3><ul>%s</ul></div>'
            % (L["last"], esc(home), home_last or "<li>—</li>", esc(away), away_last or "<li>—</li>"))

    country_href = ("/en/countries/%s/" if lang == "en" else "/countries/%s/") % target_country
    main = (
        '<div class="wrap"><div class="crumbs"><a href="/">%s</a> / '
        '<a href="/matches/">%s</a> / <a href="%s">%s</a></div>'
        '<h1 style="font-size:22px;margin:0 0 12px;line-height:1.5">%s</h1>'
        '<p class="lede" style="margin:0 0 14px;line-height:1.9">%s</p>'
        '<div class="panel" style="margin-bottom:16px">'
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">'
        '<span class="tag">%s</span><span class="meta">%s</span></div>'
        '<div style="display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:14px">'
        '<div style="text-align:center"><div style="font-weight:700">%s</div></div>'
        '<div style="text-align:center"><div style="font-size:34px;font-weight:800;letter-spacing:2px">%s</div>'
        '<div class="score"><span class="st">%s</span></div></div>'
        '<div style="text-align:center"><div style="font-weight:700">%s</div></div>'
        "</div></div>"
        '<div class="panel" style="margin-bottom:16px"><h2 style="font-size:18px">%s</h2>'
        '<p style="font-size:18px;margin:0 0 8px">%s</p>'
        '<div class="table-wrap"><table class="standings"><tbody>'
        "<tr><td>%s</td><td>%s</td></tr><tr><td>%s</td><td>%s</td></tr>"
        "<tr><td>%s</td><td>%s</td></tr><tr><td>%s</td><td>%s</td></tr>"
        "<tr><td>%s</td><td>%s</td></tr></tbody></table></div>"
        '<p class="meta"><a href="%s">%s</a> · <a href="/matches/">%s</a></p></div>'
        "%s%s</div>"
        % ("الرئيسية" if lang != "en" else "Home", "المباريات" if lang != "en" else "Matches",
           country_href, esc(league), h1, esc(lede), esc(league), esc(when),
           esc(home), score, state, esc(away),
           L["data"], zone_line,
           L["comp"], esc(league), L["round"], esc(rnd), L["venue"], esc(venue),
           L["state"], state, L["time"], zone_line,
           country_href, L["country"], L["back"],
           table_block, last_block)
    )
    alt_head = head_for(head, lang, title, desc, url, alt_url)
    if not indexable:
        alt_head = alt_head.replace("</head>", '<meta name="robots" content="noindex,follow">\n</head>', 1)
    alt_head = re.sub(r'(?is)<script type="application/ld\+json">.*?</script>',
                      jsonld(h1, m.get("kickoff") or "", url, league, home, away),
                      alt_head, count=1)
    page = alt_head + "<main>" + main + "</main>" + tail
    write(os.path.join(SITE, "en" if lang == "en" else "", "matches", slug, "index.html"), page)
    return slug, dt, finished


LIVE_BTN = ('<a id="gz-live-link" style="display:inline-block;margin:0 0 12px;padding:8px 14px;'
            'border-radius:8px;background:#0b6b3a;color:#fff;font-weight:700;text-decoration:none" '
            'href="/live/%s/">موعد المباراة وبياناتها</a>')


def add_live_button(slug):
    page = os.path.join(SITE, "matches", slug, "index.html")
    src = read(page)
    if not src or "gz-live-link" in src or "</h1>" not in src:
        return 0
    i = src.index("</h1>") + len("</h1>")
    write(page, src[:i] + LIVE_BTN % slug + src[i:])
    return 1


def build_live(entry, m, lang, en_names, head, tail, slug):
    """A live page for an upcoming match, mirroring the site's live pages."""
    if lang == "en":
        return 0
    path = os.path.join(SITE, "live", slug, "index.html")
    if os.path.isfile(path):
        return 0
    src = read(os.path.join(SITE, "matches", slug, "index.html"))
    if not src:
        return 0
    home = m["home"]["name"]
    away = m["away"]["name"]
    league = entry.get("name") or entry["slug"]
    dt = kickoff_dt(m.get("kickoff"))
    title = "موعد مباراة %s و%s — %s | Goalzy" % (home, away, league)
    src = re.sub(r"(?is)<title>.*?</title>", "<title>%s</title>" % esc(title), src, count=1)
    src = src.replace('href="/matches/%s/"' % slug, 'href="/live/%s/"' % slug)
    write(path, src)
    return 1


def country_block(entry, matches, lang):
    """Links block added to the country page, one row per match page."""
    slug = entry["slug"]
    rows = []
    for m in matches:
        ms = "%s-%s" % (slug, m["id"])
        home = m["home"]["name"]
        away = m["away"]["name"]
        hs, as_ = m["home"].get("score"), m["away"].get("score")
        score = ("%s - %s" % (int(hs), int(as_))) if (m.get("status") == "finished" and hs is not None and as_ is not None) else ""
        dt = kickoff_dt(m.get("kickoff"))
        when = long_date(dt, lang)
        zl = zones(dt, lang)
        tip = zl[0][0] if zl else ""
        label = "%s × %s" % (home, away) if lang != "en" else "%s v %s" % (home, away)
        meta = " · ".join([x for x in (when, score or tip) if x])
        href = ("/en/matches/%s/" if lang == "en" else "/matches/%s/") % ms
        rows.append('<li><a href="%s">%s</a> <span class="meta">%s</span></li>' % (href, esc(label), esc(meta)))
    if not rows:
        return ""
    head = "مباريات %s — صفحة لكل مباراة" % (entry.get("name") or slug) if lang != "en" \
        else "Every %s match has its own page" % (entry.get("name") or slug)
    return ('<div class="panel" id="%s" style="margin-bottom:16px"><h2 style="font-size:18px">%s</h2>'
            "<ul>%s</ul></div>" % (MARK, esc(head), "".join(rows)))


def add_country_links(entry, matches, lang, country_slug):
    page = os.path.join(SITE, "en" if lang == "en" else "", "countries", country_slug, "index.html")
    src = read(page)
    if not src:
        return 0
    block = country_block(entry, matches, lang)
    if not block:
        return 0
    if 'id="%s"' % MARK in src:
        start = src.index('id="%s"' % MARK)
        start = src.rfind("<div", 0, start)
        end = src.index("</div>", src.index("</ul>", start)) + len("</div>")
        src = src[:start] + block + src[end:]
    elif "</main>" in src:
        i = src.index("</main>")
        src = src[:i] + block + src[i:]
    else:
        return 0
    write(page, src)
    return 1


def sitemap_add(urls):
    path = os.path.join(SITE, "sitemap.xml")
    src = read(path)
    if not src or "</urlset>" not in src:
        return 0
    added = 0
    for url in urls:
        if url in src:
            continue
        src = src.replace("</urlset>", "<url><loc>%s</loc></url>\n</urlset>" % url, 1)
        added += 1
    if added:
        write(path, src)
    return added


def main(site=None, data=None):
    global SITE, DATA
    if site:
        SITE = site
    if data:
        DATA = data
    doc = {}
    try:
        with io.open(DATA, encoding="utf-8") as fh:
            doc = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print("arab match pages: cannot read %s (%s)" % (DATA, exc))
        return
    comps = {c.get("slug"): c for c in doc.get("competitions") or []}
    now = datetime.now(timezone.utc)
    total_pages = total_live = 0
    urls = []
    for target in TARGETS:
        entry = comps.get(target["slug"])
        if not entry or not entry.get("matches"):
            print("arab match pages: no matches for %s, skipped" % target["slug"])
            continue
        head_ar, tail_ar = chrome("ar")
        head_en, tail_en = chrome("en")
        en_names = {}
        if entry.get("en"):
            for em in entry["en"].get("matches") or []:
                en_names[str(em.get("id"))] = {
                    "home": (em.get("home") or {}).get("name"),
                    "away": (em.get("away") or {}).get("name")}
        made = 0
        cut = now - timedelta(days=7)
        horizon = now + timedelta(days=target["live_days"])
        for m in entry["matches"]:
            if not m.get("id"):
                continue
            for lang, head, tail in (("ar", head_ar, tail_ar), ("en", head_en, tail_en)):
                if not head:
                    continue
                dt = kickoff_dt(m.get("kickoff"))
                finished = m.get("status") == "finished"
                indexable = True
                if dt is not None and ZoneInfo is not None:
                    indexable = bool(
                        (finished and dt >= cut)
                        or (not finished and dt <= horizon)
                        or dt.astimezone(ZoneInfo("Africa/Cairo")).date() == now.date()
                    )
                slug, dt, finished = build_page(entry, m, lang, en_names, head, tail,
                                                target["country"], indexable)
                made += 1
                if lang == "ar":
                    if indexable:
                        urls.append(BASE + "/matches/%s/" % slug)
                    if (not finished and dt is not None
                            and now <= dt <= now + timedelta(days=target["live_days"])):
                        total_live += build_live(entry, m, lang, en_names, head, tail, slug)
                        if total_live:
                            add_live_button(slug)
                        urls.append(BASE + "/live/%s/" % slug)
                elif indexable:
                    urls.append(BASE + "/en/matches/%s/" % slug)
        total_pages += made
        for lang in ("ar", "en"):
            add_country_links(entry, entry["matches"], lang, target["country"])
        print("arab match pages: %s %d pages" % (target["slug"], made))
    added = sitemap_add(urls)
    print("arab match pages: %d page(s), %d live page(s), %d sitemap url(s)"
          % (total_pages, total_live, added))


if __name__ == "__main__":
    main()
