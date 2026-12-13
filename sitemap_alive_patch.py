# -*- coding: utf-8 -*-
"""Drop sitemap entries whose page was not built.

The sitemap is written by the generator from the same match list it renders
pages from, but later steps delete or redirect some of those pages (dead
links, thin pages, duplicate reports). Anything left pointing at a page that
no longer exists returns 404 to Google, so this runs last, before deploy, and
keeps only URLs whose file is really in the built site.

Usage: python3 sitemap_alive_patch.py site
"""
import io
import os
import re
import sys
import urllib.parse

ENTRY = re.compile(r"<url>.*?</url>", re.S)
LOC = re.compile(r"<loc>(.*?)</loc>", re.S)


def target(root, loc):
    path = urllib.parse.unquote(urllib.parse.urlparse(loc).path or "/")
    if path.endswith("/"):
        path += "index.html"
    elif not os.path.splitext(path)[1]:
        path += "/index.html"
    return os.path.join(root, path.lstrip("/"))


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    sm = os.path.join(root, "sitemap.xml")
    if not os.path.isfile(sm):
        print("sitemap alive: no sitemap.xml, nothing to do")
        return
    with io.open(sm, encoding="utf-8") as f:
        src = f.read()
    kept, dropped = [], []
    for m in ENTRY.finditer(src):
        block = m.group(0)
        loc = LOC.search(block)
        if not loc:
            kept.append(block)
            continue
        url = loc.group(1).strip()
        if os.path.isfile(target(root, url)):
            kept.append(block)
        else:
            dropped.append(url)
    if not dropped:
        print("sitemap alive: %d urls, all present" % len(kept))
        return
    open_tag_end = src.index(">", src.index("<urlset")) + 1
    close_start = src.rindex("</urlset>")
    out = src[:open_tag_end] + "\n" + "\n".join(kept) + "\n" + src[close_start:]
    with io.open(sm, "w", encoding="utf-8") as f:
        f.write(out)
    print("sitemap alive: %d urls kept, %d dropped (page not built)" % (len(kept), len(dropped)))
    for u in dropped[:15]:
        print("  dropped " + u)


if __name__ == "__main__":
    main()
