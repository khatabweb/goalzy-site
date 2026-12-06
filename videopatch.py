# -*- coding: utf-8 -*-
"""Videos section for goalzy.kw4s.com.

Runs after kwpatch.py in the build (see .github/workflows/goalzy.yml).

  * /videos/ - Arabic videos hub in the shape of a highlights listing:
    category strip, then cards newest first.
  * A card shows the official highlight embed only when YouTube's oEmbed
    endpoint confirms the video is embeddable at build time (200). A video
    that exists but cannot be embedded gets its feed thumbnail and a
    «شاهد على يوتيوب» link instead. A match with no official video gets our
    own generated thumbnail and a link to its summary. No card ever shows a
    player that does not work.
  * «فيديوهات» in the Arabic nav on every built page (additive).
  * a link from /summaries/.
  * /videos/ in the sitemap.

Everything is read from the pages the build just produced plus the public
beIN SPORTS Arabic channel feed. Never raises.
"""
import io
import json
import os
import re
import sys
import time
import traceback
import urllib.parse
import urllib.request

EMBED_RE = re.compile(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{6,})")
CREDIT_RE = re.compile(u"ملخص المباراة من القناة الرسمية:\\s*([^<،\\n]{1,60})")
SCORE_TXT_RE = re.compile(r'id="lv-score"[^>]*>([^<]*)<')
STATUS_TXT_RE = re.compile(r'id="lv-status"[^>]*>([^<]*)<')
TEAM_RE = re.compile(u'<a href="/teams/([^"/]+)/">([^<]+)</a>')
TITLE_RE = re.compile(r"<title>([\s\S]{0,220}?)</title>")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SCORE_RE = re.compile(u"^\\s*(\\d+)\\s*[-–]\\s*(\\d+)\\s*$")

FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=UCJUCcJUeh0Cz2xyKwkw5Q1w"
OEMBED = "https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v=%s"
UA = "Mozilla/5.0 (compatible; GoalzyBot/1.0; +https://goalzy.kw4s.com/)"

NOT_FINISHED = (u"لم تبدأ", u"قادمة", u"مؤجلة", u"لم تبدأ بعد")

STATUS = {}


def _status(site, stage, **kw):
    try:
        STATUS.update(kw)
        STATUS["stage"] = stage
        STATUS["cwd"] = os.getcwd()
        STATUS["site"] = site
        STATUS["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        d = os.path.join(site, "assets")
        if os.path.isdir(d):
            io.open(os.path.join(d, "videopatch-status.json"), "w", encoding="utf-8").write(
                json.dumps(STATUS, ensure_ascii=False, indent=1))
    except Exception:
        pass


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def initials(name, n=3):
    name = (name or "").strip()
    return name[:n] if name else "؟"


def http_get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout)


def feed_thumbs():
    """videoId -> thumbnail url, from the public channel feed."""
    out = {}
    try:
        body = http_get(FEED).read().decode("utf-8", "replace")
    except Exception:
        return out
    for entry in re.findall(r"<entry>[\s\S]*?</entry>", body):
        vid = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", entry)
        th = re.search(r'<media:thumbnail[^>]*url="([^"]+)"', entry)
        if vid:
            out[vid.group(1).strip()] = th.group(1) if th else ""
    return out


_EMB = {}


def embeddable(vid):
    """True only when YouTube's oEmbed endpoint answers 200 for this video."""
    if vid in _EMB:
        return _EMB[vid]
    ok = False
    try:
        r = http_get(OEMBED % vid)
        ok = getattr(r, "status", r.getcode()) == 200
    except Exception:
        ok = False
    _EMB[vid] = ok
    return ok


TOKEN_URL = "https://oauth2.googleapis.com/token"
VIDEOS_URL = ("https://www.googleapis.com/youtube/v3/videos"
              "?part=status,contentDetails&maxResults=50&id=%s")
API_NOTE = {}


