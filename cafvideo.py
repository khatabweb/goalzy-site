# -*- coding: utf-8 -*-
"""فيديوهات الدوريات الأفريقية والعربية التي لا يصلها خط البناء الأساسي.

يبني ملخصًا لكل مباراة انتهت اليوم في دوري أبطال أفريقيا وكأس الكونفدرالية
(ويمكن إضافة أي دوري من ESPN)، بنفس مولّد الفيديو mksummary: صورة اللاعب الحقيقية،
الدقيقة، النتيجة الجارية، والتعليق العربي. لا لقطات بث.

المخرجات في data/vids مثل بقية الفيديوهات، فيلتقطها yt_upload بعد ذلك.
"""
import difflib
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    import mksummary as M
except Exception:
    import mkvideo as M

OUT = os.environ.get("GOALZY_VID_DIR", "data/vids")
DAYS_BACK = int(os.environ.get("CAF_DAYS_BACK", "1"))

LEAGUES = [
    {"code": "caf.champions", "ar": u"دوري أبطال أفريقيا", "slug": "caf-champions-league"},
    {"code": "caf.confed", "ar": u"كأس الكونفدرالية الأفريقية", "slug": "caf-confederation-cup"},
]

# أسماء الأندية بالعربية (تُضاف تدريجيًا). ما ليس هنا يُحوَّل صوتيًا فلا يظهر لاتيني على الشاشة.
TEAM_AR = {
    "Al Ahly": u"الأهلي", "Zamalek": u"الزمالك", "Pyramids FC": u"بيراميدز",
    "ASKO Kara": u"أسكو كارا", "Simba SC": u"سيمبا", "Young Africans": u"يانغ أفريكانز",
    "Horoya": u"هورويا", "Petro de Luanda": u"بترو أتلتيكو", "Wiliete SC": u"ويليتي",
    "Colombe Sportiv Du Dja Et Lobo": u"كولومبي سبورتف",
    "USM Alger": u"اتحاد الجزائر", "CR Belouizdad": u"شباب بلوزداد",
    "Club Sportif Sfaxien": u"النادي الصفاقسي", "Espérance de Tunis": u"الترجي التونسي",
    "Étoile du Sahel": u"النجم الساحلي", "Réal Bamako": u"ريال باماكو",
    "Associação Black Bulls": u"بلاك بولز", "Sundowns": u"صن داونز",
    "Mamelodi Sundowns": u"صن داونز", "Raja Casablanca": u"الرجاء البيضاوي",
    "Wydad Casablanca": u"الوداد البيضاوي", "AS FAR": u"الجيش الملكي",
    "Al Hilal": u"الهلال", "Al Merrikh": u"المريخ", "TP Mazembe": u"تي بي مازيمبي",
    "AS Vita Club": u"فيتا كلوب", "Enugu Rangers": u"إينوغو رينجرز",
    "Rivers United": u"ريفرز يونايتد", "Stade Malien": u"ستاد مالي",
    "Berkane": u"بركان", "Renaissance Berkane": u"نهضة بركان",
}


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace"))


