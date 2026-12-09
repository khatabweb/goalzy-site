# -*- coding: utf-8 -*-
"""Match center for /matches/ and /en/matches/ on goalzy.kw4s.com.

Rebuilds the page body as a match-center layout: a five-day date strip, status
and competition filters, matches grouped by competition with live status and
scores, and a sidebar with our own football news plus a most-viewed list.

Data: ESPN's public scoreboard plus the Arab competitions this build already
fetched from 365scores (arab-leagues.json). Club names come from the site's own
Arabic map, crests from the files the build stores under assets/crests, and the
sidebar links only to pages this build actually wrote. Every step is guarded:
if the site tree or a feed is missing, the page keeps what earlier steps wrote.
"""
import io
import json
import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
      "Accept": "application/json", "Accept-Language": "ar,en"}

# ESPN slug, Arabic label, English label, the site's own league page slug, order
LEAGUES = [
    ("ksa.1", u"دوري روشن السعودي", "Saudi Pro League", "saudi-league", 1),
    ("eng.1", u"الدوري الإنجليزي", "Premier League", "premier-league", 2),
    ("esp.1", u"الدوري الإسباني", "LaLiga", "la-liga", 3),
    ("ita.1", u"الدوري الإيطالي", "Serie A", "serie-a", 4),
    ("ger.1", u"الدوري الألماني", "Bundesliga", "bundesliga", 5),
    ("fra.1", u"الدوري الفرنسي", "Ligue 1", "ligue-1", 6),
    ("uefa.champions", u"دوري أبطال أوروبا", "Champions League", "champions-league", 7),
    ("uefa.europa", u"الدوري الأوروبي", "Europa League", "europa-league", 8),
    ("ned.1", u"الدوري الهولندي", "Eredivisie", "eredivisie", 9),
    ("por.1", u"الدوري البرتغالي", "Primeira Liga", "primeira-liga", 10),
    ("tur.1", u"الدوري التركي", "Süper Lig", "super-lig", 11),
    ("mex.1", u"الدوري المكسيكي", "Liga MX", "liga-mx", 12),
    ("usa.1", u"الدوري الأمريكي", "MLS", "mls", 13),
    ("arg.1", u"الدوري الأرجنتيني", "Liga Profesional", "argentine-league", 14),
    ("bra.1", u"الدوري البرازيلي", "Brasileirão", "brasileirao", 15),
]

# 365scores slug, Arabic label, order weight, league page candidates (first that exists wins)
ARAB = [
    ("egypt-premier-league", u"الدوري المصري الممتاز", 0.1, ["/leagues/egyptian-league/"]),
    ("saudi-pro-league", u"دوري روشن السعودي", 0.2, ["/leagues/saudi-league/"]),
    ("uae-pro-league", u"دوري أدنوك الإماراتي", 0.3, ["/countries/uae/", "/leagues/uae-pro-league/"]),
    ("kuwait-premier-league", u"الدوري الكويتي", 0.4, ["/countries/kuwait/", "/leagues/kuwait-premier-league/"]),
    ("qatar-stars-league", u"دوري نجوم قطر", 0.5, ["/countries/qatar/", "/leagues/qatar-stars-league/"]),
    ("caf-champions-league", u"دوري أبطال أفريقيا", 0.6, ["/leagues/caf-champions-league/"]),
    ("caf-confederation-cup", u"كأس الكونفدرالية الأفريقية", 0.7, ["/leagues/caf-confederation-cup/"]),
]

ARAB_EN = {
    "egypt-premier-league": "Egyptian Premier League",
    "saudi-pro-league": "Saudi Pro League",
    "uae-pro-league": "UAE Pro League",
    "kuwait-premier-league": "Kuwaiti Premier League",
    "qatar-stars-league": "Qatar Stars League",
    "caf-champions-league": "CAF Champions League",
    "caf-confederation-cup": "CAF Confederation Cup",
}

DAY_SPAN = (-2, -1, 0, 1, 2)
MAX_PER_DAY = 160

