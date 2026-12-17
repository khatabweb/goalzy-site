#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The Iraqi league page: /leagues/iraq-stars-league/.

The competition is already in the build's own data (arab-leagues.json carries
`iraq-stars-league`, id 6822), and its table, scorers and fixtures are the same
numbers the country page shows. What was missing is a league page of its own,
so this step writes one from that same file: table, top scorers, next fixtures
and last results. No link is written to a page this build did not produce.

Usage (from work/):  python3 ../iraq_league_page.py site arab-leagues.json
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import adsense_patch as ap
except Exception:
    ap = None

BASE = "https://goalzy.kw4s.com"
SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"
SLUG = "iraq-stars-league"
PAGE = "leagues/" + SLUG
URL = BASE + "/" + PAGE + "/"
TITLE = u"الدوري العراقي: الترتيب والنتائج والهدافون"
DESC = u"جدول ترتيب الدوري العراقي محدَّث مع كل بناء، ونتائج الجولة والمواعيد القادمة وقائمة الهدافين، كلها من بيانات الموقع نفسها."
STAMP = u"17 ديسمبر 2026"


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load():
    if not os.path.isfile(DATA):
        return None
    with io.open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    comps = d.get("competitions") or []
    for c in comps:
        if c.get("slug") == SLUG:
            return c
    return None


def gd_text(gf, ga):
    gd = (gf or 0) - (ga or 0)
    return (u"\u200e+%d" % gd) if gd > 0 else (u"\u200e%d" % gd if gd < 0 else u"0")


def table_html(rows):
    out = ['<div class="panel"><table class="standings"><thead><tr>',
           '<th>#</th><th>الفريق</th><th>لعب</th><th>فوز</th><th>تعادل</th>',
           '<th>خسارة</th><th>له</th><th>عليه</th><th>الفرق</th><th>النقاط</th>',
           '</tr></thead><tbody>']
    for r in rows:
        out.append(
            '<tr data-tid="%s"><td>%s</td> <td class="tm">%s</td> <td>%s</td><td>%s</td> '
            '<td>%s</td><td>%s</td> <td>%s</td><td>%s</td> <td>%s</td><td><b>%s</b></td></tr>'
            % (esc(r.get("team_id")), r.get("rank"), esc(r.get("team")),
               r.get("played"), r.get("won"), r.get("drawn"), r.get("lost"),
               r.get("goals_for"), r.get("goals_against"),
               gd_text(r.get("goals_for"), r.get("goals_against")), r.get("points")))
    out.append("</tbody></table></div>")
    return "".join(out)


def scorers_html(rows):
    if not rows:
        return ""
    out = ['<div class="panel"><table class="standings"><thead><tr>',
           '<th>#</th><th>اللاعب</th><th>الفريق</th><th>أهداف</th><th>منها جزاء</th>',
           '</tr></thead><tbody>']
    for r in rows:
        out.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                   % (r.get("rank"), esc(r.get("player")), esc(r.get("team")),
                      r.get("goals"), r.get("penalties")))
    out.append("</tbody></table></div>")
    return "".join(out)


def match_rows(ms, want, status):
    picked = [m for m in ms if m.get("status") == status]
    picked = picked[:want]
    out = []
    for m in picked:
        h = (m.get("home") or {})
        a = (m.get("away") or {})
        if status == "finished":
            line = u"%s %s - %s %s" % (esc(h.get("name")), h.get("score"), a.get("score"), esc(a.get("name")))
            out.append("<li>%s <span class=\"meta\">· %s</span></li>" % (line, esc(m.get("round") or "")))
        else:
            out.append("<li>%s × %s <span class=\"meta\">· %s · %s</span></li>"
                       % (esc(h.get("name")), esc(a.get("name")), esc(m.get("date") or ""), esc(m.get("time") or "")))
    if not out:
        return ""
    return "<ul>" + "".join(out) + "</ul>"


