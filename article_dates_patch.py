#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give every article page its own date, and the sitemap the same date.

Two things go wrong on a rebuild-every-two-hours site:

  * the site-wide "site data updated" stamp is injected into every page, so an
    article written on 7 December looks as if it was published today, and a
    batch of old articles reads as a publishing burst;
  * the sitemap carries no <lastmod> for those articles, or the build's date,
    which tells a crawler the same thing.

This step reads the date each article page already carries in its own body and:
  * removes the site-wide stamp from article pages (the page keeps its own date
    line, which is the truth);
  * writes that date as the <lastmod> of the article's URL in sitemap.xml.

A page with no date of its own keeps whatever the build gave it: nothing is
guessed and no date is invented.

Usage (from work/):  python3 ../article_dates_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"

STAMP_RE = re.compile(r'<div id="gz-updated">[\s\S]*?</div>')
ISO_RE = re.compile(r"(20\d\d)-(\d\d)-(\d\d)")
MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10,
    "نوفمبر": 11, "ديسمبر": 12,
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6, "July": 7,
    "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
}
DATE_LINE_RE = re.compile(r"(?:آخر تحديث|نُشر في|نشر في|Updated|Published)[^\n<]{0,60}")
AR_DATE_RE = re.compile(r"(\d{1,2})\s+([^\W\d_]+)\s+(20\d\d)")


def article_date(src):
    """The first date the page states about itself, as YYYY-MM-DD."""
    for m in DATE_LINE_RE.finditer(src):
        line = m.group(0)
        iso = ISO_RE.search(line)
        if iso:
            return "%s-%s-%s" % iso.groups()
        ar = AR_DATE_RE.search(line)
        if ar:
            month = MONTHS.get(ar.group(2))
            if month:
                return "%04d-%02d-%02d" % (int(ar.group(3)), month, int(ar.group(1)))
    return None


def is_article(rel):
    return ((rel.startswith("blog/") and rel.count("/") >= 2) or
            (rel.startswith("en/blog/") and rel.count("/") >= 3))


def set_lastmod(sm, path, day):
    """Point one sitemap entry's <lastmod> at the article's own date."""
    entry_re = re.compile(r"<url>\s*<loc>%s%s</loc>[\s\S]*?</url>" % (re.escape(BASE), re.escape(path)))
    m = entry_re.search(sm)
    if not m:
        return sm, False
    entry = m.group(0)
    if re.search(r"<lastmod>%s</lastmod>" % re.escape(day), entry):
        return sm, False
    if "<lastmod>" in entry:
        new = re.sub(r"<lastmod>[^<]*</lastmod>", "<lastmod>%s</lastmod>" % day, entry, count=1)
    else:
        new = entry.replace("</loc>", "</loc><lastmod>%s</lastmod>" % day, 1)
    return sm.replace(entry, new, 1), True


def main():
    blog = os.path.join(SITE, "blog")
    if not os.path.isdir(blog):
        print("article_dates: no blog directory, nothing to do")
        return
    sm_path = os.path.join(SITE, "sitemap.xml")
    sm = io.open(sm_path, encoding="utf-8").read() if os.path.isfile(sm_path) else ""
    cleaned = 0
    dated = 0
    lastmod = 0
    for root, _d, files in os.walk(blog):
        for fn in files:
            if fn != "index.html":
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, SITE).replace(os.sep, "/")
            if not is_article(rel):
                continue
            src = io.open(p, encoding="utf-8").read()
            day = article_date(src)
            if STAMP_RE.search(src):
                io.open(p, "w", encoding="utf-8").write(STAMP_RE.sub("", src))
                cleaned += 1
            if day:
                dated += 1
                if sm:
                    path = "/" + rel[:-len("index.html")]
                    sm, changed = set_lastmod(sm, path, day)
                    if changed:
                        lastmod += 1
    if sm and lastmod:
        io.open(sm_path, "w", encoding="utf-8").write(sm)
    print("article_dates: %d article pages, %d site stamps removed, %d with their own date, %d sitemap lastmod set"
          % (dated + cleaned, cleaned, dated, lastmod))


if __name__ == "__main__":
    main()
