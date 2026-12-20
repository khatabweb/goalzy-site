#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give the match centre a real text block, built from this build's match pages.

Google crawls /matches/ and does not index it. The page had a heading, a meta
line and a grid of cards; the cards are the only place the matches appear, and
a card grid is not much for a crawler to read. This step writes a short Arabic
summary above the grid: today's finished results with their scores, the matches
that have not started, and one paragraph that says what the page is and how it
updates. Every line links to the match page it came from, so the match centre
also becomes an internal-links hub for the match pages.

The block is rebuilt on every run (markers keep it to one copy) because the
matches change every day.

Usage (from work/):  python3 ../matches_text_patch.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
START = "<!--gz-matches-text-->"
END = "<!--/gz-matches-text-->"
TITLE = re.compile(r"<title>(.*?)</title>", re.S)


def read(p):
    with io.open(p, encoding="utf-8", errors="ignore") as f:
        return f.read()


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def strip_tags(t):
    return re.sub(r"<[^>]+>", "", t).strip()


def score_of(h, desc):
    """The final score, from the score element or from the page description."""
    m = re.search(r'<div[^>]*>\s*(\d{1,2})\s*-\s*(\d{1,2})\s*</div>', h)
    if m:
        return m.group(1), m.group(2)
    m = re.search(u"\u0627\u0644\u0646\u062a\u064a\u062c\u0629 \u0627\u0644\u0646\u0647\u0627\u0626\u064a\u0629\\s*(\\d{1,2})\\s*-\\s*(\\d{1,2})", desc or "")
    if m:
        return m.group(1), m.group(2)
    return None


def teams_of(h, desc, label):
    """(team A, team B) from the h1, else from the description, else None."""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
    h1 = strip_tags(m.group(1)) if m else ""
    h1 = h1.split(u"\u2014")[0].strip()
    if u" \u0636\u062f " in h1:
        a, b = h1.split(u" \u0636\u062f ", 1)
        return a.strip(), b.strip()
    for sep in (u" \u0645\u0639 ", u" \u0648"):
        m2 = re.search(u"^(.+?)" + re.escape(sep) + u"(.+?)(?:\\s+\u0641\u064a|$)", desc or "")
        if m2:
            return m2.group(1).strip(), m2.group(2).strip()
    if u" \u0648" in label:
        a, b = label.split(u" \u0648", 1)
        return a.strip(), b.strip()
    return None


def scan():
    """(finished, upcoming) lists of (label, href, league) from the match pages."""
    d = os.path.join(SITE, "matches")
    if not os.path.isdir(d):
        return [], []
    finished, upcoming = [], []
    for slug in sorted(os.listdir(d)):
        p = os.path.join(d, slug, "index.html")
        if not os.path.isfile(p):
            continue
        h = read(p)
        m = TITLE.search(h)
        if not m:
            continue
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        head = title.split("|")[0].strip()
        if u" \u2014 " in head:
            label, tail = head.split(u" \u2014 ", 1)
        else:
            label, tail = head, ""
        label = label.strip()
        dm = re.search(r'<meta name="description" content="([^"]*)"', h)
        desc = dm.group(1) if dm else ""
        score = score_of(h, desc)
        teams = teams_of(h, desc, label)
        if score and teams:
            label = u"%s %s-%s %s" % (teams[0], score[0], score[1], teams[1])
        else:
            label = re.sub(u"^(\u0646\u062a\u064a\u062c\u0629 \u0645\u0628\u0627\u0631\u0627\u0629|\u0645\u0648\u0639\u062f \u0645\u0628\u0627\u0631\u0627\u0629)\\s*", "", label)
        league = tail.replace(u"\u0646\u062a\u064a\u062c\u0629 \u0645\u0628\u0627\u0631\u0627\u0629", "").replace(u"\u0645\u0648\u0639\u062f \u0645\u0628\u0627\u0631\u0627\u0629", "").strip()
        league = re.sub(u"^(\u0641\u064a|\u0645\u0646)\\s+", "", league)
        href = "/matches/%s/" % slug
        if u"\u0627\u0646\u062a\u0647\u062a" in h:
            finished.append((label, href, league))
        else:
            upcoming.append((label, href, league))
    return finished, upcoming


def block(finished, upcoming):
    out = ['<section class="panel" style="margin:18px 0">',
           u'<h2>نتائج اليوم وأهم المباريات كنص</h2>']
    if finished:
        out.append(u'<h3>نتائج انتهت اليوم</h3><ul>')
        for label, href, league in finished[:10]:
            extra = (u" — %s" % esc(league)) if league else u""
            out.append(u'<li><a href="%s">%s</a>%s</li>' % (href, esc(label), extra))
        out.append(u'</ul>')
    if upcoming:
        out.append(u'<h3>مباريات لم تبدأ بعد</h3><ul>')
        for label, href, league in upcoming[:10]:
            extra = (u" — %s" % esc(league)) if league else u""
            out.append(u'<li><a href="%s">%s</a>%s</li>' % (href, esc(label), extra))
        out.append(u'</ul>')
    total = len(finished) + len(upcoming)
    out.append(
        u'<p class="meta">الصفحة دي بتجمع مباريات اليوم في الدوريات اللي بنغطيها: '
        u'%d مباراة في هذا البناء، منهم %d انتهت و%d لسه. كل نتيجة هنا بتفتح صفحة المباراة '
        u'بالتفاصيل (التاريخ والملعب والترتيب وآخر خمس نتائج للفريقين)، والصفحة بتتحدّث مع كل بناء '
        u'كل ساعتين، والنتائج المباشرة في <a href="/live/">صفحة النتائج المباشرة</a>.</p>'
        % (total, len(finished), len(upcoming)))
    out.append(u'</section>')
    return "".join(out)


def main(site=None):
    global SITE
    if site:
        SITE = site
    p = os.path.join(SITE, "matches", "index.html")
    if not os.path.isfile(p):
        print("matches_text: no match centre page")
        return 0
    finished, upcoming = scan()
    if not finished and not upcoming:
        print("matches_text: no match pages to summarise")
        return 0
    h = read(p)
    new = START + block(finished, upcoming) + END
    if START in h and END in h:
        h = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: new, h, count=1, flags=re.S)
    elif '<div class="mc-wrap">' in h:
        h = h.replace('<div class="mc-wrap">', new + '<div class="mc-wrap">', 1)
    elif "</main>" in h:
        h = h.replace("</main>", new + "</main>", 1)
    else:
        print("matches_text: no insertion point")
        return 0
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(h)
    print("matches_text: %d finished, %d upcoming, block written" % (len(finished), len(upcoming)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
