# -*- coding: utf-8 -*-
"""Keyword blog + match summaries for goalzy.kw4s.com (single-file build patch).

Runs after arab.py in the build (see .github/workflows/goalzy.yml):

  * /summaries/  - the "ملخص المباريات" hub, plus a dated page per day
    /summaries/YYYY-MM-DD/ for every day we still hold results for.
  * three evergreen blog articles rebuilt from the site's own tables:
    ترتيب الدوريات / الفرق الكبيرة / أقوى هجوم وأقوى دفاع.
  * the "ملخص المباريات" entry in the Arabic nav on every built page.
  * sitemap entries for all of the above (IndexNow runs later on the sitemap).

Real data only: tables come from the pages goalzy.py just built, finished
matches from the public ESPN feed the site already uses. Never raises, so a
build can never fail because of this patch.
"""
import datetime
import io
import json
import os
import re
import sys
import time
import traceback
from urllib import request as _rq

import io
import json
import os
import re
from urllib import request as _rq

BASE = "https://goalzy.kw4s.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
          "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ar_count(n, one, two, few, many):
    """Arabic count phrase: ar_count(7, 'مباراة واحدة', 'مباراتان', 'مباريات', 'مباراة')."""
    n = abs(int(n))
    if n == 1:
        return one
    if n == 2:
        return two
    if 3 <= n % 100 <= 10:
        return "%d %s" % (n, few)
    return "%d %s" % (n, many)


def ar_date(y, m, d):
    """2026-12-06 -> الأحد 6 ديسمبر 2026"""
    import datetime
    dt = datetime.date(y, m, d)
    return "%s %d %s %d" % (DAYS[dt.weekday()], d, MONTHS[m - 1], y)


def fetch(url, tries=3, timeout=25):
    for i in range(tries):
        try:
            req = _rq.Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/html,*/*"})
            with _rq.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if i == tries - 1:
                return None
            import time as _t
            _t.sleep(2 + 3 * i)
    return None


def shell_parts(site):
    """Chrome (head, tail) from an existing built page, like arab.py does."""
    for rel in ("standings/index.html", "matches/index.html", "index.html"):
        p = os.path.join(site, rel)
        if os.path.isfile(p):
            s = io.open(p, encoding="utf-8").read()
            m = re.search(r"<main[^>]*>", s)
            e = s.find("</main>")
            if m and e > m.start():
                return s[:m.start()], s[e + 7:]
    return None, None


def _strip_alts(head):
    head = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*"\s*/?>\s*', "", head)
    return head


def page_html(head, tail, title, crumbs, body, url, desc, jsonld="", alts=True):
    head = _strip_alts(head)
    head = re.sub(r"<title>[^<]*</title>", "<title>%s</title>" % esc(title), head, count=1)
    head = re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>',
                  '<link rel="canonical" href="%s">' % url, head, count=1)
    for pat in (r'(<meta name="description" content=")[^"]*(")',
                r'(<meta name="desc" content=")[^"]*(")',
                r'(<meta property="og:description" content=")[^"]*(")',
                r'(<meta property="og:title" content=")[^"]*(")',
                r'(<meta property="og:url" content=")[^"]*(")'):
        val = {"description": desc, "desc": desc, "og:description": desc,
               "og:title": title, "og:url": url}
        key = re.search(r'(?:name|property)="([^"]+)"', pat).group(1)
        head = re.sub(pat, lambda m, v=val[key]: m.group(1) + esc(v) + m.group(2), head, count=1)
    if alts:
        head = head.replace("</head>", (
            '<link rel="alternate" hreflang="ar" href="%s">'
            '<link rel="alternate" hreflang="x-default" href="%s">') % (url, url) + "</head>", 1)
    if jsonld:
        head = head.replace("</head>", jsonld + "</head>", 1)
    return (head + '<main><div class="wrap">' + '<div class="crumbs">%s</div>' % crumbs
            + body + "</div></main>" + tail)


def ld(obj):
    return ('<script type="application/ld+json">%s</script>'
            % json.dumps(obj, ensure_ascii=False).replace("</", "<\\/"))


def article_ld(title, desc, url, published, modified, section, cover, words):
    return ld({"@context": "https://schema.org", "@type": "Article",
               "headline": title, "description": desc, "inLanguage": "ar",
               "datePublished": published, "dateModified": modified,
               "articleSection": section, "wordCount": words,
               "image": BASE + cover, "mainEntityOfPage": {"@type": "WebPage", "@id": url},
               "author": {"@type": "Organization", "name": "Goalzy — جولزي", "url": BASE + "/"},
               "publisher": {"@type": "Organization", "name": "Goalzy — جولزي",
                             "logo": {"@type": "ImageObject", "url": BASE + "/assets/favicon.svg"}},
               "isAccessibleForFree": True})


def crumbs_ld(items):
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList",
               "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                   for i, (n, u) in enumerate(items)]})


def add_nav(site, link, marker, style=""):
    """Adds one nav entry to every Arabic page, keeping the nav markup intact."""
    n = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, site).replace(os.sep, "/")
            if rel == "en" or rel.startswith("en/"):
                continue
            try:
                s = io.open(p, encoding="utf-8").read()
            except Exception:
                continue
            if marker in s or 'class="nav"' not in s:
                continue
            s2 = re.sub(r'(<a href="/matches/"[^>]*>[^<]*</a>)', lambda m: m.group(1) + link, s, count=1)
            if s2 == s:
                s2 = re.sub(r'(<nav class="nav">)', lambda m: m.group(1) + link, s, count=1)
            if style and "</head>" in s2 and "nav a[href=\"/summaries/\"]" not in s2:
                s2 = s2.replace("</head>", style + "</head>", 1)
            if s2 != s:
                io.open(p, "w", encoding="utf-8").write(s2)
                n += 1
    return n


