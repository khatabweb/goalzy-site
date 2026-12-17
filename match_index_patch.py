#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Index only the match pages that are worth indexing.

Runs right after the pages are written. For the Iraqi and Bahraini match pages:
  * upcoming (within the live window), today's, and the last seven days stay
    indexable and stay in sitemap.xml;
  * anything older gets <meta name="robots" content="noindex,follow"> and is
    dropped from the sitemap;
  * every page gets two sentences built from its own numbers, so no page is a
    thin shell: score and winner, both teams' table row, and their last results.

Usage (from work/):  python3 ../match_index_patch.py site arab-leagues.json
"""
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"
BASE = "https://goalzy.kw4s.com"
SLUGS = ("iraq-stars-league", "bahrain-premier-league")
DAYS_BACK = 7
DAYS_AHEAD = 12
FORM_AR = {"W": "فوز", "D": "تعادل", "L": "خسارة"}
FORM_EN = {"W": "win", "D": "draw", "L": "loss"}


def read(path):
    try:
        with io.open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def write(path, text):
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def num(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value if value not in (None, "") else 0
    return int(value) if value == int(value) else value


def when(iso):
    try:
        dt = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else (dt.replace(tzinfo=ZoneInfo("Africa/Cairo")) if ZoneInfo else dt)


def form(entry, team_id, lang, limit=3):
    out = []
    for m in entry.get("matches") or []:
        if m.get("status") != "finished":
            continue
        hs, as_ = m["home"].get("score"), m["away"].get("score")
        if hs is None or as_ is None:
            continue
        if team_id == m["home"].get("id"):
            mine, theirs = hs, as_
        elif team_id == m["away"].get("id"):
            mine, theirs = as_, hs
        else:
            continue
        out.append("W" if mine > theirs else ("D" if mine == theirs else "L"))
        if len(out) >= limit:
            break
    names = FORM_EN if lang == "en" else FORM_AR
    return (", " if lang == "en" else "، ").join(names[x] for x in out)


def row_for(entry, team_id):
    for row in entry.get("table") or []:
        if row.get("team_id") == team_id:
            return row
    return None


def lede(entry, m, lang, en_names=None):
    home, away = m["home"]["name"], m["away"]["name"]
    if lang == "en" and en_names:
        pair = en_names.get(str(m.get("id"))) or {}
        home = pair.get("home") or home
        away = pair.get("away") or away
    league = entry.get("name") or entry["slug"]
    hs, as_ = m["home"].get("score"), m["away"].get("score")
    done = m.get("status") == "finished" and hs is not None and as_ is not None
    parts = []
    if done:
        score = "%s - %s" % (int(hs), int(as_))
        if int(hs) == int(as_):
            parts.append(("Drew %s in %s." % (score, league)) if lang == "en"
                         else ("تعادل %s و%s %s في %s." % (home, away, score, league)))
        else:
            win, lose = (home, away) if hs > as_ else (away, home)
            parts.append(("%s beat %s %s in %s." % (win, lose, score, league)) if lang == "en"
                         else ("فاز %s على %s %s في %s." % (win, lose, score, league)))
    else:
        parts.append(("%s meet %s in %s." % (home, away, league)) if lang == "en"
                     else ("يلتقي %s و%s في %s." % (home, away, league)))
    bits = []
    for team, rid in ((home, m["home"].get("id")), (away, m["away"].get("id"))):
        row = row_for(entry, rid)
        if not row:
            continue
        played, pts = num(row.get("played")), num(row.get("points"))
        if lang == "en":
            bits.append("%s are %s with %s points from %s games"
                        % (team, num(row.get("rank")), pts, played))
        else:
            unit = "مباريات" if isinstance(played, int) and played <= 10 else "مباراة"
            punit = "نقاط" if isinstance(pts, int) and pts <= 10 else "نقطة"
            bits.append("%s في المركز %s برصيد %s %s من %s %s"
                        % (team, num(row.get("rank")), pts, punit, played, unit))
    if bits:
        parts.append(("In the table, " + " and ".join(bits) + ".") if lang == "en"
                     else ("وفي الجدول " + " و".join(bits) + "."))
    for team, rid in ((home, m["home"].get("id")), (away, m["away"].get("id"))):
        seq = form(entry, rid, lang)
        if seq:
            parts.append(("Last results for %s: %s." % (team, seq)) if lang == "en"
                         else ("آخر نتائج %s: %s." % (team, seq)))
    return " ".join(parts[:4])


def patch_page(path, lang, text, indexable):
    src = read(path)
    if not src:
        return 0
    changed = 0
    has_noindex = 'name="robots" content="noindex' in src
    if not indexable and not has_noindex:
        src = src.replace("</head>", '<meta name="robots" content="noindex,follow">\n</head>', 1)
        changed += 1
    elif indexable and has_noindex:
        src = re.sub(r'\s*<meta name="robots" content="noindex[^"]*">', "", src, count=1)
        changed += 1
    if text and 'class="lede"' not in src and "</h1>" in src:
        block = '<p class="lede" style="margin:0 0 14px;line-height:1.9">%s</p>' % text
        i = src.index("</h1>") + len("</h1>")
        src = src[:i] + block + src[i:]
        changed += 1
    if changed:
        write(path, src)
    return changed


def sitemap_keep(urls_drop):
    path = os.path.join(SITE, "sitemap.xml")
    src = read(path)
    if not src or not urls_drop:
        return 0
    out, dropped = [], 0
    for line in src.splitlines(True):
        if any(u in line for u in urls_drop):
            dropped += 1
            continue
        out.append(line)
    if dropped:
        write(path, "".join(out))
    return dropped



SCORE_JS = """<script id="gz-score-split">
(function(){
  function split(){
    var grids=[].slice.call(document.querySelectorAll('div')).filter(function(d){
      return /grid-template-columns/.test(d.getAttribute('style')||'') && d.children.length>=3;
    });
    grids.forEach(function(g){
      var mid=g.children[1];
      var s=document.getElementById('lv-score')||mid.querySelector('div');
      if(!s) return;
      var m=(s.textContent||'').match(/^\\s*(\\d+)\\s*-\\s*(\\d+)\\s*$/);
      if(!m) return;
      [[g.children[0],m[1]],[g.children[2],m[2]]].forEach(function(pair){
        var cell=pair[0], val=pair[1], e=cell.querySelector('.gz-num');
        if(!e){e=document.createElement('div');e.className='gz-num';
          e.style.cssText='font-size:30px;font-weight:800;line-height:1.15;margin:2px 0';
          cell.insertBefore(e,cell.firstChild);}
        if(e.textContent!==val) e.textContent=val;
      });
      s.style.display='none';
    });
  }
  if(document.readyState!=='loading') split(); else document.addEventListener('DOMContentLoaded',split);
  setTimeout(split,1200); setTimeout(split,4000);
  var obs=new MutationObserver(split);
  obs.observe(document.body,{childList:true,subtree:true,characterData:true});
})();
</script>"""


def fix_scores():
    """Each number sits under its own team, so no reader has to guess which is which."""
    pages = 0
    for rel in ("matches", "live", os.path.join("en", "matches")):
        folder = os.path.join(SITE, rel)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            page = os.path.join(folder, name, "index.html")
            src = read(page)
            if not src or 'id="gz-score-split"' in src or "</body>" not in src:
                continue
            write(page, src.replace("</body>", SCORE_JS + "\n</body>", 1))
            pages += 1
    return pages



LEAGUES = ("premier-league", "la-liga", "serie-a", "bundesliga", "ligue-1", "saudi-league",
           "egyptian-league", "champions-league", "caf-champions-league", "caf-confederation-cup",
           "europa-league", "eredivisie", "primeira-liga", "super-lig", "brasileirao",
           "argentine-league")

CODE_LEAGUE = {
    "eng.1": "premier-league", "esp.1": "la-liga", "ita.1": "serie-a", "ger.1": "bundesliga",
    "fra.1": "ligue-1", "por.1": "primeira-liga", "tur.1": "super-lig", "ksa.1": "saudi-league",
    "uefa.europa": "europa-league", "uefa.champions": "champions-league",
    "caf.champions": "caf-champions-league", "caf.confederation": "caf-confederation-cup",
    "ned.1": "eredivisie", "arg.1": "argentine-league", "bra.1": "brasileirao",
}


def _page_exists(path):
    return os.path.isfile(os.path.join(SITE, path.strip("/"), "index.html"))


def dead_redirects():
    """301 the old match and report URLs Google still asks for, to the league page."""
    listing = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dead_404.txt")
    src = read(listing)
    if not src:
        print("redirects: dead_404.txt missing, skipped")
        return 0
    rules = []
    skipped = []
    for line in src.splitlines():
        path = line.strip()
        if not path.startswith("/"):
            continue
        en = path.startswith("/en/")
        rest = path[4:] if en else path[1:]
        if "/" not in rest:
            continue
        kind, slug = rest.split("/", 1)
        slug = slug.strip("/")
        target = None
        if kind == "matches":
            league = re.sub(r"-\d+$", "", slug)
            if league in LEAGUES and _page_exists(("/en" if en else "") + "/leagues/" + league):
                target = ("/en" if en else "") + "/leagues/%s/" % league
        elif kind == "reports":
            m = re.match(r"([a-z0-9.]+)-(\d+)$", slug)
            if m:
                league = CODE_LEAGUE.get(m.group(1))
                if league:
                    match_path = ("/en" if en else "") + "/matches/%s-%s" % (league, m.group(2))
                    if _page_exists(match_path):
                        target = match_path + "/"
                    elif _page_exists(("/en" if en else "") + "/leagues/" + league):
                        target = ("/en" if en else "") + "/leagues/%s/" % league
        if target and target.rstrip("/") != path.rstrip("/"):
            rules.append("%s %s 301" % (path, target))
            if path.endswith("/"):
                rules.append("%s %s 301" % (path.rstrip("/"), target))
                # The exact slug plus a splat, never /matches/* : this catches the
                # trailing-slash form Pages otherwise resolves before _redirects.
                rules.append("%s* %s 301" % (path, target))
        elif target:
            skipped.append("%s -> %s (same path)" % (path, target))
        else:
            skipped.append("%s (no live replacement)" % path)
    if not rules:
        print("redirects: nothing to add")
        return 0
    target_file = os.path.join(SITE, "_redirects")
    current = read(target_file)
    have = set(line.strip().split(" ")[0] for line in current.splitlines() if line.strip())
    fresh = [r for r in rules if r.split(" ")[0] not in have]
    if not fresh:
        print("redirects: all %d rule(s) already present" % len(rules))
        return 0
    write(target_file, "\n".join(fresh) + "\n" + current)
    ar = sum(1 for r in fresh if not r.startswith("/en/"))
    en = len(fresh) - ar
    print("redirects: %d new rule(s) at the top of _redirects (%d ar, %d en)" % (len(fresh), ar, en))
    return len(fresh)


def main(site=None, data=None):
    global SITE, DATA
    SITE = site or SITE
    DATA = data or DATA
    try:
        with io.open(DATA, encoding="utf-8") as fh:
            doc = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print("match index: cannot read %s (%s)" % (DATA, exc))
        return
    now = datetime.now(timezone.utc)
    cut = now - timedelta(days=DAYS_BACK)
    horizon = now + timedelta(days=DAYS_AHEAD)
    indexed = noindex = 0
    drop = []
    for entry in doc.get("competitions") or []:
        if entry.get("slug") not in SLUGS:
            continue
        en_names = {}
        for em in (entry.get("en") or {}).get("matches") or []:
            en_names[str(em.get("id"))] = {"home": (em.get("home") or {}).get("name"),
                                           "away": (em.get("away") or {}).get("name")}
        for m in entry.get("matches") or []:
            dt = when(m.get("kickoff"))
            if dt is None:
                continue
            slug = "%s-%s" % (entry["slug"], m["id"])
            finished = m.get("status") == "finished"
            today = ZoneInfo and dt.astimezone(ZoneInfo("Africa/Cairo")).date() == now.date()
            indexable = bool((finished and dt >= cut) or (not finished and dt <= horizon) or today)
            for lang in ("ar", "en"):
                path = os.path.join(SITE, "en" if lang == "en" else "", "matches", slug, "index.html")
                if not os.path.isfile(path):
                    continue
                patch_page(path, lang, lede(entry, m, lang, en_names), indexable)
            if indexable:
                indexed += 1
            else:
                noindex += 1
                drop.append("/matches/%s/" % slug)
                drop.append("/en/matches/%s/" % slug)
    removed = sitemap_keep(drop)
    scores = fix_scores()
    dead_redirects()
    print("match index: %d indexed, %d noindex, %d sitemap url(s) removed, %d score page(s) fixed"
          % (indexed, noindex, removed, scores))


if __name__ == "__main__":
    main()