def _names():
    for p in ("team_names.json", "../team_names.json"):
        if os.path.isfile(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                return {}
    return {}


# --- أسماء الأندية من 365scores (عربية أصلية) ---------------------------------
# المصدر الأول للأسماء: ملف الـadapter arab_leagues.py الذي يقرأ 365scores بالعربية.
# الخريطة اليدوية TEAM_AR تبقى احتياطًا ثانيًا، ثم التحويل الصوتي أخيرًا.

SCORES_BASE = "https://webws.365scores.com/web"
SCORES_COMPS = {"caf.champions": 624, "caf.confed": 627}


def _scores_get(path, params):
    import urllib.parse
    url = SCORES_BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                              "Accept": "application/json",
                                              "Accept-Language": "ar"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace"))


def _scores_live():
    """fixtures + results من 365scores بالعربية (بدون مفتاح ولا حساب)."""
    out = {"competitions": []}
    for slug, cid in SCORES_COMPS.items():
        params = {"appTypeId": 5, "langId": 27, "timezoneName": "Africa/Cairo",
                  "userCountryId": 63, "competitions": cid}
        matches, seen = [], set()
        for path in ("/games/results/", "/games/fixtures/"):
            try:
                data = _scores_get(path, params)
            except Exception as exc:
                print("cafvideo: 365scores %s %s failed (%s)" % (slug, path, str(exc)[:80]))
                continue
            for game in data.get("games") or []:
                gid = str(game.get("id") or "")
                if not gid or gid in seen:
                    continue
                seen.add(gid)
                home = game.get("homeCompetitor") or {}
                away = game.get("awayCompetitor") or {}
                kick = game.get("startTime") or ""
                matches.append({
                    "id": gid, "date": kick[:10],
                    "home": {"id": home.get("id"), "name": home.get("name"),
                             "score": home.get("score")},
                    "away": {"id": away.get("id"), "name": away.get("name"),
                             "score": away.get("score")},
                    "goals": [],
                })
        out["competitions"].append({"slug": slug, "matches": matches})
    return out


def _scores_doc():
    env = (os.environ.get("AR_LEAGUES_JSON") or "").strip()
    for path in ([env] if env else []) + ["arab-leagues.json", "work/arab-leagues.json"]:
        if path and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    doc = json.load(fh)
                print("cafvideo: names source = %s" % path)
                return doc
            except Exception as exc:
                print("cafvideo: 365scores json unreadable %s (%s)" % (path, str(exc)[:80]))
    try:
        doc = _scores_live()
        print("cafvideo: names source = 365scores live")
        return doc
    except Exception as exc:
        print("cafvideo: 365scores live failed (%s), falling back to the hand map"
              % str(exc)[:80])
        return {}


def _game_goals(match_id):
    """أهداف مباراة واحدة بأسماء عربية من 365scores."""
    if not match_id:
        return []
    try:
        data = _scores_get("/game/", {"gameId": match_id, "appTypeId": 5,
                                      "langId": 27, "timezoneName": "Africa/Cairo"})
    except Exception as exc:
        print("cafvideo: 365scores game %s failed (%s)" % (match_id, str(exc)[:80]))
        return []
    game = data.get("game") or {}
    members = {m.get("id"): m for m in (game.get("members") or [])}
    home_id = (game.get("homeCompetitor") or {}).get("id")
    out = []
    for ev in game.get("events") or []:
        if (ev.get("eventType") or {}).get("id") != 1:
            continue
        player = members.get(ev.get("playerId")) or {}
        out.append({"minute": ev.get("gameTimeDisplay"), "player": player.get("name"),
                    "team": "home" if ev.get("competitorId") == home_id else "away"})
    return out


def _norm_ar(s):
    s = (s or "").strip()
    s = re.sub(u"[\u064B-\u0652\u0670\u0640]", u"", s)
    s = re.sub(u"^\u0627\u0644", u"", s)
    s = s.replace(u"\u0623", u"\u0627").replace(u"\u0625", u"\u0627").replace(u"\u0622", u"\u0627")
    s = s.replace(u"\u0649", u"\u064A").replace(u"\u0629", u"\u0647")
    return s.strip()


def _scores_index(doc):
    """{(التاريخ, نتيجة المستضيف, نتيجة الضيف): [(اسم المستضيف, اسم الضيف)]}."""
    idx = {}
    for comp in doc.get("competitions") or []:
        for mt in comp.get("matches") or []:
            home = mt.get("home") or {}
            away = mt.get("away") or {}
            hs, as_ = home.get("score"), away.get("score")
            if hs is None or as_ is None or not home.get("name") or not away.get("name"):
                continue
            try:
                key = ((mt.get("date") or "")[:10], int(hs), int(as_))
            except Exception:
                continue
            idx.setdefault(key, []).append({
                "home": home["name"], "away": away["name"],
                "home_id": home.get("id"), "away_id": away.get("id"),
                "goals": mt.get("goals") or [], "match_id": mt.get("id"),
            })
    return idx


def _badge(cid):
    """شعار النادي من 365scores (ESPN لا يعطي شعارات لأندية أفريقيا)."""
    if not cid:
        return u""
    return ("https://imagecache.365scores.com/image/upload/f_png,w_150,h_150,"
            "c_limit/v1/Competitors/%s" % cid)


def _pick(cands, home_en, away_en, swap=False):
    if not cands:
        return None
    if len(cands) == 1:
        return cands[0]
    try:
        import arlatin
        hl = _norm_ar(arlatin.ar(home_en) or u"")
        al = _norm_ar(arlatin.ar(away_en) or u"")
    except Exception:
        hl = al = u""
    best, best_score = None, -1.0
    for c in cands:
        h_ar, a_ar = (c["away"], c["home"]) if swap else (c["home"], c["away"])
        hh, aa = _norm_ar(h_ar), _norm_ar(a_ar)
        score = 0.0
        if hl and hh:
            score += difflib.SequenceMatcher(None, hl, hh).ratio()
        if al and aa:
            score += difflib.SequenceMatcher(None, al, aa).ratio()
        if score > best_score:
            best, best_score = c, score
    return best


def _minute_names(goals):
    """{minute: arabic player name} from 365scores, plus a base-minute fallback."""
    exact, base = {}, {}
    for g in goals or []:
        nm = (g.get("player") or u"").strip()
        mn = (g.get("minute") or u"").strip().strip(u"'")
        if not nm or not mn:
            continue
        exact.setdefault(mn, nm)
        b = re.sub(u"[^0-9].*$", u"", mn)
        if b:
            if base.get(b) and base[b] != nm:
                base[b] = u""
            else:
                base.setdefault(b, nm)
    return exact, base


def _scores_names(idx, date, hs, as_, home_en, away_en):
    """مباراة 365scores المطابقة: بالتاريخ والنتيجة (ويوم قبله/بعده لفروق التوقيت)."""
    d = (date or "")[:10]
    try:
        hs, as_ = int(hs), int(as_)
    except Exception:
        return None
    try:
        from datetime import datetime as _dt, timedelta as _td
        base = _dt.strptime(d, "%Y-%m-%d")
        days = [(base + _td(days=k)).strftime("%Y-%m-%d") for k in (0, -1, 1)]
    except Exception:
        days = [d]
    for day in days:
        exact = idx.get((day, hs, as_))
        if exact:
            pick = _pick(exact, home_en, away_en)
            if pick:
                return pick
    for day in days:
        rev = idx.get((day, as_, hs))
        if rev:
            pick = _pick(rev, home_en, away_en, swap=True)
            if pick:
                out = dict(pick)
                out["home"], out["away"] = pick["away"], pick["home"]
                out["home_id"], out["away_id"] = pick["away_id"], pick["home_id"]
                return out
    return None


def _ar(name, extra, override=u""):
    n = (name or "").strip()
    if not n:
        return u""
    if override:
        return override
    for src in (TEAM_AR, extra):
        if src.get(n):
            return src[n]
    try:
        import arlatin
        out = (arlatin.ar(n) or u"").strip()
        if out:
            return out
    except Exception:
        pass
    return n


def _scoreboard(code, day):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s"
           % (code, day))
    try:
        return _get(url)
    except Exception as exc:
        print("cafvideo: scoreboard failed %s %s (%s)" % (code, day, str(exc)[:80]))
        return {}


