# -*- coding: utf-8 -*-
"""Videos section for goalzy.kw4s.com.

Runs after kwpatch.py in the build (see .github/workflows/goalzy.yml).

  * /videos/  - Arabic videos hub in the shape of a highlights listing:
    category strip, then cards newest first. A card carries the official
    highlight embed the match page already holds (YouTube, rights holder
    channel) when there is one, and links to the match summary when there
    is not. No card ever shows a player without a real official video.
  * «فيديوهات» in the Arabic nav on every built page (additive).
  * a link from /summaries/.
  * /videos/ in the sitemap.

Everything is read from the pages the build just produced: the match pages
carry the embed, the score, the teams and the competition. Never raises.
"""
import io
import json
import os
import re
import sys
import time
import traceback

EMBED_RE = re.compile(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{6,})")
CREDIT_RE = re.compile(u"ملخص المباراة من القناة الرسمية:\\s*([^<،\\n]{1,60})")
SCORE_TXT_RE = re.compile(r'id="lv-score"[^>]*>([^<]*)<')
STATUS_TXT_RE = re.compile(r'id="lv-status"[^>]*>([^<]*)<')
TEAM_RE = re.compile(u'<a href="/teams/[^"]+/">([^<]+)</a>')
TITLE_RE = re.compile(r"<title>([\s\S]{0,220}?)</title>")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SCORE_RE = re.compile(u"^\\s*(\\d+)\\s*[-–]\\s*(\\d+)\\s*$")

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
    if credit in (u"Serie A", u"Premier League", u"LaLiga", u"La Liga", u"Bundesliga", u"Ligue 1"):
        credit = credit
    return {
        "url": "/matches/%s/" % os.path.basename(os.path.dirname(path)),
        "home": teams[0].strip(),
        "away": teams[1].strip(),
        "score": "%s - %s" % (sc.group(1), sc.group(2)),
        "comp": comp,
        "date": date,
        "video": vid,
        "credit": credit,
    }


def thumb(m):
    """Our own generated card image: competition, the two teams' initials, the score."""
    play = ""
    if m["video"]:
        play = ('<circle cx="286" cy="34" r="20" fill="#e11d48"/>'
                '<path d="M279 24 L279 44 L297 34 Z" fill="#ffffff"/>')
    return (
        '<svg viewBox="0 0 320 180" xmlns="http://www.w3.org/2000/svg" role="img" '
        'aria-label="%s %s %s" style="display:block;width:100%%;height:auto">'
        '<rect width="320" height="180" fill="#0b1220"/>'
        '<rect x="0" y="0" width="320" height="180" fill="url(#g)" opacity="0.35"/>'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#1d4ed8"/><stop offset="1" stop-color="#0b1220"/>'
        '</linearGradient></defs>'
        '<text x="160" y="26" fill="#93c5fd" font-size="12" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '%s'
        '<circle cx="74" cy="96" r="27" fill="#1e293b" stroke="#334155"/>'
        '<text x="74" y="103" fill="#e2e8f0" font-size="17" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '<circle cx="246" cy="96" r="27" fill="#1e293b" stroke="#334155"/>'
        '<text x="246" y="103" fill="#e2e8f0" font-size="17" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '<text x="160" y="104" fill="#ffffff" font-size="26" font-weight="700" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '<text x="74" y="150" fill="#cbd5e1" font-size="12" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '<text x="246" y="150" fill="#cbd5e1" font-size="12" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,Tahoma,sans-serif">%s</text>'
        '</svg>'
    ) % (esc(m["home"]), esc(m["away"]), esc(m["score"]),
         esc(m["comp"][:34]), play,
         esc(initials(m["home"])), esc(initials(m["away"])), esc(m["score"]),
         esc(m["home"][:14]), esc(m["away"][:14]))


