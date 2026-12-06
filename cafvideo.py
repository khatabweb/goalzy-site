# -*- coding: utf-8 -*-
"""فيديوهات الدوريات الأفريقية والعربية التي لا يصلها خط البناء الأساسي.

يبني ملخصًا لكل مباراة انتهت اليوم في دوري أبطال أفريقيا وكأس الكونفدرالية
(ويمكن إضافة أي دوري من ESPN)، بنفس مولّد الفيديو mksummary: صورة اللاعب الحقيقية،
الدقيقة، النتيجة الجارية، والتعليق العربي. لا لقطات بث.

المخرجات في data/vids مثل بقية الفيديوهات، فيلتقطها yt_upload بعد ذلك.
"""
import json
import os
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


def _ar(name, extra):
    n = (name or "").strip()
    if not n:
        return u""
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


def main():
    os.makedirs(OUT, exist_ok=True)
    extra = _names()
    today = datetime.now(timezone.utc)
    days = [(today - timedelta(days=i)).strftime("%Y%m%d") for i in range(DAYS_BACK + 1)]
    made = 0
    for lg in LEAGUES:
        seen = set()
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
                only = os.environ.get("CAF_ONLY", "").strip()
                if only and eid != only:
                    continue
                seen.add(eid)
                hn = home["team"].get("displayName", "")
                an = away["team"].get("displayName", "")
                m = {
                    "id": eid, "league": lg["code"], "league_code": lg["code"],
                    "league_ar": lg["ar"], "slug": "%s-%s" % (lg["slug"], eid),
                    "home": _ar(hn, extra), "away": _ar(an, extra),
                    "home_en": hn, "away_en": an,
                    "home_logo": home["team"].get("logo") or "",
                    "away_logo": away["team"].get("logo") or "",
                    "home_score": home.get("score"), "away_score": away.get("score"),
                    "kickoff": ev.get("date", ""), "date": ev.get("date", ""),
                }
                print("cafvideo: %s %s %s-%s %s" % (lg["ar"], m["home"], m["home_score"],
                                                    m["away_score"], m["away"]))
                summary = _summary(lg["code"], eid)
                if not summary:
                    continue
                try:
                    name, dur = M.make(m, summary, OUT)
                except Exception as exc:
                    print("cafvideo: render failed %s (%s)" % (eid, str(exc)[:120]))
                    continue
                if name:
                    made += 1
                    print("cafvideo: rendered %s (%.1fs)" % (name, dur or 0))
    print("cafvideo: done, %d video(s)" % made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
