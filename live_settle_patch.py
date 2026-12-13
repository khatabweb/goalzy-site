# -*- coding: utf-8 -*-
"""Settle match pages that are still showing "live" after the match ended.

A match page is written once, while the match is in the build's window, and the
live script only refreshes the cards on /matches/. So a page built at 60' stays
at that score and keeps the "مباشر الآن" pill for ever. This asks the same ESPN
event the page was built from, and if the match is over it writes the final
score and the finished state into the page. When ESPN cannot be reached and the
kick-off is hours old, the page stops claiming to be live and keeps the score it
has, so the badge is never left lying.

Runs before the match SEO step so the title and description are rebuilt from the
final score.

Usage: python3 live_settle_patch.py site
"""
import io
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 (compatible; GoalzyBuild/1.0)"
SCORE = re.compile(r'(id="lv-score"[^>]*>)([^<]*)(</div>)', re.S)
STATUS = re.compile(r'(id="lv-status"[^>]*class=")([^"]*)("[^>]*>)([^<]*)(</span>)', re.S)
LG = re.compile(r'data-lg="([^"]*)"')
EID = re.compile(r'data-eid="([^"]*)"')
LIVE_WORD = re.compile(u"مباشر")


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def espn_event(lg, eid):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s" % (lg, eid))
    try:
        data = get_json(url)
    except Exception:
        return None
    comp = ((data.get("header") or {}).get("competitions") or [{}])[0]
    stype = ((comp.get("status") or {}).get("type") or {})
    home = away = None
    for c in comp.get("competitors") or []:
        if c.get("homeAway") == "home":
            home = c
        elif c.get("homeAway") == "away":
            away = c
    return {"completed": bool(stype.get("completed")), "state": stype.get("state", ""),
            "hs": (home or {}).get("score"), "as": (away or {}).get("score"),
            "date": comp.get("date") or ""}


def old_enough(date_str, hours=6):
    if not date_str:
        return False
    d = None
    try:
        d = datetime.strptime(date_str.replace("Z", "+0000"), "%Y-%m-%dT%H:%M%z")
    except Exception:
        try:
            d = datetime.strptime(date_str[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        except Exception:
            return False
    return datetime.now(timezone.utc) - d > timedelta(hours=hours)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    settled = blind = still_live = checked = 0
    for base in (os.path.join(root, "matches"), os.path.join(root, "en", "matches")):
        if not os.path.isdir(base):
            continue
        en = (os.sep + "en" + os.sep) in (base + os.sep)
        for name in sorted(os.listdir(base)):
            p = os.path.join(base, name, "index.html")
            if not os.path.isfile(p):
                continue
            with io.open(p, encoding="utf-8", errors="replace") as f:
                src = f.read()
            sm = STATUS.search(src)
            if not sm:
                continue
            label = sm.group(4)
            if not (LIVE_WORD.search(label) or label.strip().lower() == "live"):
                continue
            checked += 1
            lg = LG.search(src)
            eid = EID.search(src)
            ev = espn_event(lg.group(1), eid.group(1)) if (lg and eid) else None
            word = "Full time" if en else u"انتهت"
            if ev and ev.get("completed") and ev.get("hs") is not None and ev.get("as") is not None:
                out = SCORE.sub(lambda m: m.group(1) + "%s - %s" % (str(ev["hs"]), str(ev["as"])) + m.group(3), src, count=1)
                out = STATUS.sub(lambda m: m.group(1) + "st done" + m.group(3) + word + m.group(5), out, count=1)
                settled += 1
            elif ev and old_enough(ev.get("date")):
                out = STATUS.sub(lambda m: m.group(1) + "st done" + m.group(3) + word + m.group(5), src, count=1)
                blind += 1
            else:
                still_live += 1
                continue
            if out != src:
                with io.open(p, "w", encoding="utf-8") as f:
                    f.write(out)
    print("live settle: %d pages were live, %d settled with the final score, %d settled without a final score, %d left live"
          % (checked, settled, blind, still_live))


if __name__ == "__main__":
    main()