def card(m):
    title = u"ملخص مباراة %s و %s (%s) %s" % (m["home"], m["away"], m["score"], m["comp"])
    title_html = u"ملخص مباراة %s و %s (<bdi dir=\"ltr\">%s</bdi>) %s" % (
        esc(m["home"]), esc(m["away"]), esc(m["score"]), esc(m["comp"]))
    meta = u'<div class="vz-meta">%s · %s</div>' % (esc(m["date"]), esc(m["comp"]))
    if m["video"]:
        player = (
            u'<div style="position:relative;padding-top:56.25%%">'
            u'<iframe src="https://www.youtube-nocookie.com/embed/%s" title="%s" loading="lazy" '
            u'style="position:absolute;inset:0;width:100%%;height:100%%;border:0" '
            u'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen '
            u'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
            u'<div class="vz-credit">%s</div>'
            u'<div class="vz-links"><a href="%s">الملخص بالنتائج والأهداف</a> · '
            u'<a href="https://www.youtube.com/watch?v=%s" rel="nofollow noopener" target="_blank">'
            u'شاهد على يوتيوب</a></div>'
        ) % (m["video"], esc(title),
             esc(u"ملخص المباراة من القناة الرسمية: %s، جميع الحقوق محفوظة لأصحابها." % (m["credit"] or m["comp"])),
             m["url"], m["video"])
    else:
        player = (
            u'<a href="%s" style="display:block">%s</a>'
            u'<div class="vz-credit">لا يوجد فيديو رسمي لهذه المباراة على قنوات أصحاب الحقوق بعد.</div>'
            u'<div class="vz-links"><a href="%s">الملخص بالنتائج والأهداف</a></div>'
        ) % (m["url"], thumb(m), m["url"])
    return (
        u'<article class="vz-card" id="%s">'
        u'<h3 class="vz-title">%s</h3>'
        u'%s'
        u'%s'
        u'</article>'
    ) % ("v" + re.sub(r"[^a-z0-9]+", "-", m["url"].rsplit("/", 2)[-2])[:40], title_html, player, meta)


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
    """Reuse the built site header/nav/footer so the page looks like the rest of it."""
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
    desc = (u"ملخصات المباريات بالفيديو: فيديو رسمي لكل مباراة انتهت في الدوريات التي نغطيها، "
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
    head = head.replace(u'<a href="/videos/">فيديوهات</a>',
                        u'<a href="/videos/" class="active">فيديوهات</a>')
    head = head.replace("</head>", "<style>%s</style></head>" % CSS)

    with_vid = [m for m in matches if m["video"]]
    without = [m for m in matches if not m["video"]]
    with_vid.sort(key=lambda m: (m["date"], m["url"]), reverse=True)
    without.sort(key=lambda m: (m["date"], m["url"]), reverse=True)
    without = without[:90]

    parts = []
    parts.append(u'<div class="wrap"><div class="crumbs"><a href="/">الرئيسية</a> / فيديوهات</div>')
    parts.append(u'<div class="section-head" style="margin-top:0">'
                 u'<h1 style="margin:0;font-size:22px">فيديوهات ملخصات المباريات</h1></div>')
    parts.append(u'<p class="meta">كل مباراة انتهت في الدوريات التي نغطيها، الأحدث أولًا. الفيديو المعروض '
                 u'هو الفيديو الرسمي الذي ينشره صاحب الحق في قناته على يوتيوب، ونعرضه هنا مضمَّنًا من '
                 u'قناته الرسمية كما هو، ولا نستضيف أي فيديو ولا نعيد رفعه. المباريات التي لا يوجد لها '
                 u'فيديو رسمي تظهر ببطاقة تفتح ملخصها بالنتيجة والأهداف.</p>')
    parts.append(u'<div class="vz-strip"><a href="#official" class="on">ملخص المباريات بالفيديو (%d)</a>'
                 u'<a href="#results">مباريات منتهية بدون فيديو رسمي (%d)</a>'
                 u'<a href="/summaries/">ملخصات اليوم</a></div>'
                 % (len(with_vid), len(without)))
    parts.append(u'<div class="section-head" id="official" style="margin-top:10px">'
                 u'<h2 style="margin:0;font-size:19px">ملخص المباريات بالفيديو</h2></div>')
    if with_vid:
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(card(m) for m in with_vid))
    else:
        parts.append(u'<p class="meta">لا يوجد حتى الآن فيديو رسمي لمباراة انتهت في الدوريات التي نغطيها. '
                     u'تظهر هنا تلقائيًا مع كل بناء جديد أول مباراة ينشر لها صاحب الحق فيديو رسمي.</p>')
    parts.append(u'<div class="section-head" id="results" style="margin-top:26px">'
                 u'<h2 style="margin:0;font-size:19px">مباريات منتهية بدون فيديو رسمي</h2></div>')
    parts.append(u'<p class="meta">هذه المباريات لا يوجد لها فيديو رسمي على قنوات أصحاب الحقوق، '
                 u'فلا نعرض لها مشغلًا. البطاقة تفتح ملخص المباراة بالنتيجة والأهداف.</p>')
    if without:
        parts.append(u'<div class="vz-grid">%s</div>' % "".join(card(m) for m in without))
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
    return {"videos": len(with_vid), "results": len(without), "bytes": len(page)}


def patch_nav(site):
    """Add «فيديوهات» to the Arabic nav on every built page (additive, idempotent)."""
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
            if u'<a href="/summaries/">' not in html:
                continue
            if u'>فيديوهات</a>' in html:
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
    if "</urlset>" in x:
        x = x.replace("</urlset>", loc + "</urlset>", 1)
    else:
        x = x + loc
    io.open(p, "w", encoding="utf-8").write(x)
    return 1


def main():
    site = os.path.join(os.getcwd(), "site")
    print("videopatch: start cwd=%s site=%s" % (os.getcwd(), site))
    if not os.path.isdir(site):
        print("videopatch: no site directory, skipped")
        return 0
    _status(site, "start")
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
            with_video=len([m for m in matches if m["video"]]),
            finished=len(matches), **(res or {}))
    print("videopatch: done matches=%d with_video=%d nav=%d" % (
        len(matches), len([m for m in matches if m["video"]]), nav))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        try:
            _status(os.path.join(os.getcwd(), "site"), "error",
                    error=traceback.format_exc()[-1200:])
        except Exception:
            pass
        print("videopatch: error")
        print(traceback.format_exc()[-1200:])
        sys.exit(0)
