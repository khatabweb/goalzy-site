#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gulf coverage: add Bahrain, and drop the source brand from our pages.

Three edits, all on files that later build steps read:
  * arab.py        - a 365 standings source so a country with no ESPN/Wikipedia/
                     TheSportsDB entry (Bahrain) still gets a real table page,
                     plus the Bahrain competition id.
  * arab_leagues.py- fetch Bahrain's results/fixtures/scorers like the others.
  * arab365.py     - render those blocks on /countries/bahrain/ and its English
                     page, and replace the visible credit line that named the
                     data source: Sayed's rule forbids another sports site's
                     name anywhere on our pages.

Usage:  python3 ../gulf365_patch.py            (edits the files in place)
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- arab365.py
ARAB365_SRC_OLD = """SRC_NOTE = ('<p class="meta">المصدر: 365scores (بيانات مفتوحة، أسماء اللاعبين والأندية بالعربية).</p>')"""
ARAB365_SRC_NEW = """SRC_NOTE = ('<p class="meta">بيانات مفتوحة، أسماء اللاعبين والأندية بالعربية.</p>')"""
ARAB365_SRCEN_OLD = """SRC_NOTE_EN = ('<p class="meta">Source: 365scores open data (club and player names in English).</p>')"""
ARAB365_SRCEN_NEW = """SRC_NOTE_EN = ('<p class="meta">Open data, club and player names in English.</p>')"""

ARAB365_TARGET_OLD = '''    {"slug": "iraq-stars-league", "page": "countries/iraq", "label": "الدوري العراقي الممتاز",'''
ARAB365_TARGET_NEW = '''    {"slug": "bahrain-premier-league", "page": "countries/bahrain", "label": "الدوري البحريني الممتاز",
     "en_page": "en/countries/bahrain",
     "results": True, "goals": True, "fixtures": True, "scorers": True, "table_h2": "ترتيب"},
    {"slug": "iraq-stars-league", "page": "countries/iraq", "label": "الدوري العراقي الممتاز",'''

# ------------------------------------------------------------ arab_leagues.py
LEAGUES_OLD = '''    {"slug": "iraq-stars-league",     "id": 6822, "group": "arab",  "country": "العراق"},'''
LEAGUES_NEW = '''    {"slug": "bahrain-premier-league", "id": 5479, "group": "gulf", "country": "البحرين"},
    {"slug": "iraq-stars-league",     "id": 6822, "group": "arab",  "country": "العراق"},'''

# ------------------------------------------------------------------ arab.py
BAHRAIN_OLD = '''    {"slug": "bahrain", "ar": u"البحرين", "league_ar": u"الدوري البحريني الممتاز", "tsdb": "", "season": "2026-2027", "en": u"Bahrain", "league_en": u"Bahraini Premier League"},'''
BAHRAIN_NEW = '''    {"slug": "bahrain", "ar": u"البحرين", "league_ar": u"الدوري البحريني الممتاز", "tsdb": "", "t365": 5479, "season": "2026-2027", "en": u"Bahrain", "league_en": u"Bahraini Premier League"},'''

ARAB_BRANCH_OLD = '''        if not cfg.get("tsdb"):
            status[cfg["slug"]] = {"state": "no_source", "note": "no free source with full data"}
            continue'''
ARAB_BRANCH_NEW = '''        if cfg.get("t365"):
            try:
                trows, s1 = t365_standings(cfg["t365"])
            except Exception as exc:  # noqa: BLE001
                trows, s1 = [], "exc:%s" % str(exc)[:40]
            if s1 != "ok" or len(trows) < 6:
                status[cfg["slug"]] = {"state": "no_data", "source": "365", "table": len(trows), "s1": s1}
                print("arab: %s skipped (365 %s)" % (cfg["slug"], s1))
                continue
            try:
                build_country(site, head, tail, cfg, trows, [], [], live=live)
                live.append(cfg)
                status[cfg["slug"]] = {"state": "live", "source": "365", "teams": len(trows)}
                print("arab: %s live via open standings (teams=%d)" % (cfg["slug"], len(trows)))
                try:
                    eh, et = shell_parts_en(site)
                    if eh is not None:
                        build_country_en(site, eh, et, cfg, trows, [], [], live=live)
                        status[cfg["slug"]]["en"] = True
                except Exception as exc:  # noqa: BLE001
                    print("arab: en %s skipped (%s)" % (cfg["slug"], exc))
            except Exception as exc:  # noqa: BLE001
                status[cfg["slug"]] = {"state": "render_error", "err": str(exc)[:80]}
                print("arab: %s render failed (%s)" % (cfg["slug"], exc))
            continue
        if not cfg.get("tsdb"):
            status[cfg["slug"]] = {"state": "no_source", "note": "no free source with full data"}
            continue'''

