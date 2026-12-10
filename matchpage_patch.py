# -*- coding: utf-8 -*-
"""Post-process generated match pages (/matches/<league>-<id>/ and /en/...):
- drop placeholder-only panels (events, lineups) and empty news sections
- add a grounded "where to watch" panel (no invented broadcaster)
- add a short match-info panel built from the page's own tag/meta line
Runs late in the build so it wins over the generator. No-ops on any page it
does not recognise.
"""
import io
import os
import re
import sys

AR_PLACEHOLDERS = (
    u"تُسحب الأحداث من بيانات مزود البيانات بعد انطلاق المباراة",
    u"التشكيل يُنشر عند إعلانه رسميًا قبل المباراة",
)
EN_PLACEHOLDERS = (
    "Events are pulled from the data provider after kick-off",
    "Lineups are published once confirmed before kick-off",
)

AR_WATCH = (
    u'<div class="panel"><h3>القناة الناقلة</h3>'
    u'<p>الناقل الرسمي للمباراة يتحدد حسب بلدك وحقوق البث لكل موسم، وليس لكل بطولة قناة واحدة ثابتة. '
    u'القنوات والمنصات الرسمية التي نتابعها: beIN SPORTS، شاهد (Shahid)، WATCH IT. '
    u'راجع <a href="/where-to-watch/">صفحة أين تشاهد</a>، وتأكد من الموقع الرسمي للمنصة أنها تنقل هذه البطولة في بلدك قبل الاشتراك.</p></div>'
)
EN_WATCH = (
    '<div class="panel"><h3>Where to watch</h3>'
    '<p>The official broadcaster depends on your country and on the rights deal for each season; there is no single fixed channel per competition. '
    'The official channels and platforms we follow: beIN SPORTS, Shahid, WATCH IT. '
    'See the <a href="/en/where-to-watch/">where to watch page</a> and confirm on the platform\'s own site that it carries this competition in your country before subscribing.</p></div>'
)


def balanced_div(src, start):
    """Return end index (exclusive) of the <div ...> block starting at start."""
    i = start
    depth = 0
    n = len(src)
    while i < n:
        m = re.compile(r"<div\b|</div>").search(src, i)
        if not m:
            return -1
        if m.group(0) == "</div>":
            depth -= 1
            i = m.end()
            if depth == 0:
                return i
        else:
            depth += 1
            i = m.end()
    return -1


def strip_panels(src, needles):
    out = src
    for needle in needles:
        while True:
            idx = out.find(needle)
            if idx < 0:
                break
            start = out.rfind('<div class="panel"', 0, idx)
            if start < 0:
                break
            end = balanced_div(out, start)
            if end < 0:
                break
            out = out[:start] + out[end:]
    return out


def strip_empty_cards(src):
    return re.sub(r'<div class="section-head"><h2>[^<]*</h2>\s*<a [^>]*>[^<]*</a></div>\s*<div class="cards"></div>',
                  "", src)


def info_panel(inner, is_en):
    tag = re.search(r'<span class="tag">([^<]+)</span>', inner)
    meta = re.search(r'<span class="meta">([^<]+)</span>', inner)
    if not meta:
        return ""
    bits = [b.strip() for b in meta.group(1).split(u"—")]
    rows = []
    if tag:
        rows.append((("Competition" if is_en else u"البطولة"), tag.group(1).strip()))
    if len(bits) >= 1 and bits[0]:
        rows.append((("Date" if is_en else u"التاريخ"), bits[0]))
    if len(bits) >= 2 and bits[1]:
        rows.append((("Kick-off (Cairo)" if is_en else u"موعد انطلاق المباراة (بتوقيت القاهرة)"), bits[1]))
    if len(bits) >= 3 and bits[2]:
        rows.append((("Venue" if is_en else u"الملعب"), bits[2]))
    if not rows:
        return ""
    lg = tag.group(1).strip() if tag else ""
    if is_en:
        rows.append(("League table", '<a href="/en/standings/">%s standings</a>' % (lg or "League")))
    else:
        rows.append((u"ترتيب البطولة", u'<a href="/standings/">جدول ترتيب %s</a>' % (lg or u"الدوري")))
    head = "Match info" if is_en else u"معلومات المباراة"
    if is_en:
        tail = ('Follow the live score and the result on the <a href="/en/matches/">match center</a>, updated automatically during the match.')
    else:
        tail = (u'تابع النتيجة المباشرة ونتيجة المباراة في <a href="/matches/">مركز المباريات</a>، وتتحدّث تلقائيًا أثناء المباراة.')
    lis = "".join("<li><b>%s:</b> %s</li>" % (k, v) for k, v in rows)
    return '<div class="panel"><h3>%s</h3><ul>%s</ul><p>%s</p></div>' % (head, lis, tail)


