#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A live page that was removed must not answer 404.

The site creates a /live/<slug>/ page for every fixture and deletes it once the
match is over. A deleted URL that returns 404 is an error Google records against
the whole domain, and these paths churn every day, so this step turns every live
page we have ever published into a redirect instead:

  /live/<slug>/  ->  /matches/<slug>/  301   when the match page exists
  /live/<slug>/  ->  /live/            301   when it does not

Cloudflare Pages only honours 200/301/302/303/307/308 in _redirects, so a clean
410 is not available on this host; a 301 to a real page is what Google asks for
anyway: no 404, no soft 404.

The set of slugs ever seen is kept in data/live_seen.txt, which the build's
state archive carries from one run to the next.

Usage (from work/):  python3 ../live_gone_patch.py site
"""
import io
import os
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
STATE = os.path.join("data", "live_seen.txt")
SEED = [
    # removed before this step existed (verified 404 on 21 December 2026)
    "caf-champions-league-401932151",
    "caf-champions-league-401932155",
]
START = "# live pages that were removed: redirect, never 404"


def current_slugs():
    d = os.path.join(SITE, "live")
    if not os.path.isdir(d):
        return []
    out = []
    for name in sorted(os.listdir(d)):
        if os.path.isfile(os.path.join(d, name, "index.html")):
            out.append(name)
    return out


def read_seen():
    try:
        with io.open(STATE, encoding="utf-8") as f:
            return [l.strip() for l in f if l.strip()]
    except OSError:
        return []


def write_seen(slugs):
    d = os.path.dirname(STATE)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(STATE, "w", encoding="utf-8") as f:
        f.write("\n".join(slugs) + "\n")


def main():
    now = current_slugs()
    seen = sorted(set(read_seen()) | set(now) | set(SEED))
    write_seen(seen)

    gone = [s for s in seen if s not in now]
    if not gone:
        print("live gone: nothing removed yet (%d live, %d seen)" % (len(now), len(seen)))
        return 0

    rules = []
    to_match = 0
    for slug in gone:
        match_page = os.path.join(SITE, "matches", slug, "index.html")
        if os.path.isfile(match_page):
            rules.append("/live/%s/ /matches/%s/ 301" % (slug, slug))
            to_match += 1
        else:
            rules.append("/live/%s/ /live/ 301" % slug)

    path = os.path.join(SITE, "_redirects")
    body = ""
    try:
        with io.open(path, encoding="utf-8") as f:
            body = f.read()
    except OSError:
        body = ""

    # drop an older block of ours, then put the fresh one at the very top:
    # Cloudflare reads _redirects top-down and the build's catch-all is below.
    lines = [l for l in body.split("\n")]
    kept, skipping = [], False
    for line in lines:
        if line.strip() == START:
            skipping = True
            continue
        if skipping:
            if line.startswith("/live/") and line.rstrip().endswith("301"):
                continue
            skipping = False
        kept.append(line)
    body = "\n".join(kept).lstrip("\n")
    block = START + "\n" + "\n".join(rules) + "\n"
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(block + body)

    print("live gone: %d removed page(s) redirected (%d to their match page), %d live now"
          % (len(gone), to_match, len(now)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