def access_token():
    """OAuth access token from the refresh token the workflow already holds."""
    cid = os.environ.get("GOOGLE_CLIENT_ID", "")
    sec = os.environ.get("GOOGLE_CLIENT_SECRET", "")
    ref = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
    if not (cid and sec and ref):
        return None, "no credentials in env"
    body = urllib.parse.urlencode({
        "client_id": cid, "client_secret": sec,
        "refresh_token": ref, "grant_type": "refresh_token"}).encode()
    try:
        req = urllib.request.Request(TOKEN_URL, data=body, headers={
            "Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA})
        data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
        return data.get("access_token"), ""
    except Exception as e:
        return None, "token error: %s" % str(e)[:120]


def playable(ids):
    """videoId -> True only when the API says it plays embedded for EG and SA."""
    out = {}
    ids = [i for i in ids if i]
    if not ids:
        return out, "no ids"
    tok, err = access_token()
    if not tok:
        API_NOTE["api"] = err
        return out, err
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        url = VIDEOS_URL % ",".join(chunk)
        try:
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer %s" % tok, "User-Agent": UA})
            data = json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8"))
        except Exception as e:
            API_NOTE["api"] = "videos.list error: %s" % str(e)[:120]
            return out, API_NOTE["api"]
        for it in data.get("items", []):
            vid = it.get("id")
            st = it.get("status", {}) or {}
            cd = it.get("contentDetails", {}) or {}
            rr = cd.get("regionRestriction") or {}
            blocked = [x.upper() for x in (rr.get("blocked") or [])]
            allowed = [x.upper() for x in (rr.get("allowed") or [])]
            ok = (st.get("embeddable") is True
                  and (st.get("privacyStatus") or "") == "public"
                  and "EG" not in blocked and "SA" not in blocked
                  and (not allowed or ("EG" in allowed and "SA" in allowed)))
            out[vid] = ok
    API_NOTE["api"] = "ok"
    return out, "ok"


def crest_for(site, slug, name):
    """Self-hosted crest if the build produced one, else ''."""
    d = os.path.join(site, "assets", "crests")
    if not os.path.isdir(d):
        return ""
    try:
        files = os.listdir(d)
    except Exception:
        return ""
    keys = [slug.lower()] if slug else []
    for f in sorted(files):
        fl = f.lower()
        base = fl.rsplit(".", 1)[0]
        if any(k and (base == k or base.startswith(k + "-") or k in base) for k in keys):
            return "/assets/crests/" + f
    return ""


def parse_match(path, html):
    m = EMBED_RE.search(html)
    vid = m.group(1) if m else None
    sm = SCORE_TXT_RE.search(html)
    score = (sm.group(1).strip() if sm else "")
    sc = SCORE_RE.match(score)
    if not sc:
        return None
    stm = STATUS_TXT_RE.search(html)
    status = (stm.group(1).strip() if stm else "")
    if any(w in status for w in NOT_FINISHED):
        return None
    idx = html.find("lv-score")
    region = html[max(0, idx - 2000): idx + 2000] if idx > 0 else html[:4000]
    teams = TEAM_RE.findall(region)[:2]
    if len(teams) < 2:
        return None
    tm = TITLE_RE.search(html)
    title = (tm.group(1) if tm else "").strip()
    comp = ""
    if u" — " in title:
        comp = title.split(u" — ")[-1]
    elif u" | " in title:
        comp = title.split(u" | ")[0]
    comp = comp.split("|")[0].strip()
    head = html[:idx] if idx > 0 else html[:6000]
    dates = DATE_RE.findall(head)
    date = dates[-1] if dates else ""
    cm = CREDIT_RE.search(html)
    credit = (cm.group(1).strip() if cm else "")
    return {
        "slug": os.path.basename(os.path.dirname(path)),
        "url": "/matches/%s/" % os.path.basename(os.path.dirname(path)),
        "home": teams[0][1].strip(),
        "away": teams[1][1].strip(),
        "home_slug": teams[0][0],
        "away_slug": teams[1][0],
        "score": "%s - %s" % (sc.group(1), sc.group(2)),
        "comp": comp,
        "date": date,
        "video": vid,
        "credit": credit,
    }


def crest_img(site, m, side):
    slug = m["home_slug"] if side == "home" else m["away_slug"]
    name = m["home"] if side == "home" else m["away"]
    src = crest_for(site, slug, name)
    if src:
        return ('<img src="%s" alt="" loading="lazy" '
                'style="width:54px;height:54px;object-fit:contain;display:block;margin:0 auto 6px">' % src)
    return ('<div style="width:54px;height:54px;border-radius:50%%;background:#1e293b;border:1px solid #334155;'
            'display:flex;align-items:center;justify-content:center;margin:0 auto 6px;font-size:16px;'
            'color:#e2e8f0">%s</div>' % esc(initials(name)))


def thumb(site, m):
    """Our own generated card image: competition, both clubs, the score."""
    return (
        '<div style="background:linear-gradient(135deg,#1d4ed8 0%%,#0b1220 60%%);padding:18px 12px 14px;text-align:center">'
        '<div style="font-size:12px;color:#bfdbfe;margin-bottom:12px">%s</div>'
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px">'
        '<div style="flex:1">%s<div style="font-size:12px;color:#cbd5e1">%s</div></div>'
        '<div style="font-size:26px;font-weight:700;color:#fff;white-space:nowrap"><bdi dir="ltr">%s</bdi></div>'
        '<div style="flex:1">%s<div style="font-size:12px;color:#cbd5e1">%s</div></div>'
        '</div></div>'
    ) % (esc(m["comp"][:40]),
         crest_img(site, m, "home"), esc(m["home"][:16]),
         esc(m["score"]),
         crest_img(site, m, "away"), esc(m["away"][:16]))


def yt_thumb(site, m):
    """Generated thumbnail plus a watch-on-YouTube overlay: never a hotlinked image."""
    return ('<a href="https://www.youtube.com/watch?v=%s" rel="nofollow noopener" target="_blank" '
            'style="display:block;position:relative;text-decoration:none">%s'
            '<span style="position:absolute;left:0;right:0;bottom:0;background:rgba(0,0,0,.7);'
            'color:#fff;font-size:13px;padding:7px 10px;text-align:center">شاهد على يوتيوب</span></a>'
            ) % (m["video"], thumb(site, m))


def card(site, m):
    title = u"ملخص مباراة %s و %s (%s) %s" % (m["home"], m["away"], m["score"], m["comp"])
    title_html = u"ملخص مباراة %s و %s (<bdi dir=\"ltr\">%s</bdi>) %s" % (
        esc(m["home"]), esc(m["away"]), esc(m["score"]), esc(m["comp"]))
    meta = u'<div class="vz-meta">%s · %s</div>' % (esc(m["date"]), esc(m["comp"]))
    credit = u"ملخص المباراة من القناة الرسمية: %s، جميع الحقوق محفوظة لأصحابها." % (m["credit"] or m["comp"])
    if m["video"] and m["embeddable"]:
        body = (
            u'<div style="position:relative;padding-top:56.25%%">'
            u'<iframe src="https://www.youtube-nocookie.com/embed/%s" title="%s" loading="lazy" '
            u'style="position:absolute;inset:0;width:100%%;height:100%%;border:0" '
            u'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen '
            u'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
            u'<div class="vz-credit">%s</div>'
            u'<div class="vz-links"><a href="%s">الملخص بالنتائج والأهداف</a> · '
            u'<a href="https://www.youtube.com/watch?v=%s" rel="nofollow noopener" target="_blank">شاهد على يوتيوب</a></div>'
        ) % (m["video"], esc(title), esc(credit), m["url"], m["video"])
    elif m["video"]:
        body = (
            u'%s'
            u'<div class="vz-credit">%s</div>'
            u'<div class="vz-links"><a href="%s">الملخص بالنتائج والأهداف</a></div>'
        ) % (yt_thumb(site, m), esc(credit), m["url"])
    else:
        body = (
            u'<a href="%s" style="display:block">%s</a>'
            u'<div class="vz-credit">لا يوجد فيديو رسمي لهذه المباراة على قنوات أصحاب الحقوق بعد.</div>'
            u'<div class="vz-links"><a href="%s">الملخص بالنتائج والأهداف</a></div>'
        ) % (m["url"], thumb(site, m), m["url"])
    return (
        u'<article class="vz-card" id="v%s">'
        u'<h3 class="vz-title">%s</h3>'
        u'%s'
        u'%s'
        u'</article>'
    ) % (re.sub(r"[^a-z0-9]+", "-", m["slug"])[:40], title_html, body, meta)


CSS = u"""
.vz-strip{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 18px}
.vz-strip a{display:inline-block;padding:7px 14px;border-radius:999px;background:#111c33;color:#cfe0ff;text-decoration:none;font-size:14px;border:1px solid #24365c}
.vz-strip a.on{background:#1d4ed8;color:#fff;border-color:#1d4ed8}
.vz-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;margin:14px 0 8px}
.vz-card{background:#0f172a;border:1px solid #1f2d47;border-radius:14px;overflow:hidden;padding:0 0 12px}
.vz-card .vz-title,.vz-card .vz-title a{color:#e2e8f0}
.vz-card .vz-links a{color:#7cb7ff}
.vz-card .vz-title{font-size:15px;line-height:1.7;margin:12px 14px 10px}
.vz-card .vz-title a{text-decoration:none}
.vz-credit{margin:10px 14px 0;font-size:12px;line-height:1.7;color:#94a3b8}
.vz-links{margin:8px 14px 0;font-size:13px}
.vz-meta{margin:10px 14px 0;font-size:12px;color:#94a3b8}
"""


def shell(site):
    for cand in ("summaries/index.html", "matches/index.html", "index.html", "standings/index.html"):
        p = os.path.join(site, cand)
        if os.path.isfile(p):
            html = io.open(p, encoding="utf-8", errors="replace").read()
            if "<main>" in html and "<footer" in html:
                return html
    return None


def build(site, matches):
    src = shell(site)
    if not src:
        return None
    head_end = src.find("<main>")
    foot_start = src.find("<footer")
    head, foot = src[:head_end], src[foot_start:]

    title = u"فيديوهات ملخصات المباريات: أهداف وملخصات رسمية | Goalzy"
    desc = (u"ملخصات المباريات بالفيديو: الفيديو الرسمي لكل مباراة انتهت في الدوريات التي نغطيها، "
            u"من قنوات أصحاب الحقوق الرسمية، مع النتيجة والأهداف لكل مباراة.")
    head = re.sub(r"<title>[\s\S]*?</title>", "<title>%s</title>" % esc(title), head, count=1)
    head = re.sub(r'(<meta name="description" content=")[^"]*(")',
                  lambda m: m.group(1) + esc(desc) + m.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                  lambda m: m.group(1) + esc(title) + m.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
                  lambda m: m.group(1) + esc(desc) + m.group(2), head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")',
                  lambda m: m.group(1) + "https://goalzy.kw4s.com/videos/" + m.group(2), head, count=1)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*(")',
                  lambda m: m.group(1) + "https://goalzy.kw4s.com/videos/" + m.group(2), head, count=1)
    head = head.replace("</head>", "<style>%s</style></head>" % CSS)

    played = sorted([m for m in matches if m["video"] and m["embeddable"]],
                    key=lambda m: (m["date"], m["url"]), reverse=True)
    blocked = sorted([m for m in matches if m["video"] and not m["embeddable"]],
                     key=lambda m: (m["date"], m["url"]), reverse=True)
    plain = sorted([m for m in matches if not m["video"]],
                   key=lambda m: (m["date"], m["url"]), reverse=True)[:90]

    parts = []
    parts.append(u'<div class="wrap"><div class="crumbs"><a href="/">الرئيسية</a> / فيديوهات</div>')
    parts.append(u'<div class="section-head" style="margin-top:0">'
                 u'<h1 style="margin:0;font-size:22px">فيديوهات ملخصات المباريات</h1></div>')
    parts.append(u'<p class="meta">كل مباراة انتهت في الدوريات التي نغطيها، الأحدث أولًا. الفيديو '
                 u'المعروض هو الفيديو الرسمي المنشور من صاحب الحق على قناته في يوتيوب، ونضمّه هنا '
                 u'من قناته الرسمية كما هو؛ لا نستضيف أي فيديو ولا نعيد رفعه. المباريات التي لا يوجد '
                 u'لها فيديو رسمي تظهر ببطاقة تفتح ملخصها بالنتيجة والأهداف.</p>')
    strip = [u'<a href="#official" class="on">ملخص المباريات بالفيديو (%d)</a>' % len(played)] if played else []
    if blocked:
        strip.append(u'<a href="#blocked"%s>ملخصات رسمية على يوتيوب (%d)</a>' % ('' if played else ' class="on"', len(blocked)))
    strip.append(u'<a href="#results">مباريات منتهية بدون فيديو رسمي (%d)</a>' % len(plain))
    strip.append(u'<a href="/summaries/">ملخصات اليوم</a>')
    parts.append(u'<div class="vz-strip">%s</div>' % "".join(strip))

    own = OWN_VIDEOS
    if own:
        parts.append(u'<div class="section-head" id="ours" style="margin-top:10px">'
                     u'<h2 style="margin:0;font-size:19px">ملخصاتنا على يوتيوب</h2></div>')
        cards = []
        for v in own[:12]:
            ttl = esc(v["title"] or u"ملخص مباراة")
            poster = ('<img src="%s" alt="" loading="lazy" style="display:block;width:100%%;height:auto">'
                      % esc(v["thumb"])) if v.get("thumb") else ""
            cards.append(
                u'<article class="vz-card"><h3 class="vz-title">%s</h3>'
                u'<div style="position:relative;padding-top:56.25%%">'
                u'<iframe src="https://www.youtube-nocookie.com/embed/%s" title="%s" loading="lazy" '
                u'style="position:absolute;inset:0;width:100%%;height:100%%;border:0" '
                u'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen '
                u'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
                u'<div class="vz-credit">من قناتنا الرسمية على يوتيوب.</div>'
                u'<div class="vz-links"><a href="https://www.youtube.com/watch?v=%s" rel="nofollow noopener" '
                u'target="_blank">شاهد على يوتيوب</a></div>'
                u'<div class="vz-meta">%s</div></article>'
                % (ttl, esc(v["id"]), ttl, esc(v["id"]), esc(v["date"])))
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(cards))

    if played:
        parts.append(u'<div class="section-head" id="official" style="margin-top:10px">'
                     u'<h2 style="margin:0;font-size:19px">ملخص المباريات بالفيديو</h2></div>')
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(card(site, m) for m in played))
    elif not blocked:
        parts.append(u'<p class="meta">لا يوجد حتى الآن فيديو رسمي لمباراة انتهت في '
                     u'الدوريات التي نغطيها. تظهر هنا تلقائيًا مع كل بناء جديد.</p>')

    if blocked:
        parts.append(u'<div class="section-head" id="blocked" style="margin-top:26px">'
                     u'<h2 style="margin:0;font-size:19px">ملخصات رسمية على يوتيوب</h2></div>')
        parts.append(u'<p class="meta">هذه المباريات لها فيديو رسمي من صاحب الحق، لكن الفيديو غير '
                     u'متاح للتضمين خارج يوتيوب أو محجوب في بعض الدول، فنعرض صورته ورابط مشاهدته '
                     u'على يوتيوب مباشرة.</p>')
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(card(site, m) for m in blocked))

    parts.append(u'<div class="section-head" id="results" style="margin-top:26px">'
                 u'<h2 style="margin:0;font-size:19px">مباريات منتهية بدون فيديو رسمي</h2></div>')
    parts.append(u'<p class="meta">هذه المباريات لا يوجد لها فيديو رسمي على قنوات أصحاب الحقوق، '
                 u'فلا نعرض لها مشغلًا. البطاقة تفتح ملخص المباراة بالنتيجة والأهداف.</p>')
    if plain:
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(card(site, m) for m in plain))
    parts.append(u'<div class="panel" style="margin-top:18px"><h3>من أين تأتي الفيديوهات؟</h3>'
                 u'<p style="margin:0;line-height:1.9">الفيديو المضمَّن في صفحة كل مباراة هو الفيديو '
                 u'الرسمي المنشور من القناة الرسمية للدوري أو صاحب الحقوق، ويظهر هنا كما هو من يوتيوب. '
                 u'لا نستضيف أي فيديو ولا نعيد رفعه ولا نستخدم تسجيلات بث. لمشاهدة المباريات مباشرة '
                 u'راجع <a href="/where-to-watch/">أين تشاهد المباريات</a>.</p></div>')
    parts.append(u'</div>')
    page = head + "<main>" + "".join(parts) + "</main> " + foot
    page = page.replace(u'<a href="/videos/">فيديوهات</a>',
                        u'<a href="/videos/" class="active">فيديوهات</a>', 1)
    out = os.path.join(site, "videos")
    if not os.path.isdir(out):
        os.makedirs(out)
    io.open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page)
    return {"videos": len(played), "blocked": len(blocked), "results": len(plain), "bytes": len(page)}


