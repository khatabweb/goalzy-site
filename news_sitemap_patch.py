#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Google News sitemap and a published date on every article page.

The news sitemap used to be written from a list that outlived the pages, so it
listed two articles while the site published dozens. This step walks the blog
pages the build actually wrote and derives everything from the page itself:

  * /news-sitemap.xml  one <url> per article, newest first, capped at 1000,
    in the Google News shape (news:news + publication + publication_date +
    title), each entry pointing at a page that exists in this build;
  * every article page gets a visible "نُشر في <date>" line, an
    article:published_time meta tag and a datePublished in the schema, all
    taken from the date already on the page. No date is invented: when a page
    carries none, the build writes nothing rather than a guess.

Usage (from work/):  python3 ../news_sitemap_patch.py site [.]
"""
import html
import io
import os
import re
import sys
from datetime import datetime, timedelta, timezone

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
OUT = os.path.join(SITE, "news-sitemap.xml")
MAX_URLS = 1000
WINDOW_DAYS = 2  # Google News: only articles created in the last two days

H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
TITLE_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.I)
ISO_RE = re.compile(r"(20\d\d-\d\d-\d\d)(?:[ T](\d\d:\d\d))?")
AR_MONTHS = {u"يناير": 1, u"فبراير": 2, u"مارس": 3, u"أبريل": 4, u"ابريل": 4, u"مايو": 5,
             u"يونيو": 6, u"يوليو": 7, u"أغسطس": 8, u"اغسطس": 8, u"سبتمبر": 9,
             u"أكتوبر": 10, u"اكتوبر": 10, u"نوفمبر": 11, u"ديسمبر": 12}
AR_DATE_RE = re.compile(u"(\\d{1,2})\\s+(" + "|".join(AR_MONTHS) + u")\\s+(20\\d\\d)")
MARK = u"gz-published"


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def esc(text):
    return html.escape(text or "", quote=True)


def page_title(src):
    m = H1_RE.search(src)
    if m and clean(m.group(1)):
        return clean(m.group(1))
    m = TITLE_RE.search(src)
    if not m:
        return ""
    return re.split(r"\s+[|\u2014\u2013-]\s+", clean(m.group(1)))[0].strip()


META_P_RE = re.compile(r'<p([^>]*)>([\s\S]{0,300}?)</p>', re.I)


def _meta_blocks(src):
    """(attributes, text) for the small meta paragraphs, stamp excluded."""
    out = []
    for attrs, body in META_P_RE.findall(src):
        if 'meta' not in attrs:
            continue
        if MARK in attrs:
            continue
        out.append((attrs, body))
    return out[:4]


def page_date(src):
    """The date the page itself carries, or None. Never today's build date."""
    blocks = _meta_blocks(src)
    for _attrs, body in blocks:
        if (u"\u062a\u062d\u062f\u064a\u062b" in body or u"\u0646\u064f\u0634\u0631" in body
                or u"\u0646\u0634\u0631" in body):
            when = _date_from(body)
            if when is not None:
                return when
    for _attrs, body in blocks:
        if u"\u0628\u064a\u0627\u0646\u0627\u062a \u0627\u0644\u0645\u0648\u0642\u0639" in body:
            continue
        when = _date_from(body)
        if when is not None:
            return when
    return _date_from(src)


def _date_from(src):
    m = AR_DATE_RE.search(src)
    if m:
        try:
            return datetime(int(m.group(3)), AR_MONTHS[m.group(2)], int(m.group(1)))
        except ValueError:
            pass
    for m in ISO_RE.finditer(src):
        try:
            return datetime.strptime(m.group(1) + " " + (m.group(2) or "00:00"), "%Y-%m-%d %H:%M")
        except ValueError:
            continue
    return None


