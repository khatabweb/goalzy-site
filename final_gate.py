# -*- coding: utf-8 -*-
"""بوابة التشغيل السريع: تعمل كل عشر دقائق وتقرر هل انتهت مباراة الآن.

تطبع TRIGGER مع معرّفات المباريات إن وجدت مباراة انتهت ولم تُعالَج،
وتحفظها في live_seen.json حتى لا تُعالَج مرتين. الخروج 1 يعني لا شيء جديد.
"""
import datetime
import json
import os
import sys
import urllib.request

LEAGUES = ["eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "ksa.1",
           "uefa.champions", "uefa.europa", "ned.1", "por.1", "tur.1",
           "bra.1", "arg.1", "caf.champions", "caf.confed"]
SEEN = "live_seen.json"
MIN_AGE = 20      # دقائق من صافرة البداية قبل اعتبارها منتهية
MAX_AGE = 150     # لا نلاحق مباريات قديمة
KEEP_DAYS = 3


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    days = {(now).strftime("%Y%m%d"),
            (now - datetime.timedelta(hours=6)).strftime("%Y%m%d")}
    seen = {}
    if os.path.isfile(SEEN):
        try:
            seen = json.load(open(SEEN, encoding="utf-8"))
        except Exception:
            seen = {}

    hits = []
    for code in LEAGUES:
        for d in sorted(days):
            url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/"
                   "%s/scoreboard?dates=%s" % (code, d))
            try:
                data = get(url)
            except Exception as exc:
                print("scoreboard failed %s %s %s" % (code, d, str(exc)[:80]))
                continue
            for ev in data.get("events", []):
                st = (ev.get("status") or {}).get("type") or {}
                if not st.get("completed"):
                    continue
                eid = str(ev.get("id"))
                if eid in seen:
                    continue
                try:
                    ko = datetime.datetime.fromisoformat(
                        (ev.get("date") or "").replace("Z", "+00:00"))
                except Exception:
                    continue
                age = (now - ko).total_seconds() / 60.0
                if age < MIN_AGE or age > MAX_AGE:
                    continue
                hits.append(eid)

    if not hits:
        print("no-final")
        return 1

    for eid in hits:
        seen[eid] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    cutoff = now - datetime.timedelta(days=KEEP_DAYS)
    pruned = {}
    for k, v in seen.items():
        try:
            if datetime.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=datetime.timezone.utc) >= cutoff:
                pruned[k] = v
        except Exception:
            pruned[k] = v
    try:
        json.dump(pruned, open(SEEN, "w", encoding="utf-8"), indent=0)
    except Exception as exc:
        print("state write failed %s" % str(exc)[:80])
    print("TRIGGER " + " ".join(hits))
    return 0


if __name__ == "__main__":
    sys.exit(main())
