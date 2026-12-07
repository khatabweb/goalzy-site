#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fill the English blog index.

/en/blog/ shipped with an empty <div class="cards"></div>: no article was
ever linked from it, so the six English league-analysis pages and the
explainers sat in the sitemap with nothing pointing at them. This step
lists every English article that exists, then adds a panel of the English
league pages. Only pages that are actually on disk are linked.

Usage (from work/):  python3 ../en_blog_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
ENB = os.path.join(SITE, "en", "blog")
INDEX = os.path.join(ENB, "index.html")
MARK_OPEN = "<!--blog:auto-->"
MARK_CLOSE = "<!--/blog:auto-->"
LEAGUE_MARK = "<!--blog:leagues-->"
BASE = "https://goalzy.kw4s.com"

# league page slug -> English label; only linked when the page exists
LEAGUES = (
    ("premier-league", "Premier League"),
    ("la-liga", "LaLiga"),
    ("serie-a", "Serie A"),
    ("bundesliga", "Bundesliga"),
    ("ligue-1", "Ligue 1"),
    ("saudi-league", "Saudi Pro League"),
    ("egyptian-league", "Egyptian Premier League"),
    ("uae-pro-league", "UAE Pro League"),
    ("kuwait-premier-league", "Kuwait Premier League"),
    ("qatar-stars-league", "Qatar Stars League"),
)


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def articles():
    out = []
    if not os.path.isdir(ENB):
        return out
    for name in sorted(os.listdir(ENB)):
        d = os.path.join(ENB, name)
        f = os.path.join(d, "index.html")
        if name == "index.html" or not os.path.isfile(f):
            continue
        try:
            h = io.open(f, encoding="utf-8").read()
        except Exception:
            continue
        m = re.search(r"<title>([\s\S]*?)</title>", h)
        title = clean(m.group(1)) if m else name
        title = re.sub(r"\s*\|\s*Goalzy\s*$", "", title)
        md = re.search(r'<meta name="description" content="([^"]*)"', h)
        desc = clean(md.group(1)) if md else u""
        if len(desc) > 165:
            desc = desc[:162].rstrip() + u"\u2026"
        out.append((name, title, desc))
    return out


def card(name, title, desc):
    return (u'<article class="card"><h3><a href="/en/blog/%s/">%s</a></h3><p>%s</p></article>'
            % (name, esc(title), esc(desc)))


def league_panel():
    links = []
    for slug, label in LEAGUES:
        if os.path.isfile(os.path.join(SITE, "en", "leagues", slug, "index.html")):
            links.append(u'<li><a href="/en/leagues/%s/">%s table</a></li>' % (slug, esc(label)))
    if not links:
        return u""
    return (LEAGUE_MARK + u'<section class="panel"><h2>League tables</h2><ul>%s</ul></section>'
            % u"".join(links))


def main():
    if not os.path.isfile(INDEX):
        print("en_blog: %s not found, skipped" % INDEX)
        return 0
    items = articles()
    if not items:
        print("en_blog: no English articles on disk, index left alone")
        return 0
    index = io.open(INDEX, encoding="utf-8").read()
    # drop a panel written by an earlier run before deciding what to insert
    index = re.sub(re.escape(LEAGUE_MARK) + r"[\s\S]*?</section>", u"", index)
    cards = u"".join(card(*it) for it in items)
    block = MARK_OPEN + cards + MARK_CLOSE
    if MARK_OPEN in index:
        new = re.sub(re.escape(MARK_OPEN) + r"[\s\S]*?" + re.escape(MARK_CLOSE), lambda m: block, index, count=1)
    elif u'<div class="cards"></div>' in index:
        new = index.replace(u'<div class="cards"></div>', u'<div class="cards">%s</div>' % block, 1)
    else:
        new = index.replace(u"</main>", u'<div class="cards">%s</div></main>' % block, 1)
    panel = league_panel()
    if panel:
        new = new.replace(u"</main>", panel + u"</main>", 1)
    if new != index:
        io.open(INDEX, "w", encoding="utf-8").write(new)
    print("en_blog: linked %d articles%s" % (len(items), ", plus the league panel" if panel else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
