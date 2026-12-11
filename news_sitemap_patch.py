#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: Google News sitemap + real publication dates on articles.

What it does, in the work/ directory of the build:
  1. reads blog/posts/*.json (the generator's own post records: slug, date, title)
  2. writes site/news-sitemap.xml with every post from the last 48 hours, in the
     Google News sitemap format (news:news / news:publication / publication_date)
  3. for each of those posts, puts a visible date line under the <h1> of
     site/blog/<slug>/index.html (only if the page has no <time> yet) and adds an
     Article JSON-LD block with headline + datePublished + dateModified
Nothing is invented: the date is the one the generator stored for the post.
"""
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
WORK = sys.argv[2] if len(sys.argv) > 2 else "."
BASE = "https://goalzy.kw4s.com"
CAIRO = timezone(timedelta(hours=2))
AR_MONTHS = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}
AR_DAYS = {0: "الاثنين", 1: "الثلاثاء", 2: "الأربعاء", 3: "الخميس", 4: "الجمعة", 5: "السبت", 6: "الأحد"}


def ar_when(dt):
    h = dt.hour % 12 or 12
    ap = "م" if dt.hour >= 12 else "ص"
    return "%s %d %s %d — %d:%02d %s" % (AR_DAYS[dt.weekday()], dt.day, AR_MONTHS[dt.month], dt.year, h, dt.minute, ap)


def load_posts():
    out = []
    for base in ("blog/posts", os.path.join("blog", "posts_en")):
        d = os.path.join(WORK, base)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, name), encoding="utf-8") as fh:
                    p = json.load(fh)
            except Exception:
                continue
            slug = p.get("slug") or name[:-5]
            date = p.get("date") or p.get("published")
            title = p.get("title") or p.get("headline")
            if not (slug and date and title):
                continue
            try:
                dt = datetime.fromisoformat(str(date).replace("Z", "+00:00"))
            except ValueError:
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CAIRO)
            out.append({"slug": slug, "title": title, "dt": dt,
                        "lang": "en" if base.endswith("posts_en") else "ar"})
    return out


def news_sitemap(posts, now):
    recent = [p for p in posts if now - p["dt"] <= timedelta(hours=48)]
    recent.sort(key=lambda p: p["dt"], reverse=True)
    items = []
    for p in recent:
        loc = "%s%s" % (BASE, ("/en/blog/" if p["lang"] == "en" else "/blog/") + p["slug"] + "/")
        items.append(
            "<url><loc>%s</loc><news:news><news:publication>"
            "<news:name>Goalzy</news:name><news:language>%s</news:language>"
            "</news:publication><news:publication_date>%s</news:publication_date>"
            "<news:title>%s</news:title></news:news></url>"
            % (html.escape(loc), p["lang"], p["dt"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               html.escape(p["title"])))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
           + "\n".join(items) + "\n</urlset>\n")
    with open(os.path.join(ROOT, "news-sitemap.xml"), "w", encoding="utf-8") as fh:
        fh.write(xml)
    return len(items)


def stamp_page(path, post):
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    if 'class="pubdate"' in h:
        return False
    when = ar_when(post["dt"].astimezone(CAIRO))
    line = '<p class="meta pubdate" style="margin:6px 0 14px">نُشر في %s</p>' % html.escape(when)
    m = re.search(r"</h1>", h)
    if m:
        h = h[:m.end()] + line + h[m.end():]
    ld = {"@context": "https://schema.org", "@type": "Article",
          "headline": post["title"],
          "datePublished": post["dt"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "dateModified": post["dt"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "inLanguage": post["lang"],
          "mainEntityOfPage": {"@type": "WebPage",
                               "url": BASE + ("/en/blog/" if post["lang"] == "en" else "/blog/") + post["slug"] + "/"},
          "publisher": {"@type": "Organization", "name": "Goalzy"}}
    block = '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False)
    h = h.replace("</head>", block + "</head>", 1)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(h)
    return True


def touch_robots():
    p = os.path.join(ROOT, "robots.txt")
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8") as fh:
        txt = fh.read()
    line = "Sitemap: %s/news-sitemap.xml" % BASE
    if "news-sitemap.xml" in txt:
        return False
    if not txt.endswith("\n"):
        txt += "\n"
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(txt + line + "\n")
    return True


def main():
    posts = load_posts()
    now = datetime.now(timezone.utc)
    n = news_sitemap(posts, now)
    robots = touch_robots()
    stamped = 0
    for p in posts:
        if now - p["dt"] > timedelta(hours=48):
            continue
        rel = os.path.join("en" if p["lang"] == "en" else "", "blog", p["slug"], "index.html")
        if stamp_page(os.path.join(ROOT, rel), p):
            stamped += 1
    print("news_sitemap: %d post(s) in the last 48h, %d page(s) stamped, robots %s" % (n, stamped, robots))


if __name__ == "__main__":
    main()
