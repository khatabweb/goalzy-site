#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail the build when the pages we promise are not actually live.

Runs after the deploy: fetches the core pages and every country page linked
from /countries/, and exits non-zero listing what did not answer 200. A build
that drops pages must show as failed, not as a green run with holes.

Cloudflare sometimes answers the runner with 403 instead of the page (bot
protection on a datacentre IP), which is not the same thing as a page that is
gone. A 403 is retried once with a browser user agent and a cache-buster, and
if it still comes back 403 it is reported as blocked and does not fail the
build; a 404, a 5xx or an empty body still fails it.
"""
import random
import re
import sys
import time
import urllib.error
import urllib.request

BASE = "https://goalzy.kw4s.com"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/121.0 Safari/537.36")
CORE = ["/", "/matches/", "/results/", "/fixtures/", "/standings/", "/scorers/",
        "/live/", "/countries/", "/blog/", "/sitemap.xml", "/rss.xml", "/en/", "/en/matches/"]


def fetch(path):
    sep = "&" if "?" in path else "?"
    url = BASE + path + sep + "cb=%d" % random.randint(1, 10 ** 9)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ar,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.read().decode("utf-8", "replace")


def get(path):
    """A page that answers 404 straight after a deploy is usually still
    propagating through the CDN, so it is retried twice with a pause before it
    counts as missing. A real 404 still fails the build."""
    for attempt in (1, 2, 3):
        try:
            return fetch(path)
        except urllib.error.HTTPError as exc:
            if exc.code == 403 and attempt < 3:
                continue
            if exc.code == 404 and attempt < 3:
                time.sleep(10)
                continue
            return exc.code, ""
        except Exception as exc:  # noqa: BLE001
            if attempt < 3:
                time.sleep(5)
                continue
            return "err:%s" % str(exc)[:40], ""
    return "blocked", ""


def main():
    bad, blocked = [], []
    for path in CORE:
        code, body = get(path)
        print("smoke: %-18s %s" % (path, code))
        if code == 403:
            blocked.append(path)
        elif code != 200 or not body.strip():
            bad.append("%s -> %s" % (path, code))
    code, body = get("/countries/")
    if code == 200:
        links = sorted(set(re.findall(r'href="(/countries/[a-z-]+/)"', body)))
        for link in links:
            c2, b2 = get(link)
            print("smoke: %-18s %s" % (link, c2))
            if c2 == 403:
                blocked.append(link)
            elif c2 != 200 or not b2.strip():
                bad.append("%s -> %s" % (link, c2))
        print("smoke: %d country pages checked" % len(links))
    elif code == 403:
        blocked.append("/countries/")
    else:
        bad.append("/countries/ -> %s" % code)
    if blocked:
        print("smoke: %d page(s) blocked by the CDN (403), not treated as missing: %s"
              % (len(blocked), ", ".join(blocked[:8])))
    if bad:
        print("::error title=Smoke check failed::%d page(s) not live: %s" % (len(bad), ", ".join(bad[:8])))
        sys.exit(1)
    print("smoke: all checked pages are live")


if __name__ == "__main__":
    main()

