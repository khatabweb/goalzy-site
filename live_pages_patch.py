#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add a "live stream" page for the matches people search for by name.

Sayed asked for pages that answer «بث مباشر.. مشاهدة مباراة X وY» for the big
competitions. The page never streams anything and never links to an unlicensed
stream. It gives the kickoff in Cairo and Riyadh time, the venue, the round, the
broadcaster when the feed really carries one (otherwise it says to check the
official channel), the live score from the same data as the rest of the site,
plus enough real context to not be a thin page: both teams' league position,
their last five results, the head-to-head, and the league's top scorers - all
from the same data the rest of the site is built from. A link to our own match
page and to /where-to-watch/ close the page.

The generator is patched into goalzy.py at build time, right where the match
pages are written, so the pages follow the same data as everything else.

Usage:  python3 ../live_pages_patch.py goalzy.py
"""
import io
import os
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"

ANCHOR_DEF = "def event_ld(m):"
ANCHOR_CALL = '    write_page("/leagues/", render_leagues_index(standings))'

CODE = u'''
LIVE_CODES = ("egy.1", "ksa.1", "uefa.champions", "caf.champions")
LIVE_MAX = 20
LIVE_TZ = timezone(timedelta(hours=3))  # الرياض
_LIVE_D = {ord("0") + i: ord("\\u0660") + i for i in range(10)}


def _live_num(v):
    return str(v).translate(_LIVE_D)


def _live_round(r):
    if not r:
        return u""
    raw = str(r)
    low = raw.lower()
    num = re.search(r"\d+", raw)
    n = _live_num(num.group(0)) if num else u""
    if "round of 16" in low:
        return u"دور الـ١٦"
    if "quarter" in low:
        return u"ربع النهائي"
    if "semi" in low:
        return u"نصف النهائي"
    if "final" in low:
        return u"النهائي"
    if "group" in low:
        return (u"دور المجموعات " + n).strip()
    if "round" in low or "matchday" in low or "journee" in low:
        return (u"الجولة " + n).strip()
    if "regular season" in low:
        return u"الدوري العام"
    return re.sub(r"\d+", lambda mm: _live_num(mm.group(0)), raw).strip()


def _live_when(m):
    try:
        dt = datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None, None
    return dt.astimezone(CAIRO), dt.astimezone(LIVE_TZ)


def _live_head(m):
    h, a, lg = m["home"], m["away"], m["league"]
    ch = (m.get("broadcast") or "").strip()
    if m.get("state") == "post":
        return u"نتيجة مباراة %s و%s — %s" % (h, a, lg)
    if m.get("state") == "in":
        if ch:
            return u"نتيجة مباراة %s و%s الآن وأين تشاهد" % (h, a)
        return u"نتيجة مباراة %s و%s الآن" % (h, a)
    if ch:
        return u"موعد مباراة %s و%s والقنوات الناقلة — %s" % (h, a, lg)
    return u"موعد مباراة %s و%s — %s" % (h, a, lg)


def _live_crumb(m):
    return u"موعد المباراة" if m.get("state") == "pre" else u"النتيجة"


def _live_rank_sentence(rows, home, away):
    rk = {r["team"]: r for r in (rows or [])}
    bits = []
    for t in (home, away):
        r = rk.get(t)
        if not r:
            continue
        losses = r.get("losses")
        if losses in (None, ""):
            try:
                losses = int(r["played"]) - int(r["wins"]) - int(r["ties"])
            except (TypeError, ValueError, KeyError):
                losses = ""
        bits.append(u"%s: المركز %s، لعب %s، فاز %s، تعادل %s، خسر %s، له %s، عليه %s، %s نقطة" % (
            t, _live_num(r["rank"]), _live_num(r["played"]), _live_num(r["wins"]), _live_num(r["ties"]),
            _live_num(losses), _live_num(r.get("gf") or 0), _live_num(r.get("ga") or 0), _live_num(r["points"])))
    return u"، و".join(bits) + u"." if bits else u""


def _live_rank_table(rows, home, away):
    rk = {r["team"]: r for r in (rows or [])}
    picks = [rk[t] for t in (home, away) if t in rk]
    if not picks:
        return u""
    trs = u""
    for r in picks:
        losses = r.get("losses")
        if losses in (None, ""):
            try:
                losses = int(r["played"]) - int(r["wins"]) - int(r["ties"])
            except (TypeError, ValueError, KeyError):
                losses = u"—"
        trs += (u"<tr><td>%s</td><td style='text-align:right'>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                u"<td>%s</td><td><b>%s</b></td></tr>") % (
                    esc(r["rank"]), team_link(r["team"]), esc(r["played"]), esc(r["wins"]), esc(r["ties"]),
                    esc(losses), esc(r["points"]))
    return (u'<div class="panel" style="margin-bottom:16px"><h3>ترتيب الفريقين في الدوري</h3>'
            u'<div class="table-wrap"><table class="standings"><thead><tr><th>#</th>'
            u'<th style="text-align:right">الفريق</th><th>لعب</th><th>فاز</th><th>تعادل</th><th>خسر</th><th>نقاط</th>'
            u'</tr></thead><tbody>%s</tbody></table></div>'
            u'<p class="meta">لعب = فاز + تعادل + خسر، والنقاط = فاز × ٣ + تعادل.</p></div>' % trs)


def _live_line(x):
    """One match line with its Cairo date, so the reader can check it."""
    try:
        dt = datetime.fromisoformat(x["kickoff"].replace("Z", "+00:00")).astimezone(CAIRO)
        stamp = u'<div class="meta" style="margin:6px 0 0">%s — %s</div>' % (esc(ar_date(dt)), esc(ar_time(dt)))
    except Exception:  # noqa: BLE001
        stamp = u""
    return stamp + match_row(x)


def _live_form(matches, name, limit=5):
    res, _up = team_matches(name, matches)
    res = [x for x in res if x.get("home_score") is not None]
    if not res:
        return u'<p class="meta">لا نتائج مسجّلة لهذا الفريق في نطاق البيانات الحالي.</p>'
    return u"".join(_live_line(x) for x in res[:limit])


def _live_next(matches, name, limit=3):
    _res, up = team_matches(name, matches)
    if not up:
        return u'<p class="meta">لا مباريات مجدولة لهذا الفريق في نطاق البيانات الحالي.</p>'
    return u"".join(_live_line(x) for x in up[:limit])


def _live_form_sentence(matches, name):
    res, _up = team_matches(name, matches)
    res = [x for x in res if x.get("home_score") is not None][:5]
    if not res:
        return u""
    w = d = l = gf = ga = 0
    for x in res:
        try:
            hs, as_ = int(x["home_score"]), int(x["away_score"])
        except (TypeError, ValueError):
            continue
        mine, theirs = (hs, as_) if x["home"] == name else (as_, hs)
        gf += mine
        ga += theirs
        if mine > theirs:
            w += 1
        elif mine == theirs:
            d += 1
        else:
            l += 1
    parts = []
    if w:
        parts.append(u"%s فوز" % _live_num(w))
    if d:
        parts.append(u"%s تعادل" % _live_num(d))
    if l:
        parts.append(u"%s خسارة" % _live_num(l))
    return u"%s في آخر %s مباريات: %s، سجّل %s واستقبل %s." % (
        name, _live_num(len(res)), u" و".join(parts), _live_num(gf), _live_num(ga))


def _live_h2h(matches, m, limit=5):
    pair = {m["home"], m["away"]}
    ms = [x for x in matches if x["id"] != m["id"] and {x["home"], x["away"]} == pair]
    ms.sort(key=lambda x: x.get("kickoff") or "", reverse=True)
    if not ms:
        return u'<p class="meta">لا توجد مواجهات سابقة بين الفريقين في نطاق البيانات الحالي.</p>'
    return u"".join(_live_line(x) for x in ms[:limit])


def _live_lineups(summary, home, away):
    lu = (summary or {}).get("lineups") or {}
    h, a = lu.get("home") or [], lu.get("away") or []
    if not h or not a:
        return u""
    def col(name, players):
        ps = [p for p in players if p.get("starter")] or players
        lis = u"".join(u"<li>%s — %s <span class='meta'>(%s)</span></li>" % (
            esc(p.get("number") or ""), esc(p.get("name") or ""), esc(p.get("pos") or "")) for p in ps[:11])
        return u'<div style="flex:1;min-width:240px"><h4 style="margin:0 0 6px">%s</h4><ul style="line-height:1.9;margin:0;padding-inline-start:18px">%s</ul></div>' % (
            esc(name), lis)
    return (u'<div class="panel" style="margin-bottom:16px"><h3>التشكيل المتوقع</h3>'
            u'<div style="display:flex;gap:20px;flex-wrap:wrap">%s%s</div>'
            u'<p class="meta">التشكيل من بيانات ESPN، ويُحدَّث عند إعلانه رسميًا.</p></div>' % (
                col(home, h), col(away, a)))


def _live_render(m, standings, all_leaders, summaries, matches):
    cairo, riyadh = _live_when(m)
    if cairo is None:
        return None
    when = (u"%s — %s بتوقيت القاهرة · %s بتوقيت الرياض" % (
        ar_date(cairo), ar_time(cairo), ar_time(riyadh)))
    try:
        _stale = (m.get("state") == "pre"
                  and datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
                  < datetime.now(timezone.utc) - timedelta(hours=3))
    except Exception:  # noqa: BLE001
        _stale = False
    stale_note = (u'<p class="meta">الموعد المعلن فات ولم تُسجَّل المباراة كنتيجة بعد؛ '
                  u'راجع <a href="/matches/%s/">صفحة المباراة</a> لآخر تحديث.</p>' % esc(m["slug"])) if _stale else u""
    venue = m.get("venue") or u"غير معلن"
    rnd = _live_round(m.get("round"))
    channel = (m.get("broadcast") or u"").strip() or u"غير معروفة"
    rows = standings.get(m["league_code"]) or []
    leaders = (all_leaders or {}).get(m["league_code"]) or {}
    if m.get("state") != "pre" and m.get("home_score") is not None:
        head = u"النتيجة النهائية" if m.get("state") == "post" else u"النتيجة الآن"
        score = u'<div class="panel" style="margin-bottom:16px"><h3>%s</h3><p style="font-size:28px;margin:0">%s - %s</p><p class="meta">%s</p></div>' % (
            esc(head), esc(str(m["home_score"])), esc(str(m["away_score"])), esc(m.get("status") or ""))
    else:
        score = u'<div class="panel" style="margin-bottom:16px"><h3>موعد المباراة</h3><p style="font-size:20px;margin:0">%s</p>%s</div>' % (
            esc(when), stale_note)
    table_rows = u"".join([
        u"<tr><td>المسابقة</td><td>%s</td></tr>" % esc(m["league"]),
        u"<tr><td>الجولة</td><td>%s</td></tr>" % (esc(rnd) if rnd else u"—"),
        u"<tr><td>الملعب</td><td>%s</td></tr>" % esc(venue),
        u"<tr><td>القناة الناقلة</td><td>%s</td></tr>" % esc(channel),
        u"<tr><td>التوقيت</td><td>%s</td></tr>" % esc(when),
    ])
    rank_sentence = _live_rank_sentence(rows, m["home"], m["away"])
    if m.get("state") == "pre":
        intro = (u"موعد مباراة %s و%s في %s، مع التوقيت بتوقيت القاهرة والرياض، والملعب، والجولة، "
                 u"والقناة الناقلة إن كانت معلومة، وترتيب الفريقين وآخر نتائجهما.") % (
                     m["home"], m["away"], m["league"])
    else:
        intro = (u"نتيجة مباراة %s و%s في %s من نفس بيانات الموقع، مع التوقيت بتوقيت القاهرة والرياض، "
                 u"والملعب، وترتيب الفريقين وآخر نتائجهما والمواجهات المباشرة.") % (
                     m["home"], m["away"], m["league"])
    if rank_sentence:
        intro += u" " + rank_sentence
    for _t in (m["home"], m["away"]):
        _fs = _live_form_sentence(matches, _t)
        if _fs:
            intro += u" " + _fs
    intro += u" الموقع لا ينشر بثًا غير مرخّص ولا يعيد بث أي مباراة."
    sc_html = u""
    if leaders.get("goals"):
        sc_html = (u'<div class="panel" style="margin-bottom:16px"><h3>هدافو %s</h3>%s'
                   u'<p class="meta"><a href="/scorers/">قائمة الهدافين كاملة ←</a></p></div>') % (
                       esc(m["league"]), scorers_table(leaders["goals"][:5], u"أهداف"))
    body = u"""<div class="crumbs"><a href="/">الرئيسية</a> / <a href="/matches/">المباريات</a> / %s</div>
