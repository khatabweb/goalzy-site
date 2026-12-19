#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give the homepage real text, and make sure the index pages are indexable.

Search Console said two things about goalzy: the homepage and /matches/ were
crawled and not indexed, and /matches/ was not in the sitemap at all. Both are
fixable in the build:

  * /matches/ and the English pair were being dropped from the sitemap because
    the pre-match pass mistook them for a match page and closed them. That pass
    now only touches real match pages, and this step puts the index pages back
    in the sitemap after clearing any robots tag on them.
  * The homepage was mostly cards and links. This step writes a text section
    from the tables this build produced: who leads each league, by how many
    points, and the latest results - real sentences with real numbers, which is
    what separates the homepage from the match pages it links to.
  * Every match page gets a link back to the homepage, the match centre and the
    standings, so the two index pages are not orphans.

Nothing is invented: every number is read from the league pages in this build.

Usage (from work/):  python3 ../home_text_patch.py site
"""
import io
import os
import re
import sys

BASE = "https://goalzy.kw4s.com"
SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MARK_A = "<!--gz-home-text-->"
MARK_B = "<!--/gz-home-text-->"
INDEX_PAGES = [("ar", "/matches/", "matches"), ("ar", "/en/matches/", "en/matches"),
               ("en", "/en/", "en"), ("ar", "/", "")]
NOINDEX = re.compile(r'<meta[^>]*name=["\']robots["\'][^>]*content=["\'][^"\']*noindex[^"\']*["\'][^>]*>\s*', re.I)

LEAGUES = [
    ("saudi-league", u"دوري روشن السعودي"),
    ("egyptian-league", u"الدوري المصري الممتاز"),
    ("premier-league", u"الدوري الإنجليزي الممتاز"),
    ("la-liga", u"الدوري الإسباني"),
    ("iraq-stars-league", u"الدوري العراقي"),
]
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
TD = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)


def read(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def num(s):
    s = clean(s).replace(u"\u200e", "").replace("+", "").replace("-", "-")
    try:
        return int(s)
    except ValueError:
        return None


def pl(n, one, few, many):
    if n == 1:
        return one
    return few if 3 <= n <= 10 else many


def table_rows(html):
    """First table on the page as a list of cell lists."""
    m = re.search(r"<table[^>]*>(.*?)</table>", html, re.S | re.I)
    if not m:
        return []
    out = []
    for tr in TR.findall(m.group(1)):
        cells = [clean(c) for c in TD.findall(tr)]
        if len(cells) < 10:
            continue
        if not re.match(r"^\d+$", cells[0].replace(u"\u200e", "")):
            continue          # header row
        out.append(cells)
    return out


def league_summary(slug, name):
    p = os.path.join(SITE, "leagues", slug, "index.html")
    if not os.path.isfile(p):
        return None
    html = read(p)
    rows = table_rows(html)
    if len(rows) < 3:
        return None
    def row(i):
        c = rows[i]
        return dict(team=c[1], played=num(c[2]), won=num(c[3]), drawn=num(c[4]),
                    lost=num(c[5]), gf=num(c[6]), ga=num(c[7]), pts=num(c[9]))
    a, b, c3 = row(0), row(1), row(2)
    if None in (a["pts"], b["pts"]):
        return None
    gap = a["pts"] - b["pts"]
    ppg = (a["pts"] / a["played"]) if a["played"] else 0
    if gap == 0:
        lead = (u"%s و%s متساويان في الصدارة بـ%d %s لكل منهما، والترتيب يحسمه فارق الأهداف"
                % (a["team"], b["team"], a["pts"], pl(a["pts"], u"نقطة", u"نقاط", u"نقطة")))
    else:
        lead = (u"%s في الصدارة بـ%d %s من %d %s، ويليه %s بفارق %d %s"
                % (a["team"], a["pts"], pl(a["pts"], u"نقطة", u"نقاط", u"نقطة"),
                   a["played"], pl(a["played"], u"مباراة", u"مباريات", u"مباراة"),
                   b["team"], gap, pl(gap, u"نقطة", u"نقاط", u"نقطة")))
    extra = (u"%s ثالثًا بـ%d %s" % (c3["team"], c3["pts"], pl(c3["pts"], u"نقطة", u"نقاط", u"نقطة"))
             if c3["pts"] is not None else u"")
    line = (u"%s. %s. معدل المتصدر %.2f نقطة في المباراة، وسجل %d هدفًا واستقبل %d."
            % (lead, extra, ppg, a["gf"] or 0, a["ga"] or 0))
    # latest results: the list items on the same page, never the table cells
    latest = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", html, re.S | re.I):
        txt = clean(li)
        m2 = re.match(r"^(.{3,40}?)\s+(\d{1,2})\s*-\s*(\d{1,2})\s+(.{3,40})$", txt)
        if m2:
            latest.append(u"%s %s-%s %s" % (m2.group(1).strip(), m2.group(2), m2.group(3), m2.group(4).strip()))
        if len(latest) >= 3:
            break
    return dict(line=line, latest=latest, table=rows[:5], slug=slug, name=name, top=a["team"], pts=a["pts"])


def build_section():
    items = [x for x in (league_summary(s, n) for s, n in LEAGUES) if x]
    if not items:
        return ""
    out = [MARK_A, '<section class="panel"><h2>الترتيب والنتائج الآن: قراءة في أرقام اليوم</h2>']
    out.append(u'<p>هذه الصفحة تُبنى من جديد كل ساعتين، والأرقام أدناه مقروءة من جداول البطولات في '
               u'نفس البناء: من يتصدر، بكم نقطة، وبأي فارق عن أقرب منافسيه. '
               u'<a href="/standings/">صفحة الترتيب</a> فيها كل الجداول، و<a href="/matches/">مركز المباريات</a> فيه مواعيد اليوم ونتائجه.</p>')
    for it in items:
        out.append(u"<h3>%s</h3>" % it["name"])
        out.append(u"<p>%s</p>" % it["line"])
        if it["latest"]:
            out.append(u'<p class="meta">آخر نتائج ظهرت في الجدول: %s.</p>' % u" · ".join(it["latest"]))
        out.append(u'<p><a href="/leagues/%s/">جدول %s كاملًا</a></p>' % (it["slug"], it["name"]))
    out.append(u'<p>لو تبحث عن مباراة بعينها: <a href="/matches/">مباريات اليوم</a> · '
               u'<a href="/results/">النتائج</a> · <a href="/scorers/">الهدافون</a> · '
               u'<a href="/fixtures/">المواعيد</a>.</p>')
    out.append("</section>" + MARK_B)
    return "".join(out)


def write_home(section):
    p = os.path.join(SITE, "index.html")
    if not os.path.isfile(p):
        return 0
    t = read(p)
    if MARK_A in t and MARK_B in t:
        i, j = t.index(MARK_A), t.index(MARK_B) + len(MARK_B)
        t = t[:i] + section + t[j:]
    elif "</main>" in t:
        t = t.replace("</main>", section + "</main>", 1)
    else:
        return 0
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(t)
    return 1


CRUMB_AR = (u'<p class="crumbs">'
            u'<a href="/">الرئيسية</a> · <a href="/matches/">مباريات اليوم</a> · '
            u'<a href="/standings/">الترتيب</a> · <a href="/results/">النتائج</a></p>')
CRUMB_EN = ('<p class="crumbs">'
            '<a href="/en/">Home</a> · <a href="/en/matches/">Matches</a> · '
            '<a href="/en/standings/">Standings</a></p>')


def link_match_pages():
    """Every match page links back to the homepage, the match centre and the table."""
    added = 0
    for lang, sub in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        d = os.path.join(SITE, sub)
        if not os.path.isdir(d):
            continue
        crumb = CRUMB_EN if lang == "en" else CRUMB_AR
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            t = read(p)
            if "<!--gz-index-links-->" in t:
                continue
            # the page template already prints a breadcrumb back to the homepage
            # and the match centre; only add ours when that breadcrumb is missing
            if 'href="/"' in t and ('href="/matches/"' in t or 'href="/en/matches/"' in t):
                continue
            block = "<!--gz-index-links-->" + crumb
            if "<main>" in t:
                t = t.replace("<main>", "<main>" + block, 1)
            elif "<body>" in t:
                t = t.replace("<body>", "<body>" + block, 1)
            else:
                continue
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(t)
            added += 1
    return added


def ensure_index_pages():
    """The index pages must be indexable and listed in the sitemap."""
    sm = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(sm):
        return 0, 0
    t = read(sm)
    fixed = added = 0
    for _lang, url, rel in INDEX_PAGES:
        p = os.path.join(SITE, rel, "index.html") if rel else os.path.join(SITE, "index.html")
        if not os.path.isfile(p):
            continue
        h = read(p)
        if NOINDEX.search(h):
            h = NOINDEX.sub("", h)
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(h)
            fixed += 1
        loc = BASE + url
        if ("<loc>%s</loc>" % loc) in t:
            continue
        if "</urlset>" in t:
            t = t.replace("</urlset>", "  <url><loc>%s</loc></url>\n</urlset>" % loc, 1)
            added += 1
    if added:
        with io.open(sm, "w", encoding="utf-8") as f:
            f.write(t)
    return fixed, added


def main(site="site"):
    global SITE
    SITE = site if os.path.isdir(site) else "site"
    section = build_section()
    home = write_home(section) if section else 0
    links = link_match_pages()
    fixed, added = ensure_index_pages()
    print("home_text: home section %d (%d chars), match page links %d, robots cleared %d, sitemap +%d"
          % (home, len(section), links, fixed, added))
    return home


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "site")
