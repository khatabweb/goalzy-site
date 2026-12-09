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
    jobs = ((os.path.join(SITE, "index.html"), insert_home,
             u"دوريات عربية: العراق وقطر والأردن"),
            (os.path.join(SITE, "standings", "index.html"), insert_standings,
             u"ترتيب الدوريات العربية: العراق وقطر والأردن"))
    done = []
    for path, fn, head in jobs:
        if not os.path.isfile(path):
            print("arab_links: %s not built, skipped" % path)
            continue
        html = io.open(path, encoding="utf-8").read()
        new = fn(html, block(head, live))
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