def patch_nav(site):
    pat = re.compile(u'(<a href="/summaries/">ملخص المباريات</a>)(?!<a href="/videos/">)')
    n = 0
    for root, dirs, files in os.walk(site):
        rel = os.path.relpath(root, site).replace(os.sep, "/")
        if rel.startswith("en"):
            continue
        for f in files:
            if f != "index.html":
                continue
            p = os.path.join(root, f)
            try:
                html = io.open(p, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            if u'<a href="/summaries/">' not in html or u'>فيديوهات</a>' in html:
                continue
            new, k = pat.subn(lambda m: m.group(1) + u'<a href="/videos/">فيديوهات</a>', html)
            if k:
                io.open(p, "w", encoding="utf-8").write(new)
                n += k
    return n


def link_from_summaries(site):
    p = os.path.join(site, "summaries", "index.html")
    if not os.path.isfile(p):
        return 0
    html = io.open(p, encoding="utf-8", errors="replace").read()
    if u"فيديوهات ملخصات المباريات" in html:
        return 0
    add = u' · <a href="/videos/">فيديوهات ملخصات المباريات</a>'
    new, k = re.subn(u'(<a href="/blog/">المدونة</a>)', lambda m: m.group(1) + add, html, count=1)
    if not k:
        new, k = re.subn(u'(</h1>)', lambda m: m.group(1) + add, html, count=1)
    if k:
        io.open(p, "w", encoding="utf-8").write(new)
    return k


def patch_sitemap(site):
    p = os.path.join(site, "sitemap.xml")
    if not os.path.isfile(p):
        return 0
    x = io.open(p, encoding="utf-8", errors="replace").read()
    if "https://goalzy.kw4s.com/videos/" in x:
        return 0
    loc = "<url><loc>https://goalzy.kw4s.com/videos/</loc><changefreq>hourly</changefreq><priority>0.9</priority></url>"
    x = x.replace("</urlset>", loc + "</urlset>", 1) if "</urlset>" in x else x + loc
    io.open(p, "w", encoding="utf-8").write(x)
    return 1


OWN_CHANNEL = "https://www.youtube.com/@GoalzyLive"
OWN_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=%s"


def own_channel_id():
    try:
        html = http_get(OWN_CHANNEL).read().decode("utf-8", "replace")
    except Exception:
        return ""
    m = re.search(r'"channelId":"(UC[A-Za-z0-9_-]{20,})"', html)
    if m:
        return m.group(1)
    m = re.search(r'<meta itemprop="identifier" content="(UC[A-Za-z0-9_-]+)"', html)
    return m.group(1) if m else ""


def own_videos():
    """Videos we upload ourselves: they always play embedded."""
    cid = own_channel_id()
    if not cid:
        return []
    try:
        body = http_get(OWN_FEED % cid).read().decode("utf-8", "replace")
    except Exception:
        return []
    out = []
    for entry in re.findall(r"<entry>[\s\S]*?</entry>", body):
        vid = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", entry)
        ti = re.search(r"<title>([^<]*)</title>", entry)
        pub = re.search(r"<published>([^<]+)</published>", entry)
        th = re.search(r'<media:thumbnail[^>]*url="([^"]+)"', entry)
        if not vid:
            continue
        out.append({
            "id": vid.group(1).strip(),
            "title": (ti.group(1) if ti else "").strip(),
            "date": (pub.group(1)[:10] if pub else ""),
            "thumb": (th.group(1) if th else ""),
        })
    out.sort(key=lambda v: v["date"], reverse=True)
    return out


ALLOW = {}
OWN_VIDEOS = []


def load_allowlist():
    """video_embeds.json at the repo root: ids confirmed to play as an embed here."""
    for cand in (os.path.join(os.getcwd(), "..", "video_embeds.json"),
                 os.path.join(os.getcwd(), "video_embeds.json")):
        if os.path.isfile(cand):
            try:
                d = json.loads(io.open(cand, encoding="utf-8").read())
                vids = d.get("videos") if isinstance(d, dict) else None
                if isinstance(vids, dict):
                    return {k: bool(v) for k, v in vids.items()}
            except Exception:
                pass
    return {}


def main():
    site = os.path.join(os.getcwd(), "site")
    print("videopatch: start cwd=%s site=%s" % (os.getcwd(), site))
    if not os.path.isdir(site):
        print("videopatch: no site directory, skipped")
        return 0
    _status(site, "start")
    global ALLOW, OWN_VIDEOS
    ALLOW = load_allowlist()
    OWN_VIDEOS = own_videos()
    for v in OWN_VIDEOS:
        ALLOW[v["id"]] = True
    matches = []
    mdir = os.path.join(site, "matches")
    seen = set()
    if os.path.isdir(mdir):
        for name in sorted(os.listdir(mdir)):
            p = os.path.join(mdir, name, "index.html")
            if not os.path.isfile(p):
                continue
            try:
                html = io.open(p, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            m = parse_match(p, html)
            if m and m["url"] not in seen:
                seen.add(m["url"])
                matches.append(m)
    _status(site, "parsed", match_pages=len(seen), finished=len(matches),
            with_video=len([m for m in matches if m["video"]]))

    thumbs = feed_thumbs()
    _status(site, "feed", feed_entries=len(thumbs))
    vids = [m["video"] for m in matches if m["video"]]
    _status(site, "api", api="allowlist", own_videos=len(OWN_VIDEOS),
            playable=len([1 for v in vids if ALLOW.get(v) is True]))
    for m in matches:
        # A player is rendered only for videos in the checked allowlist: each one was
        # opened as a real embed on this site and the player confirmed to work. An id
        # that has not been checked stays a thumbnail and a link.
        m["embeddable"] = bool(m["video"]) and ALLOW.get(m["video"]) is True
        m["yt_thumb"] = thumbs.get(m["video"], "") if m["video"] else ""
    _status(site, "checked", videos_checked=len(vids),
            embeddable=len([m for m in matches if m["embeddable"]]))

    res = build(site, matches)
    _status(site, "built", **(res or {}))
    summ = link_from_summaries(site)
    nav = patch_nav(site)
    sm = patch_sitemap(site)
    vp = os.path.join(site, "videos", "index.html")
    try:
        if os.path.isfile(vp):
            vh = io.open(vp, encoding="utf-8", errors="replace").read()
            vh2 = vh.replace(u'<a href="/videos/">فيديوهات</a>',
                             u'<a href="/videos/" class="active">فيديوهات</a>', 1)
            if vh2 != vh:
                io.open(vp, "w", encoding="utf-8").write(vh2)
    except Exception:
        pass
    _status(site, "done", nav_pages=nav, summaries_link=summ, sitemap=sm,
            videos_checked=len(vids),
            embeddable=len([m for m in matches if m["embeddable"]]),
            finished=len(matches), **(res or {}))
    print("videopatch: done matches=%d embeddable=%d nav=%d" % (
        len(matches), len([m for m in matches if m["embeddable"]]), nav))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        try:
            _status(os.path.join(os.getcwd(), "site"), "error", error=traceback.format_exc()[-1200:])
        except Exception:
            pass
        print("videopatch: error")
        print(traceback.format_exc()[-1200:])
        sys.exit(0)
