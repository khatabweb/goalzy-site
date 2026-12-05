"""ملخصات مباريات رسمية: نبحث في خلاصات RSS لقنوات الدوريات الرسمية على يوتيوب عن مقطع ملخّص لكل مباراة منتهية،
ونتحقق من أن القناة تسمح بالتضمين (oEmbed) ثم نضمّنه عبر مشغّل يوتيوب الرسمي. لا نحمّل ولا نعيد رفع أي لقطات."""
import re, json, os, unicodedata, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

CHANNELS = {
    "eng.1": [("Premier League", "UCG5qGWdu8nIRZqJ_GgDwQ-w")],
    "esp.1": [("LALIGA EA SPORTS", "UCTv-XvfzLX3i4IGWAm4sbmA")],
    "ger.1": [("Bundesliga", "UC6UL29enLNe4mqwTfAyeNuw")],
    "ita.1": [("Serie A", "UCBJeMCIeLQos7wacox4hmLQ")],
}
GOOD = ("highlight", "resumen", "zusammenfassung", "sintesi", "resume", "all goals", "extended")
BAD = ("live", "classic", "pre-match", "prematch", "full match", "partido completo", "press", "rueda", "preview", "reaction", "reacts",
       "interview", "predict")
STOP = {"fc", "cf", "ac", "as", "sc", "afc", "club", "de", "the", "city", "united", "real", "1.", "sv", "vfl", "vfb", "ssc", "us", "rc"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def keys(name):
    toks = [t for t in norm(name).split() if t not in STOP and len(t) > 2]
    return toks or norm(name).split()


def fetch_feed(cid):
    url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + cid
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    ns = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015"}
    out = []
    for e in root.findall("a:entry", ns):
        out.append({"id": e.find("y:videoId", ns).text, "title": e.find("a:title", ns).text or "",
                    "published": e.find("a:published", ns).text})
    return out


def embeddable(vid):
    try:
        u = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + vid)
        with urllib.request.urlopen(u, timeout=15) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def find_all(matches, cache_path, log=print):
    cache = {}
    try:
        cache = json.load(open(cache_path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    feeds = {}
    for code, chans in CHANNELS.items():
        for name, cid in chans:
            try:
                feeds.setdefault(code, []).extend([dict(v, channel=name) for v in fetch_feed(cid)])
            except Exception as e:  # noqa: BLE001
                log(f"فيديو: تعذّر جلب خلاصة {name}: {e}")
    added = 0
    for m in matches:
        key = f'{m["league_code"]}:{m["id"]}'
        if key in cache or not m.get("completed") or m["league_code"] not in feeds:
            continue
        hk, ak = keys(m.get("home_en", "")), keys(m.get("away_en", ""))
        if not hk or not ak:
            continue
        for v in feeds[m["league_code"]]:
            t = norm(v["title"])
            if not any(g in t for g in GOOD) or any(b in t for b in BAD):
                continue
            if not (any(k in t.split() for k in hk) and any(k in t.split() for k in ak)):
                continue
            if v["published"][:10] < m["kickoff"][:10]:
                continue
            if embeddable(v["id"]):
                cache[key] = {"id": v["id"], "title": v["title"], "channel": v["channel"]}
                added += 1
                break
    json.dump(cache, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
    log(f"فيديو: ملخصات رسمية مضمّنة {len(cache)} (جديد {added})")
    return cache


def embed_html(v):
    from html import escape as e
    return ('<section class="panel" style="margin:16px 0"><h2 style="margin:0 0 10px;font-size:18px">ملخص المباراة (فيديو رسمي)</h2>'
            f'<div style="position:relative;padding-top:56.25%"><iframe src="https://www.youtube-nocookie.com/embed/{e(v["id"])}" '
            'title="ملخص المباراة" loading="lazy" style="position:absolute;inset:0;width:100%;height:100%;border:0" '
            'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
            f'<p class="meta" style="margin-top:8px">المصدر: قناة {e(v["channel"])} الرسمية على يوتيوب. الفيديو يُعرض بمشغّل يوتيوب الرسمي وحقوقه لأصحابه.</p></section>')
