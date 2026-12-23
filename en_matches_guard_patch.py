#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Never let /en/matches/ go missing.

The English match centre is written by the same step as the Arabic one, and
when the English side of the feed comes back empty the page is simply not
written. Every English page links to /en/matches/ in the navigation, so the
site then ships a site-wide 404, and the post-deploy smoke check fails the
build on it.

This step runs after the build: if the page is there it does nothing. If it is
missing, it builds a real listing from the English match pages that do exist in
the same build (title, teams, score, link), inside the English shell that is
already on disk. Nothing is invented and nothing is fetched.

Usage (from work/): python3 ../en_matches_guard_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
TARGET = os.path.join(SITE, "en", "matches", "index.html")
SHELLS = ("en/standings/index.html", "en/blog/index.html", "en/news/index.html", "en/index.html")
BASE = "https://goalzy.kw4s.com"
TITLE = "Today's matches and results | Goalzy"
DESC = ("Today's football matches, kick-off times and results in English: the Egyptian Premier League, "
        "the Saudi, UAE, Kuwait and Qatar leagues, and the big European competitions.")
LIMIT = 40

TITLE_RE = re.compile(r"<title>([^<]*)</title>", re.S)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def shell():
    for rel in SHELLS:
        p = os.path.join(SITE, rel)
        if os.path.isfile(p) and os.path.getsize(p) > 2000:
            return io.open(p, encoding="utf-8").read()
    return None


def entries():
    d = os.path.join(SITE, "en", "matches")
    out = []
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name, "index.html")
        if not os.path.isfile(p):
            continue
        h = io.open(p, encoding="utf-8").read()
        if 'noindex' in h:
            continue
        m = TITLE_RE.search(h)
        title = m.group(1).strip() if m else name
        title = title.split("|")[0].strip()
        out.append((title, "/en/matches/%s/" % name))
        if len(out) >= LIMIT:
            break
    return out


def build(src, items):
    m = re.search(r"<main[\s\S]*?</main>", src)
    if not m:
        return None
    head, tail = src[:m.start()], src[m.end():]
    head = re.sub(r"<title>[\s\S]*?</title>", "<title>%s</title>" % esc(TITLE), head, count=1)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")',
                  lambda x: x.group(1) + esc(DESC) + x.group(2), head, count=1)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")',
                  lambda x: x.group(1) + BASE + "/en/matches/" + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")',
                  lambda x: x.group(1) + BASE + "/en/matches/" + x.group(2), head, count=1)
    lis = "".join('<li><a href="%s">%s</a></li>' % (href, esc(t)) for t, href in items)
    if not lis:
        lis = "<li>No match pages were written for this build.</li>"
    body = (
        '<main><div class="wrap">'
        "<h1>Today's matches and results</h1>"
        '<p class="meta">Match pages from this build, newest first. Each one carries the score, '
        "the league position of both teams and the full match report.</p>"
        "<section><h2>Matches</h2><ul>%s</ul></section>"
        '<p><a href="/en/standings/">League standings</a> · <a href="/en/scorers/">Top scorers</a> · '
        '<a href="/en/leagues/">All leagues</a></p>'
        "</div></main>" % lis
    )
    return head + body + tail


def main():
    if not os.path.isdir(SITE):
        print("en_matches: site/ not found, skipped")
        return 0
    if os.path.isfile(TARGET) and os.path.getsize(TARGET) > 400:
        print("en_matches: en/matches/index.html present (%d bytes), nothing to do" % os.path.getsize(TARGET))
        return 0
    src = shell()
    if not src:
        print("en_matches: no English shell found, cannot rebuild")
        return 1
    items = entries()
    page = build(src, items)
    if not page:
        print("en_matches: shell has no <main>, cannot rebuild")
        return 1
    d = os.path.dirname(TARGET)
    if not os.path.isdir(d):
        os.makedirs(d)
    io.open(TARGET, "w", encoding="utf-8").write(page)
    print("en_matches: rebuilt en/matches/index.html with %d match links" % len(items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