ARAB_FUNC_ANCHOR = '''def first_list(data):'''
ARAB_FUNC = '''def t365_standings(comp_id):
    """League table for a competition our other sources do not cover."""
    url = ("https://webws.365scores.com/web/standings/?appTypeId=5&langId=27"
           "&timezoneName=Asia/Riyadh&userCountryId=63&competitions=%s" % comp_id)
    data, st = fetch(url)
    if st != "ok" or not data:
        return [], "http:%s" % st
    rows = []
    for group in data.get("standings") or []:
        for row in group.get("rows") or []:
            team = row.get("competitor") or {}
            gd = row.get("goalDifference")
            if gd is None:
                gd = (row.get("for") or 0) - (row.get("against") or 0)
            def _s(v):
                if v is None:
                    return ""
                if isinstance(v, float) and v == int(v):
                    return str(int(v))
                return str(v)
            rows.append({
                "strTeam": str(team.get("name") or ""),
                "intRank": _s(row.get("position")),
                "intPlayed": _s(row.get("gamePlayed")),
                "intWin": _s(row.get("gamesWon")),
                "intDraw": _s(row.get("gamesEven")),
                "intLoss": _s(row.get("gamesLost")),
                "intGoalsFor": _s(row.get("for")),
                "intGoalsAgainst": _s(row.get("against")),
                "intGoalDifference": _s(gd),
                "intPoints": _s(row.get("points")),
            })
    ranks = sorted(int(r["intRank"] or 0) for r in rows)
    if not rows or ranks != list(range(1, len(rows) + 1)):
        return [], "bad_table"
    return rows, "ok"


def first_list(data):'''


def patch(path, pairs, required=True):
    full = os.path.join(ROOT, path)
    with io.open(full, encoding="utf-8") as fh:
        src = fh.read()
    changed = 0
    for old, new in pairs:
        if old in src:
            src = src.replace(old, new, 1)
            changed += 1
    with io.open(full, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("gulf365: %s patched (%d/%d)" % (path, changed, len(pairs)))
    return changed


def main():
    wire_build_gate()
    patch("arab365.py", [(ARAB365_SRC_OLD, ARAB365_SRC_NEW),
                         (ARAB365_SRCEN_OLD, ARAB365_SRCEN_NEW),
                         (ARAB365_TARGET_OLD, ARAB365_TARGET_NEW)])
    # arab_leagues.py now carries Bahrain itself; nothing to patch here.
    patch("arab.py", [(BAHRAIN_OLD, BAHRAIN_NEW),
                      (ARAB_FUNC_ANCHOR, ARAB_FUNC),
                      (ARAB_BRANCH_OLD, ARAB_BRANCH_NEW)])


GATE_ANCHOR = '    print("live cleanup: removed %d stale page(s)%s" % ('

GATE_CALL = (
    '    try:\n'
    '        import build_gate\n'
    '        if not build_gate.check(SITE):\n'
    '            sys.exit(1)\n'
    '    except SystemExit:\n'
    '        raise\n'
    '    except Exception as _exc:  # noqa: BLE001\n'
    '        print("::error title=Build gate missing::%s" % _exc)\n'
    '        sys.exit(1)\n'
    '\n')


def wire_build_gate():
    path = os.path.join(ROOT, 'live_stale_cleanup.py')
    try:
        with io.open(path, encoding='utf-8') as fh:
            src = fh.read()
    except OSError:
        print('gulf365: live_stale_cleanup.py not found, gate not wired')
        return
    if 'build_gate.check' in src:
        print('gulf365: build gate already wired')
        return
    if GATE_ANCHOR not in src:
        print('gulf365: gate anchor not found, gate not wired')
        return
    src = src.replace(GATE_ANCHOR, GATE_CALL + GATE_ANCHOR, 1)
    with io.open(path, 'w', encoding='utf-8') as fh:
        fh.write(src)
    print('gulf365: build gate wired into live_stale_cleanup.py')

if __name__ == "__main__":
    main()
