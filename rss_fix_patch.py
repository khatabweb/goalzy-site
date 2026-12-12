#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build rss.xml from the pages this site writes itself.

The feed used to be assembled from the news list, and every one of those pages
is deleted later in the build on purpose (no republished outlet content), so
the feed was 25 dead links. This step rewrites the feed from the pages that
actually ship: the match reports under /news/match-*/ and the blog articles
under /blog/. Nothing is invented: an item is written only for a page that
exists in this build.

Usage (from work/):  python3 ../rss_own_patch.py [site]
"""
import html
import io
import os
import re
import sys
import time
from datetime import datetime, timezone

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
OUT = os.path.join(SITE, "rss.xml")
MAX_ITEMS = 25
MIN_ITEMS = 5

H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
TITLE_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.I)
DESC_RE = re.compile(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', re.I)
DESC_RE2 = re.compile(r'<meta[^>]+content="([^"]*)"[^>]+name="description"', re.I)
ISO_RE = re.compile(r"(20\d\d-\d\d-\d\d)(?:[ T](\d\d:\d\d))?")
AR_MONTHS = {"يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6,
             "يوليو": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10,
             "نوفمبر": 11, "ديسمبر": 12}
AR_DATE_RE = re.compile(u"(\\d{1,2})\\s+(" + "|".join(AR_MONTHS) + u")\\s+(20\\d\\d)")


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


META_P_RE = re.compile(r'<p[^>]*class="[^"]*meta[^"]*"[^>]*>([\s\S]{0,300}?)</p>', re.I)


def _date_from(text):
    """A date inside one short piece of page text, or None."""
    m = AR_DATE_RE.search(text)
    if m:
        try:
            return datetime(int(m.group(3)), AR_MONTHS[m.group(2)], int(m.group(1)))
        except Exception:
            return None
    m = ISO_RE.search(text)
    if m:
        hhmm = m.group(2) or "00:00"
        try:
            return datetime.strptime(m.group(1) + " " + hhmm, "%Y-%m-%d %H:%M")
        except Exception:
            return None
    return None


def page_facts(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    title = ""
    m = H1_RE.search(src)
    if m:
        title = clean(m.group(1))
    if not title:
        m = TITLE_RE.search(src)
        if m:
            title = re.split(r"\s+[|\u2014\u2013-]\s+", clean(m.group(1)))[0].strip()
    desc = ""
    m = DESC_RE.search(src) or DESC_RE2.search(src)
    if m:
        desc = clean(m.group(1))
    metas = [clean(x) for x in META_P_RE.findall(src)]
    when = None
    for txt in metas:
        if u"\u062a\u062d\u062f\u064a\u062b" in txt or u"\u0646\u064f\u0634\u0631" in txt or u"\u0646\u0634\u0631" in txt:
            when = _date_from(txt)
            if when is not None:
                break
    if when is None:
        for txt in metas:
            when = _date_from(txt)
            if when is not None:
                break
    if when is None:
        when = _date_from(src)
    if when is None:
        when = datetime.fromtimestamp(os.path.getmtime(path))
    return title, desc, when


def collect():
    items = []
    news = os.path.join(SITE, "news")
    if os.path.isdir(news):
        for name in sorted(os.listdir(news)):
            if not name.startswith("match-"):
                continue
            page = os.path.join(news, name, "index.html")
            if not os.path.isfile(page):
                continue
            title, desc, when = page_facts(page)
            if not title:
                continue
            items.append({"url": "%s/news/%s/" % (BASE, name), "title": title, "desc": desc,
                          "when": when, "cat": u"تقرير مباراة"})
    blog = os.path.join(SITE, "blog")
    if os.path.isdir(blog):
        for name in sorted(os.listdir(blog)):
            page = os.path.join(blog, name, "index.html")
            if not os.path.isfile(page):
                continue
            title, desc, when = page_facts(page)
            if not title:
                continue
            items.append({"url": "%s/blog/%s/" % (BASE, name), "title": title, "desc": desc,
                          "when": when, "cat": u"تحليل"})
    items.sort(key=lambda x: x["when"], reverse=True)
    return items[:MAX_ITEMS]


def esc(text):
    return html.escape(text or "", quote=True)


def main():
    items = collect()
    if len(items) < MIN_ITEMS:
        print("rss_own: only %d page(s) found, leaving rss.xml untouched" % len(items))
        return
    body = []
    for it in items:
        body.append(
            "<item><title>%s</title>\n<link>%s</link>\n<guid isPermaLink=\"true\">%s</guid>\n"
            "<pubDate>%s</pubDate>\n<category>%s</category>\n<description>%s</description></item>"
            % (esc(it["title"]), esc(it["url"]), esc(it["url"]),
               it["when"].strftime("%a, %d %b %Y %H:%M:%S +0200"),
               esc(it["cat"]), esc(it["desc"][:280])))
    xml_text = (u'<?xml version="1.0" encoding="UTF-8"?>\n'
                u'<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
                u"<title>Goalzy — جولزي</title><link>%s/</link>\n"
                u"<description>تقارير المباريات وتحليلات الجداول من جولزي</description><language>ar</language>\n"
                u"<lastBuildDate>%s</lastBuildDate>\n"
                u'<atom:link href="%s/rss.xml" rel="self" type="application/rss+xml"/>\n'
                u"%s</channel></rss>\n") % (
        BASE, datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000"), BASE,
        "\n".join(body))
    old = ""
    if os.path.isfile(OUT):
        with io.open(OUT, encoding="utf-8", errors="replace") as fh:
            old = fh.read()
    if old != xml_text:
        with io.open(OUT, "w", encoding="utf-8") as fh:
            fh.write(xml_text)
    print("rss_own: %d items written from this build's own pages" % len(items))


if __name__ == "__main__":
    main()
