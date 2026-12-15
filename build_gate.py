#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Refuse to publish a site that is missing the pages we promise.

Called at the end of the last post-build step. If anything required is missing
the site directory is moved aside, so the deploy step finds nothing to upload
and fails instead of publishing a broken build.
"""
import io
import os
import re
import shutil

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


def check(site):
    problems = []
    for rel, min_size in REQUIRED:
        size = _size(os.path.join(site, rel))
        if size < min_size:
            problems.append("%s (%d bytes, want >= %d)" % (rel, size, min_size))
    try:
        with io.open(os.path.join(site, "countries", "index.html"), encoding="utf-8") as fh:
            html = fh.read()
    except OSError:
        html = ""
    slugs = sorted(set(re.findall(r'href="/countries/([a-z-]+)/"', html)))
    for slug in slugs:
        for rel in ("countries/%s/index.html" % slug, "en/countries/%s/index.html" % slug):
            if _size(os.path.join(site, rel)) < 3000:
                problems.append("missing " + rel)
    try:
        with io.open(os.path.join(site, "matches", "index.html"), encoding="utf-8") as fh:
            if "gz-live-scores" not in fh.read():
                problems.append("matches/index.html lost gz-live-scores")
    except OSError:
        pass
    for slug in ("iraq", "bahrain"):
        try:
            with io.open(os.path.join(site, "countries", slug, "index.html"), encoding="utf-8") as fh:
                country = fh.read()
        except OSError:
            continue
        links = sorted(set(re.findall(r'href="/matches/((?:iraq-stars-league|bahrain-premier-league)-[a-z0-9-]+)/"', country)))
        for ms in links:
            for rel in ("matches/%s/index.html" % ms, "en/matches/%s/index.html" % ms):
                if _size(os.path.join(site, rel)) < 3000:
                    problems.append("missing " + rel)
        if links:
            print("gate: %s page links %d match pages" % (slug, len(links)))
    try:
        with io.open(os.path.join(site, "sitemap.xml"), encoding="utf-8") as fh:
            urls = fh.read().count("<loc>")
    except OSError:
        urls = 0
    if urls < 200:
        problems.append("sitemap.xml has only %d urls" % urls)
    print("gate: %d country pages, sitemap %d urls" % (len(slugs), urls))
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
        print("gate: moved the site aside so nothing broken gets published")
    except OSError as exc:
        print("gate: could not move the site aside: %s" % exc)
    return False


if __name__ == "__main__":
    import sys
    sys.exit(0 if check(sys.argv[1] if len(sys.argv) > 1 else "site") else 1)