def add_sitemap(site, urls):
    p = os.path.join(site, "sitemap.xml")
    if not os.path.isfile(p) or not urls:
        return 0
    try:
        s = io.open(p, encoding="utf-8").read()
    except Exception:
        return 0
    today = __import__("time").strftime("%Y-%m-%d")
    missing = [u for u in urls if u not in s]
    if not missing:
        return 0
    add = "".join('<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>daily</changefreq>'
                  '<priority>0.6</priority></url>' % (u, today) for u in missing)
    if "</urlset>" in s:
        s = s.replace("</urlset>", add + "</urlset>", 1)
    else:
        s = s.rstrip() + add
    io.open(p, "w", encoding="utf-8").write(s)
    return len(missing)


def cover(site, slug, line1, line2, hue):
    """A simple Goalzy-style SVG cover, same palette idea as the existing ones."""
    d = os.path.join(site, "assets", "covers")
    os.makedirs(d, exist_ok=True)
    rel = "/assets/covers/kw-%s.svg" % slug
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" width="800" height="450" '
           'role="img" aria-label="%s" font-family="Cairo,Tahoma,Arial,sans-serif">'
           '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           '<stop offset="0" stop-color="hsl(%d,60%%,26%%)"/>'
           '<stop offset="1" stop-color="hsl(%d,55%%,11%%)"/></linearGradient>'
           '<pattern id="p" width="70" height="70" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(-13)"><path d="M0 35h70" stroke="#fff" stroke-opacity="0.06" '
           'stroke-width="16"/></pattern></defs>'
           '<rect width="800" height="450" fill="url(#g)"/><rect width="800" height="450" fill="url(#p)"/>'
           '<circle cx="660" cy="110" r="140" fill="none" stroke="hsl(%d,70%%,60%%)" '
           'stroke-opacity="0.25" stroke-width="3"/>'
           '<text x="400" y="205" text-anchor="middle" font-size="44" font-weight="bold" fill="#fff">%s</text>'
           '<text x="400" y="265" text-anchor="middle" font-size="26" fill="#d9e6df">%s</text>'
           '<text x="400" y="330" text-anchor="middle" font-size="20" fill="#8fb3a4">Goalzy — جولزي</text>'
           '</svg>') % (esc(line1), hue, hue, (hue + 150) % 360, esc(line1), esc(line2))
    io.open(os.path.join(d, "kw-%s.svg" % slug), "w", encoding="utf-8").write(svg)
    return rel


def text_words(html):
    t = re.sub(r"<[^>]+>", " ", html or "")
    t = re.sub(r"\s+", " ", t).strip()
    return len(t.split())

import datetime
import io
import json
import os
import re


EXTRA = {"egy.1": {"ar": "الدوري المصري الممتاز", "slug": "egyptian-league", "en": "Egyptian Premier League"}}


def leagues(site):
    """ESPN code -> {ar, slug, en}, from the map the site already ships."""
    p = os.path.join(site, "assets", "gz.js")
    out = {}
    try:
        s = io.open(p, encoding="utf-8").read()
        m = re.search(r"window\.GZ=(\{.*?\});?\s*$", s, re.S)
        if m:
            out = json.loads(m.group(1)).get("leagues") or {}
    except Exception:
        out = {}
    return out


def _cells(row):
    out = []
    for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S):
        out.append(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip())
    return out