AR_LINE = re.compile(u"المركز (\d+)[^<]*برصيد (\d+) نقطة بعد (\d+) مباراة \((\d+) فوز، (\d+) تعادل، (\d+) خسارة\)، الأهداف له (\d+) وعليه (\d+)")


def numeric_panel(inner, is_en):
    if is_en:
        return ""
    rows = []
    for m in AR_LINE.finditer(inner):
        pos, pts, pl, w, d, l, gf, ga = [int(x) for x in m.groups()]
        if not pl:
            continue
        team = None
        head = inner[max(0, m.start() - 200):m.start()]
        tm = re.findall(r">([^<>]{2,40})</a>:\s*$", head)
        if tm:
            team = tm[-1]
        ppg = pts / float(pl)
        gd = gf - ga
        wr = 100.0 * w / pl
        rows.append((team or u"الفريق", pos, pts, pl, gd, ppg, wr, gf / float(pl), ga / float(pl)))
    if not rows:
        return ""
    lis = []
    for team, pos, pts, pl, gd, ppg, wr, gfp, gap in rows:
        lis.append(u"<li><b>%s</b>: المركز %d برصيد %d نقطة من %d مباراة، بمعدل %.2f نقطة لكل مباراة، وفارق أهداف %+d، ونسبة فوز %.0f%%. يسجّل %.2f هدف لكل مباراة ويستقبل %.2f.</li>"
                   % (team, pos, pts, pl, ppg, gd, wr, gfp, gap))
    return (u'<div class="panel"><h3>قراءة رقمية قبل المباراة</h3><ul>%s</ul>'
            u'<p class="meta">أرقام محسوبة من ترتيب الفريقين في البطولة قبل انطلاق المباراة.</p></div>' % "".join(lis))


def patch_file(path, is_en):
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return 0
    m = re.search(r"<main[^>]*>", src)
    e = src.find("</main>")
    if not m or e < 0:
        return 0
    inner = src[m.end():e]
    if 'class="panel"' not in inner or 'class="crumbs"' not in inner:
        return 0
    orig = inner
    inner = strip_panels(inner, EN_PLACEHOLDERS if is_en else AR_PLACEHOLDERS)
    inner = strip_empty_cards(inner)
    if "where to watch" not in inner.lower() and u"القناة الناقلة" not in inner:
        add = EN_WATCH if is_en else AR_WATCH
        info = info_panel(inner, is_en)
        block = info + numeric_panel(inner, is_en) + add
        gi = inner.find('<div class="grid">')
        if gi > 0:
            inner = inner[:gi] + block + inner[gi:]
        else:
            inner = inner + block
    if inner == orig:
        return 0
    io.open(path, "w", encoding="utf-8").write(src[:m.end()] + inner + src[e:])
    return 1


def patch_sitemap(site):
    sm_path = os.path.join(site, "sitemap.xml")
    if not os.path.isfile(sm_path):
        return 0
    try:
        sm = io.open(sm_path, encoding="utf-8").read()
    except Exception:
        return 0
    if "</urlset>" not in sm:
        return 0
    have = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    added = []
    for base, prefix in ((os.path.join(site, "teams"), "/teams/"),
                         (os.path.join(site, "en", "teams"), "/en/teams/")):
        if not os.path.isdir(base):
            continue
        for slug in sorted(os.listdir(base)):
            idx = os.path.join(base, slug, "index.html")
            if not os.path.isfile(idx):
                continue
            url = "https://goalzy.kw4s.com" + prefix + slug + "/"
            if url not in have:
                added.append(url)
                have.add(url)
    if not added:
        return 0
    from datetime import date
    today = date.today().isoformat()
    block = "".join("<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq><priority>0.5</priority></url>" % (u, today) for u in added)
    sm = sm.replace("</urlset>", block + "</urlset>")
    io.open(sm_path, "w", encoding="utf-8").write(sm)
    return len(added)


def main():
    site = "site"
    if not os.path.isdir(site):
        print("matchpage: site/ not found, skipped")
        return
    changed = 0
    scanned = 0
    roots = [os.path.join(site, "matches"), os.path.join(site, "en", "matches")]
    for base in roots:
      if not os.path.isdir(base):
        continue
      for root, dirs, files in os.walk(base):
        for f in files:
            if f != "index.html":
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, site)
            if rel.replace(os.sep, "/") in ("matches/index.html", "en/matches/index.html"):
                continue
            is_en = rel.replace(os.sep, "/").startswith("en/")
            scanned += 1
            changed += patch_file(p, is_en)
    added = patch_sitemap(site)
    print("matchpage: %d pages scanned, %d patched, %d team urls added to sitemap" % (scanned, changed, added))


if __name__ == "__main__":
    main()