def _summary(code, eid):
    url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s"
           % (code, eid))
    try:
        return _get(url)
    except Exception as exc:
        print("cafvideo: summary failed %s (%s)" % (eid, str(exc)[:80]))
        return None


def _forced_ids():
    """CAF_FORCE: أرقام ESPN أو الشرائح الكاملة (caf-confederation-cup-401932105)."""
    raw = (os.environ.get("CAF_FORCE") or "").replace(" ", ",")
    out = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        eid = re.sub(u"^.*-", u"", item)
        slug = item[:len(item) - len(eid)].rstrip("-") if eid != item else u""
        if eid.isdigit() and all(x[0] != eid for x in out):
            out.append((eid, slug))
    return out


def _render_one(lg, eid, hn, an, home_logo, away_logo, hs, as_, date, summary,
                scores_idx, extra):
    """ينتج فيديو مباراة واحدة. الأسماء من 365scores أولًا ثم الخريطة ثم التحويل."""
    if not summary:
        return False
    nm = _scores_names(scores_idx, date, hs, as_, hn, an)
    if nm and not nm.get("goals"):
        nm["goals"] = _game_goals(nm.get("match_id"))
    h_ar, a_ar = ((nm["home"], nm["away"]) if nm else (u"", u""))
    mn_exact, mn_base = _minute_names(nm["goals"] if nm else [])
    if h_ar and hn:
        extra.setdefault(hn, h_ar)
    if a_ar and an:
        extra.setdefault(an, a_ar)
    print("cafvideo: names for %s from %s" % (eid, "365scores" if nm else "hand map"))
    m = {
        "id": eid, "league": lg["code"], "league_code": lg["code"],
        "league_ar": lg["ar"], "slug": "%s-%s" % (lg["slug"], eid),
        "home": _ar(hn, extra, h_ar), "away": _ar(an, extra, a_ar),
        "home_en": hn, "away_en": an,
        "home_logo": (home_logo or _badge(nm["home_id"] if nm else None)),
        "away_logo": (away_logo or _badge(nm["away_id"] if nm else None)),
        "home_score": hs, "away_score": as_,
        "kickoff": date, "date": date,
        "minute_names": mn_exact, "minute_names_base": mn_base,
    }
    print("cafvideo: %s %s %s-%s %s" % (lg["ar"], m["home"], hs, as_, m["away"]))
    try:
        name, dur = M.make(m, summary, OUT)
    except Exception as exc:
        print("cafvideo: render failed %s (%s)" % (eid, str(exc)[:120]))
        return False
    if name:
        print("cafvideo: rendered %s (%.1fs)" % (name, dur or 0))
        return True
    return False


