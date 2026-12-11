# -*- coding: utf-8 -*-
"""Daily freshness pass for goalzy.kw4s.com.

Runs after goalzy.py and arab.py. Two jobs, both from real data only:

1. A «مباريات اليوم» strip at the top of the homepage (Arabic and English),
   built from ESPN's public scoreboard for every competition ESPN exposes.
   Live matches show the minute; finished matches show the score; the rest
   show kick-off time in Cairo. If ESPN has nothing for a competition, that
   competition is simply absent - no filler rows.
2. A visible «آخر تحديث» stamp on every built page, so the site's freshness
   is obvious on any page a reader lands on.

Writes site/assets/daily.json so each build can be inspected.
"""
import io
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://goalzy.kw4s.com"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
      "Accept": "application/json", "Accept-Language": "ar,en"}

# Competition list: ESPN slugs, Arabic label, English label, order weight.
LEAGUES = [
    ("ksa.1", u"دوري روشن السعودي", "Saudi Pro League", 1),
    ("eng.1", u"الدوري الإنجليزي", "Premier League", 2),
    ("esp.1", u"الدوري الإسباني", "LaLiga", 3),
    ("ita.1", u"الدوري الإيطالي", "Serie A", 4),
    ("ger.1", u"الدوري الألماني", "Bundesliga", 5),
    ("fra.1", u"الدوري الفرنسي", "Ligue 1", 6),
    ("uefa.champions", u"دوري أبطال أوروبا", "Champions League", 7),
    ("uefa.europa", u"الدوري الأوروبي", "Europa League", 8),
    ("ned.1", u"الدوري الهولندي", "Eredivisie", 9),
    ("por.1", u"الدوري البرتغالي", "Primeira Liga", 10),
    ("tur.1", u"الدوري التركي", "Süper Lig", 11),
    ("mex.1", u"الدوري المكسيكي", "Liga MX", 12),
    ("usa.1", u"الدوري الأمريكي", "MLS", 13),
    ("arg.1", u"الدوري الأرجنتيني", "Liga Profesional", 14),
    ("bra.1", u"الدوري البرازيلي", "Brasileirão", 15),
]

MAX_MATCHES = 40


def fetch(url, timeout=12):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def cairo_time(iso, fmt="%H:%M"):
    """ESPN dates are UTC ISO strings; readers are in Cairo."""
    try:
        import datetime
        d = iso.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(d)
        try:
            from zoneinfo import ZoneInfo
            dt = dt.astimezone(ZoneInfo("Africa/Cairo"))
        except Exception:
            dt = dt.astimezone(datetime.timezone(datetime.timedelta(hours=2)))
        return dt.strftime(fmt)
    except Exception:
        return ""