def ar_date(dt):
    months = [u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو", u"يوليو",
              u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"]
    return u"%d %s %d" % (dt.day, months[dt.month - 1], dt.year)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+02:00")


def article_pages():
    out = []
    blog = os.path.join(SITE, "blog")
    if not os.path.isdir(blog):
        return out
    for name in sorted(os.listdir(blog)):
        page = os.path.join(blog, name, "index.html")
        if os.path.isfile(page):
            out.append((name, page))
    return out


def stamp_page(page, title, when):
    """Visible line, published_time meta and schema date, once per page."""
    with io.open(page, encoding="utf-8") as fh:
        src = fh.read()
    orig = src
    if MARK not in src:
        line = (u'<p class="meta %s">نُشر في %s</p>' % (MARK, ar_date(when)))
        m = re.search(r"(?is)<h1[^>]*>[\s\S]*?</h1>", src)
        if m:
            src = src[:m.end()] + line + src[m.end():]
    if 'property="article:published_time"' not in src and "</head>" in src:
        src = src.replace(
            "</head>",
            '<meta property="article:published_time" content="%s">\n</head>' % iso(when), 1)
    if '"datePublished"' not in src and "</head>" in src:
        schema = ('<script type="application/ld+json">{"@context":"https://schema.org",'
                  '"@type":"Article","headline":%s,"datePublished":"%s","dateModified":"%s",'
                  '"inLanguage":"ar","mainEntityOfPage":{"@type":"WebPage","@id":"%s"},'
                  '"publisher":{"@type":"Organization","name":"Goalzy","url":"%s/"}}'
                  "</script>\n" % (
                      _json_str(title), iso(when), iso(when),
                      BASE + page_url_slug(page), BASE))
        src = src.replace("</head>", schema + "</head>", 1)
    if src != orig:
        with io.open(page, "w", encoding="utf-8") as fh:
            fh.write(src)
        return 1
    return 0


def _json_str(s):
    return '"%s"' % (s or "").replace("\\", "\\\\").replace('"', '\\"')


def page_url_slug(page):
    name = os.path.basename(os.path.dirname(page))
    return "/blog/%s/" % name


def main():
    pages = article_pages()
    if not pages:
        print("news_sitemap: no blog pages, nothing to do")
        return
    entries = []
    stamped = 0
    undated = []
    for name, page in pages:
        with io.open(page, encoding="utf-8") as fh:
            src = fh.read()
        title = page_title(src)
        when = page_date(src)
        if when is None:
            undated.append(name)
            continue
        url = "%s/blog/%s/" % (BASE, name)
        entries.append({"url": url, "title": title or name, "when": when, "page": page})
    entries.sort(key=lambda e: e["when"], reverse=True)
    for e in entries:
        stamped += stamp_page(e["page"], e["title"], e["when"])
    # Google News only takes articles created in the last two days; older ones
    # stay in sitemap.xml. A page's date is read from the page itself, never
    # invented or moved, so nothing old is pushed into the window.
    cutoff = datetime.now() - timedelta(days=WINDOW_DAYS)
    recent = [e for e in entries if e["when"] >= cutoff][:MAX_URLS]
    body = []
    for e in recent:
        body.append(
            "<url><loc>%s</loc><news:news><news:publication>"
            "<news:name>Goalzy</news:name><news:language>ar</news:language>"
            "</news:publication><news:publication_date>%s</news:publication_date>"
            "<news:title>%s</news:title></news:news></url>"
            % (esc(e["url"]), iso(e["when"]), esc(e["title"])))
    xml = (u'<?xml version="1.0" encoding="UTF-8"?>\n'
           u'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           u'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
           + "\n".join(body) + u"\n</urlset>\n")
    old = ""
    if os.path.isfile(OUT):
        with io.open(OUT, encoding="utf-8", errors="replace") as fh:
            old = fh.read()
    if old != xml:
        with io.open(OUT, "w", encoding="utf-8") as fh:
            fh.write(xml)
    print("news_sitemap: %d article page(s), %d in the %d-day window, %d older kept out, "
          "%d stamped, undated=%s"
          % (len(pages), len(recent), WINDOW_DAYS, len(entries) - len(recent), stamped,
             ",".join(undated[:5]) if undated else "none"))


if __name__ == "__main__":
    main()
