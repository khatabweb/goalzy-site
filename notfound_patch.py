#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make the 404 page useful: search over the latest headlines.

Pages that were removed on purpose stay 404 instead of being redirected to an
unrelated list. So the 404 page itself has to help: this step adds a search box
over the newest headlines the build just wrote (news and blog) plus links to
the sections. No request leaves the page: the filter runs in the browser.

Usage (from work/):  python3 ../notfound_patch.py site
"""
import html
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MARK = "gz-404-help"
NEWS_MAX = 8
BLOG_MAX = 4
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
TITLE_RE = re.compile(r"<title[^>]*>([\s\S]*?)</title>", re.I)


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def newest(folder, limit):
    out = []
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        page = os.path.join(folder, name, "index.html")
        if not os.path.isfile(page):
            continue
        out.append((os.path.getmtime(page), name, page))
    out.sort(reverse=True)
    return out[:limit]


def headline(page):
    with io.open(page, encoding="utf-8") as fh:
        src = fh.read()
    m = H1_RE.search(src)
    if m and clean(m.group(1)):
        return clean(m.group(1))
    m = TITLE_RE.search(src)
    if not m:
        return ""
    return re.split(r"\s+[|\u2014\u2013-]\s+", clean(m.group(1)))[0].strip()


def main():
    path = os.path.join(SITE, "404.html")
    if not os.path.isfile(path):
        print("notfound: no 404.html, skipped")
        return
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if MARK in src:
        print("notfound: help block already present")
        return
    items = []
    for _ts, name, page in newest(os.path.join(SITE, "news"), NEWS_MAX):
        if name == "index.html":
            continue
        title = headline(page)
        if title:
            items.append(("/news/%s/" % name, title))
    for _ts, name, page in newest(os.path.join(SITE, "blog"), BLOG_MAX):
        if name == "index.html":
            continue
        title = headline(page)
        if title:
            items.append(("/blog/%s/" % name, title))
    if not items:
        print("notfound: no headlines to link, skipped")
        return
    rows = "".join('<li><a href="%s">%s</a></li>' % (esc(u), esc(t)) for u, t in items)
    block = (
        '<div class="panel" id="%s" style="margin-bottom:16px">'
        '<h2 style="font-size:18px;margin:0 0 10px">ابحث في آخر الأخبار</h2>'
        '<input id="gz-404-q" type="search" placeholder="اكتب اسم فريق أو بطولة" '
        'style="width:100%%;padding:10px;border-radius:8px;border:1px solid #d8d8d8;font:inherit">'
        '<ul id="gz-404-list" style="margin:12px 0 0;padding-inline-start:18px;line-height:2">%s</ul>'
        '<p class="meta"><a href="/news/">كل الأخبار</a> · <a href="/matches/">مباريات اليوم</a>'
        ' · <a href="/blog/">المدونة</a> · <a href="/standings/">الجداول</a></p>'
        "</div>"
        "<script>(function(){var q=document.getElementById('gz-404-q'),l=document.getElementById('gz-404-list');"
        "if(!q||!l)return;q.addEventListener('input',function(){var v=q.value.trim();"
        "for(var i=0;i<l.children.length;i++){var li=l.children[i];"
        "li.style.display=(!v||li.textContent.indexOf(v)>-1)?'':'none';}});})();</script>"
    ) % (MARK, rows)
    if "</main>" in src:
        src = src.replace("</main>", block + "</main>", 1)
    elif "</body>" in src:
        src = src.replace("</body>", block + "</body>", 1)
    else:
        print("notfound: no anchor in 404.html, skipped")
        return
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("notfound: added search plus %d headline links to 404.html" % len(items))


def esc(text):
    return html.escape(text or "", quote=True)


if __name__ == "__main__":
    main()