def ar_names():
    """Reuse the club-name map already maintained in arab.py, without running it."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arab.py")
    try:
        src = io.open(path, encoding="utf-8").read()
        m = re.search(r"TEAM_AR = \{.*?\n\}", src, re.S)
        if not m:
            return {}
        ns = {}
        exec(m.group(0), ns)
        return ns.get("TEAM_AR", {}) or {}
    except Exception:
        return {}


TEAM_AR = ar_names()


def extra_names():
    """Arabic club names for every competition we build (team_names.json next to this file)."""
    try:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "team_names.json")
        return json.loads(io.open(p, encoding="utf-8").read())
    except Exception:
        return {}


TEAM_AR.update(extra_names())


def team(name, arabic=True):
    name = (name or "").strip()
    if arabic and name in TEAM_AR:
        return TEAM_AR[name]
    return name


def day_slug(offset=0):
    import datetime
    d = datetime.datetime.utcnow() + datetime.timedelta(days=offset)
    return d.strftime("%Y%m%d")


def one_league(args):
    slug, ar, en, order = args
    out = []
    for date in (day_slug(-1), day_slug(0), day_slug(1)):
        data = fetch(ESPN % (slug, date))
        if not data:
            continue
        for ev in data.get("events", []) or []:
            try:
                comp = ev["competitions"][0]
                st = comp["status"]["type"]
                state = st.get("state")  # pre | in | post
                if state == "pre" and date != day_slug(0):
                    continue
                comps = comp.get("competitors", [])
                home = next(c for c in comps if c.get("homeAway") == "home")
                away = next(c for c in comps if c.get("homeAway") == "away")
                goals = []
                for det in comp.get("details", []) or []:
                    if det.get("scoringPlay"):
                        who = ""
                        try:
                            who = det["athletesInvolved"][0]["displayName"]
                        except Exception:
                            who = ""
                        goals.append({"team": (det.get("team") or {}).get("displayName", ""),
                                      "player": who,
                                      "clock": (det.get("clock") or {}).get("displayValue", "")})
                out.append({
                    "league": slug, "league_ar": ar, "league_en": en, "order": order,
                    "id": ev.get("id"),
                    "date": comp.get("date") or ev.get("date"),
                    "state": state,
                    "detail": st.get("shortDetail") or st.get("detail") or "",
                    "clock": (comp.get("status") or {}).get("displayClock", ""),
                    "home": team(home["team"].get("displayName")),
                    "away": team(away["team"].get("displayName")),
                    "home_en": home["team"].get("displayName"),
                    "away_en": away["team"].get("displayName"),
                    "home_logo": home["team"].get("logo") or "", "away_logo": away["team"].get("logo") or "",
                    "home_id": home["team"].get("id"), "away_id": away["team"].get("id"),
                    "home_score": home.get("score"),
                    "away_score": away.get("score"),
                    "goals": goals[:12],
                })
            except Exception:
                continue
    return out


def collect():
    matches = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(one_league, LEAGUES):
            matches.extend(res)
    def rank(m):
        state_rank = {"in": 0, "post": 1, "pre": 2}.get(m["state"], 3)
        return (state_rank, m["order"], m.get("date") or "")
    matches.sort(key=rank)
    return matches[:MAX_MATCHES]


def crest_uri(url, tid, site):
    """Self-host the crest under /assets/crests and return it as a data URI for the card."""
    import base64
    if not url or not tid:
        return ""
    fp = os.path.join(site, "assets", "crests", "%s.png" % tid)
    try:
        if not os.path.isfile(fp):
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=12) as r:
                data = r.read()
            if len(data) < 200 or len(data) > 400000:
                return ""
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(data)).convert("RGBA")
                im.thumbnail((160, 160))
                buf = io.BytesIO()
                im.save(buf, "PNG", optimize=True)
                data = buf.getvalue()
            except Exception:
                pass
            if len(data) > 60000:
                return ""
            io.open(fp, "wb").write(data)
        return "data:image/png;base64," + base64.b64encode(io.open(fp, "rb").read()).decode()
    except Exception:
        return ""


def _crest_node(uri, name, x):
    if uri:
        return '<image href="%s" x="%d" y="110" width="140" height="140" preserveAspectRatio="xMidYMid meet"/>' % (uri, x)
    ch = (name or "?").strip()[:1]
    return ('<circle cx="%d" cy="180" r="62" fill="#ffffff" fill-opacity="0.15" stroke="#fff" stroke-opacity="0.5" stroke-width="3"/>'
            '<text x="%d" y="200" text-anchor="middle" font-size="60" font-weight="700" fill="#fff" '
            'font-family="Noto Naskh Arabic, Tahoma, Arial, sans-serif">%s</text>' % (x + 70, x + 70, esc_xml(ch)))


def make_card(site, m):
    """Our own 800x450 match image: both crests, score, competition, stadium-style background."""
    m["card_en"] = ""
    if m.get("home_en"):
        try:
            m["card_en"] = render_card(site, m, True)
        except Exception as exc:
            print("daily: english card failed (%s)" % exc)
    try:
        return render_card(site, m)
    except Exception as exc:
        print("daily: png card failed (%s)" % exc)
    slug = "%s-%s" % (m["league"], m["id"])
    rel = "/assets/cards/%s.svg" % slug
    if m["state"] == "pre":
        mid = cairo_time(m.get("date") or "")
    else:
        mid = "%s - %s" % (m.get("home_score"), m.get("away_score"))
    sub = ""
    if m["state"] == "in":
        sub = m.get("clock") or m.get("detail") or ""
    hu = crest_uri(m.get("home_logo"), m.get("home_id"), site)
    au = crest_uri(m.get("away_logo"), m.get("away_id"), site)
    fa = 'font-family="Noto Naskh Arabic, Tahoma, Arial, sans-serif"'
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450" viewBox="0 0 800 450">'
           '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0a2418"/>'
           '<stop offset="1" stop-color="#14502f"/></linearGradient></defs>'
           '<rect width="800" height="450" fill="url(#g)"/>'
           '<g fill="none" stroke="#fff" stroke-opacity="0.18" stroke-width="3">'
           '<ellipse cx="400" cy="225" rx="300" ry="145"/><line x1="400" y1="60" x2="400" y2="390"/>'
           '<rect x="20" y="20" width="760" height="410"/></g>'
           '<rect x="0" y="0" width="800" height="62" fill="#000" fill-opacity="0.35"/>'
           '<text x="400" y="42" text-anchor="middle" font-size="26" font-weight="700" fill="#fff" %s>%s</text>'
           '%s%s'
           '<text x="400" y="248" text-anchor="middle" font-size="68" font-weight="700" fill="#fff" '
           'font-family="Arial, sans-serif" direction="ltr">%s</text>'
           '<text x="400" y="290" text-anchor="middle" font-size="22" fill="#ffd54a" font-family="Arial, sans-serif">%s</text>'
           '<text x="155" y="318" text-anchor="middle" font-size="26" font-weight="700" fill="#fff" %s>%s</text>'
           '<text x="645" y="318" text-anchor="middle" font-size="26" font-weight="700" fill="#fff" %s>%s</text>'
           '<text x="400" y="420" text-anchor="middle" font-size="18" font-weight="700" fill="#fff" fill-opacity="0.7" '
           'font-family="Arial, sans-serif">Goalzy</text></svg>'
           % (fa, esc_xml(m["league_ar"]), _crest_node(hu, m["home"], 85), _crest_node(au, m["away"], 575),
              esc_xml(mid), esc_xml(sub), fa, esc_xml(m["home"]), fa, esc_xml(m["away"])))
    fp = os.path.join(site, "assets", "cards", "%s.svg" % slug)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    io.open(fp, "w", encoding="utf-8").write(svg)
    return rel




def inject_after(path, block, marker="gz-today"):
    """Put a block right after an existing marker section (or right after <main>)."""
    try:
        s = io.open(path, encoding="utf-8").read()
    except Exception:
        return False
    if not block:
        return False
    pos = -1
    idx = s.find('id="%s"' % marker)
    if idx != -1:
        e = s.find("</section>", idx)
        if e != -1:
            pos = e + len("</section>")
    if pos == -1:
        m = re.search(r"<main[^>]*>", s)
        if not m:
            return False
        pos = m.end()
    io.open(path, "w", encoding="utf-8").write(s[:pos] + block + s[pos:])
    return True


def news_block(matches, is_en=False):
    """News cards generated from finished matches: our own match image + the auto report."""
    fins = [m for m in matches if m["state"] == "post" and m.get("home_score") is not None and m.get("card")]
    if not fins:
        return ""
    cards = []
    for m in fins[:8]:
        slug = "%s-%s" % (m["league"], m["id"])
        if is_en:
            home = m.get("home_en") or m["home"]
            away = m.get("away_en") or m["away"]
            lg = m.get("league_en") or ""
            title = "%s %s-%s %s" % (home, m.get("home_score"), m.get("away_score"), away)
            line = "Full time: %s %s-%s %s in the %s." % (
                home, m.get("home_score"), m.get("away_score"), away, lg)
            cards.append('<a class="card" href="/en/matches/">'
                         '<img src="%s" alt="%s" width="800" height="450" loading="lazy" '
                         'style="width:100%%;height:auto;display:block;border-radius:10px">'
                         '<h3>%s</h3><p class="meta">%s · FT</p><p>%s</p></a>'
                         % (m.get("card_en") or m["card"], esc(title), esc(title), esc(lg), esc(line)))
            continue
        text = report_text(m)
        title = u"%s %s-%s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])
        cards.append('<a class="card" href="/news/match-%s/">'
                     '<img src="%s" alt="%s" width="800" height="450" loading="lazy" '
                     'style="width:100%%;height:auto;display:block;border-radius:10px">'
                     '<h3>%s</h3><p class="meta">%s · %s</p><p>%s</p></a>'
                     % (slug, m["card"], esc(title), esc(title), esc(m["league_ar"]),
                        esc(m.get("detail") or ""), esc(text[:150])))
    head = u"تقارير المباريات" if not is_en else "Latest results"
    sub = (u"تقرير تلقائي لكل مباراة انتهت، بصورة من المباراة نفسها."
           if not is_en else "Every finished match, with a match image and the full-time score.")
    more = (u'<p class="meta"><a href="/reports/">كل التقارير</a> · <a href="/matches/">مباريات اليوم</a></p>'
            if not is_en else '<p class="meta"><a href="/en/matches/">All matches and results</a></p>')
    return ('<section id="gz-news" style="margin:18px 0 6px">'
            '<h2 style="font-size:18px;margin:0 0 4px">%s</h2>'
            '<p class="meta" style="margin:0 0 10px">%s</p>'
            '<div class="cards">%s</div>%s</section>'
            % (head, sub, "".join(cards), more))


# ESPN slug -> the site's own league page slug and match page slug
LEAGUE_PAGE = {"ksa.1": "saudi-league", "eng.1": "premier-league", "esp.1": "la-liga",
               "ita.1": "serie-a", "ger.1": "bundesliga", "fra.1": "ligue-1",
               "uefa.champions": "champions-league", "uefa.europa": "europa-league",
               "ned.1": "eredivisie", "por.1": "primeira-liga", "tur.1": "super-lig",
               "bra.1": "brasileirao", "arg.1": "argentine-league"}
MATCH_PAGE = dict(LEAGUE_PAGE)


def league_sections(matches, is_en=False):
    """One homepage section per competition, each match as its own match image card."""
    groups = {}
    for m in matches:
        if m.get("card"):
            groups.setdefault(m["league"], []).append(m)
    if not groups:
        return ""
    order = sorted(groups, key=lambda k: min(x["order"] for x in groups[k]))
    out = []
    for slug in order[:8]:
        ms = groups[slug][:8]
        name = ms[0]["league_en"] if is_en else ms[0]["league_ar"]
        cards = []
        for m in ms:
            home = (m.get("home_en") or m["home"]) if is_en else m["home"]
            away = (m.get("away_en") or m["away"]) if is_en else m["away"]
            if m["state"] == "post":
                label = u"%s %s-%s %s" % (home, m.get("home_score"), m.get("away_score"), away)
            elif m["state"] == "in":
                label = u"%s %s %s" % (home, m.get("clock") or m.get("detail") or "", away)
            else:
                label = (u"%s v %s · %s" if is_en else u"%s × %s · %s") % (
                    home, away, cairo_time(m.get("date") or ""))
            if is_en:
                href = "/en/matches/"
            elif m["state"] == "post":
                href = "/reports/%s-%s/" % (m["league"], m["id"])
            else:
                href = "/matches/%s-%s/" % (MATCH_PAGE.get(m["league"], m["league"]), m["id"])
            cards.append('<a class="card" href="%s">'
                         '<img src="%s" alt="%s" width="800" height="450" loading="lazy" '
                         'style="width:100%%;height:auto;display:block;border-radius:10px">'
                         '<h3 style="font-size:15px;margin:6px 0 0">%s</h3></a>'
                         % (href, m["card"], esc(label), esc(label)))
        more = (u"كل مباريات %s" % name) if not is_en else ("All %s matches" % name)
        out.append('<section class="gz-lgsec" style="margin:18px 0 6px">'
                   '<h2 style="font-size:18px;margin:0 0 8px">%s</h2>'
                   '<div class="cards">%s</div>'
                   '<p class="meta"><a href="%sleagues/%s/">%s</a></p></section>'
                   % (esc(name), "".join(cards), "/en/" if is_en else "/",
                      LEAGUE_PAGE.get(slug, ""), esc(more)))
    return "".join(out)


STAND = "https://site.api.espn.com/apis/v2/sports/soccer/%s/standings"


def standings_table():
    """League position and season numbers for every club, straight from the feed."""
    out = {}

    def one(args):
        slug, ar, en, order = args
        d = fetch(STAND % slug)
        res = {}
        if not d:
            return res
        entries = []

        def walk(n):
            if isinstance(n, list):
                for x in n:
                    walk(x)
                return
            if not isinstance(n, dict):
                return
            if isinstance(n.get("entries"), list) and n["entries"]:
                entries.extend(n["entries"])
            for k, v in n.items():
                if k != "entries":
                    walk(v)

        walk(d)
        for e in entries:
            t = (e or {}).get("team") or {}
            tid = t.get("id")
            if not tid:
                continue
            st = {x.get("name"): x.get("displayValue") for x in (e.get("stats") or [])}
            res[tid] = {"rank": st.get("rank"), "points": st.get("points"), "played": st.get("gamesPlayed"),
                        "wins": st.get("wins"), "ties": st.get("ties"), "losses": st.get("losses"),
                        "gf": st.get("pointsFor"), "ga": st.get("pointsAgainst"), "overall": st.get("overall"),
                        "league": slug, "league_ar": ar, "league_en": en}
        return res

    with ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(one, LEAGUES):
            out.update(res)
    return out


def build_teams(site, matches, table):
    """One page per club in the window: position, season numbers, fixtures and results."""
    head, tail = shell_parts(site)
    if head is None:
        return 0
    by_team, names = {}, {}
    for m in matches:
        for side in ("home", "away"):
            tid = m.get(side + "_id")
            if not tid:
                continue
            by_team.setdefault(tid, []).append(m)
            names.setdefault(tid, m[side])
    cards, made = [], 0
    for tid, ms in by_team.items():
        name = names.get(tid) or tid
        info = table.get(tid, {})
        lg = ms[0]["league_ar"]
        rows = []
        for m in ms[:12]:
            if m["state"] == "post":
                txt = u"%s %s-%s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])
                href = "/reports/%s-%s/" % (m["league"], m["id"])
                when = "FT"
            elif m["state"] == "in":
                txt = u"%s %s - %s %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"])
                href = "/matches/%s-%s/" % (MATCH_PAGE.get(m["league"], m["league"]), m["id"])
                when = m.get("clock") or ""
            else:
                txt = u"%s × %s" % (m["home"], m["away"])
                href = "/matches/%s-%s/" % (MATCH_PAGE.get(m["league"], m["league"]), m["id"])
                when = cairo_time(m.get("date") or "")
            rows.append('<li><span class="meta">%s</span> <a href="%s">%s</a></li>' % (esc(when), href, esc(txt)))
        tbl = ""
        if info:
            tbl = ('<section class="panel"><h2>الموقف في الدوري</h2><p>المركز <b>%s</b> · %s نقطة من %s مباراة '
                   '(%s فاز، %s تعادل، %s خسارة) · له %s وعليه %s</p></section>'
                   % (esc(info.get("rank") or "-"), esc(info.get("points") or "-"), esc(info.get("played") or "-"),
                      esc(info.get("wins") or "-"), esc(info.get("ties") or "-"), esc(info.get("losses") or "-"),
                      esc(info.get("gf") or "-"), esc(info.get("ga") or "-")))
        body = ('<div class="section-head"><h1 style="margin:0;font-size:22px">%s</h1></div>'
                '<p class="meta">%s</p>'
                '<img src="/assets/crests/%s.png" alt="%s" width="120" height="120" '
                'style="width:120px;height:120px;object-fit:contain;display:block;margin:8px 0 14px">'
                '%s'
                '<section class="panel"><h2>المباريات</h2><ul class="evlist">%s</ul></section>'
                '<p class="meta"><a href="/teams/">كل الفرق</a> · <a href="/reports/">تقارير المباريات</a>'
                ' · <a href="/leagues/%s/">%s</a></p>'
                % (esc(name), esc(lg), esc(tid), esc(name), tbl, "".join(rows),
                   LEAGUE_PAGE.get(ms[0]["league"], ""), esc(lg)))
        d = os.path.join(site, "teams", str(tid))
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            page_html(head, tail, u"%s — %s | Goalzy" % (name, lg),
                      '<a href="/">الرئيسية</a> / <a href="/teams/">الفرق</a> / %s' % esc(name),
                      body, url="%s/teams/%s/" % (BASE, tid)))
        cards.append('<a class="card" href="/teams/%s/"><img src="/assets/crests/%s.png" alt="%s" width="120" '
                     'height="120" loading="lazy" style="width:88px;height:88px;object-fit:contain;display:block">'
                     '<h3 style="font-size:15px;margin:6px 0 0">%s</h3><p class="meta">%s</p></a>'
                     % (tid, tid, esc(name), esc(name), esc(lg)))
        made += 1
    if not cards:
        return 0
    hub = ('<div class="section-head"><h1 style="margin:0;font-size:22px">الفرق</h1></div>'
           '<p class="meta">كل فريق يظهر في مباريات اليوم، بصفحة فيها موقفه في الدوري ومبارياته.</p>'
           '<div class="cards">%s</div>' % "".join(cards))
    d = os.path.join(site, "teams")
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
        page_html(head, tail, u"الفرق — Goalzy", '<a href="/">الرئيسية</a> / الفرق', hub, url=BASE + "/teams/"))
    return made


NEWS_OUTLETS = ("اليوم السابع", "المصري اليوم", "في الجول", "كووورة", "يالاكورة", "hihi2",
                "filgoal", "btolat", "سبورت 360", "سكاي نيوز")
# These are also ordinary Arabic words ("مباريات اليوم", "الدول العربية", "البطولة الوطنية"),
# so they are only removed where they read as a source label, never inside a normal sentence.
OUTLET_WORDS = ("اليوم", "العربية", "الوطن", "الشروق", "بطولات")
SOURCE_MARK = u"(?:المصدر\\s*:?|صحيفة|موقع|قناة|شبكة|وكالة|بحسب|حسب|نقلا?ً?\\s*عن)"
OUTLET_WORD_RE = re.compile(u"(" + SOURCE_MARK + u")\\s*(?:ال)?(?:"
                            + "|".join(OUTLET_WORDS)
                            + u")(?![\\u0621-\\u064a])\\s*")


def strip_outlet_words(html):
    """Drop an outlet name only where it is used as the source of a sentence."""
    def sub(m):
        nxt = m.string[m.end():m.end() + 1]
        if nxt and nxt not in u".،؛:!؟)]</":
            return m.group(1) + u" "
        return m.group(1)
    return OUTLET_WORD_RE.sub(sub, html)


def purge_external(site):
    """No other outlet on the site: drop republished items, source labels and outbound news links."""
    removed_pages = removed_cards = cleaned = 0
    deleted = []
    news_dir = os.path.join(site, "news")
    if os.path.isdir(news_dir):
        for name in sorted(os.listdir(news_dir)):
            d = os.path.join(news_dir, name)
            page = os.path.join(d, "index.html")
            if not os.path.isdir(d) or not os.path.isfile(page):
                continue
            try:
                src = io.open(page, encoding="utf-8").read()
            except Exception:
                continue
            if u"المصدر:" in src:
                import shutil
                shutil.rmtree(d, ignore_errors=True)
                deleted.append(name)
                removed_pages += 1

    def unlink(m):
        url, inner = m.group(1), m.group(2)
        host = re.sub(r"^https?://([^/]+).*$", r"\1", url)
        if "goalzy.kw4s.com" in host or "youtube.com" in host or "youtu.be" in host:
            return m.group(0)
        return inner

    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(root, fn)
            try:
                src = io.open(fp, encoding="utf-8").read()
            except Exception:
                continue
            out = src
            out, n1 = re.subn(r'<article class="card".*?</article>', "", out, flags=re.S)
            out, n2 = re.subn(r'<span>\s*المصدر:[^<]*</span>', "", out)
            out, n3 = re.subn(r'<span>\s*بقلم:[^<]*</span>', "", out)
            out, n4 = re.subn(r'<a [^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', unlink, out, flags=re.S)
            out = re.sub(r'<p>\s*موقع رياضي عربي[^<]*</p>',
                         '<p>موقع رياضي عربي يتابع أخبار الكرة المحلية والعالمية، ويعرض النتائج والجداول '
                         'من بيانات رسمية من مزودي البيانات.</p>', out)
            out = re.sub(r'<p[^>]*>\s*لا نعرض بثًا مباشرًا[^<]*</p>',
                         '<p style="font-size:12px;color:#7f8c86">لا نعرض بثًا مباشرًا لأي مباراة محمية بحقوق.'
                         '</p>', out)
            is_en = "/en/" in fp.replace(os.sep, "/")
            for o in ("ESPN", "FotMob", "OpenFoot"):
                out = out.replace(o, "the data provider" if is_en else "مزود البيانات")
            if is_en:
                out = out.replace("{N2}", "Egyptian Premier League")
                # the redaction above leaves broken English behind: tidy the
                # sentences it lands in, and the "Al Masry league" label
                out = out.replace("the data provider API / the data provider", "the data provider API")
                out = out.replace("from public the data provider data", "from public data")
                out = out.replace("Al Masry league", "Egyptian Premier League")
                out = out.replace("the data provider FC", "a US sports site")
            else:
                out = out.replace(u"مزود البيانات API / مزود البيانات",
                                  u"مزود البيانات API")
                out = out.replace(u"من بيانات مزود البيانات العامة",
                                  u"من بيانات مزود البيانات")
            for o in NEWS_OUTLETS:
                if o in out:
                    out = out.replace(o, "")
            out = strip_outlet_words(out)
            if out != src:
                io.open(fp, "w", encoding="utf-8").write(out)
                cleaned += 1
            removed_cards += n1
    sp = os.path.join(site, "sitemap.xml")
    if deleted and os.path.isfile(sp):
        src = io.open(sp, encoding="utf-8").read()
        for name in deleted:
            src = re.sub(r"<url>\s*<loc>[^<]*/news/" + re.escape(name) + r"/</loc>.*?</url>", "", src, flags=re.S)
        io.open(sp, "w", encoding="utf-8").write(src)
    return removed_pages, removed_cards, cleaned


def build_news(site, matches):
    """Our own news page per finished match, written from the feed facts."""
    finished = [m for m in matches if m["state"] == "post" and m.get("home_score") is not None and m.get("card")]
    head, tail = shell_parts(site)
    if head is None:
        return 0, ""
    made, first = 0, ""
    for m in finished[:24]:
        text = report_text(m)
        if not text:
            continue
        slug = "match-%s-%s" % (m["league"], m["id"])
        parts = [x.strip() for x in re.split(r"(?<=[.!\u061f])\s+", text) if x.strip()]
        lead = parts[0] if parts else text
        body = "".join('<p style="line-height:1.9">%s</p>' % esc(x) for x in parts[1:])
        title = u"%s %s-%s %s — %s" % (m["home"], m.get("home_score"), m.get("away_score"), m["away"], m["league_ar"])
        date = cairo_time(m.get("date") or "", "%Y-%m-%d %H:%M")
        goals = [g for g in m.get("goals", []) if g.get("player")]
        sc = "".join('<li><span class="meta">%s</span> %s</li>' % (esc(g.get("clock") or ""), esc(g["player"]))
                     for g in goals[:12])
        sc_block = ('<section class="panel"><h2>الهدافون</h2><ul class="evlist">%s</ul></section>' % sc) if sc else ""
        page = ('<div class="section-head"><h1 style="margin:0;font-size:26px;line-height:1.5">%s</h1></div>'
                '<p class="meta">%s · %s (القاهرة)</p>'
                '<figure class="postimg" style="margin:14px 0"><img src="%s" alt="%s" width="800" height="450" '
                'style="width:100%%;height:auto;display:block;border-radius:10px"></figure>'
                '<p style="font-size:18px;line-height:1.9;font-weight:600">%s</p>'
                '%s%s'
                '<p class="meta" style="margin-top:18px">'
                '<a href="/reports/%s-%s/">تقرير المباراة الكامل</a> · '
                '<a href="/leagues/%s/">%s</a> · <a href="/news/">كل الأخبار</a></p>'
                % (esc(title), esc(m["league_ar"]), esc(date), m["card"], esc(title), esc(lead), body, sc_block,
                   m["league"], m["id"], LEAGUE_PAGE.get(m["league"], ""), esc(m["league_ar"])))
        d = os.path.join(site, "news", slug)
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            page_html(head, tail, u"%s | Goalzy" % title,
                      '<a href="/">الرئيسية</a> / <a href="/news/">أخبار</a> / %s' % esc(title),
                      page, url="%s/news/%s/" % (BASE, slug), desc=lead[:160]))
        made += 1
        if not first:
            first = "%s/news/%s/" % (BASE, slug)
    return made, first


CARD_W, CARD_H = 800, 450
AR_FONT = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
LAT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _font(path, size):
    from PIL import ImageFont
    for p in (path, AR_FONT, LAT_FONT):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _fit(draw, text, font_path, max_w, max_lines, start=40, low=16):
    """Largest font size at which the text fits max_w in at most max_lines lines."""
    size = start
    while size > low:
        f = _font(font_path, size)
        words, lines, cur = (text or "").split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if draw.textlength(t, font=f) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
        size -= 2
    return _font(font_path, low), [text]


def render_card(site, m, is_en=False):
    """Our own match image as a PNG, drawn with explicit geometry so nothing can clip.

    is_en draws the English edition of the same card (English competition and
    team names, FT / kick-off in English) next to the Arabic one.
    """
    from PIL import Image, ImageDraw
    W, H = CARD_W, CARD_H
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    # background: deep green gradient with a soft light spot
    for y in range(H):
        t = y / float(H)
        d.line([(0, y), (W, y)], fill=(int(8 + 6 * t), int(34 + 16 * t), int(24 + 12 * t)))
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.18, -H * 0.35, W * 0.82, H * 0.95], fill=70)
    img = Image.composite(Image.new("RGB", (W, H), (46, 120, 84)), img, glow.point(lambda v: int(v * 0.55)))
    d = ImageDraw.Draw(img)
    # pitch markings, faint, well inside the frame
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([150, 110, W - 150, H - 90], outline=(255, 255, 255, 26), width=2)
    od.line([(W // 2, 110), (W // 2, H - 90)], fill=(255, 255, 255, 26), width=2)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)

    pad = 40
    # competition chip, top right (RTL page) with fixed padding
    chip_txt = (m.get("league_en") or m["league_ar"]) if is_en else m["league_ar"]
    cf = _font(LAT_FONT if is_en else AR_FONT, 18)
    cw = d.textlength(chip_txt, font=cf) + 28
    d.rounded_rectangle([W - pad - cw, pad - 8, W - pad, pad + 26], radius=17, fill=(0, 0, 0))
    d.text((W - pad - cw / 2, pad + 9), chip_txt, font=cf, fill=(235, 235, 235), anchor="mm")

    # crests: 190px boxes, centred vertically, equal margins
    box = 150
    cy = 200
    for side, cx in (("home", 180), ("away", W - 180)):
        d.rounded_rectangle([cx - 82, cy - 82, cx + 82, cy + 82], radius=22, fill=(255, 255, 255))
        uri = crest_uri(m.get(side + "_logo"), m.get(side + "_id"), site)
        placed = False
        if uri:
            try:
                import base64
                raw = base64.b64decode(uri.split(",", 1)[1])
                cim = Image.open(io.BytesIO(raw)).convert("RGBA")
                cim.thumbnail((box - 24, box - 24), Image.LANCZOS)
                img.paste(cim, (int(cx - cim.width / 2), int(cy - cim.height / 2)), cim)
                placed = True
            except Exception:
                placed = False
        if not placed:
            d.ellipse([cx - box / 2, cy - box / 2, cx + box / 2, cy + box / 2],
                      fill=(255, 255, 255, 30), outline=(255, 255, 255), width=3)

    # score, the largest element, centred
    if m["state"] == "pre":
        big = cairo_time(m.get("date") or "")
    else:
        big = "%s - %s" % (m.get("home_score"), m.get("away_score"))
    bf = _font(LAT_FONT, 84)
    d.text((W / 2, 190), big, font=bf, fill=(255, 255, 255), anchor="mm")
    if is_en:
        if m["state"] == "in":
            sub = (m.get("clock") or "").replace("'", "")
        elif m["state"] == "post":
            sub = "FT"
        else:
            sub = "Cairo time"
    elif m["state"] == "in":
        sub = (m.get("clock") or "").replace("'", "")
        sub = (u"د " + sub) if sub else (m.get("detail") or "")
    elif m["state"] == "post":
        sub = u"انتهت"
    else:
        sub = u"بتوقيت القاهرة"
    sf = _font(LAT_FONT if is_en else AR_FONT, 20)
    d.text((W / 2, 246), sub, font=sf, fill=(255, 214, 102), anchor="mm")

    # team names: full text, auto-fitted, never clipped
    name_w = 240
    for side, cx in (("home", 180), ("away", W - 180)):
        nm = ((m.get(side + "_en") or m.get(side)) if is_en else m.get(side)) or ""
        f, lines = _fit(d, nm, LAT_FONT if is_en else AR_FONT, name_w, 2, start=30, low=15)
        y = 330
        for line in lines:
            d.text((cx, y), line, font=f, fill=(255, 255, 255), anchor="mm")
            y += (f.size + 6)

    dt = cairo_time(m.get("date") or "", "%Y-%m-%d · %H:%M")
    df = _font(LAT_FONT, 15)
    d.text((pad, H - pad), dt, font=df, fill=(205, 205, 205), anchor="ls")
    wf = _font(LAT_FONT, 15)
    d.text((W - pad, H - pad), "Goalzy", font=wf, fill=(210, 210, 210), anchor="rs")
    stem = ("en-%s-%s" % (m["league"], m["id"])) if is_en else ("%s-%s" % (m["league"], m["id"]))
    rel = "/assets/cards/%s.png" % stem
    fp = os.path.join(site, "assets", "cards", "%s.png" % stem)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    img.save(fp, "PNG", optimize=True)
    return rel

STYLE = ("<style>#gz-today{margin:14px 0 6px}#gz-today h2{font-size:18px;margin:0 0 8px}"
         "#gz-today .gz-row{display:flex;gap:10px;overflow-x:auto;padding-bottom:6px}"
         "#gz-today .gz-card img{width:100%;height:auto;display:block;border-radius:8px;margin-bottom:6px}#gz-today .gz-card{flex:0 0 auto;width:250px;border:1px solid rgba(128,128,128,.35);"
         "border-radius:10px;padding:8px 10px;font-size:13px;line-height:1.5}"
         "#gz-today .gz-lg{opacity:.7;font-size:11px}"
         "#gz-today .gz-live{color:#d33;font-weight:700}"
         "#gz-today .gz-sc{font-weight:700}"
         "#gz-updated{font-size:11px;opacity:.7;margin:10px 0 0}"
         "</style>")


def strip_html(matches, is_en=False):
    if not matches:
        return ""
    cards = []
    for m in matches:
        lg = m["league_en"] if is_en else m["league_ar"]
        home = m["home_en"] if is_en else m["home"]
        away = m["away_en"] if is_en else m["away"]
        if m["state"] == "in":
            when = '<span class="gz-live">%s</span>' % (m.get("clock") or m.get("detail") or "")
        elif m["state"] == "post":
            when = '<span class="gz-sc">%s - %s</span>' % (m.get("home_score"), m.get("away_score"))
        else:
            when = cairo_time(m.get("date") or "")
        goals = ""
        if m["state"] in ("in", "post") and m.get("goals"):
            g = [x for x in m["goals"] if x.get("player")]
            if g:
                goals = '<div style="opacity:.75;font-size:11px">%s</div>' % (
                    (", " if is_en else u"، ").join(
                        "%s %s" % (x["player"], x.get("clock") or "") for x in g[:4]))
        img = ('<img src="%s" alt="%s" width="800" height="450" loading="lazy">' % (m["card"], esc(home + " - " + away))
               if m.get("card") else "")
        cards.append('<div class="gz-card">%s<div class="gz-lg">%s</div>'
                     '<div>%s <b>%s</b> %s</div>%s</div>'
                     % (img, lg, home, when, away, goals))
    title = u"مباريات اليوم" if not is_en else "Today's matches"
    more = (u'<a href="/matches/">كل المباريات</a> · <a href="/reports/">تقارير المباريات</a>'
            if not is_en else '<a href="/en/matches/">All matches</a>')
    return ('<section id="gz-today">%s<h2>%s</h2><div class="gz-row">%s</div>'
            '<p class="meta">%s · %s</p></section>'
            % (STYLE, title, "".join(cards), more,
               u"تُحدَّث تلقائياً كل ثلاث ساعات" if not is_en else "Refreshed automatically every three hours"))


def stamp(is_en=False):
    now = cairo_time(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "%Y-%m-%d %H:%M")
    label = "Site data updated" if is_en else u"بيانات الموقع محدّثة"
    return '<div id="gz-updated">%s: %s (Cairo)</div>' % (label, now)


def inject(path, block, anchor):
    try:
        s = io.open(path, encoding="utf-8").read()
    except Exception:
        return False
    if not block or "id=\"gz-updated\"" in s and anchor == "end":
        return False
    if anchor == "main":
        m = re.search(r"<main[^>]*>", s)
        if not m:
            return False
        if 'id="gz-today"' in s:
            return False
        s2 = s[:m.end()] + block + s[m.end():]
    else:
        if 'id="gz-updated"' in s:
            return False
        if "</footer>" in s:
            s2 = s.replace("</footer>", block + "</footer>", 1)
        elif "</body>" in s:
            s2 = s.replace("</body>", block + "</body>", 1)
        else:
            return False
    io.open(path, "w", encoding="utf-8").write(s2)
    return True


IMG_EXT = re.compile(r'<img\s+src="https?://(?!goalzy\.kw4s\.com)[^"]+"([^>]*?)>', re.I)
CREDIT = re.compile(r'<span class="credit">.*?</span>', re.S)


def local_cover(html):
    """Replace hotlinked news photos with the locally generated cover art."""
    def rep(m):
        attrs = m.group(1)
        cov = re.search(r"this\.src='([^']+)'", attrs)
        local = cov.group(1) if cov else "/assets/covers/n-default.svg"
        attrs = re.sub(r'\s*onerror="[^"]*"', "", attrs)
        return '<img src="%s"%s>' % (local, attrs)
    out = IMG_EXT.sub(rep, html)
    out = CREDIT.sub("", out)
    return out


COVER_IMG = re.compile(r'<img\s+src="(/assets/covers/[^"]+)"([^>]*)>', re.I)
ALT_ATTR = re.compile(r'alt="([^"]*)"')


def esc_xml(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _wrap(text, per=26, lines=3):
    words = (text or "").split()
    out, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= per:
            cur = (cur + " " + w).strip()
        else:
            out.append(cur)
            cur = w
        if len(out) == lines:
            break
    if cur and len(out) < lines:
        out.append(cur)
    return out


def cover_svg(title, seed):
    """Our own 800x450 card image: deterministic colour from the file name."""
    h = 0
    for ch in seed:
        h = (h * 131 + ord(ch)) % 360
    c1 = "hsl(%d,55%%,32%%)" % h
    c2 = "hsl(%d,60%%,16%%)" % ((h + 40) % 360)
    lines = _wrap(title, 26, 3)
    fs = 42 if len(lines) <= 2 else 36
    y0 = 300 - (len(lines) - 1) * (fs + 6)
    is_ar = any("\u0600" <= ch <= "\u06ff" for ch in title)
    xa = 'x="760" text-anchor="start" direction="rtl"' if is_ar else 'x="40" text-anchor="start" direction="ltr"'
    tspans = "".join(
        '<text %s y="%d" font-size="%d" font-weight="700" fill="#fff" '
        'font-family="Noto Naskh Arabic, Tahoma, Arial, sans-serif">%s</text>'
        % (xa, y0 + i * (fs + 6), fs, esc_xml(l)) for i, l in enumerate(lines))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450" viewBox="0 0 800 450">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
            '<rect width="800" height="450" fill="url(#g)"/>'
            '<g opacity="0.10" stroke="#fff" stroke-width="26">'
            '<line x1="-60" y1="470" x2="330" y2="-30"/><line x1="90" y1="480" x2="480" y2="-20"/>'
            '<line x1="240" y1="490" x2="630" y2="-10"/><line x1="390" y1="500" x2="780" y2="0"/></g>'
            '<circle cx="660" cy="110" r="120" fill="none" stroke="#fff" stroke-opacity="0.18" stroke-width="3"/>'
            '<circle cx="660" cy="110" r="7" fill="#fff" fill-opacity="0.55"/>'
            '<rect x="0" y="0" width="800" height="450" fill="none" stroke="#fff" stroke-opacity="0.12" stroke-width="6"/>'
            '%s'
            '<text x="40" y="415" font-size="24" font-weight="700" fill="#fff" fill-opacity="0.85" '
            'font-family="Arial, sans-serif">Goalzy</text></svg>') % (c1, c2, tspans)


def ensure_covers(site, html):
    """Guarantee every cover image referenced by a page exists on disk."""
    made = 0
    for m in COVER_IMG.finditer(html):
        rel = m.group(1)
        fp = os.path.join(site, rel.lstrip("/"))
        if os.path.isfile(fp):
            continue
        alt = ALT_ATTR.search(m.group(2) or "")
        title = alt.group(1) if alt else ""
        try:
            d = os.path.dirname(fp)
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            io.open(fp, "w", encoding="utf-8").write(cover_svg(title, rel))
            made += 1
        except Exception:
            pass
    return made


# ---------------------------------------------------------------- match reports

def shell_parts(site):
    for rel in ("standings/index.html", "matches/index.html", "index.html"):
        p = os.path.join(site, rel)
        if os.path.isfile(p):
            s = io.open(p, encoding="utf-8").read()
            m = re.search(r"<main[^>]*>", s)
            e = s.find("</main>")
            if m and e > m.start():
                return s[:m.start()], s[e + 7:]
    return None, None


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def report_text(m):
    """Arabic report written only from the feed's own facts."""
    home, away = m["home"], m["away"]
    hs, as_ = m.get("home_score"), m.get("away_score")
    try:
        hs_i, as_i = int(hs), int(as_)
    except Exception:
        return ""
    if hs_i == as_i:
        head = u"انتهت مباراة %s و%s بالتعادل %d-%d في %s." % (home, away, hs_i, as_i, m["league_ar"])
    else:
        win, lose, ws, ls = (home, away, hs_i, as_i) if hs_i > as_i else (away, home, as_i, hs_i)
        head = u"فاز %s على %s بنتيجة %d-%d في %s." % (win, lose, ws, ls, m["league_ar"])
    goals = [g for g in m.get("goals", []) if g.get("player")]
    parts = [head]
    if goals:
        seq = []
        for g in goals[:8]:
            who = g["player"]
            clk = g.get("clock") or ""
            seq.append(u"%s (%s)" % (who, clk) if clk else who)
        parts.append(u"وجاءت الأهداف عن طريق: %s." % u"، ".join(seq))
    else:
        parts.append(u"ولم يسجل أي لاعب في المباراة حتى نهاية الوقت الأصلي.")
    if hs_i != as_i:
        parts.append(u"بهذه النتيجة يحصد %s ثلاث نقاط، فيما يبقى %s بلا إضافة في هذه الجولة."
                     % (home if hs_i > as_i else away, away if hs_i > as_i else home))
    else:
        parts.append(u"ويضيف كل فريق نقطة واحدة إلى رصيده.")
    return u" ".join(parts)


