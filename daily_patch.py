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
    for date in (day_slug(0), day_slug(1)):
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


STYLE = ("<style>#gz-today{margin:14px 0 6px}#gz-today h2{font-size:18px;margin:0 0 8px}"
         "#gz-today .gz-row{display:flex;gap:10px;overflow-x:auto;padding-bottom:6px}"
         "#gz-today .gz-card{flex:0 0 auto;min-width:210px;border:1px solid rgba(128,128,128,.35);"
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
                goals = '<div style="opacity:.75;font-size:11px">%s</div>' % "، ".join(
                    "%s %s" % (x["player"], x.get("clock") or "") for x in g[:4])
        cards.append('<div class="gz-card"><div class="gz-lg">%s</div>'
                     '<div>%s <b>%s</b> %s</div>%s</div>'
                     % (lg, home, when, away, goals))
    title = u"مباريات اليوم" if not is_en else "Today's matches"
    more = u'<a href="/matches/">كل المباريات</a>' if not is_en else '<a href="/en/matches/">All matches</a>'
    return ('<section id="gz-today">%s<h2>%s</h2><div class="gz-row">%s</div>'
            '<p class="meta">%s · %s</p></section>'
            % (STYLE, title, "".join(cards), more,
               u"تُحدَّث تلقائياً كل ثلاث ساعات" if not is_en else "Refreshed automatically every three hours"))


def stamp(is_en=False):
    now = cairo_time(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "%Y-%m-%d %H:%M")
    label = "Last updated" if is_en else u"آخر تحديث"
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


def main():
    site = "site"
    if not os.path.isdir(site):
        print("daily: site/ not found, skipped")
        return
    matches = collect()
    live = [m for m in matches if m["state"] == "in"]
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
    for root, _d, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, site).replace(os.sep, "/")
            is_en = rel.startswith("en/")
            try:
                src = io.open(p, encoding="utf-8").read()
                fixed = local_cover(src)
                if fixed != src:
                    io.open(p, "w", encoding="utf-8").write(fixed)
                    cleaned += 1
            except Exception:
                pass
            if inject(p, stamp(is_en), "end"):
                stamped += 1
    os.makedirs(os.path.join(site, "assets"), exist_ok=True)
    io.open(os.path.join(site, "assets", "daily.json"), "w", encoding="utf-8").write(json.dumps({
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "matches": len(matches), "live": len(live),
        "leagues": sorted({m["league"] for m in matches}),
        "homepages": n, "stamped_pages": stamped, "images_localised": cleaned,
    }, ensure_ascii=False, indent=1))
    print("daily: %d matches (%d live), homepages %d, stamped %d pages, images localised %d"
          % (len(matches), len(live), n, stamped, cleaned))


try:
    main()
except Exception as exc:
    print("daily: skipped (%s)" % exc)