def _forced(lg, eid, summary, scores_idx, extra):
    """مباراة مطلوبة صراحةً (CAF_FORCE) ولو خرجت من نافذة الأيام."""
    comps = (summary.get("header") or {}).get("competitions") or []
    if not comps:
        return False
    comp = comps[0]
    cs = comp.get("competitors") or []
    home = next((c for c in cs if c.get("homeAway") == "home"), None)
    away = next((c for c in cs if c.get("homeAway") == "away"), None)
    if not home or not away:
        return False
    return _render_one(lg, eid,
                       home["team"].get("displayName", ""),
                       away["team"].get("displayName", ""),
                       home["team"].get("logo") or "", away["team"].get("logo") or "",
                       home.get("score"), away.get("score"),
                       comp.get("date") or "", summary, scores_idx, extra)


def main():
    os.makedirs(OUT, exist_ok=True)
    extra = _names()
    scores_idx = _scores_index(_scores_doc())
    print("cafvideo: 365scores index has %d match(es)" % len(scores_idx))
    today = datetime.now(timezone.utc)
    days = [(today - timedelta(days=i)).strftime("%Y%m%d") for i in range(DAYS_BACK + 1)]
    only = os.environ.get("CAF_ONLY", "").strip()
    forced = _forced_ids()
    if forced:
        print("cafvideo: forced fixtures %s" % ",".join(x[0] for x in forced))
    made = 0
    seen = set()
    for lg in LEAGUES:
        for day in days:
            for ev in (_scoreboard(lg["code"], day).get("events") or []):
                eid = str(ev.get("id") or "")
                if not eid or eid in seen:
                    continue
                comp = (ev.get("competitions") or [{}])[0]
                cs = comp.get("competitors") or []
                home = next((c for c in cs if c.get("homeAway") == "home"), None)
                away = next((c for c in cs if c.get("homeAway") == "away"), None)
                if not home or not away:
                    continue
                st = (ev.get("status") or {}).get("type") or {}
                if not st.get("completed"):
                    continue
                try:
                    if int(home.get("score")) + int(away.get("score")) <= 0:
                        continue
                except Exception:
                    continue
                if only and eid != only:
                    continue
                seen.add(eid)
                if _render_one(lg, eid,
                               home["team"].get("displayName", ""),
                               away["team"].get("displayName", ""),
                               home["team"].get("logo") or "",
                               away["team"].get("logo") or "",
                               home.get("score"), away.get("score"),
                               ev.get("date", ""), _summary(lg["code"], eid),
                               scores_idx, extra):
                    made += 1
    # المباريات المطلوبة صراحةً: تُعاد كل تشغيل حتى تُرفع، ولو خرجت من نافذة الأيام.
    for eid, slug in forced:
        if eid in seen:
            continue
        order = [l for l in LEAGUES if l["slug"] == slug] or LEAGUES
        for lg in order:
            summary = _summary(lg["code"], eid)
            if not summary:
                continue
            if _forced(lg, eid, summary, scores_idx, extra):
                made += 1
                seen.add(eid)
                break
    print("cafvideo: done, %d video(s)" % made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