def report_page(head, tail, m, text, cover):
    title = u"%s × %s — %s | Goalzy" % (m["home"], m["away"], m["league_ar"])
    desc = text[:180]
    body = ('<div class="section-head"><h1 style="margin:0;font-size:22px">%s × %s</h1></div>'
            '<p class="meta">%s · %s</p>'
            '<img src="%s" alt="%s" width="800" height="450" style="width:100%%;height:auto;display:block;border-radius:10px">'
            '<section class="panel"><h2>النتيجة</h2><p style="font-size:20px"><b>%s %s - %s %s</b></p></section>'
            '<section class="panel"><h2>تقرير المباراة</h2><p>%s</p></section>'
            % (esc(m["home"]), esc(m["away"]), esc(m["league_ar"]), esc(m.get("detail") or ""),
               cover, esc(title), esc(m["home"]), esc(m.get("home_score")), esc(m.get("away_score")),
               esc(m["away"]), esc(text)))
    goals = [g for g in m.get("goals", []) if g.get("player")]
    if goals:
        rows = "".join('<li><span class="meta">%s</span> %s</li>'
                       % (esc(g.get("clock") or ""), esc(g["player"])) for g in goals[:12])
        body += '<section class="panel"><h2>الهدافون</h2><ul class="evlist">%s</ul></section>' % rows
    body += ('<p class="meta">المصدر: ESPN (بيانات المباراة الرسمية). '
             '<a href="/reports/">كل التقارير</a> · <a href="/matches/">مباريات اليوم</a></p>')
    url = "%s/reports/%s-%s/" % (BASE, m["league"], m["id"])
    return ('<!DOCTYPE html><html lang="ar" dir="rtl">' + head.split("<body>")[-1]
            if False else ""), url


