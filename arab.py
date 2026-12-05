# -*- coding: utf-8 -*-
"""Arab country pages for goalzy.kw4s.com.

Runs after goalzy.py in the build. Pulls each Arab league from a free source
(TheSportsDB, paced and cached), and publishes a country page only when the
source returns a real table and real fixtures. Never writes a placeholder page.

Writes site/assets/arab-status.json with what each country got, so the result
of every build is inspectable.
"""
import io
import json
import os
import re
import time
import urllib.error
import urllib.request

TSDB = "https://www.thesportsdb.com/api/v1/json/123/"
UA = {"User-Agent": "Mozilla/5.0 (Goalzy build; +https://goalzy.kw4s.com)"}
PAUSE = 2.5
BUDGET = 360  # seconds for the whole module; remaining countries are skipped, never published empty

# priority order: Kuwait, UAE, Qatar, Bahrain, Oman, Jordan, Iraq, Algeria, Morocco, Tunisia, then the rest
COUNTRIES = [
    {"slug": "kuwait", "ar": u"الكويت", "league_ar": u"الدوري الكويتي الممتاز", "tsdb": "4823", "season": "2026-2027"},
    {"slug": "uae", "ar": u"الإمارات", "league_ar": u"دوري أدنوك للمحترفين", "tsdb": "4678", "season": "2026-2027"},
    {"slug": "qatar", "ar": u"قطر", "league_ar": u"دوري نجوم قطر", "tsdb": "4663", "season": "2026-2027"},
    {"slug": "bahrain", "ar": u"البحرين", "league_ar": u"الدوري البحريني الممتاز", "tsdb": "4826", "season": "2026-2027"},
    {"slug": "oman", "ar": u"عُمان", "league_ar": u"الدوري العماني للمحترفين", "tsdb": "5250", "season": "2026-2027"},
    {"slug": "jordan", "ar": u"الأردن", "league_ar": u"الدوري الأردني للمحترفين", "tsdb": "5055", "season": "2026-2027"},
    {"slug": "iraq", "ar": u"العراق", "league_ar": u"الدوري العراقي الممتاز", "tsdb": "5056", "season": "2026-2027"},
    {"slug": "algeria", "ar": u"الجزائر", "league_ar": u"الدوري الجزائري المحترف الأول", "tsdb": "4753", "season": "2026-2027"},
    {"slug": "morocco", "ar": u"المغرب", "league_ar": u"البطولة الوطنية المغربية", "tsdb": "4520", "season": "2026-2027"},
    {"slug": "tunisia", "ar": u"تونس", "league_ar": u"الرابطة التونسية المحترفة الأولى", "tsdb": "4828", "season": "2026-2027"},
    {"slug": "sudan", "ar": u"السودان", "league_ar": u"الدوري السوداني الممتاز", "tsdb": "", "season": "2026-2027"},
    {"slug": "libya", "ar": u"ليبيا", "league_ar": u"الدوري الليبي الممتاز", "tsdb": "", "season": "2026-2027"},
    {"slug": "lebanon", "ar": u"لبنان", "league_ar": u"الدوري اللبناني", "tsdb": "", "season": "2026-2027"},
    {"slug": "syria", "ar": u"سوريا", "league_ar": u"الدوري السوري", "tsdb": "", "season": "2026-2027"},
    {"slug": "palestine", "ar": u"فلسطين", "league_ar": u"الدوري الفلسطيني", "tsdb": "", "season": "2026-2027"},
    {"slug": "yemen", "ar": u"اليمن", "league_ar": u"الدوري اليمني", "tsdb": "", "season": "2026-2027"},
]

