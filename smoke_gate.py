#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail the build when the pages we promise are not actually live.

Runs after the deploy: fetches the core pages and every country page linked
from /countries/, and exits non-zero listing what did not answer 200. A build
that drops pages must show as failed, not as a green run with holes.
"""
import random
import re
import sys
import urllib.error
import urllib.request

BASE = "https://goalzy.kw4s.com"
UA = "Mozilla/5.0 (compatible; GoalzySmoke/1.0; +https://goalzy.kw4s.com)"
CORE = ["/", "/matches/", "/results/", "/fixtures/", "/standings/", "/scorers/",
        "/live/", "/countries/", "/blog/", "/sitemap.xml", "/rss.xml", "/en/", "/en/matches/"]


def get(path):
    url = "%s%s%s%scb=%d" % (BASE, path, "&" if "?" in path else "?", "", random.randint(1, 10 ** 6))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:  # noqa: BLE001
        return "err:%s" % str(exc)[:40], ""


def main():
    bad = []
    for path in CORE:
        code, body = get(path)
        print("smoke: %-18s %s" % (path, code))
        if code != 200 or not body.strip():
            bad.append("%s -> %s" % (path, code))
    code, body = get("/countries/")
    if code == 200:
        links = sorted(set(re.findall(r'href="(/countries/[a-z-]+/)"', body)))
        for link in links:
            c2, b2 = get(link)
            print("smoke: %-18s %s" % (link, c2))
            if c2 != 200 or not b2.strip():
                bad.append("%s -> %s" % (link, c2))
        print("smoke: %d country pages checked" % len(links))
    if bad:
        print("::error title=Smoke check failed::%d page(s) not live: %s" % (len(bad), ", ".join(bad[:8])))
        sys.exit(1)
    print("smoke: all checked pages are live")


if __name__ == "__main__":
    main()
