#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep every news page a build has ever written alive.

The news pages are written fresh on each build from the feed's current items,
so a story that scrolls out of the feed takes its page with it and every link
to it (the rss feed, the sitemap, a search result) becomes a 404. That is the
largest source of 404s on the site.

This step runs late in the build, after the pages exist and before the deploy:

  * every page under site/news/ is copied into news_archive/ (one flat file per
    slug), so the next build can bring it back;
  * any archived page the current build did not write is copied back into
    site/news/<slug>/index.html, so the URL keeps answering 200;
  * a slug we know about that still has no page gets an explicit 301 to the
    news index in site/_redirects, so a visitor never lands on a 404.

The archive travels with the build's saved state (the workflow tars
news_archive/ next to data/ and blog/posts). Nothing is deleted here.

Usage (from work/):  python3 ../news_archive_patch.py [site]
"""
import io
import os
import re
import shutil
import sys
import urllib.parse

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
NEWS = os.path.join(SITE, "news")
ARCHIVE = "news_archive"
MAX_ARCHIVE = 4000          # a hard ceiling so the state file cannot grow forever

BEGIN = "# --- news fallback (auto) ---"
END = "# --- end news fallback ---"
RSS_RE = re.compile(r"<item>[\s\S]*?<link>([^<]*)</link>")


def missing_slugs(archived, current):
    """Every news slug we know about that has no page in this build."""
    out = set()
    for fn in archived:
        if fn.endswith(".html") and fn[:-5] not in current:
            out.add(fn[:-5])
    rss_path = os.path.join(SITE, "rss.xml")
    if os.path.isfile(rss_path):
        with io.open(rss_path, encoding="utf-8") as fh:
            body = fh.read()
        for link in RSS_RE.findall(body):
            path = urllib.parse.urlsplit(link).path.strip("/")
            if path.startswith("news/") and path.count("/") == 1:
                slug = path.split("/")[1]
                if slug and slug not in current:
                    out.add(slug)
    return sorted(out)


def write_fallback(slugs):
    """A 301 to the news index for every news slug that has no page.

    Explicit rules, one per slug: a splat such as "/news/* /news/ 301" points
    back into the path it matches and is not applied, while the match-page
    rules written the same explicit way have worked all along.
    """
    rf = os.path.join(SITE, "_redirects")
    existing = ""
    if os.path.isfile(rf):
        with io.open(rf, encoding="utf-8") as fh:
            existing = fh.read()
    kept, skip = [], False
    for line in existing.splitlines():
        t = line.strip()
        if t == BEGIN:
            skip = True
            continue
        if t == END:
            skip = False
            continue
        if skip:
            continue
        kept.append(line)
    body = "\n".join(kept).rstrip("\n")
    rules = "".join("/news/%s/ /news/ 301\n" % urllib.parse.quote(s) for s in slugs)
    body += ("\n" if body else "") + BEGIN + "\n" + rules + END + "\n"
    if body != existing:
        with io.open(rf, "w", encoding="utf-8") as fh:
            fh.write(body)
    return len(slugs)


def main():
    if not os.path.isdir(NEWS):
        print("news_archive: no news directory, nothing to do")
        return
    if not os.path.isdir(ARCHIVE):
        os.makedirs(ARCHIVE)

    stored = 0
    current = []
    for name in sorted(os.listdir(NEWS)):
        src = os.path.join(NEWS, name, "index.html")
        if not os.path.isfile(src):
            continue
        current.append(name)
        dst = os.path.join(ARCHIVE, name + ".html")
        with io.open(src, encoding="utf-8", errors="replace") as fh:
            body = fh.read()
        old = ""
        if os.path.isfile(dst):
            with io.open(dst, encoding="utf-8", errors="replace") as fh:
                old = fh.read()
        if old != body:
            with io.open(dst, "w", encoding="utf-8") as fh:
                fh.write(body)
            stored += 1

    restored = 0
    have = set(current)
    archived = sorted(os.listdir(ARCHIVE))
    for fn in archived[:MAX_ARCHIVE]:
        if not fn.endswith(".html"):
            continue
        slug = fn[:-5]
        if slug in have:
            continue
        dst_dir = os.path.join(NEWS, slug)
        if not os.path.isdir(dst_dir):
            os.makedirs(dst_dir)
        shutil.copyfile(os.path.join(ARCHIVE, fn), os.path.join(dst_dir, "index.html"))
        restored += 1
        have.add(slug)

    rules = write_fallback(missing_slugs(archived, have))
    print("news_archive: %d pages in this build, %d stored, %d restored, %d in archive, %d fallback rules"
          % (len(current), stored, restored, len(archived), rules))


if __name__ == "__main__":
    main()
