# -*- coding: utf-8 -*-
"""Internal links to the Arab league pages from the homepage and /standings/.

Runs late in the build, after the homepage and the standings page exist, and
writes one marked block into each. The marker is removed first, so a rebuild
replaces the block instead of stacking another copy on top of it.
"""
import io
import os
import re

SITE = "site"

LEAGUES = [
    ("iraq", u"الدوري العراقي الممتاز"),
    ("qatar", u"دوري نجوم قطر"),
    ("jordan", u"الدوري الأردني للمحترفين"),
]

LEAGUES_EN = [
    ("iraq", u"Iraq Stars League"),
    ("qatar", u"Qatar Stars League"),
    ("jordan", u"Jordanian Pro League"),
]


def marked(key, html):
    return "<!--%s-->%s<!--/%s-->" % (key, html, key)


def strip_marked(html, key):
    return re.sub(r"<!--%s-->.*?<!--/%s-->" % (key, key), "", html, flags=re.S)


def block(headline, live):
    cards = "".join(
        '<a class="card" href="/countries/%s/"><h3>ترتيب %s</h3>'
        '<p class="meta">الجدول والنتائج والهدافون</p></a>' % (slug, name)
        for slug, name in live)
    return ('<section class="panel" style="margin-top:18px"><h2>%s</h2><div class="grid">%s</div>'
            '<p class="meta">تابع أيضاً <a href="/countries/">الدول العربية</a> و'
            '<a href="/standings/">ترتيب الدوريات</a>.</p></section>' % (headline, cards))


def block_en(headline, live):
    cards = "".join(
        '<a class="card" href="/en/countries/%s/"><h3>%s</h3>'
        '<p class="meta">Table, results and scorers</p></a>' % (slug, name)
        for slug, name in live)
    return ('<section class="panel" style="margin-top:18px"><h2>%s</h2><div class="grid">%s</div>'
            '<p class="meta">See also <a href="/en/countries/">Arab leagues by country</a> and '
            '<a href="/en/standings/">league standings</a>.</p></section>' % (headline, cards))


def insert_home_en(html, blk):
    key = "arablinks-home-en"
    html = strip_marked(html, key)
    i = html.find(u"Explore Goalzy")
    j = html.rfind("<section", 0, i) if i > 0 else -1
    if j < 0:
        j = html.find("</main>")
    if j < 0:
        return html
    return html[:j] + marked(key, blk) + html[j:]


def insert_standings_en(html, blk):
    key = "arablinks-standings-en"
    html = strip_marked(html, key)
    j = html.find("</main>")
    if j < 0:
        j = html.find("<footer")
    if j < 0:
        return html
    return html[:j] + marked(key, blk) + html[j:]


def insert_home(html, blk):
    key = "arablinks-home"
    html = strip_marked(html, key)
    i = html.find(u"أقسام الموقع")
    j = html.rfind('<div class="grid"', 0, i) if i > 0 else -1
    if j < 0:
        j = html.find("</main>")
    if j < 0:
        return html
    return html[:j] + marked(key, blk) + html[j:]


def insert_standings(html, blk):
    key = "arablinks-standings"
    html = strip_marked(html, key)
    j = html.find("</main>")
    if j < 0:
        j = html.find("<footer")
    if j < 0:
        return html
    return html[:j] + marked(key, blk) + html[j:]


def main():
    if not os.path.isdir(SITE):
        print("arab_links: site/ not found, skipped")
        return
    live = [(s, n) for s, n in LEAGUES
            if os.path.isfile(os.path.join(SITE, "countries", s, "index.html"))]
    if not live:
        print("arab_links: no Arab country pages built, skipped")
        return
    live_en = [(s, n) for s, n in LEAGUES_EN
               if os.path.isfile(os.path.join(SITE, "en", "countries", s, "index.html"))]
    jobs = [(os.path.join(SITE, "index.html"), insert_home, block,
             u"دوريات عربية: العراق وقطر والأردن", live),
            (os.path.join(SITE, "standings", "index.html"), insert_standings, block,
             u"ترتيب الدوريات العربية: العراق وقطر والأردن", live),
            (os.path.join(SITE, "en", "index.html"), insert_home_en, block_en,
             u"Arab leagues: Iraq, Qatar and Jordan", live_en),
            (os.path.join(SITE, "en", "standings", "index.html"), insert_standings_en, block_en,
             u"Arab league standings: Iraq, Qatar and Jordan", live_en)]
    done = []
    for path, fn, mkblock, head, items in jobs:
        if not items or not os.path.isfile(path):
            print("arab_links: %s skipped (no pages or not built)" % path)
            continue
        html = io.open(path, encoding="utf-8").read()
        new = fn(html, mkblock(head, items))
        if new != html:
            io.open(path, "w", encoding="utf-8").write(new)
            done.append(path)
            print("arab_links: %s updated (%d -> %d bytes)" % (path, len(html), len(new)))
    print("arab_links: pages updated %d (%s)" % (len(done), ", ".join(done)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("arab_links: skipped (%s)" % exc)
