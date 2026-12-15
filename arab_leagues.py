#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Goalzy — Arab leagues data adapter.

Pulls fixtures, results, league tables and goalscorers for the competitions the
ESPN feed does not carry: the Egyptian Premier League, the four main Gulf
leagues (Saudi, UAE, Kuwait, Qatar) and the two CAF club competitions.

Source: 365scores public web endpoint (https://webws.365scores.com/web),
Arabic locale (langId=27). No API key, no account, no cost.

Output: one JSON document (schema in README.md) written with --out.

Usage:
    python3 arab_leagues.py --out arab-leagues.json
    python3 arab_leagues.py --out /tmp/x.json --only egypt-premier-league --scorer-days 5
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://webws.365scores.com/web"
UA = "Mozilla/5.0 (compatible; Goalzy/1.0; +https://goalzy.pages.dev)"
LANG = 27          # Arabic locale: team, player and competition names come back in Arabic
EN_LANG = 1        # English locale, used only for the English pages
# Competitions whose English page carries results, fixtures and scorers too.
EN_SLUGS = ("qatar-stars-league", "iraq-stars-league", "jordan-pro-league",
            "bahrain-premier-league")
TZ = "Africa/Cairo"
COUNTRY = 63       # Egypt (365scores country id used by their web client)
SLEEP = 0.4        # polite gap between requests

# slug -> 365scores competition id, plus a country label used by the renderer.
COMPETITIONS = [
    {"slug": "egypt-premier-league",  "id": 552,  "group": "egypt", "country": "مصر"},
    {"slug": "saudi-pro-league",      "id": 649,  "group": "gulf",  "country": "السعودية"},
    {"slug": "uae-pro-league",        "id": 549,  "group": "gulf",  "country": "الإمارات"},
    {"slug": "kuwait-premier-league", "id": 5473, "group": "gulf",  "country": "الكويت"},
    {"slug": "qatar-stars-league",    "id": 408,  "group": "gulf",  "country": "قطر"},
    {"slug": "iraq-stars-league",     "id": 6822, "group": "arab",  "country": "العراق"},
    {"slug": "bahrain-premier-league", "id": 5479, "group": "gulf", "country": "البحرين"},
    {"slug": "jordan-pro-league",     "id": 565,  "group": "arab",  "country": "الأردن"},
    {"slug": "caf-champions-league",  "id": 624,  "group": "caf",   "country": "أفريقيا"},
    {"slug": "caf-confederation-cup", "id": 627,  "group": "caf",   "country": "أفريقيا"},
]

# statusGroup -> our status. 365scores uses 1/2 = not started, 3 = in play, 4 = ended.
STATUS_BY_GROUP = {1: "scheduled", 2: "scheduled", 3: "live", 4: "finished", 5: "postponed"}


def _get(path, params, retries=3, timeout=30):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "application/json",
                "Accept-Language": "ar",
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # network hiccup, 5xx, throttling
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError("GET %s failed: %s" % (url, last))


def _common(comp_id):
    return {"appTypeId": 5, "langId": LANG, "timezoneName": TZ,
            "userCountryId": COUNTRY, "competitions": comp_id}


def _score(side):
    s = side.get("score")
    if s is None or s < 0:      # -1 means the match has not been played yet
        return None
    return int(s)


def _status(game):
    st = (game.get("statusText") or "")
    if st in ("انتهت", "Ended"):
        return "finished"
    if st in ("لم تبدأ", "Scheduled"):
        return "scheduled"
    return STATUS_BY_GROUP.get(game.get("statusGroup"), "scheduled")


def _round(game):
    name = (game.get("roundName") or "").strip()
    num = game.get("roundNum")
    if not num:
        return name or None
    if str(num) in name:
        return name
    return ("%s %s" % (name, num)).strip()


def _match(game):
    home, away = game.get("homeCompetitor") or {}, game.get("awayCompetitor") or {}
    kickoff = game.get("startTime") or ""
    return {
        "id": str(game.get("id")),
        "kickoff": kickoff,
        "date": kickoff[:10],
        "time": kickoff[11:16],
        "status": _status(game),
        "status_text": game.get("statusText"),
        "round": _round(game),
        "round_num": game.get("roundNum"),
        "home": {"id": home.get("id"), "name": home.get("name"), "score": _score(home)},
        "away": {"id": away.get("id"), "name": away.get("name"), "score": _score(away)},
        "goals": [],
        "goals_complete": False,
        "venue": None,
    }


def _standings(comp):
    data = _get("/standings/", _common(comp["id"]))
    tables = data.get("standings") or []
    if not tables:
        return [], None
    table = tables[0]
    rows = []
    for row in table.get("rows") or []:
        team = row.get("competitor") or {}
        rows.append({
            "rank": row.get("position"),
            "team": team.get("name"),
            "team_id": team.get("id"),
            "played": row.get("gamePlayed"),
            "won": row.get("gamesWon"),
            "drawn": row.get("gamesEven"),
            "lost": row.get("gamesLost"),
            "goals_for": row.get("for"),
            "goals_against": row.get("against"),
            "points": int(row["points"]) if isinstance(row.get("points"), (int, float)) else row.get("points"),
            "form": row.get("recentForm"),
        })
    # Only trust a table when the ranking is one clean 1..N sequence. Group-stage
    # competitions (CAF) come back as a mixed list of teams from several groups,
    # and rendering that as one table would show wrong standings.
    ranks = sorted(r.get("rank") or 0 for r in rows)
    if rows and ranks != list(range(1, len(rows) + 1)):
        rows = []
    return rows, [], table.get("displayName")


def _goals(game_id, cache):
    """Goalscorers for one finished match, memoised in the cache file."""
    key = str(game_id)
    if key in cache:
        return cache[key]
    data = _get("/game/", {"gameId": game_id, "appTypeId": 5, "langId": LANG, "timezoneName": TZ})
    game = data.get("game") or {}
    members = {m.get("id"): m for m in (game.get("members") or [])}
    home_id = (game.get("homeCompetitor") or {}).get("id")
    out = []
    for ev in game.get("events") or []:
        if (ev.get("eventType") or {}).get("id") != 1:      # 1 = goal
            continue
        player = members.get(ev.get("playerId")) or {}
        out.append({
            "minute": ev.get("gameTimeDisplay"),
            "team": "home" if ev.get("competitorId") == home_id else "away",
            "player": player.get("name"),
            "player_id": ev.get("playerId"),
            "kind": (ev.get("eventType") or {}).get("subTypeName"),
        })
    venue = (game.get("venue") or {}).get("name")
    payload = {"goals": out, "venue": venue}
    cache[key] = payload
    return payload


def _top_scorers(comp_id, team_names, limit=15, lang=LANG):
    """League top scorers (الأهداف leaderboard). typeId 1 = goals, 10 = penalties scored."""
    data = _get("/stats/", {"appTypeId": 5, "langId": lang, "timezoneName": TZ,
                            "userCountryId": COUNTRY, "competitions": comp_id})
    blocks = (data.get("stats") or {}).get("athletesStats") or []
    if isinstance(blocks, dict):        # shape is {tables: [...], filters: [...]}
        blocks = blocks.get("tables") or []
    block = None
    for b in blocks:
        if b.get("id") == 1:
            block = b
            break
    if not block:
        return []
    out = []
    for row in (block.get("rows") or [])[:limit]:
        ent = row.get("entity") or {}
        stats = {s.get("typeId"): s.get("value") for s in (row.get("stats") or [])}
        team_id = ent.get("competitorId")
        out.append({
            "player": ent.get("name"),
            "player_id": ent.get("id"),
            "team": team_names.get(team_id),
            "team_id": team_id,
            "goals": int(stats.get(1) or 0),
            "penalties": int(stats.get(10) or 0),
        })
    for i, row in enumerate(out, 1):
        row["rank"] = i
    return out


def _en_pack(comp):
    """Same matches and scorers as the Arabic pack, with English names (langId 1).

    Used only by the English pages, which must not carry Arabic club or player names.
    """
    def params():
        return {"appTypeId": 5, "langId": EN_LANG, "timezoneName": TZ,
                "userCountryId": COUNTRY, "competitions": comp["id"]}

    out = {"matches": [], "top_scorers": []}
    games = {}
    for path in ("/games/results/", "/games/fixtures/"):
        data = _get(path, params())
        time.sleep(SLEEP)
        for g in data.get("games") or []:
            games[str(g.get("id"))] = g
    for gid in sorted(games, key=lambda k: games[k].get("startTime") or ""):
        out["matches"].append(_match(games[gid]))
    teams = {}
    try:
        st = _get("/standings/", params())
        time.sleep(SLEEP)
        for block in (st.get("standings") or [])[:1]:
            for row in block.get("rows") or []:
                c = row.get("competitor") or {}
                teams[c.get("id")] = c.get("name")
    except Exception:
        pass
    for m in out["matches"]:
        teams.setdefault(m["home"]["id"], m["home"]["name"])
        teams.setdefault(m["away"]["id"], m["away"]["name"])
    try:
        out["top_scorers"] = _top_scorers(comp["id"], teams, lang=EN_LANG)
        time.sleep(SLEEP)
    except Exception as exc:
        out["scorers_error"] = str(exc)
    return out


def build(only=None, scorer_days=3, cache_path=None, max_detail=80, verbose=True):
    comps = [c for c in COMPETITIONS if not only or c["slug"] in only]
    cache = {}
    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as fh:
                cache = json.load(fh)
        except Exception:
            cache = {}

    now = datetime.now(timezone.utc)
    window_start = (now - timedelta(days=scorer_days)).strftime("%Y-%m-%d")
    detail_budget = max_detail
    doc = {
        "generated_at": now.isoformat(),
        "source": {
            "name": "365scores",
            "endpoint": BASE,
            "locale": "ar",
            "license": "public web endpoint, no key",
            "note": "scores, fixtures and scorer names are facts; no article text or footage is taken",
        },
        "competitions": [],
    }

    for comp in comps:
        entry = {"slug": comp["slug"], "source_id": comp["id"], "group": comp["group"],
                 "country": comp["country"], "name": None, "table": [], "top_scorers": [],
                 "matches": []}
        try:
            fixtures = _get("/games/fixtures/", _common(comp["id"]))
            time.sleep(SLEEP)
            results = _get("/games/results/", _common(comp["id"]))
            time.sleep(SLEEP)
            table, groups, display = _standings(comp)
            time.sleep(SLEEP)
        except Exception as exc:
            entry["error"] = str(exc)
            doc["competitions"].append(entry)
            if verbose:
                print("!! %s: %s" % (comp["slug"], exc), file=sys.stderr)
            continue

        entry["name"] = display or comp["slug"]
        entry["table"] = table
        games = {}
        for g in (results.get("games") or []) + (fixtures.get("games") or []):
            games[str(g.get("id"))] = g
        for gid in sorted(games, key=lambda k: games[k].get("startTime") or ""):
            m = _match(games[gid])
            if (m["status"] in ("finished", "live") and detail_budget > 0
                    and (m["date"] or "") >= window_start):
                try:
                    cached = gid in cache
                    info = _goals(gid, cache)
                    m["goals"] = info["goals"]
                    m["goals_complete"] = True
                    m["venue"] = info["venue"]
                    if not cached:
                        detail_budget -= 1
                        time.sleep(SLEEP)
                except Exception as exc:
                    m["goals_error"] = str(exc)
            entry["matches"].append(m)
        entry["counts"] = {
            "matches": len(entry["matches"]),
            "finished": sum(1 for m in entry["matches"] if m["status"] == "finished"),
            "live": sum(1 for m in entry["matches"] if m["status"] == "live"),
            "scheduled": sum(1 for m in entry["matches"] if m["status"] == "scheduled"),
        }
        team_names = {r.get("team_id"): r.get("team") for r in entry["table"]}
        for m in entry["matches"]:
            team_names.setdefault(m["home"]["id"], m["home"]["name"])
            team_names.setdefault(m["away"]["id"], m["away"]["name"])
        try:
            entry["top_scorers"] = _top_scorers(comp["id"], team_names)
            time.sleep(SLEEP)
        except Exception as exc:
            entry["top_scorers"] = []
            entry["top_scorers_error"] = str(exc)
        if comp["slug"] in EN_SLUGS:
            try:
                entry["en"] = _en_pack(comp)
            except Exception as exc:
                entry["en"] = None
                entry["en_error"] = str(exc)
        doc["competitions"].append(entry)
        if verbose:
            print("%-24s %-22s %s" % (comp["slug"], entry["name"], entry["counts"]))

    if cache_path:
        cutoff = (now - timedelta(days=30)).strftime("%Y-%m-%d")
        pruned = {k: v for k, v in cache.items()}
        with open(cache_path, "w", encoding="utf-8") as fh:
            json.dump(pruned, fh, ensure_ascii=False)
        doc["_cache_cutoff"] = cutoff
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description="Goalzy Arab leagues adapter (365scores)")
    ap.add_argument("--out", required=True, help="output JSON path")
    ap.add_argument("--only", action="append", help="limit to one slug (repeatable)")
    ap.add_argument("--scorer-days", type=int, default=3,
                    help="fetch goalscorers for matches finished in the last N days (default 3)")
    ap.add_argument("--cache", help="JSON cache file for match details (recommended)")
    ap.add_argument("--max-detail", type=int, default=80, help="cap on match-detail requests per run")
    args = ap.parse_args(argv)

    doc = build(only=args.only, scorer_days=args.scorer_days,
                cache_path=args.cache, max_detail=args.max_detail)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print("wrote %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

