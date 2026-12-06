# -*- coding: utf-8 -*-
"""أسماء اللاعبين بالعربية من Wikidata (لاعب كرة قدم + تسمية عربية)، مع ذاكرة مؤقتة.
الملف: data/player_names.json — يُقرأ ويُحدَّث في كل بناء، ويُستخدم عند الرسم.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://www.wikidata.org/w/api.php"
UA = {"User-Agent": "GoalzyBot/1.0 (+https://goalzy.kw4s.com)"}
CACHE = os.environ.get("GOALZY_PLAYER_CACHE", "data/player_names.json")
FOOTBALLER = "Q937857"


def _get(params):
    params = dict(params)
    params["format"] = "json"
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8"))


def load():
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        return {}


def save(cache):
    try:
        os.makedirs(os.path.dirname(CACHE) or ".", exist_ok=True)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    except Exception as exc:
        print("players_ar: cache save failed %s" % exc)


def lookup(name, cache):
    if name in cache:
        return cache[name]
    ar = ""
    try:
        j = _get({"action": "wbsearchentities", "search": name, "language": "en",
                  "uselang": "en", "type": "item", "limit": 6})
        ids = [x.get("id") for x in j.get("search", []) if x.get("id")]
        if ids:
            j2 = _get({"action": "wbgetentities", "ids": "|".join(ids),
                       "props": "claims|labels", "languages": "ar|en"})
            for qid in ids:
                ent = (j2.get("entities") or {}).get(qid) or {}
                labels = ent.get("labels") or {}
                en = (labels.get("en") or {}).get("value") or ""
                cand = (labels.get("ar") or {}).get("value") or ""
                if not cand or en.strip().lower() != name.strip().lower():
                    continue
                occ = []
                for c in ((ent.get("claims") or {}).get("P106") or []):
                    try:
                        occ.append(c["mainsnak"]["datavalue"]["value"]["id"])
                    except Exception:
                        pass
                if FOOTBALLER in occ:
                    ar = cand
                    break
    except Exception as exc:
        print("players_ar: lookup failed for %s (%s)" % (name, str(exc)[:80]))
    cache[name] = ar
    return ar


def resolve(names):
    cache = load()
    out = {}
    for n in names:
        if not n:
            continue
        out[n] = lookup(n, cache)
    save(cache)
    return out


if __name__ == "__main__":
    res = resolve(sys.argv[1:])
    for k, v in res.items():
        print("%s => %s" % (k, v or "(none)"))
