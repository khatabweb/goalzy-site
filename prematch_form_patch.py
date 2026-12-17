#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-match pages: a real last-five block, and indexing only when it is there.

The four big leagues carry the search demand on fixture pages, but those pages
were noindex because they carried no match history at all. This step adds what
was missing - each team's last five results, computed from this build's own
match data - and then, and only then, opens the page for indexing.

A page is opened only when all of these hold:
  * the local kickoff line is on the page,
  * the venue line is on the page,
  * the last-five block was written by this step.

Everything comes from data/build.json (this build's own numbers): no external
call, and nothing invented. A team with fewer than five finished matches gets
the results it has; a page whose teams cannot be matched keeps its noindex.

Runs after the build, before the sitemap is written:
    python3 ../prematch_form_patch.py site
"""
import io
import json
import os
import re
import sys

LEAGUES = {
    "premier-league": u"الدوري الإنجليزي الممتاز",
    "la-liga": u"الدوري الإسباني",
    "saudi-league": u"دوري روشن السعودي",
    "egyptian-league": u"الدوري المصري الممتاز",
}
MARK = "<!--gz-last5-->"
NOINDEX = re.compile(r'<meta name="robots" content="noindex[^"]*">\s*', re.I)
AR_MAP = {ord(u"أ"): u"ا", ord(u"إ"): u"ا", ord(u"آ"): u"ا", ord(u"ى"): u"ي",
          ord(u"ة"): u"ه", ord(u"ؤ"): u"و", ord(u"ئ"): u"ي"}
CHIP = {"W": u"ف", "D": u"ت", "L": u"خ"}


def norm(s):
    s = (s or "").translate(AR_MAP)
    s = re.sub(u"[\u064b-\u065f\u0670\u200e\u200f]", "", s)
    s = re.sub(u"[^\\w\u0600-\u06ff]+", "", s)
    return s.replace(u"ال", "")


HOME_KEYS = ("home", "home_name", "homeTeam", "home_team", "homeName")
AWAY_KEYS = ("away", "away_name", "awayTeam", "away_team", "awayName")


def _pick(m, keys):
    for k in keys:
        if k in m and m[k] not in (None, "", {}):
            return m[k]
    return None


def walk_matches(obj, out):
    """Every dict that looks like a finished match, wherever it sits."""
    if isinstance(obj, dict):
        if _pick(obj, HOME_KEYS) is not None and _pick(obj, AWAY_KEYS) is not None:
            if score_of(obj, "home") is not None and score_of(obj, "away") is not None:
                out.append(obj)
        for v in obj.values():
            walk_matches(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk_matches(v, out)


def name_of(v):
    if isinstance(v, dict):
        for k in ("name", "ar", "team", "displayName", "shortName", "title"):
            if v.get(k):
                return v[k]
        return ""
    return v or ""


def score_of(m, side):
    other = "away" if side == "home" else "home"
    keys = ("score_%s" % side, "%s_score" % side, "%sScore" % side,
            "goals_%s" % side, "%sGoals" % side)
    if side == "home":
        keys += ("hs", "home")
    else:
        keys += ("as", "away")
    for k in keys:
        if k in m:
            try:
                return int(m[k])
            except (TypeError, ValueError):
                pass
    for key in ("score", "ft", "fullTime", "full_time", "goals"):
        s = m.get(key)
        if isinstance(s, (list, tuple)) and len(s) == 2:
            try:
                return int(s[0] if side == "home" else s[1])
            except (TypeError, ValueError):
                pass
        if isinstance(s, dict):
            for k in (side, "home" if side == "home" else "away"):
                if k in s:
                    try:
                        return int(s[k])
                    except (TypeError, ValueError):
                        pass
            if "%sTeam" % side in s:
                try:
                    return int(s["%sTeam" % side])
                except (TypeError, ValueError):
                    pass
    return None


def date_of(m):
    for k in ("kickoff", "date", "start", "utcDate", "when"):
        if m.get(k):
            return str(m[k])
    return ""


def load_form(data_path):
    """normalised team name -> [(date, W/D/L), ...] oldest to newest, max 5."""
    form = {}
    if not os.path.isfile(data_path):
        return form, 0, 0, None, "no %s" % data_path
    with io.open(data_path, encoding="utf-8") as f:
        doc = json.load(f)
    ms = []
    walk_matches(doc, ms)
    for m in ms:
        h, a = name_of(m.get("home")), name_of(m.get("away"))
        hs, as_ = score_of(m, "home"), score_of(m, "away")
        if not h or not a or hs is None or as_ is None:
            continue
        d = date_of(m)
        for team, gf, ga in ((h, hs, as_), (a, as_, hs)):
            res = "W" if gf > ga else ("D" if gf == ga else "L")
            form.setdefault(norm(team), []).append((d, res))
    for k in form:
        form[k].sort(key=lambda x: x[0])
        form[k] = form[k][-5:]
    sample = ({k: str(v)[:120] for k, v in list(ms[0].items())[:25]} if ms else None)
    top = sorted(doc.keys())[:20] if isinstance(doc, dict) else type(doc).__name__
    return form, len(ms), len(form), sample, top


def h1_text(h):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
    return norm(re.sub(r"<[^>]+>", " ", m.group(1) if m else ""))


def ar_to_en(site):
    p = os.path.join(site, "assets", "teams-ar.json")
    if not os.path.isfile(p):
        return {}
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
        return {norm(v): k for k, v in d.items() if v}
    except Exception:
        return {}


def teams_in(h1n, form, back=None):
    """Known teams the heading names, longest name first."""
    hits = [k for k in form if len(k) >= 4 and k in h1n]
    for ar, en in (back or {}).items():
        if len(ar) >= 4 and ar in h1n and norm(en) in form:
            hits.append(norm(en))
    hits.sort(key=len, reverse=True)
    out = []
    for k in hits:
        if not any(k in o for o in out):
            out.append(k)
    return out[:2]


def block(team, rows, league_ar):
    if not rows:
        return ""
    chips = "".join('<span class="tag">%s %s</span>' % (CHIP[r], (d or "")[:10])
                    for d, r in rows)
    return ('<div class="panel"><h3>آخر ٥ نتائج — %s</h3><p class="chips">%s</p>'
            '<p class="meta">%s · محسوبة من نتائج هذا البناء</p></div>'
            % (team, chips, league_ar))


def main(site="site", data="data/build.json"):
    if not os.path.isdir(site):
        site = "site"
    if not os.path.isfile(data):
        for cand in (os.path.join("..", "data", "build.json"),
                     os.path.join(site, "..", "data", "build.json")):
            if os.path.isfile(cand):
                data = cand
                break
    form, n_matches, n_teams, sample, top = load_form(data)
    print("prematch_form: %d match(es) in build data, %d team(s) with form" % (n_matches, n_teams))
    try:
        with io.open(os.path.join(site, "_form_debug.json"), "w", encoding="utf-8") as f:
            json.dump({"data": data, "top": top, "matches": n_matches, "teams": n_teams,
                       "sample_teams": sorted(form.keys())[:12], "sample": sample},
                      f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("prematch_form: debug write failed: %s" % e)

    back = ar_to_en(site)
    opened, skipped = {}, 0
    for sub in ("matches", os.path.join("en", "matches")):
        d = os.path.join(site, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            league = None
            for slug in LEAGUES:
                if name.startswith(slug + "-"):
                    league = slug
                    break
            if not league:
                continue
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            with io.open(p, encoding="utf-8") as f:
                h = f.read()
            if MARK in h:
                continue
            if u"موعد انطلاق المباراة" not in h or u"الملعب" not in h:
                skipped += 1
                continue
            found = teams_in(h1_text(h), form, back)
            if len(found) < 2:
                skipped += 1
                continue
            blocks = "".join(block(t, form[t], LEAGUES[league]) for t in found)
            anchor = u'<div class="panel"><h3>القناة الناقلة</h3>'
            if anchor in h:
                h = h.replace(anchor, MARK + blocks + anchor, 1)
            elif "</main>" in h:
                h = h.replace("</main>", MARK + blocks + "</main>", 1)
            else:
                skipped += 1
                continue
            h = NOINDEX.sub("", h)
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(h)
            opened[league] = opened.get(league, 0) + 1
    total = sum(opened.values())
    print("prematch_form: %d page(s) opened for indexing %s, %d skipped"
          % (total, opened, skipped))
    return total


if __name__ == "__main__":
    arg_site = sys.argv[1] if len(sys.argv) > 1 else "site"
    main(arg_site)