# English -> Arabic club names. Anything missing falls back to the source name
# and is listed in arab-status.json so the map can be completed.
TEAM_AR = {
    # Kuwait Premier League
    "Kuwait SC": u"الكويت", "Kuwait": u"الكويت", "Al Qadsia": u"القادسية", "Qadsia": u"القادسية",
    "Al Arabi": u"العربي", "Kazma": u"كاظمة", "Al Salmiya": u"السالمية", "Al Naser": u"النصر",
    "Al Tadamun": u"التضامن", "Al Shabab": u"الشباب", "Al Jahra": u"الجهراء", "Al Fahaheel": u"الفحيحيل",
    "Burgan": u"برقان", "Yarmouk": u"اليرموك", "Khaitan": u"خيطان", "Al Sahel": u"الساحل",
    # UAE Pro League
    "Al Ain": u"العين", "Shabab Al Ahli": u"شباب الأهلي", "Al Wasl": u"الوصل", "Al Jazira": u"الجزيرة",
    "Al Nasr": u"النصر", "Sharjah": u"الشارقة", "Al Wahda": u"الوحدة", "Baniyas": u"بني ياس",
    "Ittihad Kalba": u"اتحاد كلباء", "Khor Fakkan": u"خورفكان", "Ajman": u"عجمان", "Al Bataeh": u"البطائح",
    "Dibba Al Hisn": u"دبا الحصن", "Emirates Club": u"الإمارات", "Al Orooba": u"العروبة",
    # Qatar Stars League
    "Al Sadd": u"السد", "Al Duhail": u"الدحيل", "Al Rayyan": u"الريان", "Al Gharafa": u"الغرافة",
    "Al Ahli Doha": u"الأهلي", "Umm Salal": u"أم صلال", "Al Arabi Doha": u"العربي", "Qatar SC": u"قطر",
    "Al Shamal": u"الشمال", "Al Wakrah": u"الوكرة", "Al Khor": u"الخور", "Al Shahania": u"الشحانية",
    # Bahrain
    "Al Riffa": u"الرفاع", "Riffa": u"الرفاع", "Al Muharraq": u"المحرق", "Muharraq": u"المحرق",
    "Manama": u"المنامة", "Al Hidd": u"الحد", "East Riffa": u"الرفاع الشرقي", "Al Najma": u"النجمة",
    "Al Shabab Manama": u"الشباب", "Sitra": u"سترة", "Al Hala": u"الحالة", "Busaiteen": u"البسيتين",
    # Oman
    "Al Nahda": u"النهضة", "Dhofar": u"ظفار", "Al Suwaiq": u"السويق", "Al Nasr Salalah": u"النصر",
    "Sohar": u"صحار", "Al Seeb": u"السيب", "Oman Club": u"عمان", "Al Rustaq": u"الرستاق",
    "Al Musannah": u"المصنعة", "Bahla": u"بهلاء", "Sur": u"صور", "Ibri": u"عبري",
    # Jordan
    "Al Wehdat": u"الوحدات", "Wehdat": u"الوحدات", "Al Faisaly": u"الفيصلي", "Faisaly": u"الفيصلي",
    "Al Ramtha": u"الرمثا", "Ramtha": u"الرمثا", "Al Jazeera": u"الجزيرة", "Shabab Al Ordon": u"شباب الأردن",
    "Al Hussein": u"الحسين", "Al Ahli Amman": u"الأهلي", "Ma'an": u"معان", "Al Salt": u"السلط",
    "Moghayer Al Sarhan": u"مغير السرحان", "Al Sareeh": u"الصريح",
    # Iraq
    "Al Zawraa": u"الزوراء", "Zawraa": u"الزوراء", "Al Quwa Al Jawiya": u"القوة الجوية", "Al Shorta": u"الشرطة",
    "Shorta": u"الشرطة", "Al Talaba": u"الطلبة", "Erbil": u"أربيل", "Al Naft": u"النفط",
    "Al Minaa Basra": u"الميناء", "Naft Al Wasat": u"نفط الوسط", "Al Kahrabaa": u"الكهرباء",
    "Karbala": u"كربلاء", "Diyala": u"ديالى", "Al Najaf": u"النجف", "Naft Maysan": u"نفط ميسان",
    # Algeria
    "CR Belouizdad": u"شباب بلوزداد", "Belouizdad": u"بلوزداد", "JS Kabylie": u"شبيبة القبائل",
    "JS Saoura": u"شبيبة الساورة", "MC Alger": u"مولودية الجزائر", "MC Oran": u"مولودية وهران",
    "USM Alger": u"اتحاد الجزائر", "ES Setif": u"وفاق سطيف", "Setif": u"سطيف",
    "CS Constantine": u"شباب قسنطينة", "Paradou AC": u"بارادو", "ASO Chlef": u"أولمبي الشلف",
    "MC El Bayadh": u"مولودية البيض", "US Biskra": u"اتحاد بسكرة",
    # Morocco
    "Raja Casablanca": u"الرجاء البيضاوي", "Raja CA": u"الرجاء", "Wydad Casablanca": u"الوداد البيضاوي",
    "Wydad AC": u"الوداد", "AS FAR": u"الجيش الملكي", "FAR Rabat": u"الجيش الملكي",
    "Maghreb de Fes": u"المغرب الفاسي", "MAS Fes": u"المغرب الفاسي", "RS Berkane": u"نهضة بركان",
    "Berkane": u"بركان", "Olympic Safi": u"أولمبيك آسفي", "Hassania Agadir": u"حسنية أكادير",
    "Difaa El Jadida": u"الدفاع الجديدي", "Moghreb Tetouan": u"المغرب التطواني",
    "Chabab Mohammedia": u"شباب المحمدية", "Ittihad Tanger": u"اتحاد طنجة",
    # Tunisia
    "Esperance de Tunis": u"الترجي التونسي", "Esperance": u"الترجي", "Club Africain": u"النادي الإفريقي",
    "Etoile du Sahel": u"النجم الساحلي", "CS Sfaxien": u"النادي الصفاقسي", "Sfaxien": u"الصفاقسي",
    "US Monastir": u"الاتحاد المنستيري", "Monastir": u"المنستير", "CA Bizertin": u"النادي البنزرتي",
    "Stade Tunisien": u"الملعب التونسي", "JS Kairouan": u"شبيبة القيروان", "US Ben Guerdane": u"اتحاد بن قردان",
}


