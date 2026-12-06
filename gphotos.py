# -*- coding: utf-8 -*-
"""صور اللاعبين من ويكيميديا كومنز فقط (رخصة حرة) مع بيانات النسبة.

المسار: اسم اللاعب -> بحث Wikidata -> خاصية P18 (الصورة) -> ملف كومنز ->
تنزيل الصورة + المؤلف والرخصة. أي فشل أو رخصة غير حرة = لا صورة (بديل: الشعار فقط).
"""
import json
import os
import re
import tempfile
import urllib.parse
import urllib.request

UA = "GoalzyBot/1.0 (https://goalzy.kw4s.com; contact@goalzy.kw4s.com)"
WD = "https://www.wikidata.org/w/api.php"
CM = "https://commons.wikimedia.org/w/api.php"
_FREE = re.compile(r"(cc[ -]?by|cc0|public domain|pd-|gfdl|cc[ -]?sa)", re.I)
# لا نستخدم صورة مؤلفها أو مصدرها قناة/موقع منافس (سياسة القناة: لا اسم لأي جهة أخرى)
_OUTLET = re.compile(r"(bein|espn|sky ?sport|dazn|ssc|on ?sport|nile ?sport|mbc|bt ?sport|tnt ?sport|fox ?sport|goal\.com|getty|reuters|afp|ap images|associated press|canal\+|supersport)", re.I)
_cachedir = None


def _cache():
    global _cachedir
    if not _cachedir:
        _cachedir = os.path.join(tempfile.gettempdir(), "gz-photos")
        os.makedirs(_cachedir, exist_ok=True)
    return _cachedir


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read()


def _json(url):
    return json.loads(_get(url).decode("utf-8", "replace"))


def _clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = s.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'")
    return re.sub(r"\s+", " ", s).strip()


def _search(name):
    """يبحث في Wikidata عن اللاعب ويعيد قاموس الوصف لو كان لاعب كرة قدم."""
    if not name:
        return None
    for q in (name, name + " footballer"):
        try:
            url = WD + "?" + urllib.parse.urlencode({
                "action": "wbsearchentities", "search": q, "language": "en",
                "uselang": "en", "limit": "10", "format": "json", "type": "item"})
            for hit in _json(url).get("search") or []:
                desc = (hit.get("description") or "").lower()
                if ("football" in desc or "soccer" in desc or u"كرة القدم" in (hit.get("description") or "")):
                    return hit.get("id")
        except Exception as exc:
            print("photos: wikidata search failed %s: %s" % (name, str(exc)[:80]))
    return None


def _p18(qid):
    """يعيد (اسم الملف في كومنز، الاسم بالعربي من ويكيداتا أو "")."""
    try:
        url = WD + "?" + urllib.parse.urlencode({
            "action": "wbgetentities", "ids": qid, "props": "claims|labels",
            "languages": "ar|en", "format": "json"})
        ent = (_json(url).get("entities") or {}).get(qid) or {}
        ar = (((ent.get("labels") or {}).get("ar") or {}).get("value") or "").strip()
        for claim in ((ent.get("claims") or {}).get("P18") or []):
            try:
                return claim["mainsnak"]["datavalue"]["value"], ar
            except Exception:
                continue
        return "", ar
    except Exception as exc:
        print("photos: wikidata entity failed %s: %s" % (qid, str(exc)[:80]))
    return "", ""


def _info(filename):
    """بيانات الرخصة والمؤلف من كومنز، أو None إن لم تكن حرة."""
    try:
        url = CM + "?" + urllib.parse.urlencode({
            "action": "query", "titles": "File:" + filename, "prop": "imageinfo",
            "iiprop": "extmetadata|url|size", "format": "json"})
        pages = (_json(url).get("query") or {}).get("pages") or {}
        for _, page in pages.items():
            ii = (page.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            lic = _clean((meta.get("LicenseShortName") or {}).get("value") or "")
            if not _FREE.search(lic or ""):
                print("photos: skip %s (licence %r)" % (filename, lic))
                return None
            return {
                "file": filename,
                "author": _clean((meta.get("Artist") or {}).get("value") or "")[:90],
                "licence": lic[:60],
                "licence_url": (meta.get("LicenseUrl") or {}).get("value") or "",
                "page": "https://commons.wikimedia.org/wiki/File:" + filename.replace(" ", "_"),
                "url": ii.get("url") or "",
            }
    except Exception as exc:
        print("photos: commons info failed %s: %s" % (filename, str(exc)[:80]))
    return None


def _commons_search(name):
    """بحث احتياطي في كومنز عن صورة لاعب، مع تجاهل صور القنوات/الوكالات."""
    try:
        url = CM + "?" + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": name + " footballer",
            "srnamespace": "6", "srlimit": "12", "format": "json"})
        for hit in ((_json(url).get("query") or {}).get("search") or []):
            title = (hit.get("title") or "").replace("File:", "", 1)
            if not title or _OUTLET.search(title):
                continue
            info = _info(title)
            if info and not _OUTLET.search((info.get("author") or "") + " " + title):
                return info
    except Exception as exc:
        print("photos: commons search failed %s: %s" % (name, str(exc)[:80]))
    return None


def lookup(name, width=700):
    """يعيد dict(path, author, licence, page) أو None. يخزّن النتيجة على القرص."""
    qid = _search(name)
    if not qid:
        return None
    fname, label_ar = _p18(qid)
    if not fname:
        print("photos: no P18 for %s (%s)" % (name, qid))
        return None
    if _OUTLET.search(fname):
        print("photos: %s -> outlet image, trying commons search" % name)
        info = _commons_search(name)
        if not info:
            return None
        info["label_ar"] = label_ar
        return _finish(info)
    info = _info(fname)
    if not info:
        return None
    if _OUTLET.search((info.get("author") or "") + " " + fname):
        print("photos: %s -> outlet credit, trying commons search" % name)
        alt = _commons_search(name)
        if alt:
            info = alt
        else:
            return None
    info["label_ar"] = label_ar
    return _finish(info)


def _finish(info):
    """ينزّل الملف ويحفظ بيانات النسبة بجانبه."""
    fname = info["file"]
    safe = re.sub(r"[^0-9A-Za-z._-]", "_", fname)[-80:]
    path = os.path.join(_cache(), safe)
    side = path + ".json"
    if os.path.isfile(path) and os.path.getsize(path) > 4000:
        info["path"] = path
        return info
    try:
        src = info.get("url") or ("https://commons.wikimedia.org/wiki/Special:FilePath/" +
                                  urllib.parse.quote(fname) + "?width=700")
        data = _get(src, timeout=30)
        if len(data) < 4000:
            return None
        open(path, "wb").write(data)
    except Exception as exc:
        print("photos: download failed %s: %s" % (fname, str(exc)[:80]))
        return None
    info["path"] = path
    try:
        open(side, "w", encoding="utf-8").write(json.dumps(info, ensure_ascii=False))
    except Exception:
        pass
    return info


def credit_line(info):
    """سطر النسبة للوصف: المؤلف، الرخصة، رابط الملف."""
    if not info:
        return ""
    who = info.get("author") or "Wikimedia Commons"
    lic = info.get("licence") or ""
    return u"%s — %s — %s" % (who, lic, info.get("page") or "")