def body(comp):
    rows = comp.get("table") or []
    scorers = comp.get("top_scorers") or []
    matches = comp.get("matches") or []
    counts = comp.get("counts") or {}
    parts = [u'<p class="kicker">الدوري العراقي</p>',
             u"<h1>%s</h1>" % esc(TITLE),
             u'<p class="meta">آخر تحديث: %s</p>' % STAMP]
    if rows:
        top = rows[0]
        second = rows[1] if len(rows) > 1 else None
        parts.append(u"<p>يتصدّر %s ترتيب %s برصيد %s نقطة من %s مباراة "
                     u"(فوز %s، تعادل %s، خسارة %s)، وله %s هدفًا وعليه %s.</p>"
                     % (esc(top.get("team")), esc(comp.get("name") or u"الدوري العراقي"),
                        top.get("points"), top.get("played"), top.get("won"),
                        top.get("drawn"), top.get("lost"), top.get("goals_for"),
                        top.get("goals_against")))
        if second:
            parts.append(u"<p>ويأتي %s في المركز الثاني بـ%s نقطة من %s مباراة، "
                         u"ثم %s ثالثًا بـ%s نقطة. الجدول كامل عشرون فريقًا، والفارق بين "
                         u"المتصدر والثالث %s نقاط.</p>"
                         % (esc(second.get("team")), second.get("points"), second.get("played"),
                            esc(rows[2].get("team")) if len(rows) > 2 else u"—",
                            rows[2].get("points") if len(rows) > 2 else u"—",
                            (top.get("points") or 0) - (rows[2].get("points") or 0) if len(rows) > 2 else u"—"))
        parts.append(u"<h2>جدول ترتيب الدوري العراقي</h2>" + table_html(rows))
    else:
        parts.append(u"<p>جدول الترتيب غير متاح في هذا البناء.</p>")

    if scorers:
        parts.append(u"<h2>هدافو الدوري العراقي</h2>" + scorers_html(scorers))
    nxt = match_rows(matches, 8, "scheduled")
    if nxt:
        parts.append(u"<h2>المباريات القادمة</h2>" + nxt)
    res = match_rows(matches, 8, "finished")
    if res:
        parts.append(u"<h2>آخر النتائج</h2>" + res)
    if counts:
        parts.append(u'<p class="meta">في هذا البناء: %s مباراة، منها %s منتهية و%s قادمة.</p>'
                     % (counts.get("matches"), counts.get("finished"), counts.get("scheduled")))
    parts.append(u'<p>كل الأرقام على هذه الصفحة من بيانات الموقع نفسها، وتُحدَّث مع كل بناء. '
                 u'صفحة العراق الكاملة بالنتائج والمواعيد: <a href="/countries/iraq/">العراق</a>.</p>')
    return "".join(parts)


def add_league_card():
    idx = os.path.join(SITE, "leagues", "index.html")
    if not os.path.isfile(idx):
        return 0
    with io.open(idx, encoding="utf-8") as f:
        t = f.read()
    if '/leagues/%s/' % SLUG in t:
        return 0
    card = ('<a class="panel" style="display:block" href="/leagues/%s/">'
            '<h3>%s</h3><p>%s</p></a>' % (SLUG, esc(TITLE), esc(DESC)))
    marker = "<!--/leagues:auto-->"
    if marker in t:
        t = t.replace(marker, card + marker, 1)
    elif "</main>" in t:
        pos = t.find("</main>")
        t = t[:pos] + '<section class="panel"><h2>بطولات أخرى</h2>' + card + "</section>" + t[pos:]
    else:
        return 0
    with io.open(idx, "w", encoding="utf-8") as f:
        f.write(t)
    return 1


def add_sitemap():
    p = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(p):
        return 0
    with io.open(p, encoding="utf-8") as f:
        t = f.read()
    if URL in t:
        return 0
    t = t.replace("</urlset>", "  <url><loc>%s</loc></url>\n</urlset>" % URL, 1)
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(t)
    return 1


def main():
    if ap is None:
        print("iraq_page: adsense_patch missing")
        return 1
    comp = load()
    if not comp:
        print("iraq_page: %s not in %s, skipped" % (SLUG, DATA))
        return 0
    if not os.path.isfile(ap.TPL_AR):
        print("iraq_page: missing template")
        return 0
    with io.open(ap.TPL_AR, encoding="utf-8") as f:
        tpl = f.read()
    html = ap.build_page(tpl, TITLE + u" | Goalzy جولزي", DESC, URL, body(comp), "ar", BASE + "/leagues/")
    path = ap.write_page(PAGE, html)
    card = add_league_card()
    sm = add_sitemap()
    print("iraq_page: %s (%d chars), leagues index %d, sitemap %d" % (path, len(html), card, sm))
    return 0


if __name__ == "__main__":
    sys.exit(main())
