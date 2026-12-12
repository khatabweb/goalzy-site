#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Point every Arabic blog article's language links at the article itself.

The Arabic article template writes hreflang="ar" and hreflang="en" pointing at
the blog indexes instead of the article, so every Arabic article tells Google
it is a translation of the blog front page. This step rewrites those three
links on each article page:

  ar        -> the article's own URL
  en        -> the English article, only when that page exists in this build
  x-default -> the article's own URL

A page with no English counterpart loses its en link instead of pointing at an
index. Nothing else on the page is touched, and the blog index pages are left
alone because their cross-links are correct.

Usage (from work/):  python3 ../blog_hreflang_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
LINK_RE = re.compile(r"<link\b[^>]*>", re.I)


def fix_page(path, self_url, en_url):
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    changed = [0]

    def repl(m):
        tag = m.group(0)
        if 'rel="alternate"' not in tag:
            return tag
        hm = re.search(r'hreflang="(ar|en|x-default)"', tag)
        if not hm:
            return tag
        lang = hm.group(1)
        if lang == "en" and not en_url:
            changed[0] += 1
            return ""
        target = self_url if lang in ("ar", "x-default") else en_url
        new = re.sub(r'href="[^"]*"', 'href="%s"' % target, tag, count=1)
        if new != tag:
            changed[0] += 1
        return new

    out = LINK_RE.sub(repl, src)
    if out != src:
        with io.open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
    return changed[0]


def main():
    blog = os.path.join(SITE, "blog")
    if not os.path.isdir(blog):
        print("blog_hreflang: no blog directory, nothing to do")
        return
    pages = fixed = 0
    for name in sorted(os.listdir(blog)):
        page = os.path.join(blog, name, "index.html")
        if not os.path.isfile(page):
            continue
        en_page = os.path.join(SITE, "en", "blog", name, "index.html")
        en_url = "%s/en/blog/%s/" % (BASE, name) if os.path.isfile(en_page) else ""
        n = fix_page(page, "%s/blog/%s/" % (BASE, name), en_url)
        pages += 1
        if n:
            fixed += 1
    print("blog_hreflang: %d article page(s) checked, %d rewritten" % (pages, fixed))


if __name__ == "__main__":
    main()