def _table(html):
    rows = []
    for m in re.finditer(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        tr = m.group(0)
        tid = re.search(r'data-tid="(\d+)"', tr)
        cells = _cells(tr)
        if len(cells) < 10 or not cells[0].isdigit():
            continue
        link = re.search(r'<a href="/teams/([^/"]+)/"[^>]*>([^<]+)</a>', tr)
        if not link:
            continue
        num = lambda i: int(re.sub(r"[^0-9-]", "", cells[i]) or 0)
        rows.append({"rank": num(0), "slug": link.group(1), "name": link.group(2),
                     "tid": tid.group(1) if tid else "", "p": num(2), "w": num(3), "d": num(4),
                     "l": num(5), "gf": num(6), "ga": num(7), "gd": num(8), "pts": num(9)})
    return rows


def standings(site):
    """{league slug: {name, code, rows}} and {espn team id: row}, from the built pages.

    The league pages carry the complete table (the standings hub shows the top
    of each), so they are the primary source; the hub is the fallback.
    """
    tables, teams = {}, {}

    def add(slug, name, code, rows):
        if not rows:
            return
        cur = tables.setdefault(slug, {"name": name, "code": code, "rows": []})
        seen = {r["slug"] for r in cur["rows"]}
        rows = [r for r in rows if r["slug"] not in seen]
        cur["rows"].extend(rows)
        if not cur["name"]:
            cur["name"] = name
        if not cur["code"]:
            cur["code"] = code
        for r in rows:
            if r["tid"]:
                teams.setdefault(r["tid"], r)

    ldir = os.path.join(site, "leagues")
    if os.path.isdir(ldir):
        for slug in sorted(os.listdir(ldir)):
            p = os.path.join(ldir, slug, "index.html")
            if not os.path.isfile(p):
                continue
            s = io.open(p, encoding="utf-8").read()
            t = re.search(r'<table class="standings"([^>]*)>(.*?)</table>', s, re.S)
            if not t:
                continue
            code = (re.search(r'data-live-standings="([^"]+)"', t.group(1)) or [None, ""])[1]
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
            name = re.sub(r"<[^>]+>", "", h1.group(1)).split(":")[0].strip() if h1 else ""
            add(slug, name, code, _table(t.group(2)))

    p = os.path.join(site, "standings", "index.html")
    if os.path.isfile(p):
        s = io.open(p, encoding="utf-8").read()
        for m in re.finditer(r'<section class="panel"[^>]*>(.*?)(?=<section class="panel"|</main>)', s, re.S):
            block = m.group(1)
            h = re.search(r'<h2[^>]*>\s*<a href="/leagues/([^/"]+)/">([^<]+)</a>', block)
            t = re.search(r'<table class="standings"[^>]*>(.*?)</table>', block, re.S)
            if not h or not t:
                continue
            name = re.sub(r"^ترتيب\s+", "", h.group(2)).strip()
            add(h.group(1), name, "", _table(t.group(1)))
    return tables, teams


def _club_slug(team):
    for l in team.get("links") or []:
        if "clubhouse" in (l.get("rel") or []):
            m = re.search(r"/id/\d+/([^/?#]+)", l.get("href") or "")
            if m:
                return m.group(1)
    return ""


def _cairo_date(iso):
    try:
        dt = datetime.datetime.strptime(iso, "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
    except Exception:
        try:
            dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        except Exception:
            return ""
    try:
        from zoneinfo import ZoneInfo
        dt = dt.astimezone(ZoneInfo("Africa/Cairo"))
    except Exception:
        dt = dt + datetime.timedelta(hours=2)
    return dt.strftime("%Y-%m-%d")


def _scorers(comp, home_tid):
    out = []
    for d in comp.get("details") or []:
        if not d.get("scoringPlay"):
            continue
        who = (d.get("athletesInvolved") or [{}])[0].get("displayName") or ""
        if not who:
            continue
        note = "هدف عكسي" if d.get("ownGoal") else ("ركلة جزاء" if d.get("penaltyKick") else "")
        out.append({"side": "home" if str((d.get("team") or {}).get("id")) == str(home_tid) else "away",
                    "name": who, "min": (d.get("clock") or {}).get("displayValue") or "", "note": note})
    return out


def _day_matches(code, info, ymd, teams):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s" % (code, ymd))
    raw = fetch(url, tries=2, timeout=15)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        return []
    out = []
    for ev in data.get("events") or []:
        st = ((ev.get("status") or {}).get("type") or {})
        if not st.get("completed"):
            continue
        comp = (ev.get("competitions") or [{}])[0]
        sides = {c.get("homeAway"): c for c in comp.get("competitors") or []}
        if "home" not in sides or "away" not in sides:
            continue
        h, a = sides["home"], sides["away"]
        tid_h, tid_a = str((h.get("team") or {}).get("id") or ""), str((a.get("team") or {}).get("id") or "")
        row_h, row_a = teams.get(tid_h), teams.get(tid_a)
        name_h = (row_h or {}).get("name") or (h.get("team") or {}).get("displayName") or ""
        name_a = (row_a or {}).get("name") or (a.get("team") or {}).get("displayName") or ""
        slug_h = (row_h or {}).get("slug") or _club_slug(h.get("team") or {})
        slug_a = (row_a or {}).get("slug") or _club_slug(a.get("team") or {})
        try:
            hs, as_ = int(h.get("score")), int(a.get("score"))
        except Exception:
            continue
        out.append({"code": code, "lg": info["ar"], "slug": info["slug"], "eid": str(ev.get("id") or ""),
                    "utc": ev.get("date") or "", "date": _cairo_date(ev.get("date") or ""),
                    "home": {"name": name_h, "slug": slug_h}, "away": {"name": name_a, "slug": slug_a},
                    "hs": hs, "as": as_, "scorers": _scorers(comp, tid_h)})
    return out


def store_path(site):
    root = os.path.dirname(os.path.abspath(site.rstrip("/")))
    return os.path.join(root, "data", "kwsum", "store.json")


def load_store(site):
    p = store_path(site)
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except Exception:
        return {"dates": {}}


def save_store(site, st):
    p = store_path(site)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, "w", encoding="utf-8").write(json.dumps(st, ensure_ascii=False, indent=0))


def collect(site, st, teams, days=3):
    """Fetches the last few UTC days of finished matches and merges them into the store."""
    lg = leagues(site)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    added = 0
    for code in list(lg.keys()):
        for back in range(days):
            ymd = (today - datetime.timedelta(days=back)).strftime("%Y%m%d")
            for m in _day_matches(code, lg[code], ymd, teams):
                if not m["date"] or not m["eid"]:
                    continue
                bucket = st["dates"].setdefault(m["date"], [])
                if any(x["code"] == m["code"] and x["eid"] == m["eid"] for x in bucket):
                    continue
                bucket.append(m)
                added += 1
    st["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    keep = sorted(st["dates"].keys())[-30:]
    st["dates"] = {k: st["dates"][k] for k in keep}
    for k in st["dates"]:
        st["dates"][k].sort(key=lambda x: (x.get("utc") or "", x.get("lg") or ""))
    return added

import io
import os
import re


MAIN = ["premier-league", "la-liga", "serie-a", "bundesliga", "ligue-1", "saudi-league", "egyptian-league"]
BIG_CLUBS = [
    ("premier-league", ["أرسنال", "مانشستر سيتي", "ليفربول", "مانشستر يونايتد", "تشيلسي"]),
    ("la-liga", ["برشلونة", "ريال مدريد", "أتلتيكو مدريد"]),
    ("serie-a", ["إنتر ميلان", "ميلان", "يوفنتوس"]),
    ("bundesliga", ["بايرن ميونخ", "بوروسيا دورتموند"]),
    ("ligue-1", ["باريس سان جيرمان", "مارسيليا"]),
    ("saudi-league", ["الهلال", "النصر", "الاتحاد", "الأهلي"]),
    ("egyptian-league", ["الأهلي المصري", "الزمالك"]),
]


def ltr(txt):
    """Isolates Latin/digit runs so scores and signed numbers are not reordered in RTL."""
    return '<bdi dir="ltr">%s</bdi>' % txt


def team_link(row):
    return '<a href="/teams/%s/">%s</a>' % (row["slug"], esc(row["name"]))


def _order(slugs):
    return sorted(slugs, key=lambda s: (MAIN.index(s) if s in MAIN else 99, s))


def _match_cell(site, m):
    label = "%s ضد %s" % (esc(m["home"]["name"]), esc(m["away"]["name"]))
    url = "/matches/%s-%s/" % (m["slug"], m["eid"])
    if os.path.isfile(os.path.join(site, url.strip("/"), "index.html")):
        return '<a href="%s">%s</a>' % (url, label)
    return label


def _goals_cell(m):
    parts = []
    for side in ("home", "away"):
        sc = [s for s in m.get("scorers") or [] if s["side"] == side]
        if not sc:
            continue
        txt = "، ".join("%s %s%s" % (esc(s["name"]), esc(s["min"]),
                                     (" (%s)" % s["note"]) if s.get("note") else "") for s in sc)
        parts.append("%s: %s" % (esc(m[side]["name"]), txt))
    return "<br>".join(parts) if parts else "—"


def _league_block(site, lg, ms):
    rows = []
    for m in ms:
        rows.append("<tr><td style=\"text-align:right\">%s</td><td><b>%s</b></td>"
                    "<td style=\"text-align:right;font-size:13px\">%s</td></tr>"
                    % (_match_cell(site, m), ltr("%d - %d" % (m["hs"], m["as"])), _goals_cell(m)))
    head = ("<tr><th style=\"text-align:right\">المباراة</th><th>النتيجة</th>"
            "<th style=\"text-align:right\">أهداف المباراة</th></tr>")
    return ('<section class="panel" style="margin-bottom:14px"><h3 style="margin:0 0 10px;font-size:17px">'
            '<a href="/leagues/%s/">%s</a> <span class="meta">— %s</span></h3>'
            '<div class="table-wrap"><table class="standings"><thead>%s</thead><tbody>%s</tbody></table></div>'
            '</section>') % (ms[0]["slug"], esc(ms[0]["lg"]),
                             ar_count(len(ms), "مباراة واحدة", "مباراتان", "مباريات", "مباراة"),
                             head, "".join(rows))


def day_block(site, date, matches, single=False):
    by = {}
    for m in matches:
        by.setdefault(m["slug"], []).append(m)
    out = []
    for slug in _order(list(by)):
        out.append(_league_block(site, slug, by[slug]))
    total = len(matches)
    leagues = len(by)
    label = ar_date(*[int(x) for x in date.split("-")])
    head = ""
    if not single:
        head = ('<div class="section-head" style="margin-top:22px"><h2 style="margin:0;font-size:19px">'
                'ملخص مباريات %s</h2><a class="meta" href="/summaries/%s/">كل ملخصات هذا اليوم ←</a></div>'
                % (label, date))
    summary = ('<p class="meta">%s انتهت في %s — النتائج النهائية وأهداف كل مباراة بدقائقها.</p>'
               % (ar_count(total, "مباراة واحدة", "مباراتان", "مباريات", "مباراة"),
                  ar_count(leagues, "دوري واحد", "دوريين", "دوريات", "دوري")))
    return head + summary + "".join(out)


def write_summaries(site, head, tail, store, keep=14):
    dates = sorted([d for d in store.get("dates", {}) if store["dates"][d]])[-keep:]
    if not dates:
        return [], 0
    urls = [BASE + "/summaries/"]
    for d in dates:
        urls.append(BASE + "/summaries/%s/" % d)
    # dated pages
    for i, d in enumerate(dates):
        label = ar_date(*[int(x) for x in d.split("-")])
        nav = []
        if i > 0:
            nav.append('<a href="/summaries/%s/">ملخصات %s ←</a>' % (dates[i - 1], ar_date(*[int(x) for x in dates[i - 1].split("-")])))
        if i < len(dates) - 1:
            nav.append('<a href="/summaries/%s/">ملخصات %s →</a>' % (dates[i + 1], ar_date(*[int(x) for x in dates[i + 1].split("-")])))
        body = ('<div class="section-head" style="margin-top:0"><h1 style="margin:0;font-size:22px">'
                'ملخص مباريات %s</h1></div>' % label
                + day_block(site, d, store["dates"][d], single=True)
                + '<div class="share">%s</div>' % "".join(nav)
                + '<div class="panel" style="margin-top:18px"><h3>اقرأ أيضًا</h3><ul>'
                  '<li><a href="/summaries/">كل ملخصات المباريات</a></li>'
                  '<li><a href="/matches/">مباريات اليوم ومواعيدها بتوقيت القاهرة</a></li>'
                  '<li><a href="/standings/">ترتيب الدوريات</a></li></ul></div>')
        title = "ملخص مباريات %s: النتائج والأهداف | Goalzy" % label
        desc = ("نتائج مباريات %s في الدوريات التي نغطيها وأهداف كل مباراة بدقائقها، "
                "من بيانات ESPN العامة، مع روابط جدول كل دوري." % label)
        url = BASE + "/summaries/%s/" % d
        ld = crumbs_ld([("الرئيسية", BASE + "/"), ("ملخص المباريات", BASE + "/summaries/"),
                          (label, url)])
        html = page_html(head, tail, title,
                           '<a href="/">الرئيسية</a> / <a href="/summaries/">ملخص المباريات</a> / %s' % label,
                           body, url, desc, jsonld=ld)
        p = os.path.join(site, "summaries", d)
        os.makedirs(p, exist_ok=True)
        io.open(os.path.join(p, "index.html"), "w", encoding="utf-8").write(html)
    # hub
    body = ('<div class="section-head" style="margin-top:0"><h1 style="margin:0;font-size:22px">'
            'ملخص المباريات: النتائج والأهداف</h1></div>'
            '<p class="meta">ملخص كل مباراة انتهت في الدوريات التي نغطيها: النتيجة النهائية، وأهداف '
            'المباراة بأسماء أصحابها ودقائق التسجيل، مع رابط جدول الدوري ومواعيد المباريات القادمة. '
            'البيانات من ESPN العامة، وتُحدَّث مع كل بناء جديد للموقع.</p>'
            '<p class="meta">روابط سريعة: <a href="/matches/">مباريات اليوم</a> · '
            '<a href="/live/">النتائج المباشرة</a> · <a href="/standings/">ترتيب الدوريات</a> · '
            '<a href="/blog/">المدونة</a></p>')
    import datetime
    try:
        from zoneinfo import ZoneInfo
        today = datetime.datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d")
    except Exception:
        today = datetime.datetime.now().strftime("%Y-%m-%d")
    if not store.get("dates", {}).get(today):
        body += ('<p class="meta">لم تُنهَ أي مباراة اليوم بعد — تابع '
                 '<a href="/matches/">مواعيد مباريات اليوم</a> و<a href="/live/">النتائج المباشرة</a>، '
                 'وسيظهر ملخص كل مباراة هنا بعد صافرة النهاية.</p>')
    for d in reversed(dates):
        body += day_block(site, d, store["dates"][d])
    body += ('<div class="panel" style="margin-top:18px"><h3>كيف نكتب الملخصات؟</h3>'
             '<p style="margin:0;line-height:1.9">النتائج والأهداف مأخوذة كما هي من بيانات ESPN العامة '
             'التي يعتمد عليها الموقع في الجداول والنتائج. لا نضيف توقعات ولا إحصاءات غير متاحة لنا، '
             'ولا نستضيف أي فيديو؛ مشاهدة المباريات عبر القنوات وأصحاب الحقوق، وراجع '
             '<a href="/where-to-watch/">أين تشاهد المباريات</a>.</p></div>')
    title = "ملخص المباريات: نتائج المباريات وأهدافها بالتفصيل | Goalzy"
    desc = ("ملخصات مباريات اليوم وأمس في الدوريات الأوروبية والعربية: النتيجة النهائية وأهداف "
            "المباراة ودقائق التسجيل، من بيانات ESPN العامة.")
    url = BASE + "/summaries/"
    ld = crumbs_ld([("الرئيسية", BASE + "/"), ("ملخص المباريات", url)])
    html = page_html(head, tail, title, '<a href="/">الرئيسية</a> / ملخص المباريات',
                       body, url, desc, jsonld=ld)
    p = os.path.join(site, "summaries")
    os.makedirs(p, exist_ok=True)
    io.open(os.path.join(p, "index.html"), "w", encoding="utf-8").write(html)
    return urls, len(dates)


def _num_phrase(n):
    if n == 0:
        return "المتصدر والمطاردة متساويان في النقاط"
    if n == 1:
        return "الفارق نقطة واحدة بين المتصدر والمطاردة"
    if n == 2:
        return "الفارق نقطتان بين المتصدر والمطاردة"
    return "الفارق %d نقاط بين المتصدر والمطاردة" % n


def _pts(n):
    return ar_count(n, "نقطة واحدة", "نقطتان", "نقاط", "نقطة")


def _goals(n):
    return ar_count(n, "هدف واحد", "هدفين", "أهداف", "هدفًا")


def _top_table(rows, n=5):
    head = ('<tr><th>#</th><th style="text-align:right">الفريق</th><th>لعب</th><th>له</th>'
            '<th>عليه</th><th>الفرق</th><th>النقاط</th></tr>')
    body = "".join(
        '<tr><td>%d</td><td class="tm">%s</td><td>%d</td><td>%d</td><td>%d</td><td>%s</td><td><b>%d</b></td></tr>'
        % (r["rank"], team_link(r), r["p"], r["gf"], r["ga"], ltr("%+d" % r["gd"]), r["pts"]) for r in rows[:n])
    return ('<div class="table-wrap"><table class="standings"><thead>%s</thead><tbody>%s</tbody></table></div>'
            % (head, body))


def _intro(tables):
    n = len([s for s in MAIN if s in tables])
    return ('<p>هذه الصفحة تُبنى آليًا من جداول الترتيب المنشورة على Goalzy نفسها، لا من تقديرات '
            'ولا من أرقام محفوظة قديمة. نقرأ هنا %d دوريات في كل بناء جديد: من يتصدر، وبكم نقطة، '
            'ومن يطارده، وأين يقف كل فريق هجوميًا ودفاعيًا. الأرقام كلها بعد المباريات المُلعبة حتى '
            'لحظة آخر بناء، ويمكنك مقارنتها مباشرة بصفحة <a href="/standings/">ترتيب الدوريات</a> '
            'وبصفحة كل دوري على حدة.</p>' % n)


def body_roundup(site, tables):
    out = [_intro(tables)]
    for slug in MAIN:
        t = tables.get(slug)
        if not t or len(t["rows"]) < 4:
            continue
        rows = sorted(t["rows"], key=lambda r: r["rank"])
        a, b, c = rows[0], rows[1], rows[2]
        out.append("<h2>ترتيب %s</h2>" % esc(t["name"]))
        out.append(
            '<p>%s في الصدارة برصيد <b>%s</b> بعد %s (%d فوز، %d تعادل، %d خسارة)، '
            'ويليه %s بـ%s، ثم %s في المركز الثالث بـ%s. %s.</p>'
            % (team_link(a), _pts(a["pts"]), ar_count(a["p"], "مباراة واحدة", "مباراتين", "مباريات", "مباراة"),
               a["w"], a["d"], a["l"], team_link(b), _pts(b["pts"]),
               team_link(c), _pts(c["pts"]), _num_phrase(a["pts"] - b["pts"])))
        out.append(_top_table(rows, 5))
        last = rows[-2:]
        out.append(
            '<p>في الطرف الآخر يقف %s في المركز %d بـ%s، و%s في المركز %d بـ%s. '
            'الفارق بين المتصدر وصاحب المركز الأخير %s حتى الآن. '
            'تابع <a href="/leagues/%s/">صفحة %s</a> للجدول الكامل والنتائج والمباريات القادمة.</p>'
            % (team_link(last[0]), last[0]["rank"], _pts(last[0]["pts"]), team_link(last[1]),
               last[1]["rank"], _pts(last[1]["pts"]), _pts(a["pts"] - rows[-1]["pts"]),
               slug, esc(t["name"])))
    out.append('<h2>كيف تقرأ هذه الأرقام؟</h2><p>الترتيب في كرة القدم يُحسم بالنقاط أولًا، ثم بفارق '
               'الأهداف، ثم بالأهداف المسجلة. لذلك قد تجد فريقًا بفارق أهداف أفضل لكنه خلف منافسه '
               'لأنه لعب مباراة أكثر أو أقل. عدد المباريات المُلعبة مذكور بجانب كل فريق في الجداول '
               'أعلاه، وهو المفتاح لفهم أي مقارنة. لم نضف هنا أي توقع أو معدل مصطنع، وكل ما في الصفحة '
               'مأخوذ من الجدول كما هو.</p>')
    out.append('<p>للمتابعة اليومية: <a href="/matches/">مواعيد مباريات اليوم ونتائجها</a>، '
               '<a href="/summaries/">ملخص المباريات بالأهداف</a>، و<a href="/scorers/">قائمة الهدافين</a>. '
               'وتُنشر تحليلات الجدول التفصيلية كل يوم في <a href="/blog/">مدونة Goalzy</a>.</p>')
    return "".join(out)


def body_big_clubs(site, tables):
    out = ['<p>الفرق الكبيرة تحمل الجدول معها: جمهورها يتابع مركزها ونقاطها كل جولة، وسؤال '
           '«أين يقف فريقي؟» يتكرر بعد كل مباراة. في هذه الصفحة نجمع أرقام الفرق الكبيرة في '
           'الدوريات التي نغطيها، كما هي في جداول الموقع بعد آخر بناء، مع الفارق عن المتصدر '
           'وعدد المباريات المُلعبة حتى لا تُقارن فريقًا لعب 13 مباراة بآخر لعب 16.</p>']
    rows_all = []
    details = []
    for slug, names in BIG_CLUBS:
        t = tables.get(slug)
        if not t:
            continue
        rows = sorted(t["rows"], key=lambda r: r["rank"])
        leader = rows[0]
        for r in rows:
            if r["name"] not in names:
                continue
            rows_all.append((t["name"], r, leader))
            gap = r["pts"] - leader["pts"]
            if gap == 0:
                where = "وهو المتصدر حاليًا"
            else:
                where = "ويبتعد عن المتصدر %s بـ%s" % (team_link(leader), _pts(abs(gap)))
            details.append(
                '<li><b>%s</b> — المركز %d في %s برصيد %s بعد %s (%d فوز، %d تعادل، %d خسارة)، '
                'سجّل %s واستقبل %s (فارق %s)، %s.</li>'
                % (team_link(r), r["rank"], esc(t["name"]), _pts(r["pts"]),
                   ar_count(r["p"], "مباراة واحدة", "مباراتين", "مباريات", "مباراة"),
                   r["w"], r["d"], r["l"], _goals(r["gf"]), _goals(r["ga"]),
                   ltr("%+d" % r["gd"]), where))
    if not rows_all:
        return ""
    head = ('<tr><th style="text-align:right">الفريق</th><th style="text-align:right">الدوري</th>'
            '<th>المركز</th><th>لعب</th><th>النقاط</th><th>الفارق عن المتصدر</th></tr>')
    body = "".join(
        '<tr><td class="tm">%s</td><td style="text-align:right">%s</td><td>%d</td><td>%d</td>'
        '<td><b>%d</b></td><td>%s</td></tr>'
        % (team_link(r), esc(lg), r["rank"], r["p"], r["pts"],
           "المتصدر" if r["pts"] == leader["pts"] else ltr("%+d" % (r["pts"] - leader["pts"])))
        for lg, r, leader in rows_all)
    out.append('<h2>جدول سريع للفرق الكبيرة</h2><div class="table-wrap"><table class="standings">'
               '<thead>%s</thead><tbody>%s</tbody></table></div>' % (head, body))
    out.append('<h2>فريقًا فريقًا</h2><ul>%s</ul>' % "".join(details))
    out.append('<h2>ما الذي يعنيه هذا فعليًا؟</h2><p>الفارق عن المتصدر ليس حكمًا نهائيًا، لأن كل '
               'فريق لعب عددًا مختلفًا من المباريات، وبعض الدوريات لم تكتمل جولاتها. الفريق الذي '
               'يبتعد 4 نقاط ولديه مباراة مؤجلة يملك فرصة حقيقية للعودة إلى الصدارة، بينما فريق '
               'يبتعد 10 نقاط دون مباريات مؤجلة يحتاج تعثرًا واضحًا من المتصدر. لذلك نعرض عدد '
               'المباريات مع كل رقم بدلًا من الاكتفاء بترتيب المركز.</p>')
    out.append('<p>لمتابعة كل فريق بالتفصيل، افتح صفحته من الجدول أعلاه أو تصفح '
               '<a href="/standings/">جداول الترتيب كاملة</a>، وستجد آخر نتائجه ومبارياته القادمة '
               'وموقعه في جدول الدوري. ولملخصات المباريات بالأهداف زُر '
               '<a href="/summaries/">صفحة ملخص المباريات</a>.</p>')
    return "".join(out)


def body_attack_defense(site, tables):
    out = ['<p>أقوى هجوم وأمتن دفاع سؤالان مختلفان تمامًا: الفريق الذي يسجل أكثر ليس بالضرورة '
           'الأقرب للقب، والفريق الذي يستقبل أقل قد يكون متأخرًا في الجدول لأن هجومه لا يسجل. '
           'في هذه الصفحة نستخرج من جداول الموقع أفضل هجوم وأفضل دفاع في كل دوري، مع معدل الأهداف '
           'لكل مباراة حتى تُقارن الفرق بشكل عادل مهما اختلف عدد مبارياتها.</p>']
    for slug in MAIN:
        t = tables.get(slug)
        if not t or len(t["rows"]) < 4:
            continue
        rows = [r for r in t["rows"] if r["p"] > 0]
        if not rows:
            continue
        atk = sorted(rows, key=lambda r: (-r["gf"], r["p"]))[:3]
        dfn = sorted(rows, key=lambda r: (r["ga"], -r["p"]))[:3]
        best_a, best_d = atk[0], dfn[0]
        out.append("<h2>%s</h2>" % esc(t["name"]))
        out.append('<p>أقوى هجوم: %s — <b>%s</b> في %s (%.2f لكل مباراة). '
                   'أمتن دفاع: %s — <b>%s</b> في %s (%.2f لكل مباراة).</p>'
                   % (team_link(best_a), _goals(best_a["gf"]),
                      ar_count(best_a["p"], "مباراة واحدة", "مباراتين", "مباريات", "مباراة"),
                      best_a["gf"] / float(best_a["p"]), team_link(best_d), _goals(best_d["ga"]),
                      ar_count(best_d["p"], "مباراة واحدة", "مباراتين", "مباريات", "مباراة"),
                      best_d["ga"] / float(best_d["p"])))
        head = ('<tr><th style="text-align:right">الفريق</th><th>لعب</th><th>له</th><th>له/مباراة</th>'
                '<th>عليه</th><th>عليه/مباراة</th></tr>')
        seen = []
        for r in atk + dfn:
            if r["slug"] in [x["slug"] for x in seen]:
                continue
            seen.append(r)
        body = "".join(
            '<tr><td class="tm">%s</td><td>%d</td><td>%d</td><td>%.2f</td><td>%d</td><td>%.2f</td></tr>'
            % (team_link(r), r["p"], r["gf"], r["gf"] / float(r["p"]), r["ga"], r["ga"] / float(r["p"]))
            for r in seen)
        out.append('<div class="table-wrap"><table class="standings"><thead>%s</thead><tbody>%s'
                   '</tbody></table></div>' % (head, body))
        out.append('<p class="meta">أفضل ثلاث هجمات وأفضل ثلاث دفاعات في %s حتى آخر بناء. '
                   'الجدول الكامل في <a href="/leagues/%s/">صفحة الدوري</a>.</p>'
                   % (esc(t["name"]), slug))
    out.append('<h2>خلاصة المقارنة</h2><p>معدل الأهداف لكل مباراة هو المقياس الأفضل للمقارنة بين '
               'فرق لعبت عددًا مختلفًا من المباريات، لأنه يحوّل الأرقام الكلية إلى وتيرة. فريق سجّل '
               '30 هدفًا في 15 مباراة يسجل بمعدل 2.00 في المباراة، وآخر سجّل 28 في 12 يسجل 2.33، '
               'أي أن الثاني أكثر فاعلية هجومية حتى الآن. القاعدة نفسها تنطبق على الدفاع: عدد '
               'الأهداف المستقبلة لكل مباراة أدق من الرقم الكلي.</p>')
    out.append('<p>كل الأرقام هنا من جداول <a href="/standings/">ترتيب الدوريات</a> على Goalzy، '
               'وتتغير مع كل جولة. لمعرفة من يسجل الأهداف نفسها، راجع '
               '<a href="/scorers/">قائمة الهدافين</a>، ولملخصات المباريات بالأهداف زُر '
               '<a href="/summaries/">ملخص المباريات</a>.</p>')
    return "".join(out)


def write_post(site, head, tail, slug, title, desc, tag, body, published, cover_rel, related):
    url = BASE + "/blog/" + slug + "/"
    words = text_words(body)
    modified = __import__("time").strftime("%Y-%m-%d")
    pub_label = ar_date(*[int(x) for x in published.split("-")])
    rel = "".join('<li><a href="%s">%s</a></li>' % (u, t) for u, t in related)
    inner = ('<article class="post"><div><span class="tag">%s</span> <span class="tag">Goalzy</span></div>'
             '<h1>%s</h1><div class="post-meta"><span>بقلم: فريق Goalzy</span><span>•</span>'
             '<span>نُشر: %s</span><span>•</span><span>%d كلمة</span></div>'
             '<figure class="postimg"><img src="%s" alt="%s" width="800" height="450" '
             'style="border-radius:12px;width:100%%;height:auto"><figcaption>غلاف من تصميم Goalzy'
             '</figcaption></figure><div class="post-body">%s</div>'
             '<div class="share"><a href="/blog/">كل مقالات المدونة</a><a href="/summaries/">ملخص المباريات</a>'
             '<a href="/matches/">مباريات اليوم</a><a href="/standings/">الترتيب</a></div></article>'
             '<div class="section-head"><h2>اقرأ أيضًا</h2></div><ul>%s</ul>'
             % (esc(tag), esc(title), pub_label, words, cover_rel, esc(title), body, rel))
    ld = (article_ld(title, desc, url, published, modified, tag, cover_rel, words)
          + crumbs_ld([("الرئيسية", BASE + "/"), ("المدونة", BASE + "/blog/"), (title, url)]))
    html = page_html(head, tail, title,
                       '<a href="/">الرئيسية</a> / <a href="/blog/">المدونة</a> / %s' % esc(tag),
                       inner, url, desc, jsonld=ld)
    d = os.path.join(site, "blog", slug)
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)
    return {"slug": slug, "title": title, "tag": tag, "words": words, "cover": cover_rel,
            "url": url, "date": modified}


def add_blog_cards(site, cards):
    p = os.path.join(site, "blog", "index.html")
    if not os.path.isfile(p):
        return 0
    s = io.open(p, encoding="utf-8").read()
    marker = '<div class="cards">'
    if marker not in s:
        return 0
    add = ""
    for c in cards:
        if 'href="/blog/%s/"' % c["slug"] in s:
            continue
        add += ('<article class="card"><a href="/blog/%s/"><div class="thumb"><img src="%s" alt="%s" '
                'loading="lazy" width="800" height="450"></div><div class="body"><span class="tag">%s</span>'
                '<h3>%s</h3><div class="meta"><span>%s</span><span>•</span><span>%d كلمة</span></div>'
                '</div></a></article>'
                % (c["slug"], c["cover"], esc(c["title"]), esc(c["tag"]), esc(c["title"]),
                   ar_date(*[int(x) for x in c["date"].split("-")]), c["words"]))
    if add:
        s = s.replace(marker, marker + add, 1)
        io.open(p, "w", encoding="utf-8").write(s)
    return len(cards)

import os
import sys
import traceback


ARTICLES = [
    ("league-standings-roundup",
     "ترتيب الدوريات اليوم: من يتصدر كل دوري وبكم نقطة؟",
     "ترتيب الدوريات الكبرى والعربية محدَّثًا: المتصدر ونقاطه والفارق عن المطاردة وأقرب المنافسين، "
     "من جداول الموقع نفسها دون تقديرات.",
     "ترتيب الدوريات", body_roundup, 158),
    ("big-clubs-standings",
     "الفرق الكبيرة: مركز كل فريق ونقاطه في جدول الدوري الآن",
     "أين يقف الأهلي والزمالك والهلال والنصر وريال مدريد وبرشلونة ومانشستر سيتي وليفربول وبايرن "
     "في جداول دورياتهم؟ أرقام حقيقية من جداول Goalzy مع الفارق عن المتصدر.",
     "الفرق الكبيرة", body_big_clubs, 205),
    ("best-attack-best-defense",
     "أقوى هجوم وأقوى دفاع في الدوريات: أرقام الموسم حتى اليوم",
     "أقوى هجوم وأمتن دفاع في كل دوري بالأرقام: الأهداف المسجلة والمستقبلة ومعدل الأهداف لكل "
     "مباراة، من جداول الموقع.",
     "تحليل بالأرقام", body_attack_defense, 25),
]


STATUS = {}


def _status(site, stage, **kw):
    """Writes site/assets/kwpatch-status.json so a silent CI failure is visible."""
    try:
        STATUS.update(kw)
        STATUS["stage"] = stage
        STATUS["cwd"] = os.getcwd()
        STATUS["site"] = site
        STATUS["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        d = os.path.join(site, "assets")
        if os.path.isdir(d):
            io.open(os.path.join(d, "kwpatch-status.json"), "w", encoding="utf-8").write(
                json.dumps(STATUS, ensure_ascii=False, indent=1))
    except Exception:
        pass


def main():
    site = os.path.join(os.getcwd(), "site")
    print("kwpatch: start cwd=%s site=%s" % (os.getcwd(), site))
    if not os.path.isdir(site):
        print("kwpatch: no site directory, skipped")
        return 0
    _status(site, "start")
    try:
        return _run(site)
    except Exception as exc:
        print("kwpatch: failed at %s (%s)" % (STATUS.get("stage"), exc))
        traceback.print_exc()
        _status(site, "failed:" + str(STATUS.get("stage")), error="%s: %s" % (type(exc).__name__, exc),
                traceback=traceback.format_exc()[-1500:])
        return 0


def _run(site):
    head, tail = shell_parts(site)
    if not head or not tail:
        print("kwpatch: no page chrome found, skipped")
        return 0
    tables, teams = standings(site)
    print("kwpatch: tables %d, teams %d" % (len(tables), len(teams)))
    _status(site, "tables", tables=len(tables), teams=len(teams))

    store = load_store(site)
    try:
        added = collect(site, store, teams, days=3)
        print("kwpatch: finished matches added %d" % added)
        _status(site, "espn", added=added)
    except Exception as exc:
        print("kwpatch: ESPN fetch skipped (%s)" % exc)
    save_store(site, store)

    urls = []
    try:
        surls, days = write_summaries(site, head, tail, store)
        urls += surls
        print("kwpatch: summaries hub + %d dated pages" % days)
        _status(site, "summaries", days=days)
    except Exception as exc:
        print("kwpatch: summaries failed (%s)" % exc)
        traceback.print_exc()

    art = store.setdefault("articles", {})
    today = __import__("time").strftime("%Y-%m-%d")
    cards = []
    built = []
    for slug, title, desc, tag, fn, hue in ARTICLES:
        try:
            body = fn(site, tables)
            if not body or text_words(body) < 250:
                print("kwpatch: %s skipped (not enough real data yet)" % slug)
                continue
            published = (art.get(slug) or {}).get("published") or today
            art[slug] = {"published": published}
            cover_rel = cover(site, slug, title.split(":")[0][:38], title.split(":")[-1].strip()[:44], hue)
            others = [(BASE + "/blog/%s/" % s, t) for s, t, _d, _g, _f, _h in ARTICLES if s != slug]
            others.append((BASE + "/summaries/", "ملخص المباريات: النتائج والأهداف"))
            cards.append(write_post(site, head, tail, slug, title, desc, tag, body, published, cover_rel, others))
            urls.append(BASE + "/blog/" + slug + "/")
            built.append(slug)
        except Exception as exc:
            print("kwpatch: article %s failed (%s)" % (slug, exc))
            traceback.print_exc()
    if cards:
        add_blog_cards(site, cards)
    save_store(site, store)

    nav = add_nav(site, '<a href="/summaries/">ملخص المباريات</a>', 'href="/summaries/"',
                    '<style>.nav a[href="/summaries/"]{white-space:nowrap}</style>')
    print("kwpatch: nav added on %d pages" % nav)
    _status(site, "nav", nav=nav, articles=built)
    added = add_sitemap(site, urls)
    print("kwpatch: sitemap urls %d (added %d)" % (len(urls), added))
    print("kwpatch: articles %s" % ", ".join(built))
    return 0


try:
    main()
except Exception as exc:
    print("kwpatch: skipped (%s)" % exc)
    traceback.print_exc()
