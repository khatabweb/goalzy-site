#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Drop live pages for fixtures the feed still marks as not started.

The Egyptian feed sometimes keeps a fixture at "not started" days after it was
played. A page titled «موعد مباراة ...» for a match that already kicked off is
wrong, so this step deletes those pages before the sitemap and the match-page
links are built. Pages whose match has a score (live or finished) stay.

Usage (from work/):  python3 ../live_stale_cleanup.py site
"""
import io
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
GRACE_HOURS = 6
LIVE = os.path.join(SITE, "live")


def stale(page):
    try:
        with io.open(page, encoding="utf-8") as fh:
            head = fh.read(6000)
    except OSError:
        return False
    if u"موعد مباراة" not in head:
        return False
    m = re.search(r'"startDate":\s*"([^"]+)"', head)
    if not m:
        return False
    try:
        start = datetime.fromisoformat(m.group(1).replace("Z", "+00:00"))
    except ValueError:
        return False
    return start < datetime.now(timezone.utc) - timedelta(hours=GRACE_HOURS)


HEADERS = u"""# HTML must revalidate on every request so a new build shows immediately.
# Static assets keep a long cache; their names change with the build.
/assets/*
  Cache-Control: public, max-age=31536000, immutable

/*.css
  Cache-Control: public, max-age=31536000, immutable

/*.js
  Cache-Control: public, max-age=31536000, immutable

/*.svg
  Cache-Control: public, max-age=604800

/*.png
  Cache-Control: public, max-age=604800

/*.jpg
  Cache-Control: public, max-age=604800

/*.webp
  Cache-Control: public, max-age=604800

/*
  Cache-Control: public, max-age=0, must-revalidate
"""


def write_headers(site):
    path = os.path.join(site, "_headers")
    try:
        with io.open(path, encoding="utf-8") as fh:
            if fh.read() == HEADERS:
                print("site headers: already current")
                return
    except OSError:
        pass
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(HEADERS)
    print("site headers: written (_headers)")


REQUIRED = [
    ("index.html", 20000),
    ("matches/index.html", 20000),
    ("results/index.html", 10000),
    ("fixtures/index.html", 10000),
    ("standings/index.html", 10000),
    ("scorers/index.html", 8000),
    ("live/index.html", 8000),
    ("blog/index.html", 5000),
    ("countries/index.html", 5000),
    ("sitemap.xml", 10000),
    ("rss.xml", 5000),
    ("news-sitemap.xml", 300),
]


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def gate(site):
    """Refuse to publish a site that is missing pages we promise.

    Every post-build step in the workflow is continue-on-error, so the only way
    a broken site cannot go live is to leave nothing to deploy: the directory is
    moved aside and the deploy step fails. The next build regenerates it.
    """
    problems = []
    for rel, min_size in REQUIRED:
        p = os.path.join(site, rel)
        size = _size(p)
        if size < min_size:
            problems.append("%s (%d bytes, want >= %d)" % (rel, size, min_size))
    idx = os.path.join(site, "countries", "index.html")
    try:
        with io.open(idx, encoding="utf-8") as fh:
            html = fh.read()
    except OSError:
        html = ""
    slugs = sorted(set(re.findall(r'href="/countries/([a-z-]+)/"', html)))
    for slug in slugs:
        for rel in ("countries/%s/index.html" % slug, "en/countries/%s/index.html" % slug):
            if _size(os.path.join(site, rel)) < 3000:
                problems.append("missing %s" % rel)
    m = os.path.join(site, "matches", "index.html")
    try:
        with io.open(m, encoding="utf-8") as fh:
            if "gz-live-scores" not in fh.read():
                problems.append("matches/index.html lost gz-live-scores")
    except OSError:
        pass
    sm = os.path.join(site, "sitemap.xml")
    try:
        with io.open(sm, encoding="utf-8") as fh:
            n = fh.read().count("<loc>")
        if n < 200:
            problems.append("sitemap.xml has only %d urls" % n)
    except OSError:
        n = 0
    print("gate: %d country pages checked, sitemap %d urls" % (len(slugs), n))
    if not problems:
        print("gate: all required pages present")
        return True
    for p in problems[:12]:
        print("gate: MISSING " + p)
    print("::error title=Site incomplete::%d problem(s); deploy blocked: %s" % (
        len(problems), ", ".join(problems[:6])))
    try:
        broken = site.rstrip("/") + "-broken"
        if os.path.isdir(broken):
            shutil.rmtree(broken)
        os.rename(site, broken)
        print("gate: moved the site aside to %s so nothing broken gets published" % broken)
    except OSError as exc:
        print("gate: could not move the site aside: %s" % exc)
    return False


def main():
    if not os.path.isdir(LIVE):
        print("live cleanup: no live folder, skipped")
        return
    removed = []
    for name in sorted(os.listdir(LIVE)):
        folder = os.path.join(LIVE, name)
        page = os.path.join(folder, "index.html")
        if os.path.isfile(page) and stale(page):
            shutil.rmtree(folder)
            removed.append(name)
    print("live cleanup: removed %d stale page(s)%s" % (
        len(removed), (": " + ", ".join(removed[:5])) if removed else ""))
    write_headers(SITE)
    if not gate(SITE):
        sys.exit(1)


if __name__ == "__main__":
    main()