def build_reports(site, matches):
    """One page and one news card per finished match, all from feed facts."""
    finished = [m for m in matches if m["state"] == "post" and m.get("home_score") is not None]
    if not finished:
        return 0, 0
    head, tail = shell_parts(site)
    if head is None:
        return 0, 0
    cards, made = [], 0
    for m in finished[:24]:
        text = report_text(m)
        if not text:
            continue
        slug = "%s-%s" % (m["league"], m["id"])
        cover = m.get("card") or make_card(site, m)
        title = u"%s × %s — %s | Goalzy" % (m["home"], m["away"], m["league_ar"])
        page = ('<div class="section-head"><h1 style="margin:0;font-size:22px">%s × %s</h1></div>'
                '<p class="meta">%s · %s</p>'
                '<img src="%s" alt="%s" width="800" height="450" style="width:100%%;height:auto;display:block;border-radius:10px">'
                '<section class="panel"><h2>النتيجة</h2><p style="font-size:20px"><b>%s %s - %s %s</b></p></section>'
                '<section class="panel"><h2>تقرير المباراة</h2><p>%s</p></section>'
                % (esc(m["home"]), esc(m["away"]), esc(m["league_ar"]), esc(m.get("detail") or ""),
                   cover, esc(title), esc(m["home"]), esc(m.get("home_score")), esc(m.get("away_score")),
                   esc(m["away"]), esc(text)))
        goals = [g for g in m.get("goals", []) if g.get("player")]
        if goals:
            rows = "".join('<li><span class="meta">%s</span> %s</li>'
                           % (esc(g.get("clock") or ""), esc(g["player"])) for g in goals[:12])
            page += '<section class="panel"><h2>الهدافون</h2><ul class="evlist">%s</ul></section>' % rows
        page += ('<p class="meta">المصدر: ESPN (بيانات المباراة). '
                 '<a href="/reports/">كل التقارير</a> · <a href="/matches/">مباريات اليوم</a></p>')
        url = "%s/reports/%s/" % (BASE, slug)
        d = os.path.join(site, "reports", slug)
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            page_html(head, tail, title, '<a href="/">الرئيسية</a> / <a href="/reports/">تقارير المباريات</a> / %s'
                      % esc(m["home"]), page, url=url, desc=text[:170]))
        cards.append('<a class="card" href="/reports/%s/"><img src="%s" alt="%s" width="800" height="450" '
                     'loading="lazy" style="width:100%%;height:auto;display:block;border-radius:10px"><h3>%s %s - %s %s</h3>'
                     '<p class="meta">%s · %s</p></a>'
                     % (slug, cover, esc(title), esc(m["home"]), esc(m.get("home_score")),
                        esc(m.get("away_score")), esc(m["away"]), esc(m["league_ar"]),
                        esc(m.get("detail") or "")))
    if not cards:
        return 0, 0
    hub_body = ('<div class="section-head"><h1 style="margin:0;font-size:22px">تقارير المباريات</h1></div>'
                '<p class="meta">تقرير لكل مباراة انتهت اليوم، مكتوب تلقائياً من بيانات المباراة الرسمية.</p>'
                '<div class="cards">%s</div>' % "".join(cards))
    hub_url = BASE + "/reports/"
    hub_title = u"تقارير المباريات — %s | Goalzy" % time.strftime("%Y-%m-%d")
    d = os.path.join(site, "reports")
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
        page_html(head, tail, hub_title, '<a href="/">الرئيسية</a> / تقارير المباريات', hub_body,
                  url=hub_url, desc=u"تقارير مباريات اليوم بالنتائج والهدافين، تُولَّد تلقائياً بعد كل جولة."))
    return len(cards), made


