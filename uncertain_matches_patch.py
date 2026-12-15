#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Never show "لم تبدأ" for a match whose kick-off has already passed.

When a data source stops updating, its fixtures stay at "not started" for days
and the site looks broken: the match page says «لم تبدأ» while the news says the
match finished. This step marks any such match «غير مؤكد» instead, and leaves a
log line with the count so the stale source is visible in the build log.

Usage:  python3 ../uncertain_matches_patch.py goalzy.py
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"

OLD_STATUS = '    status = "مباشر الآن" if m["state"] == "in" else ("انتهت" if m["completed"] else "لم تبدأ")'
NEW_STATUS = ('    status = "مباشر الآن" if m["state"] == "in" else ('
              '"انتهت" if m["completed"] else ("غير مؤكد" if m.get("uncertain") else "لم تبدأ"))')

ANCHOR_CALL = '    write_page("/matches/", render_matches_index(matches))'

CODE = u'''
def _mark_uncertain(matches, hours=3):
    """Flag fixtures still marked not-started long after kick-off."""
    n = 0
    now = datetime.now(timezone.utc)
    for m in matches:
        if m.get("state") != "pre":
            continue
        try:
            ko = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            continue
        if ko < now - timedelta(hours=hours):
            m["uncertain"] = True
            m["status"] = u"غير مؤكد"
            n += 1
    if n:
        log(f"matches: {n} past kick-off with no result marked غير مؤكد")
'''

CALL = u'    _mark_uncertain(matches)\n'


def main():
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "_mark_uncertain" in src:
        print("uncertain matches: already patched")
        return
    if OLD_STATUS not in src or ANCHOR_CALL not in src:
        print("uncertain matches: anchors not found, skipped")
        return
    src = src.replace(OLD_STATUS, NEW_STATUS, 1)
    src = src.replace(ANCHOR_CALL, CALL + ANCHOR_CALL, 1)
    src = src.replace("def render_match_page(m, summary, related):", CODE + "\n\ndef render_match_page(m, summary, related):", 1)
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("uncertain matches: goalzy.py patched")


if __name__ == "__main__":
    main()
