#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add a "live stream" page for the matches people search for by name.

Sayed asked for pages that answer «بث مباشر.. مشاهدة مباراة X وY» for the big
competitions. The page never streams anything and never links to an unlicensed
stream: it gives the kickoff in Cairo and Riyadh time, the venue, the round, the
broadcaster when the feed really carries one (otherwise it says to check the
official channel), the live score from the same data as the rest of the site, a
link to our own match page and a link to /where-to-watch/.

The generator is patched into goalzy.py at build time, right where the match
pages are written, so the pages follow the same data as everything else.

Usage:  python3 ../live_pages_patch.py goalzy.py
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"

ANCHOR_DEF = "def event_ld(m):"
ANCHOR_CALL = '    write_page("/leagues/", render_leagues_index(standings))'

CODE = u'''
LIVE_CODES = ("egy.1", "ksa.1", "uefa.champions", "caf.champions")
LIVE_MAX = 20
LIVE_TZ = timezone(timedelta(hours=3))  # الرياض


def _live_when(m):
    try:
        dt = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None, None
    return dt.astimezone(CAIRO), dt.astimezone(LIVE_TZ)


def _live_head(m):
    if m.get("state") == "post":
        return u"بث مباشر.. مشاهدة مباراة %s و%s (انتهت) — النتيجة النهائية في %s" % (
            m["home"], m["away"], m["league"])
    return u"بث مباشر.. مشاهدة مباراة %s و%s الآن في %s" % (m["home"], m["away"], m["league"])


def _live_render(m):
    cairo, riyadh = _live_when(m)
    if cairo is None:
        return None
    when = (u"%s بتوقيت القاهرة · %s بتوقيت الرياض" % (ar_time(cairo), ar_time(riyadh)))
    venue = m.get("venue") or u"يُعلن في التذاكر الرسمية للنادي"
    rnd = m.get("round") or u""
    channel = m.get("broadcast") or u"راجع القناة الرسمية للبطولة قبل المباراة"
    if m.get("state") != "pre" and m.get("home_score") is not None:
        head = u"النتيجة النهائية" if m.get("state") == "post" else u"النتيجة الآن"
        score = u'<div class="panel" style="margin-bottom:16px"><h3>%s</h3><p style="font-size:28px;margin:0">%s - %s</p><p class="meta">%s</p></div>' % (
            esc(head), esc(str(m["home_score"])), esc(str(m["away_score"])), esc(m.get("status") or ""))
    else:
        score = u'<div class="panel" style="margin-bottom:16px"><h3>موعد المباراة</h3><p style="font-size:20px;margin:0">%s</p></div>' % esc(when)
    rows = u"".join([
        u"<tr><td>المسابقة</td><td>%s</td></tr>" % esc(m["league"]),
        u"<tr><td>الجولة</td><td>%s</td></tr>" % (esc(rnd) if rnd else u"—"),
        u"<tr><td>الملعب</td><td>%s</td></tr>" % esc(venue),
        u"<tr><td>القناة الناقلة</td><td>%s</td></tr>" % esc(channel),
        u"<tr><td>التوقيت</td><td>%s</td></tr>" % esc(when),
    ])
    body = u"""<div class="crumbs"><a href="/">الرئيسية</a> / <a href="/matches/">المباريات</a> / بث مباشر</div>
<div class="panel" style="margin-bottom:16px"><h1 style="margin:0 0 8px;font-size:22px">%s</h1>
<p style="margin:0;line-height:1.9">موعد مباراة %s و%s في %s، مع التوقيت بتوقيت القاهرة والرياض، والملعب، والقناة الناقلة، والنتيجة المباشرة من نفس بيانات الموقع. الموقع لا ينشر بثًا غير مرخّص ولا يعيد بث أي مباراة.</p></div>
%s
<div class="panel" style="margin-bottom:16px"><h3>بيانات المباراة</h3><div class="table-wrap"><table class="standings"><tbody>%s</tbody></table></div>
<p class="meta"><a href="/matches/%s/">صفحة المباراة بالتفاصيل والنتيجة ←</a></p></div>
<div class="panel" style="margin-bottom:16px"><h3>أين تشاهد</h3>
<p style="margin:0;line-height:1.9">المشاهدة تكون عبر القناة أو المنصة الرسمية الناقلة للبطولة. قائمة المنصات الرسمية عندنا في <a href="/where-to-watch/">صفحة أين تشاهد</a>. لا نضع أي رابط بث غير مرخّص.</p></div>""" % (
        esc(_live_head(m)),
        esc(m["home"]), esc(m["away"]), esc(m["league"]), score, rows, esc(m["slug"]))
    ld = [{"@context": "https://schema.org", "@type": "SportsEvent",
           "name": u"%s ضد %s" % (m["home"], m["away"]),
           "startDate": m["kickoff"], "eventStatus": "https://schema.org/EventScheduled",
           "location": {"@type": "Place", "name": venue},
           "homeTeam": {"@type": "SportsTeam", "name": m["home"]},
           "awayTeam": {"@type": "SportsTeam", "name": m["away"]},
           "url": url(f'/live/{m["slug"]}/')},
          breadcrumb_ld([("الرئيسية", "/"), ("المباريات", "/matches/"),
                         (u"بث مباشر %s و%s" % (m["home"], m["away"]), f'/live/{m["slug"]}/')])]
    return page_html(_live_head(m),
                     u"موعد مباراة %s و%s في %s بتوقيت القاهرة والرياض، الملعب والقناة الناقلة والنتيجة المباشرة." % (
                         m["home"], m["away"], m["league"]),
                     f'/live/{m["slug"]}/', body, "/matches/", ld)


def _live_write_all(matches):
    made = 0
    order = {"in": 0, "pre": 1, "post": 2}
    picks = [m for m in matches if m.get("league_code") in LIVE_CODES]
    picks.sort(key=lambda m: (order.get(m.get("state"), 3), m.get("kickoff") or ""))
    for m in picks[:LIVE_MAX]:
        try:
            html_out = _live_render(m)
            if html_out:
                write_page(f'/live/{m["slug"]}/', html_out)
                made += 1
        except Exception as e:  # noqa: BLE001
            log(f"live page skip {m.get('slug')}: {e}")
    log(f"live pages: {made} written of {len(picks)} candidate matches")
'''

CALL = u'    _live_write_all(matches)\n'


def main():
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "_live_write_all" in src:
        print("live pages: goalzy.py already patched")
        return
    if ANCHOR_DEF not in src or ANCHOR_CALL not in src:
        print("live pages: anchors not found, skipped")
        return
    src = src.replace(ANCHOR_DEF, CODE + "\n\n" + ANCHOR_DEF, 1)
    src = src.replace(ANCHOR_CALL, CALL + ANCHOR_CALL, 1)
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("live pages: goalzy.py patched (renderer + call)")


if __name__ == "__main__":
    main()