<div class="panel" style="margin-bottom:16px"><h1 style="margin:0 0 8px;font-size:22px">%s</h1>
<p style="margin:0;line-height:1.9">%s</p></div>
%s
<div class="panel" style="margin-bottom:16px"><h3>بيانات المباراة</h3><div class="table-wrap"><table class="standings"><tbody>%s</tbody></table></div>
<p class="meta"><a href="/matches/%s/">صفحة المباراة بالتفاصيل والنتيجة ←</a></p></div>
%s
<div class="panel" style="margin-bottom:16px"><h3>آخر ٥ نتائج لـ%s</h3>%s</div>
<div class="panel" style="margin-bottom:16px"><h3>آخر ٥ نتائج لـ%s</h3>%s</div>
<div class="panel" style="margin-bottom:16px"><h3>المباريات القادمة لـ%s و%s</h3>%s%s</div>
<div class="panel" style="margin-bottom:16px"><h3>المواجهات المباشرة بين %s و%s</h3>%s</div>
%s
%s
<div class="panel" style="margin-bottom:16px"><h3>أين تشاهد</h3>
<p style="margin:0;line-height:1.9">المشاهدة تكون عبر القناة أو المنصة الرسمية الناقلة للبطولة. قائمة المنصات الرسمية عندنا في <a href="/where-to-watch/">صفحة أين تشاهد</a>. لا نضع أي رابط بث غير مرخّص.</p></div>""" % (
        esc(_live_head(m)), esc(_live_crumb(m)), esc(intro), score, table_rows, esc(m["slug"]),
        _live_rank_table(rows, m["home"], m["away"]),
        esc(m["home"]), _live_form(matches, m["home"]),
        esc(m["away"]), _live_form(matches, m["away"]),
        esc(m["home"]), esc(m["away"]), _live_next(matches, m["home"]), _live_next(matches, m["away"]),
        esc(m["home"]), esc(m["away"]), _live_h2h(matches, m),
        sc_html, _live_lineups(summaries.get(m["id"]), m["home"], m["away"]))
    ld = [{"@context": "https://schema.org", "@type": "SportsEvent",
           "name": u"%s ضد %s" % (m["home"], m["away"]),
           "startDate": m["kickoff"], "eventStatus": "https://schema.org/EventScheduled",
           "location": {"@type": "Place", "name": venue},
           "homeTeam": {"@type": "SportsTeam", "name": m["home"]},
           "awayTeam": {"@type": "SportsTeam", "name": m["away"]},
           "url": url(f'/live/{m["slug"]}/')},
          breadcrumb_ld([("الرئيسية", "/"), ("المباريات", "/matches/"),
                         (_live_crumb(m) + u" " + m["home"] + u" و" + m["away"], f'/live/{m["slug"]}/')])]
    desc = (u"موعد مباراة %s و%s في %s بتوقيت القاهرة والرياض، الملعب والقناة الناقلة، "
            u"مع ترتيب الفريقين وآخر نتائجهما والمواجهات المباشرة وهدافي الدوري." % (
                m["home"], m["away"], m["league"])) if m.get("state") == "pre" else (
           u"نتيجة مباراة %s و%s في %s بتوقيت القاهرة والرياض، مع ترتيب الفريقين وآخر نتائجهما "
           u"والمواجهات المباشرة وهدافي الدوري." % (m["home"], m["away"], m["league"]))
    return page_html(_live_head(m),
                     desc,
                     f'/live/{m["slug"]}/', body, "/matches/", ld)


def _live_stale(m):
    """A fixture still marked "pre" long after kick-off means the feed is stale.

    Publishing «موعد مباراة» for a match that was already played is worse than
    publishing nothing, so those are skipped until the feed catches up.
    """
    if m.get("state") != "pre":
        return False
    try:
        return datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00")) < datetime.now(timezone.utc) - timedelta(hours=6)
    except Exception:  # noqa: BLE001
        return False


def _live_write_all(matches, standings, all_leaders, summaries):
    made = 0
    order = {"in": 0, "pre": 1, "post": 2}
    stale = [m for m in matches if m.get("league_code") in LIVE_CODES and _live_stale(m)]
    picks = [m for m in matches if m.get("league_code") in LIVE_CODES and not _live_stale(m)]
    picks.sort(key=lambda m: (order.get(m.get("state"), 3), m.get("kickoff") or ""))
    for m in picks[:LIVE_MAX]:
        try:
            html_out = _live_render(m, standings, all_leaders, summaries, matches)
            if html_out:
                write_page(f'/live/{m["slug"]}/', html_out)
                made += 1
        except Exception as e:  # noqa: BLE001
            log(f"live page skip {m.get('slug')}: {e}")
    log(f"live pages: {made} written of {len(picks)} candidate matches ({len(stale)} skipped: kick-off passed, feed still says not started)")
'''

CALL = u'    _live_write_all(matches, standings, all_leaders, summaries)\n'



UNCERTAIN_OLD = '    status = "مباشر الآن" if m["state"] == "in" else ("انتهت" if m["completed"] else "لم تبدأ")'
UNCERTAIN_NEW = ('    status = "مباشر الآن" if m["state"] == "in" else ('
                 '"انتهت" if m["completed"] else ("غير مؤكد" if m.get("uncertain") else "لم تبدأ"))\n'
                 '    _unc_note = (u\'<p class="meta" style="margin-top:10px">بيانات هذه المباراة غير مؤكدة من المصدر: '
                 'الموعد فات ولم تُسجَّل النتيجة بعد.</p>\') if m.get("uncertain") else u""')
UNCERTAIN_ANCHOR = '    write_page("/matches/", render_matches_index(matches))'
UNCERTAIN_TPL_OLD = '{team_block("away", m["away"])}\n</div>\n</div>'
UNCERTAIN_TPL_NEW = '{team_block("away", m["away"])}\n</div>\n{_unc_note}</div>'

UNCERTAIN_CODE = u'''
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


def patch_uncertain(src):
    if "_mark_uncertain" in src:
        return src
    if UNCERTAIN_OLD not in src or UNCERTAIN_ANCHOR not in src:
        print("live pages: uncertain anchors not found, skipped")
        return src
    src = src.replace(UNCERTAIN_OLD, UNCERTAIN_NEW, 1)
    if UNCERTAIN_TPL_OLD in src:
        src = src.replace(UNCERTAIN_TPL_OLD, UNCERTAIN_TPL_NEW, 1)
    else:
        print("live pages: uncertain template anchor not found")
    src = src.replace(UNCERTAIN_ANCHOR, "    _mark_uncertain(matches)\n" + UNCERTAIN_ANCHOR, 1)
    src = src.replace("def render_match_page(m, summary, related):",
                      UNCERTAIN_CODE + "\n\ndef render_match_page(m, summary, related):", 1)
    print("live pages: uncertain matches marked")
    return src


def run_openfoot_patch():
    """Also make OpenFoot failures loud (separate script, same generator pass)."""
    import subprocess
    import sys as _sys
    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("openfoot_error_patch.py", "egy_names_patch.py", "gulf365_patch.py"):
        script = os.path.join(here, name)
        if not os.path.isfile(script):
            print(f"live pages: {name} not found, skipped")
            continue
        try:
            subprocess.run([_sys.executable, script, TARGET], check=False, timeout=60)
        except Exception as e:  # noqa: BLE001
            print(f"live pages: {name} failed: {e}")


def main():
    run_openfoot_patch()
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "_live_write_all" in src:
        print("live pages: goalzy.py already patched")
        if patch_uncertain(src) != src:
            with io.open(TARGET, "w", encoding="utf-8") as fh:
                fh.write(patch_uncertain(src))
        return
    if ANCHOR_DEF not in src or ANCHOR_CALL not in src:
        print("live pages: anchors not found, skipped")
        return
    src = src.replace(ANCHOR_DEF, CODE + "\n\n" + ANCHOR_DEF, 1)
    src = src.replace(ANCHOR_CALL, CALL + ANCHOR_CALL, 1)
    src = patch_uncertain(src)
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("live pages: goalzy.py patched (renderer + call)")


if __name__ == "__main__":
    main()