AR_WD = [u"الإثنين", u"الثلاثاء", u"الأربعاء", u"الخميس", u"الجمعة", u"السبت", u"الأحد"]
AR_MON = [u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو", u"يوليو",
          u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"]
EN_WD = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EN_MON = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def fetch(url, timeout=12):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def cairo_dt(iso):
    try:
        dt = datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
        try:
            from zoneinfo import ZoneInfo
            return dt.astimezone(ZoneInfo("Africa/Cairo"))
        except Exception:
            return dt.astimezone(timezone(timedelta(hours=2)))
    except Exception:
        return None


def cairo_offset():
    now = cairo_dt(datetime.now(timezone.utc).isoformat())
    if not now:
        return "GMT+2"
    mins = int((now.utcoffset() or timedelta(0)).total_seconds() // 60)
    sign = "+" if mins >= 0 else "-"
    mins = abs(mins)
    return "GMT%s%d" % (sign, mins // 60) if mins % 60 == 0 else "GMT%s%d:%02d" % (sign, mins // 60, mins % 60)


def clock(dt, is_en):
    if not dt:
        return ""
    h, m = dt.hour, dt.minute
    h12 = h % 12 or 12
    if is_en:
        return "%d:%02d %s" % (h12, m, "AM" if h < 12 else "PM")
    return u"%d:%02d %s" % (h12, m, u"ص" if h < 12 else u"م")


def day_label(day, today, is_en):
    delta = (day - today).days
    if delta == 0:
        head = "Today" if is_en else u"اليوم"
    elif delta == -1:
        head = "Yesterday" if is_en else u"أمس"
    elif delta == 1:
        head = "Tomorrow" if is_en else u"غداً"
    else:
        head = EN_WD[day.weekday()] if is_en else AR_WD[day.weekday()]
    body = ("%s %d" % (EN_MON[day.month - 1], day.day)) if is_en else (u"%d %s" % (day.day, AR_MON[day.month - 1]))
    return head, body


def team_names():
    out = {}
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        src = io.open(os.path.join(here, "arab.py"), encoding="utf-8").read()
        m = re.search(r"TEAM_AR = \{.*?\n\}", src, re.S)
        if m:
            ns = {}
            exec(m.group(0), ns)
            out.update(ns.get("TEAM_AR") or {})
    except Exception:
        pass
    try:
        out.update(json.loads(io.open(os.path.join(here, "team_names.json"), encoding="utf-8").read()))
    except Exception:
        pass
    return out


TEAM_AR = team_names()


def ar(name):
    return TEAM_AR.get((name or "").strip(), name)


def load_arab(paths):
    for p in paths:
        try:
            if os.path.isfile(p):
                return json.loads(io.open(p, encoding="utf-8").read())
        except Exception:
            continue
    return {}


def page_index(site, kind):
    """Match id -> the page this build actually wrote for that id."""
    out = {}
    try:
        for name in os.listdir(os.path.join(site, kind)):
            if "-" not in name:
                continue
            if os.path.isfile(os.path.join(site, kind, name, "index.html")):
                out[name.rsplit("-", 1)[-1]] = "/%s/%s/" % (kind, name)
    except Exception:
        pass
    return out


def first_page(site, candidates):
    for rel in candidates:
        if os.path.isfile(os.path.join(site, rel.strip("/"), "index.html")):
            return rel
    return candidates[0] if candidates else ""


def one_day(args):
    slug, ar_name, en_name, site_slug, order, day = args
    d = fetch(ESPN % (slug, day.strftime("%Y%m%d")))
    out = []
    if not d:
        return out
    for ev in d.get("events") or []:
        try:
            comp = (ev.get("competitions") or [{}])[0]
            st = (comp.get("status") or ev.get("status") or {}).get("type") or {}
            state = st.get("state") or "pre"
            teams = comp.get("competitors") or []
            home = next((t for t in teams if t.get("homeAway") == "home"), teams[0] if teams else {})
            away = next((t for t in teams if t.get("homeAway") == "away"), teams[-1] if len(teams) > 1 else {})
            dt = cairo_dt(ev.get("date") or comp.get("date"))
            out.append({
                "id": str(ev.get("id") or ""),
                "league": slug, "league_ar": ar_name, "league_en": en_name,
                "league_slug": site_slug, "order": order,
                "state": state if state in ("pre", "in", "post") else "pre",
                "detail": st.get("shortDetail") or st.get("detail") or "",
                "clock": (comp.get("status") or {}).get("displayClock") or "",
                "home": ar(home.get("team", {}).get("displayName")),
                "away": ar(away.get("team", {}).get("displayName")),
                "home_en": home.get("team", {}).get("displayName") or "",
                "away_en": away.get("team", {}).get("displayName") or "",
                "home_id": home.get("team", {}).get("id"),
                "away_id": away.get("team", {}).get("id"),
                "home_score": home.get("score"),
                "away_score": away.get("score"),
                "dt": dt,
            })
        except Exception:
            continue
    return out


def arab_matches(doc, days):
    """The Arab competitions from this build's own 365scores pull."""
    out = {}
    labels = dict((s, (a, w, c)) for (s, a, w, c) in ARAB)
    for comp in (doc or {}).get("competitions") or []:
        slug = comp.get("slug")
        if slug not in labels:
            continue
        label, order, cands = labels[slug]
        name = comp.get("name") or label
        for m in comp.get("matches") or []:
            dt = cairo_dt(m.get("kickoff"))
            if not dt:
                continue
            day = dt.date()
            if day not in days:
                continue
            status = m.get("status")
            state = {"finished": "post", "live": "in"}.get(status, "pre")
            home, away = m.get("home") or {}, m.get("away") or {}
            out.setdefault(day, []).append({
                "id": str(m.get("id") or ""),
                "league": slug, "league_ar": name, "league_en": name,
                "league_slug": slug, "order": order,
                "league_pages": cands,
                "state": state,
                "detail": m.get("status_text") or "",
                "clock": "",
                "home": home.get("name") or "", "away": away.get("name") or "",
                "home_en": home.get("name") or "", "away_en": away.get("name") or "",
                "home_id": home.get("id"), "away_id": away.get("id"),
                "home_score": home.get("score"), "away_score": away.get("score"),
                "dt": dt,
            })
    return out


def collect(days, arab_doc, want_arab):
    jobs = [(s, a, e, sl, o, d) for d in days for (s, a, e, sl, o) in LEAGUES]
    by_day = dict((d, []) for d in days)
    with ThreadPoolExecutor(max_workers=10) as pool:
        for res in pool.map(one_day, jobs):
            for m in res:
                key = m["dt"].date() if m["dt"] else None
                if key in by_day:
                    by_day[key].append(m)
    if want_arab:
        for day, rows in arab_matches(arab_doc, set(days)).items():
            by_day.setdefault(day, []).extend(rows)
    rank = {"in": 0, "pre": 1, "post": 2}
    for day, rows in by_day.items():
        seen = set()
        clean = []
        for m in rows:
            k = (m["home"], m["away"], m["dt"].strftime("%Y%m%d") if m["dt"] else "")
            if k in seen:
                continue
            seen.add(k)
            clean.append(m)
        clean.sort(key=lambda m: (m["order"], rank.get(m["state"], 3),
                                  m["dt"].strftime("%H:%M") if m["dt"] else ""))
        by_day[day] = clean[:MAX_PER_DAY]
    return by_day


def crest(site, tid):
    if tid and os.path.isfile(os.path.join(site, "assets", "crests", "%s.png" % str(tid))):
        return "/assets/crests/%s.png" % tid
    return ""


def monogram(name):
    """A club with no stored crest gets our own initial badge, never a blank cell."""
    ch = ""
    for c in (name or "").strip():
        if c.isalnum() or u"\u0600" <= c <= u"\u06ff":
            ch = c
            break
    if not ch:
        return ""
    return '<span class="mc-mono" aria-hidden="true">%s</span>' % esc(ch.upper())


def esc(s):
    s = "" if s is None else str(s)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def card_items(path, limit, pattern):
    out = []
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return out
    for m in re.finditer(pattern, src, re.S):
        href, inner = m.group(1), m.group(2)
        t = re.search(r"<h3[^>]*>(.*?)</h3>", inner, re.S)
        meta = re.search(r'<p class="meta"[^>]*>(.*?)</p>', inner, re.S)
        img = re.search(r'<img[^>]+src="([^"]+)"', inner)
        title = re.sub(r"<[^>]+>", "", t.group(1)).strip() if t else ""
        if not title or not href.startswith("/"):
            continue
        out.append((href, title, re.sub(r"<[^>]+>", "", meta.group(1)).strip() if meta else "",
                    img.group(1) if img else ""))
        if len(out) >= limit:
            break
    return out


def blog_items(path, limit):
    """Article cards written by the blog build: <article class="card"><h3><a href=..>T</a></h3>."""
    out = []
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return out
    pat = r'<article class="card">\s*<h3><a href="([^"]+)">(.*?)</a></h3>(.*?)</article>'
    for m in re.finditer(pat, src, re.S):
        href, title = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if not title or not href.startswith("/"):
            continue
        img = re.search(r'<img[^>]+src="([^"]+)"', m.group(3))
        out.append((href, title, "", img.group(1) if img else ""))
        if len(out) >= limit:
            break
    return out


def sidebar(site, is_en):
    if is_en:
        news_files = ["en/blog/index.html"]
        blog_files = ["en/blog/index.html"]
        t_news, t_rank = "Football news", "Top stories"
        m_news, m_rank = "All news", "All articles"
    else:
        news_files = ["news/index.html", "reports/index.html"]
        blog_files = ["blog/index.html"]
        t_news, t_rank = u"أخبار الكرة", u"الأبرز"
        m_news, m_rank = u"كل الأخبار", u"كل التقارير"
    card_re = r'<a class="card" href="([^"]+)"[^>]*>(.*?)</a>'
    blog_re = r'<article class="card">\s*<h3><a href="([^"]+)">(.*?)</a></h3>(.*?)</article>'
    seen, news, rank = set(), [], []
    for rel in news_files:
        p = os.path.join(site, rel)
        items = card_items(p, 8, card_re) or blog_items(p, 8)
        for item in items:
            if item[0] in seen:
                continue
            seen.add(item[0])
            news.append(item)
    rseen = set()
    for rel in [news_files[-1]] + blog_files:
        p = os.path.join(site, rel)
        items = card_items(p, 8, card_re) or blog_items(p, 8)
        for item in items:
            if item[0] in rseen:
                continue
            rseen.add(item[0])
            rank.append(item)
    if is_en:
        # The English edition carries blog articles only, so split the list
        # between the two boxes instead of repeating the same links twice.
        pool = news or rank
        half = max(1, len(pool) // 2)
        news, rank = pool[:half], pool[half:half * 2]
    news, rank = news[:6], rank[:6]

    def thumb(src, alt):
        if not src:
            return ''
        return '<span class="mc-th"><img src="%s" alt="%s" loading="lazy" width="120" height="68"></span>' % (esc(src), esc(alt))

    nl = "".join('<li><a href="%s">%s<div><b>%s</b><small>%s</small></div></a></li>'
                 % (esc(h), thumb(i, t), esc(t), esc(mt)) for (h, t, mt, i) in news)
    rl = "".join('<li><a href="%s"><span class="mc-rk">%d</span><b>%s</b></a></li>'
                 % (esc(h), n + 1, esc(t)) for n, (h, t, _mt, _i) in enumerate(rank))
    out = ['<aside class="mc-side">']
    if nl:
        out.append('<section class="mc-box"><div class="mc-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
                   '<ul class="mc-news">%s</ul></section>'
                   % (t_news, "/en/blog/" if is_en else "/news/", m_news, nl))
    if rl:
        out.append('<section class="mc-box"><div class="mc-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
                   '<ol class="mc-rank">%s</ol></section>'
                   % (t_rank, "/en/blog/" if is_en else "/reports/", m_rank, rl))
    out.append("</aside>")
    return "".join(out)


STYLE = """
<style>
#mc{--g:#0f7a3d;--gd:#0a5a2c;--gs:#e8f5ee;--ln:#e2e7e4;--mut:#5f6b70}
#mc *{box-sizing:border-box}
#mc .mc-top{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin:0 0 10px}
#mc .mc-top h2{margin:0;font-size:19px}
#mc .mc-count{font-size:12px;color:var(--mut)}
.mc-grid{display:grid;grid-template-columns:minmax(0,1fr) 316px;gap:16px;align-items:start}
#mc .mc-card{background:#fff;border:1px solid var(--ln);border-radius:14px;overflow:hidden}
#mc .mc-days{display:flex;gap:6px;overflow-x:auto;padding:8px;border-bottom:1px solid var(--ln);background:#fbfcfb}
#mc .mc-day{flex:1 0 auto;min-width:88px;border:1px solid var(--ln);background:#fff;border-radius:10px;
  padding:6px 10px;cursor:pointer;font:inherit;color:inherit;line-height:1.35;text-align:center}
#mc .mc-day b{display:block;font-size:13px}
#mc .mc-day small{display:block;font-size:11px;color:var(--mut)}
#mc .mc-day.on{background:var(--g);border-color:var(--g);color:#fff}
#mc .mc-day.on small{color:#d9efe2}
#mc .mc-filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px 10px;border-bottom:1px solid var(--ln);background:#fff}
#mc .mc-sel{border:1px solid var(--ln);border-radius:9px;padding:6px 10px;font:inherit;font-size:13px;background:#fff;color:inherit;max-width:230px}
#mc .mc-tz{font-size:12px;color:var(--mut)}
#mc .mc-tabs{display:flex;gap:2px;margin-inline-start:auto;background:#eef1ef;border-radius:10px;padding:3px}
#mc .mc-tab{border:0;background:transparent;padding:5px 12px;border-radius:8px;font:inherit;font-size:13px;
  cursor:pointer;color:#41514a}
#mc .mc-tab.on{background:#fff;color:#0d1114;font-weight:600;box-shadow:0 1px 2px rgba(0,0,0,.14)}
#mc .mc-lg{border-top:1px solid var(--ln)}
#mc .mc-lg:first-child{border-top:0}
#mc .mc-lg-h{display:flex;align-items:center;justify-content:space-between;gap:8px;
  background:#0d1114;color:#fff;padding:7px 12px}
#mc .mc-lg-h h3{margin:0;font-size:14.5px;font-weight:600}
#mc .mc-lg-h nav{display:flex;gap:12px;font-size:12px}
#mc .mc-lg-h nav a{color:#b9c7c0}
#mc .mc-lg-h nav a:hover{color:#7fd6a2}
#mc .mc-m{display:grid;grid-template-columns:1fr 108px 1fr;align-items:center;gap:8px;
  padding:9px 12px;border-top:1px solid #f1f3f2;color:inherit}
#mc .mc-m:hover{background:#f7faf8}
#mc .mc-lg-h + .mc-m{border-top:0}
#mc .mc-t{display:flex;align-items:center;gap:8px;min-width:0}
#mc .mc-t img{width:26px;height:26px;object-fit:contain;flex:0 0 26px}
#mc .mc-mono{flex:0 0 26px;width:26px;height:26px;border-radius:50%;background:var(--gs);color:var(--gd);
  display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700}
#mc .mc-t span{font-size:14px;line-height:1.35;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#mc .mc-t.home span{font-weight:600}
#mc .mc-mid{display:flex;flex-direction:column;align-items:center;gap:3px;text-align:center}
#mc .mc-pill{display:inline-block;border-radius:20px;padding:1px 9px;font-size:11.5px;line-height:1.6}
#mc .mc-pill.pre{background:var(--gs);color:var(--gd)}
#mc .mc-pill.post{background:#eef1ef;color:#41514a}
#mc .mc-pill.live{background:#d92d20;color:#fff}
#mc .mc-pill.live i{display:inline-block;width:6px;height:6px;border-radius:50%;background:#fff;
  margin-inline-end:4px;vertical-align:middle;animation:mcp 1.4s infinite}
@keyframes mcp{0%,100%{opacity:1}50%{opacity:.25}}
#mc .mc-time{font-size:13px;color:var(--mut)}
#mc .mc-sc{font-size:17px;font-weight:700;letter-spacing:.5px}
#mc .mc-empty{padding:26px 14px;text-align:center;color:var(--mut);font-size:14px}
#mc .mc-side{display:flex;flex-direction:column;gap:16px}
#mc .mc-box{background:#fff;border:1px solid var(--ln);border-radius:14px;overflow:hidden}
#mc .mc-box-h{display:flex;align-items:center;justify-content:space-between;gap:8px;
  padding:10px 12px;border-bottom:1px solid var(--ln)}
#mc .mc-box-h h2{margin:0;font-size:15px;border-inline-start:3px solid var(--g);padding-inline-start:8px}
#mc .mc-box-h a{font-size:12px;color:var(--g)}
#mc .mc-news{list-style:none;margin:0;padding:6px}
#mc .mc-news li + li{border-top:1px solid #f1f3f2}
#mc .mc-news a{display:flex;gap:9px;align-items:center;padding:7px 6px;color:inherit}
#mc .mc-news a:hover b{color:var(--gd)}
#mc .mc-th{flex:0 0 84px;width:84px;height:48px;border-radius:7px;background:var(--gs);overflow:hidden}
#mc .mc-th img{width:100%;height:100%;object-fit:cover}
#mc .mc-news b{display:block;font-size:13px;font-weight:600;line-height:1.45}
#mc .mc-news small{display:block;font-size:11px;color:var(--mut)}
#mc .mc-rank{list-style:none;margin:0;padding:6px 10px}
#mc .mc-rank li + li{border-top:1px solid #f1f3f2}
#mc .mc-rank a{display:flex;gap:9px;align-items:flex-start;padding:8px 2px;font-size:13px;line-height:1.5;color:inherit}
#mc .mc-rank a:hover b{color:var(--gd)}
#mc .mc-rk{flex:0 0 20px;font-weight:700;color:var(--g);font-size:15px;line-height:1.4}
#mc .mc-rank b{font-weight:500}
@media (max-width:980px){
  .mc-grid{grid-template-columns:1fr}
  #mc .mc-side{order:2}
}
@media (max-width:620px){
  #mc .mc-m{grid-template-columns:1fr 84px 1fr;padding:8px 9px;gap:6px}
  #mc .mc-t span{font-size:13px;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;
    -webkit-box-orient:vertical;line-height:1.25}
  #mc .mc-t img{width:22px;height:22px;flex-basis:22px}
  #mc .mc-tabs{margin-inline-start:0;width:100%;justify-content:space-between}
  #mc .mc-tab{flex:1;padding:6px 0;font-size:12.5px}
  #mc .mc-sel{max-width:100%;flex:1}
  #mc .mc-day{min-width:74px;padding:6px 6px}
}
</style>
"""

SCRIPT = """
<script>
(function(){
  var r=document.getElementById('mc');
  if(!r) return;
  function show(){
    var day=r.getAttribute('data-day'), st=r.getAttribute('data-st'), lg=r.getAttribute('data-lg');
    var total=0;
    r.querySelectorAll('.mc-day-sec').forEach(function(sec){
      var isDay = sec.getAttribute('data-day')===day;
      sec.hidden=!isDay;
      if(!isDay) return;
      var dayCount=0;
      sec.querySelectorAll('.mc-lg').forEach(function(g){
        var vis=0;
        g.querySelectorAll('.mc-m').forEach(function(m){
          var ok=(st==='all'||m.getAttribute('data-state')===st);
          m.hidden=!ok; if(ok) vis++;
        });
        var hideG = vis===0 || (lg!=='all' && g.getAttribute('data-lg')!==lg);
        g.hidden=hideG;
        if(!hideG) dayCount+=vis;
      });
      total+=dayCount;
      var em=sec.querySelector('.mc-empty'); if(em) em.hidden = dayCount>0;
    });
    var c=r.querySelector('.mc-count'); if(c) c.textContent=c.getAttribute('data-tpl').replace('%n',total);
  }
  r.querySelectorAll('.mc-tab').forEach(function(b){
    b.addEventListener('click',function(){
      r.querySelectorAll('.mc-tab').forEach(function(x){x.classList.remove('on')});
      b.classList.add('on'); r.setAttribute('data-st',b.getAttribute('data-st')); show();
    });
  });
  r.querySelectorAll('.mc-day').forEach(function(b){
    b.addEventListener('click',function(){
      r.querySelectorAll('.mc-day').forEach(function(x){x.classList.remove('on')});
      b.classList.add('on'); r.setAttribute('data-day',b.getAttribute('data-day')); show();
    });
  });
  var s=r.querySelector('.mc-sel');
  if(s) s.addEventListener('change',function(){ r.setAttribute('data-lg',s.value); show(); });
  show();
})();
</script>
"""


def match_row(m, site, is_en, idx):
    home = (m["home_en"] if is_en else m["home"]) or m["home"] or m["home_en"]
    away = (m["away_en"] if is_en else m["away"]) or m["away"] or m["away_en"]
    hc, ac = crest(site, m.get("home_id")), crest(site, m.get("away_id"))
    hc = ('<img src="%s" alt="" loading="lazy" width="26" height="26">' % hc) if hc else monogram(home)
    ac = ('<img src="%s" alt="" loading="lazy" width="26" height="26">' % ac) if ac else monogram(away)
    if m["state"] == "post":
        pill = '<span class="mc-pill post">%s</span>' % ("FT" if is_en else u"انتهت")
        mid = '<span class="mc-sc">%s - %s</span>' % (esc(m.get("home_score")), esc(m.get("away_score")))
    elif m["state"] == "in":
        pill = '<span class="mc-pill live"><i></i>%s</span>' % ("LIVE" if is_en else u"مباشر")
        mid = ('<span class="mc-sc">%s - %s</span><span class="mc-time">%s</span>'
               % (esc(m.get("home_score") if m.get("home_score") is not None else 0),
                  esc(m.get("away_score") if m.get("away_score") is not None else 0),
                  esc(m.get("clock") or m.get("detail") or "")))
    else:
        pill = '<span class="mc-pill pre">%s</span>' % ("Not started" if is_en else u"لم تبدأ")
        mid = '<span class="mc-time">%s</span>' % clock(m["dt"], is_en)
    href = ""
    for key in (("reports", "matches") if m["state"] == "post" else ("matches",)):
        href = idx.get(key, {}).get(m["id"], "")
        if href:
            break
    if not href:
        cands = m.get("league_pages") or []
        if is_en:
            cands = [c.replace("/leagues/", "/en/leagues/").replace("/countries/", "/en/countries/") for c in cands]
        href = first_page(site, cands)
    if is_en and href and not href.startswith("/en/") and not href.startswith("/assets/"):
        href = "/en" + href
    if href:
        return ('<a class="mc-m" data-state="%s" href="%s" title="%s">'
                '<span class="mc-t home"><span>%s</span>%s</span>'
                '<span class="mc-mid">%s%s</span>'
                '<span class="mc-t away">%s<span>%s</span></span></a>'
                % (m["state"], esc(href), esc("%s - %s" % (home, away)),
                   esc(home), hc, pill, mid, ac, esc(away)))
    return ('<div class="mc-m" data-state="%s">'
            '<span class="mc-t home"><span>%s</span>%s</span>'
            '<span class="mc-mid">%s%s</span>'
            '<span class="mc-t away">%s<span>%s</span></span></div>'
            % (m["state"], esc(home), hc, pill, mid, ac, esc(away)))


def day_section(day, rows, site, is_en, idx, first):
    groups = {}
    for m in rows:
        groups.setdefault(m["league"], []).append(m)
    out = ['<section class="mc-day-sec" data-day="%s"%s>' % (day.isoformat(), "" if first else " hidden")]
    if not groups:
        out.append('<p class="mc-empty">%s</p>'
                   % ("No matches in the competitions we cover on this day."
                      if is_en else u"لا توجد مباريات في البطولات التي نتابعها في هذا اليوم."))
    for slug in sorted(groups, key=lambda k: groups[k][0]["order"]):
        ms = groups[slug]
        name = (ms[0]["league_en"] if is_en else ms[0]["league_ar"])
        base = "/en" if is_en else ""
        cands = ms[0].get("league_pages") or ["/leagues/%s/" % ms[0]["league_slug"]]
        if is_en:
            cands = [c.replace("/leagues/", "/en/leagues/").replace("/countries/", "/en/countries/") for c in cands]
        lg_href = first_page(site, cands)
        if is_en and not lg_href.startswith("/en/"):
            lg_href = "/en" + lg_href
        nav = ('<nav><a href="%s/news/">%s</a><a href="%s/videos/">%s</a><a href="%s">%s</a></nav>'
               % (base, "News" if is_en else u"اخبار", base, "Video" if is_en else u"فيديو",
                  lg_href, "Table" if is_en else u"ترتيب"))
        rows_html = "".join(match_row(m, site, is_en, idx) for m in ms)
        out.append('<div class="mc-lg" data-lg="%s"><div class="mc-lg-h"><h3>%s</h3>%s</div>%s</div>'
                   % (esc(slug), esc(name), nav, rows_html))
    out.append("</section>")
    return "".join(out)


def build_main(old_main, site, by_day, days, today, is_en, idx):
    m = re.search(r'<div class="crumbs">.*?</div>', old_main, re.S)
    crumbs = m.group(0) if m else ""
    m = re.search(r"<h1[^>]*>.*?</h1>", old_main, re.S)
    h1 = m.group(0) if m else ""
    lead, ql = "", ""
    ql_key = "Quick links" if is_en else u"روابط سريعة"
    for para in re.finditer(r'<p class="meta">.*?</p>', old_main, re.S):
        if ql_key in para.group(0):
            ql = para.group(0)
        elif not lead and "<a " not in para.group(0):
            lead = para.group(0)
    tail_at = None
    for markers in ((u"ملخص مباريات اليوم", "matches summary", "Today's matches summary"),
                    (u"أسئلة شائعة", "Frequently asked")):
        for mk in markers:
            i = old_main.find(mk)
            if i > 0:
                start = max(old_main.rfind('<div class="panel"', 0, i),
                            old_main.rfind('<section class="panel"', 0, i))
                if start > 0:
                    tail_at = start
                    break
        if tail_at:
            break
    tail = old_main[tail_at:].strip() if tail_at else ""
    tail = re.sub(r"^\s*</div>", "", tail).strip()
    if tail.endswith("</div>"):
        tail = tail[:-6].rstrip()

    tabs = ([(u"الكل", "all"), (u"مباشر", "in"), (u"انتهت", "post"), (u"لم تبدأ", "pre")] if not is_en
            else [("All", "all"), ("Live", "in"), ("Finished", "post"), ("Not started", "pre")])
    days_html = "".join(
        '<button class="mc-day%s" type="button" data-day="%s"><b>%s</b><small>%s</small></button>'
        % (" on" if d == today else "", d.isoformat(), esc(day_label(d, today, is_en)[0]),
           esc(day_label(d, today, is_en)[1])) for d in days)
    present = []
    for d in days:
        for m2 in by_day.get(d, []):
            if m2["league"] not in present:
                present.append(m2["league"])
    order_of = dict([(s, o) for (s, _a, _e, _sl, o) in LEAGUES] + [(s, o) for (s, _a, o, _c) in ARAB])
    label_of = dict([(s, (a, e)) for (s, a, e, _sl, _o) in LEAGUES]
                    + [(s, (a, ARAB_EN.get(s, a))) for (s, a, _o, _c) in ARAB])
    opts = ['<option value="all">%s</option>' % ("All competitions" if is_en else u"كل البطولات")]
    for slug in sorted(present, key=lambda s: order_of.get(s, 99)):
        lbl = label_of.get(slug, (slug, slug))[1 if is_en else 0]
        opts.append('<option value="%s">%s</option>' % (esc(slug), esc(lbl)))
    sections = "".join(day_section(d, by_day.get(d, []), site, is_en, idx, d == today) for d in days)
    count_tpl = "N matches" if is_en else u"%n مباراة"
    grid = ('<div class="mc-grid" id="mc" data-day="%s" data-st="all" data-lg="all"><div class="mc-card">'
            '<div class="mc-days">%s</div>'
            '<div class="mc-filters"><select class="mc-sel" aria-label="%s">%s</select>'
            '<span class="mc-tz">%s %s</span>'
            '<div class="mc-tabs">%s</div></div>'
            '%s</div>%s</div>'
            % (today.isoformat(), days_html, "Competition" if is_en else u"البطولة", "".join(opts),
               "Time" if is_en else u"التوقيت", cairo_offset(),
               "".join('<button class="mc-tab%s" type="button" data-st="%s">%s</button>'
                       % (" on" if st == "all" else "", st, esc(lbl)) for lbl, st in tabs),
               sections, sidebar(site, is_en)))
    shown = len(by_day.get(today, []))
    top = ('<div class="mc-top"><h2>%s</h2><p class="mc-count" data-tpl="%s">%s</p></div>'
           % ("Match center" if is_en else u"مركز المباريات", esc(count_tpl),
              (("%d matches" % shown) if is_en else (u"%d مباراة" % shown))))
    return ('<div class="wrap">%s%s%s%s<div class="mc-wrap">%s%s</div>%s%s</div>'
            % (crumbs, h1, lead, ql, top, grid, STYLE + SCRIPT, tail))


def patch(path, site, by_day, days, today, is_en, idx):
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return False
    m = re.search(r"<main[^>]*>", src)
    e = src.find("</main>")
    if not m or e < 0:
        return False
    old = src[m.end():e]
    if 'class="wrap"' not in old:
        return False
    new = build_main(old, site, by_day, days, today, is_en, idx)
    if not new:
        return False
    io.open(path, "w", encoding="utf-8").write(src[:m.end()] + new + src[e:])
    return True


def main():
    site = "site"
    if not os.path.isdir(site):
        print("matchcenter: site/ not found, skipped")
        return
    today = cairo_dt(datetime.now(timezone.utc).isoformat()).date()
    days = [today + timedelta(days=n) for n in DAY_SPAN]
    arab_doc = load_arab(["arab-leagues.json", os.path.join("..", "arab-leagues.json"),
                          os.path.join(site, "..", "arab-leagues.json")])
    idx = {"matches": page_index(site, "matches"), "reports": page_index(site, "reports")}
    jobs = (("matches/index.html", False, True), ("en/matches/index.html", True, False))
    done = 0
    total = 0
    for rel, is_en, want_arab in jobs:
        by_day = collect(days, arab_doc, want_arab)
        total = sum(len(v) for v in by_day.values())
        if not total:
            print("matchcenter: no feed data, pages left untouched")
            return
        if patch(os.path.join(site, rel), site, by_day, days, today, is_en, idx):
            done += 1
    print("matchcenter: %d matches over %d days, pages rebuilt %d, arab comps %d"
          % (total, len(days), done, len((arab_doc or {}).get("competitions") or [])))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("matchcenter: skipped (%s)" % exc)
