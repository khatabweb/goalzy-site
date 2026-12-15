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


if __name__ == "__main__":
    main()
