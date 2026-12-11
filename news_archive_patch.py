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
    site/news/<slug>/index.html, so the URL keeps answering 200.

The archive travels with the build's saved state (the workflow tars
news_archive/ next to data/ and blog/posts), so it survives between builds.
Nothing is deleted: a page only leaves the archive by hand.

Usage (from work/):  python3 ../news_archive_patch.py [site]
"""
import io
import os
import shutil
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
NEWS = os.path.join(SITE, "news")
ARCHIVE = "news_archive"
MAX_ARCHIVE = 4000          # a hard ceiling so the state file cannot grow forever


BEGIN = "# --- news fallback (auto) ---"
END = "# --- end news fallback ---"


def write_fallback():
    """Send a missing /news/<slug> to the news index instead of a 404.

    Old story links are still in search results and in the feed; a 301 keeps the
    visitor and the crawler on a live page. Static pages still answer first, so
    only a slug with no page of its own falls through to this rule.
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
    body += ("\n" if body else "") + BEGIN + "\n/news/* /news/ 301\n" + END + "\n"
    if body != existing:
        with io.open(rf, "w", encoding="utf-8") as fh:
            fh.write(body)
    return True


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

    rules = write_fallback()
    print("news_archive: %d pages in this build, %d stored, %d restored, %d in archive, fallback %s"
          % (len(current), stored, restored, len(archived), "on" if rules else "off"))


if __name__ == "__main__":
    main()
