#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Never let the English homepage go missing.

goalzy.py is supposed to write site/en/index.html. When it does not (an
empty English news feed, a fetch error), every later patch silently skips
the page and /en/ returns 404. This step runs right after the build: if
the file is there it does nothing, and if it is missing it rebuilds the
page from the English shell that does exist, with the real links and the
gz-news marker the daily pass fills with news and league sections.

Usage (from work/):  python3 ../en_home_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
TARGET = os.path.join(SITE, "en", "index.html")
SHELLS = ("en/matches/index.html", "en/standings/index.html", "en/blog/index.html", "en/news/index.html")
TITLE = "Goalzy: Arab and world football news, results and tables"
DESC = ("Goalzy in English: today's matches, league standings, top scorers and results from the "
        "Egyptian Premier League, the Saudi, UAE, Kuwait and Qatar leagues, and world football.")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def shell():
    for rel in SHELLS:
        p = os.path.join(SITE, rel)
        if os.path.isfile(p):
            return io.open(p, encoding="utf-8").read()
    return None


def build(src):
    m = re.search(r"<main[\s\S]*?</main>", src)
    if not m:
        return None
    head, tail = src[:m.start()], src[m.end():]
    head = re.sub(r"<title>[\s\S]*?</title>", "<title>%s</title>" % esc(TITLE), head, count=1)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda x: x.group(1) + esc(DESC) + x.group(2), head, count=1)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda x: x.group(1) + BASE + "/en/" + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda x: x.group(1) + BASE + "/en/" + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda x: x.group(1) + esc(TITLE) + x.group(2), head, count=1)
    body = (
        u'<main><div class="wrap">'
        u'<h1>%s</h1>'
        u'<p class="meta">Today&#x27;s matches, standings, top scorers and results, updated with every build.</p>'
        u'<section id="gz-news"><h2>Latest</h2>'
        u'<p>Match reports and table stories appear here as soon as a match finishes.</p></section>'
        u'<section class="panel"><h2>Explore Goalzy</h2><ul>'
        u'<li><a href="/en/matches/">Today&#x27;s matches and results</a></li>'
        u'<li><a href="/en/standings/">League standings</a></li>'
        u'<li><a href="/en/scorers/">Top scorers</a></li>'
        u'<li><a href="/en/leagues/">Leagues</a></li>'
        u'<li><a href="/en/countries/">Arab leagues by country</a></li>'
        u'<li><a href="/en/blog/">Blog</a></li>'
        u'<li><a href="/">النسخة العربية</a></li>'
        u'</ul></section>'
        u'</div></main>'
    ) % esc(TITLE)
    return head + body + tail


def main():
    if not os.path.isdir(SITE):
        print("en_home: site/ not found, skipped")
        return 0
    if os.path.isfile(TARGET) and os.path.getsize(TARGET) > 2000:
        print("en_home: en/index.html present (%d bytes), nothing to do" % os.path.getsize(TARGET))
        return 0
    src = shell()
    if not src:
        print("en_home: no English shell found, cannot rebuild")
        return 1
    page = build(src)
    if not page:
        print("en_home: shell has no <main>, cannot rebuild")
        return 1
    os.makedirs(os.path.join(SITE, "en"), exist_ok=True)
    io.open(TARGET, "w", encoding="utf-8").write(page)
    sm = os.path.join(SITE, "sitemap.xml")
    if os.path.isfile(sm):
        s = io.open(sm, encoding="utf-8").read()
        url = BASE + "/en/"
        if url + "<" not in s and ("<loc>%s</loc>" % url) not in s:
            s = s.replace("</urlset>", "<url><loc>%s</loc><changefreq>hourly</changefreq></url></urlset>" % url, 1)
            io.open(sm, "w", encoding="utf-8").write(s)
    print("en_home: rebuilt en/index.html (%d bytes) and added it to the sitemap" % len(page))
    return 0


if __name__ == "__main__":
    sys.exit(main())