def page_html(head, tail, title, crumbs, body, url=None, desc=None):
    head = re.sub(r"<title>[^<]*</title>", "<title>%s</title>" % esc(title), head, count=1)
    if url:
        head = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', '<link rel="canonical" href="%s">' % url, head, count=1)
        head = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), head, count=1)
    if desc:
        head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), head, count=1)
    return head + '<main><div class="wrap"><div class="crumbs">%s</div>%s</div></main>' % (crumbs, body) + tail


def main():
    site = "site"
    if not os.path.isdir(site):
        print("daily: site/ not found, skipped")
        return
    matches = collect()
    live = [m for m in matches if m["state"] == "in"]
    for m in matches:
        try:
            m["card"] = make_card(site, m)
        except Exception:
            m["card"] = ""
    ar_block = strip_html(matches, False)
    en_block = strip_html(matches, True)
    n = 0
    for rel, block, is_en in (("index.html", ar_block, False), ("en/index.html", en_block, True)):
        p = os.path.join(site, rel)
        if os.path.isfile(p):
            if inject(p, block, "main"):
                n += 1
    stamped = 0
    cleaned = 0
    made = 0
    for root, _d, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, site).replace(os.sep, "/")
            is_en = rel.startswith("en/")
            try:
                src = io.open(p, encoding="utf-8").read()
                if is_en and rel == "en/index.html" and (
                        u">النسخة العربية</a>" in src or u">النسخة </a>" in src):
                    src = src.replace(u">النسخة العربية</a>", u">Arabic version</a>")
                    src = src.replace(u">النسخة </a>", u">Arabic version</a>")
                    io.open(p, "w", encoding="utf-8").write(src)
                    cleaned += 1
                fixed = local_cover(src)
                if fixed != src:
                    io.open(p, "w", encoding="utf-8").write(fixed)
                    cleaned += 1
                made += ensure_covers(site, fixed if fixed != src else src)
            except Exception:
                pass
            is_article = (rel.startswith("blog/") and rel.count("/") >= 2) or (
                rel.startswith("en/blog/") and rel.count("/") >= 3)
            if not is_article and inject(p, stamp(is_en), "end"):
                stamped += 1
    crest_idx, card_idx = {}, {}
    for m in matches:
        for side in ("home", "away"):
            tid = m.get(side + "_id")
            if tid:
                crest_idx[m.get(side + "_en") or m.get(side)] = "/assets/crests/%s.png" % tid
        if m.get("card"):
            card_idx[str(m.get("id"))] = {"card": m["card"], "league": m["league"],
                                          "home": m["home"], "away": m["away"],
                                          "home_en": m.get("home_en"), "away_en": m.get("away_en"),
                                          "home_crest": "/assets/crests/%s.png" % m.get("home_id"),
                                          "away_crest": "/assets/crests/%s.png" % m.get("away_id")}
    for rel, payload in (("assets/crests/index.json", crest_idx), ("assets/cards/index.json", card_idx)):
        fp = os.path.join(site, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        io.open(fp, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True))
    reports, rcovers = build_reports(site, matches)
    teams_made = 0
    try:
        teams_made = build_teams(site, matches, standings_table())
    except Exception as exc:
        print("daily: team pages skipped (%s)" % exc)
    purged = purge_external(site)
    news_made, news_first = build_news(site, matches)
    nb_ar = news_block(matches, False)
    nb_en = news_block(matches, True)
    news_pages = 0
    for rel, blk in (("index.html", nb_ar), ("news/index.html", nb_ar), ("en/index.html", nb_en)):
        if inject_after(os.path.join(site, rel), blk):
            news_pages += 1
    lsec_ar = league_sections(matches, False)
    lsec_en = league_sections(matches, True)
    lsec_pages = 0
    for rel, blk in (("index.html", lsec_ar), ("en/index.html", lsec_en)):
        if inject_after(os.path.join(site, rel), blk, marker="gz-news"):
            lsec_pages += 1
    os.makedirs(os.path.join(site, "assets"), exist_ok=True)
    io.open(os.path.join(site, "assets", "daily.json"), "w", encoding="utf-8").write(json.dumps({
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "matches": len(matches), "live": len(live),
        "leagues": sorted({m["league"] for m in matches}),
        "homepages": n, "news_pages": news_pages, "league_sections": lsec_pages, "teams": teams_made,
        "news_own": news_made, "news_first": news_first,
        "purged_pages": purged[0], "purged_cards": purged[1], "purged_files": purged[2], "stamped_pages": stamped, "images_localised": cleaned, "covers_generated": made + rcovers, "reports": reports,
    }, ensure_ascii=False, indent=1))
    print("daily: %d matches (%d live), homepages %d, stamped %d pages, images localised %d, covers generated %d"
          % (len(matches), len(live), n, stamped, cleaned, made + rcovers))
    print("daily: match reports built %d" % reports)


try:
    main()
except Exception as exc:
    print("daily: skipped (%s)" % exc)



