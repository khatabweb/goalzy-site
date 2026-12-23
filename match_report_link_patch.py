#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Link every finished match page to its written match report.

The match page and the report live in different corners of the site: the page
carries the score and the numbers, the report carries the written account. The
page never linked to the report, so the report had no link from the page people
land on, and the match page had no link to the deepest page about that match.

This step adds one link under the score when the report exists on disk in the
same build. Nothing is invented: if the report page is not there, no link is
added. Idempotent through the gz-report-link class.

Usage (from work/): python3 ../match_report_link_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MARK = 'class="gz-report-link"'

IDS_RE = re.compile(r'id="lv-match"[^>]*data-lg="([^"]+)"[^>]*data-eid="([^"]+)"')
IDS_RE_ALT = re.compile(r'id="lv-match"[^>]*data-eid="([^"]+)"[^>]*data-lg="([^"]+)"')
SCORE_RE = re.compile(r'<div id="lv-score"[^>]*>(.*?)</div>', re.S)
RESULT_RE = re.compile(r'\d+\s*[-–]\s*\d+')

TEXT = {
    "ar": 'تقرير المباراة كامل',
    "en": 'Full match report',
}
ANCHORS = ('<div id="gz-match-read"', '<div id="gz-match-deep"', "<footer")


def ids(html):
    m = IDS_RE.search(html)
    if m:
        return m.group(1), m.group(2)
    m = IDS_RE_ALT.search(html)
    if m:
        return m.group(2), m.group(1)
    return None, None


def patch_page(path, lang, news_dir):
    h = io.open(path, encoding="utf-8").read()
    if MARK in h:
        return 0
    score = SCORE_RE.search(h)
    if not score or not RESULT_RE.search(score.group(1)):
        return 0
    lg, eid = ids(h)
    if not lg or not eid:
        return 0
    slug = "match-%s-%s" % (lg, eid)
    target = os.path.join(SITE, news_dir, slug, "index.html")
    if not os.path.isfile(target):
        return 0
    href = "/%s/%s/" % (news_dir.replace(os.sep, "/"), slug)
    block = '<p %s><a href="%s">%s ←</a></p>' % (MARK, href, TEXT[lang])
    for anchor in ANCHORS:
        at = h.find(anchor)
        if at >= 0:
            h = h[:at] + block + h[at:]
            io.open(path, "w", encoding="utf-8").write(h)
            return 1
    return 0


def main():
    added = 0
    for lang, folder, news in (("ar", "matches", "news"),
                               ("en", os.path.join("en", "matches"), os.path.join("en", "news"))):
        d = os.path.join(SITE, folder)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            try:
                added += patch_page(p, lang, news)
            except Exception as e:
                print("reportlink: skip %s (%s)" % (p, e))
    print("reportlink: %d match pages linked to their report" % added)


if __name__ == "__main__":
    main()