def fetch(url, tries=2):
    """GET JSON with backoff on rate limiting. Returns (data, status)."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read()), "ok"
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503, 1015):
                time.sleep(10 + i * 10)
                continue
            return None, "http_%s" % exc.code
        except Exception as exc:
            time.sleep(5)
            last = str(exc)[:60]
            if i == tries - 1:
                return None, "err:" + last
    return None, "rate_limited"


def first_list(data):
    if not isinstance(data, dict):
        return []
    for k in ("table", "events", "teams", "countries", "leagues"):
        v = data.get(k)
        if isinstance(v, list):
            return v
    return []


def team_ar(name):
    n = (name or "").strip()
    if n in TEAM_AR:
        return TEAM_AR[n]
    low = n.lower()
    for k, v in TEAM_AR.items():
        if k.lower() == low:
            return v
    return n


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def shell_parts(site):
    """Take the chrome (head, header, footer) from an existing built page."""
    for rel in ("standings/index.html", "matches/index.html", "index.html"):
        p = os.path.join(site, rel)
        if os.path.isfile(p):
            s = io.open(p, encoding="utf-8").read()
            m = re.search(r"<main[^>]*>", s)
            e = s.find("</main>")
            if m and e > m.start():
                return s[:m.start()], s[e + 7:]
    return None, None


def page_html(head, tail, title, crumbs, body, is_en=False):
    head = re.sub(r"<title>[^<]*</title>", "<title>%s</title>" % esc(title), head, count=1)
    return (head + '<main><div class="wrap">'
            + '<div class="crumbs">%s</div>' % crumbs + body + "</div></main>" + tail)


def standings_table(rows, is_en=False):
    th = (["#", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"] if is_en else
          ["#", "الفريق", "لعب", "فوز", "تعادل", "خسارة", "له", "عليه", "الفرق", "النقاط"])
    out = ['<table class="tbl"><thead><tr>']
    for i, h in enumerate(th):
        out.append('<th style="text-align:right">%s</th>' % h if i == 1 else "<th>%s</th>" % h)
    out.append("</tr></thead><tbody>")
    for r in rows:
        name = team_ar(r.get("strTeam"))
        out.append("<tr><td>%s</td><td style=\"text-align:right\">%s</td>%s</tr>" % (
            esc(r.get("intRank") or ""), esc(name),
            "".join("<td>%s</td>" % esc(r.get(k) or "0") for k in
                    ("intPlayed", "intWin", "intDraw", "intLoss", "intGoalsFor", "intGoalsAgainst",
                     "intGoalDifference", "intPoints"))))
    out.append("</tbody></table>")
    return "".join(out)


def event_row(e, is_en=False):
    home = team_ar(e.get("strHomeTeam"))
    away = team_ar(e.get("strAwayTeam"))
    hs, as_ = e.get("intHomeScore"), e.get("intAwayScore")
    score = "%s - %s" % (hs, as_) if hs is not None and as_ is not None else (e.get("strTime") or "")
    date = (e.get("dateEvent") or "")[:10]
    return ('<li><span class="meta">%s</span> %s <b>%s</b> %s</li>'
            % (esc(date), esc(home), esc(score), esc(away)))


def build_country(site, head, tail, cfg, table, past, nxt):
    slug = cfg["slug"]
    body = []
    body.append('<div class="section-head"><h1 style="margin:0;font-size:22px">%s — %s</h1></div>'
                % (esc(cfg["league_ar"]), esc(cfg["ar"])))
    body.append('<p class="meta">%s · جدول الدوري وآخر النتائج والمباريات القادمة، تُحدَّث تلقائيًا.</p>'
                % esc(cfg["league_ar"]))
    body.append('<section class="panel"><h2>ترتيب %s</h2>%s</section>'
                % (esc(cfg["league_ar"]), standings_table(table)))
    if past:
        body.append('<section class="panel"><h2>آخر النتائج</h2><ul class="evlist">%s</ul></section>'
                    % "".join(event_row(e) for e in past[:12]))
    if nxt:
        body.append('<section class="panel"><h2>المباريات القادمة</h2><ul class="evlist">%s</ul></section>'
                    % "".join(event_row(e) for e in nxt[:12]))
    body.append('<p class="meta">المصدر: بيانات مفتوحة (TheSportsDB). تُعرض أسماء الأندية بالعربية، '
                'وأي فريق بلا اسم عربي معتمد يظهر باسمه الأصلي حتى يُضاف.</p>')
    crumbs = '<a href="/">الرئيسية</a> / <a href="/countries/">الدول العربية</a> / %s' % esc(cfg["ar"])
    html = page_html(head, tail, u"%s — %s | Goalzy جولزي" % (cfg["league_ar"], cfg["ar"]), crumbs, "".join(body))
    d = os.path.join(site, "countries", slug)
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)


def build_index(site, head, tail, live):
    cards = []
    for c in live:
        cards.append('<a class="card" href="/countries/%s/"><h3>%s</h3><p class="meta">%s</p></a>'
                     % (c["slug"], esc(c["ar"]), esc(c["league_ar"])))
    body = ('<div class="section-head"><h1 style="margin:0;font-size:22px">الدول العربية</h1></div>'
            '<p class="meta">دوريات عربية مغطاة بجدول الترتيب والنتائج والمباريات القادمة. '
            'الدول التي لا تتوفر بيانات مجانية لها لا تُنشر.</p>'
            '<div class="cards">%s</div>' % "".join(cards))
    crumbs = '<a href="/">الرئيسية</a> / الدول العربية'
    html = page_html(head, tail, u"الدول العربية — Goalzy جولزي", crumbs, body)
    d = os.path.join(site, "countries")
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)


def add_nav(site):
    """Adds a nav entry for the countries hub on every built page."""
    link = '<a href="/countries/">الدول العربية</a>'
    n = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            try:
                s = io.open(p, encoding="utf-8").read()
            except Exception:
                continue
            if 'href="/countries/"' in s or 'class="nav"' not in s:
                continue
            s2 = re.sub(r'(<nav class="nav">)', r"\1" + link, s, count=1)
            if s2 != s:
                io.open(p, "w", encoding="utf-8").write(s2)
                n += 1
    return n


def main():
    site = "site"
    if not os.path.isdir(site):
        print("arab: site/ not found, skipped")
        return
    head, tail = shell_parts(site)
    if head is None:
        print("arab: no shell page found, skipped")
        return
    status = {}
    live = []
    started = time.time()
    for cfg in COUNTRIES:
        if not cfg.get("tsdb"):
            status[cfg["slug"]] = {"state": "no_source"}
            continue
        if time.time() - started > BUDGET:
            status[cfg["slug"]] = {"state": "skipped_budget"}
            continue
        season = cfg["season"]
        table, st1 = fetch(TSDB + "lookuptable.php?l=%s&s=%s" % (cfg["tsdb"], season))
        time.sleep(PAUSE)
        past, st2 = fetch(TSDB + "eventspastleague.php?id=%s" % cfg["tsdb"])
        time.sleep(PAUSE)
        nxt, st3 = fetch(TSDB + "eventsnextleague.php?id=%s" % cfg["tsdb"])
        time.sleep(PAUSE)
        trows = first_list(table)
        prows = first_list(past)
        nrows = first_list(nxt)
        if st1 != "ok" or len(trows) < 6 or (not prows and not nrows):
            status[cfg["slug"]] = {"state": "no_data", "table": len(trows), "past": len(prows),
                                   "next": len(nrows), "s1": st1, "s2": st2, "s3": st3}
            continue
        untranslated = sorted(set(r.get("strTeam") for r in trows if team_ar(r.get("strTeam")) == r.get("strTeam")))
        build_country(site, head, tail, cfg, trows, prows, nrows)
        live.append(cfg)
        status[cfg["slug"]] = {"state": "live", "teams": len(trows), "past": len(prows),
                               "next": len(nrows), "untranslated": untranslated[:20]}
        print("arab: %s live (teams=%d past=%d next=%d)" % (cfg["slug"], len(trows), len(prows), len(nrows)))
    if live:
        build_index(site, head, tail, live)
        navs = add_nav(site)
        print("arab: countries index built, nav added on %d pages" % navs)
    os.makedirs(os.path.join(site, "assets"), exist_ok=True)
    io.open(os.path.join(site, "assets", "arab-status.json"), "w", encoding="utf-8").write(
        json.dumps({"live": [c["slug"] for c in live], "countries": status}, ensure_ascii=False, indent=1))
    print("arab: live countries %d of %d" % (len(live), len(COUNTRIES)))


try:
    main()
except Exception as exc:
    print("arab: skipped (%s)" % exc)
