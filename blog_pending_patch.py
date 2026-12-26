#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish blog posts that arrive as JSON files, in the next build.

The site already renders its own data articles. Articles written for the site
arrive as JSON files (id, slug, date, title, desc, subject, tags, kind, html)
and nothing was reading them, so they sat in a folder and never became pages.

This step reads blog/pending/*.json from the repository checkout, writes a real
article page at site/blog/<slug>/ for every post that does not have one yet,
and adds its card to the blog index. The page is built inside the shell of an
article that already exists in the same build, so it carries the site's own
head, navigation and footer. Nothing is invented: the title, the description
and the body come from the JSON file.

Idempotent: a slug that already has a page is left alone, and a card that is
already on the index is not added twice.

Usage (from work/): python3 ../blog_pending_patch.py [site] [pending-dir]
"""
import ast
import datetime
import glob
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
PENDING = sys.argv[2] if len(sys.argv) > 2 else os.path.join("..", "blog", "pending")
BASE = "https://goalzy.kw4s.com"
MARK = '<!--gz-post-->'
PAGE_MARK = '<!--gz-post-page-->'

MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]

SHELL_PREF = ("points-gap-arab-leagues", "pyramids-nine-of-nine-egypt-table")


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def clean_title(t):
    t = (t or "").strip()
    t = re.sub(r"^[\u0660-\u0669\d]+\s*[\)\.\-–]\s*", "", t)
    return t.strip()


def tags_list(v):
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    if not v:
        return []
    s = str(v).strip()
    try:
        out = ast.literal_eval(s)
        if isinstance(out, (list, tuple)):
            return [str(x).strip() for x in out if str(x).strip()]
    except Exception:
        pass
    return [p.strip() for p in re.split(r"[,،]", s) if p.strip()]


def ar_date(iso):
    try:
        d = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except Exception:
        return None
    return u"%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)


def shell_html():
    blog = os.path.join(SITE, "blog")
    if not os.path.isdir(blog):
        return None
    for slug in SHELL_PREF:
        p = os.path.join(blog, slug, "index.html")
        if os.path.isfile(p):
            h = io.open(p, encoding="utf-8").read()
            if '<main' in h and 'class="crumbs"' in h:
                return h
    for name in sorted(os.listdir(blog)):
        p = os.path.join(blog, name, "index.html")
        if not os.path.isfile(p):
            continue
        h = io.open(p, encoding="utf-8").read()
        if '<main' in h and 'class="crumbs"' in h and 'gz-published' in h:
            return h
    return None


def render(shell, post):
    slug = post["slug"]
    url = BASE + "/blog/" + slug + "/"
    title = esc(post["title"])
    desc = esc(post.get("desc") or "")
    m = re.search(r"<main[\s\S]*?</main>", shell)
    if not m:
        return None
    head, tail = shell[:m.start()], shell[m.end():]
    head = re.sub(r"<title>[\s\S]*?</title>", "<title>%s | Goalzy</title>" % title, head, count=1)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")',
                  lambda x: x.group(1) + desc + x.group(2), head, count=1)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")',
                  lambda x: x.group(1) + url + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")',
                  lambda x: x.group(1) + url + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                  lambda x: x.group(1) + title + x.group(2), head, count=1)
    head = re.sub(r'(<link rel="alternate" hreflang="ar" href=")[^"]*(")',
                  lambda x: x.group(1) + url + x.group(2), head, count=1)
    head = re.sub(r'(<link rel="alternate" hreflang="x-default" href=")[^"]*(")',
                  lambda x: x.group(1) + url + x.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
                  lambda x: x.group(1) + desc + x.group(2), head, count=1)
    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post["title"],
        "datePublished": post.get("date") or "",
        "dateModified": post.get("date") or "",
        "inLanguage": "ar",
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "publisher": {"@type": "Organization", "name": "Goalzy", "url": BASE + "/"},
    }
    head = re.sub(r'<script type="application/ld\+json">[\s\S]*?</script>',
                  lambda x: '<script type="application/ld+json">'
                            + json.dumps(ld, ensure_ascii=False) + '</script>',
                  head, count=1)
    pub = ar_date(post.get("date") or "")
    meta = u'<p class="meta gz-published">نُشر في %s</p>' % pub if pub else u""
    subject = post.get("subject")
    subj = u'<p class="meta">%s</p>' % esc(subject) if subject else u""
    inner = post.get("html") or ""
    inner = re.sub(r"<h3(\s[^>]*)?>", "<h2>", inner)
    inner = inner.replace("</h3>", "</h2>")
    body = (
        u'<main>%s<div class="wrap">'
        u'<p class="crumbs"><a href="/">الرئيسية</a> / <a href="/blog/">المدونة</a></p>'
        u'<h1>%s</h1>%s%s%s</div></main>' % (PAGE_MARK, title, meta, subj, inner)
    )
    return head + body + tail


def add_card(index_path, post):
    if not os.path.isfile(index_path):
        return False
    h = io.open(index_path, encoding="utf-8").read()
    slug = post["slug"]
    if ('/blog/%s/' % slug) in h:
        # The card is already there: keep it, but carry a corrected title or
        # description through, so a fixed post stops showing the old words.
        pat = re.compile(r'(<h3><a href="/blog/%s/">)([\s\S]*?)(</a></h3><p>)([\s\S]*?)(</p>)'
                         % re.escape(slug))
        m = pat.search(h)
        if not m:
            return False
        title, desc = esc(post["title"]), esc(post.get("desc") or "")
        if m.group(2) == title and m.group(4) == desc:
            return False
        h = (h[:m.start()] + m.group(1) + title + m.group(3) + desc
             + m.group(5) + h[m.end():])
        io.open(index_path, "w", encoding="utf-8").write(h)
        return True
    card = (u'%s<article class="card"><h3><a href="/blog/%s/">%s</a></h3><p>%s</p></article>'
            % (MARK, slug, esc(post["title"]), esc(post.get("desc") or "")))
    m = re.search(r'<div class="grid">', h)
    if not m:
        return False
    h = h[:m.end()] + card + h[m.end():]
    io.open(index_path, "w", encoding="utf-8").write(h)
    return True


def add_to_sitemap(slugs):
    path = os.path.join(SITE, "sitemap.xml")
    if not slugs or not os.path.isfile(path):
        return 0
    sm = io.open(path, encoding="utf-8").read()
    added = 0
    for slug in slugs:
        url = BASE + "/blog/" + slug + "/"
        if url in sm:
            continue
        block = "<url><loc>%s</loc></url>" % url
        if "</urlset>" in sm:
            sm = sm.replace("</urlset>", block + "</urlset>", 1)
            added += 1
    if added:
        io.open(path, "w", encoding="utf-8").write(sm)
    return added


def load_pending():
    posts = []
    files = sorted(glob.glob(os.path.join(PENDING, "*.json")))
    for f in files:
        try:
            data = json.load(io.open(f, encoding="utf-8"))
        except Exception as e:
            print("blogpending: skip %s (%s)" % (f, e))
            continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if not isinstance(it, dict):
                continue
            slug = (it.get("slug") or "").strip()
            if not slug:
                slug = re.sub(r"^b-", "", (it.get("id") or "").strip())
            if not slug:
                continue
            posts.append({
                "slug": slug,
                "title": clean_title(it.get("title")),
                "desc": it.get("desc") or "",
                "date": it.get("date") or "",
                "subject": it.get("subject") or "",
                "tags": tags_list(it.get("tags")),
                "kind": it.get("kind") or "",
                "html": it.get("html") or "",
            })
    return posts


def main():
    if not os.path.isdir(SITE):
        print("blogpending: site/ not found, skipped")
        return 0
    posts = load_pending()
    if not posts:
        print("blogpending: no pending posts")
        return 0
    shell = shell_html()
    if not shell:
        print("blogpending: no article shell found, cannot publish")
        return 1
    written = cards = 0
    new_slugs = []
    index_path = os.path.join(SITE, "blog", "index.html")
    for post in posts:
        target = os.path.join(SITE, "blog", post["slug"], "index.html")
        ours = False
        if os.path.isfile(target):
            have = io.open(target, encoding="utf-8").read()
            ours = PAGE_MARK in have or ("<h1>%s</h1>" % esc(post["title"])) in have
        if (not os.path.isfile(target)) or ours:
            page = render(shell, post)
            if not page:
                print("blogpending: could not render %s" % post["slug"])
                continue
            d = os.path.dirname(target)
            if not os.path.isdir(d):
                os.makedirs(d)
            io.open(target, "w", encoding="utf-8").write(page)
            written += 1
            new_slugs.append(post["slug"])
        if add_card(index_path, post):
            cards += 1
    inmap = add_to_sitemap(new_slugs)
    print("blogpending: %d post pages written, %d cards added, %d urls added to the sitemap"
          % (written, cards, inmap))
    return 0


if __name__ == "__main__":
    sys.exit(main())

