#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish one new dated article per day, built from this build's own tables.

The site already rewrites a fixed set of league-table articles every build, so
nothing new gets a URL of its own. This writes a dated article the first build
of each day: slug daily-YYYY-MM-DD, its own title, description, canonical and
hreflang, added to the blog index and the sitemap. The angle rotates with the
weekday, and every number in it is computed from arab-leagues.json in the same
build, so two days never carry the same piece.

Usage (from work/):  python3 ../daily_article_patch.py site arab-leagues.json
"""
import datetime
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"
BASE = "https://goalzy.kw4s.com"
TEMPLATE = "standings-egypt-premier-league"

ANGLES = [
    (u"أفضل دفاع في الدوريات الخمسة: من يستقبل أقل مما يستقبل غيره؟", u"defence",
     u"ننظر إلى الأهداف المستقبَلة لكل مباراة في خمس دوريات عربية، لا إلى مجموع الأهداف، حتى لا يظلم الجدول فريقًا لعب أقل."),
    (u"أقوى هجوم في الدوريات الخمسة: الأهداف لكل مباراة لا مجموعها", u"attack",
     u"مجموع الأهداف يخبرك من لعب أكثر. المعدل لكل مباراة يخبرك من يسجل أكثر فعلًا، وهذا ما قارنّاه في خمس دوريات."),
    (u"من بقي بلا خسارة؟ قراءة في سجلات الدوريات الخمسة", u"unbeaten",
     u"الخسارة الواحدة تغيّر شكل الجدول. هنا نعدّ من لم يخسر بعد في كل دوري، ونقارن بين من بقي صامدًا ومن سقط."),
    (u"الفارق بين الصدارة والوصيف في خمس دوريات عربية", u"gap",
     u"نقارن المسافة بين المتصدر والوصيف بالنقاط، ثم بالنقاط لكل مباراة، لأن الفارق قد يكون مباراة مؤجلة لا مستوى."),
    (u"النقاط لكل مباراة: من يخدعك ترتيبه في الجدول؟", u"ppg",
     u"الجدول يرتب بمجموع النقاط. قسمة النقاط على عدد المباريات تكشف الفريق الذي يلعب أقل ويجمع أكثر."),
    (u"أقرب صراع على الصدارة: أي دوري يُحسم بالنقطة الواحدة؟", u"race",
     u"في بعض الدوريات الصدارة محسومة، وفي أخرى نقطة واحدة تفصل الأول عن الثاني. هذا ما قسناه في الخمسة."),
    (u"أين تسقط النقاط؟ الفارق بين هجوم الصدارة ودفاعها", u"balance",
     u"فريق يسجل كثيرًا ويستقبل كثيرًا يبقى في مكانه. نقارن هنا بين ما يسجله المتصدر وما يستقبله، ونرى أي دوري يعتمد على الهجوم وحده."),
]


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def num(v, default=0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(default)


def leagues(data):
    out = []
    for comp in data.get("competitions") or []:
        rows = [r for r in (comp.get("table") or []) if r.get("team") and r.get("points") is not None]
        if len(rows) < 6:
            continue
        rows.sort(key=lambda r: (r.get("rank") or 99))
        out.append({"label": comp.get("label") or comp.get("name") or comp.get("slug") or u"دوري",
                    "rows": rows})
    return out


def metric_row(r, metric):
    played = num(r.get("played"), 1) or 1
    if metric == "defence":
        return num(r.get("goals_against")) / played
    if metric == "attack":
        return num(r.get("goals_for")) / played
    if metric == "ppg":
        return num(r.get("points")) / played
    if metric == "balance":
        return num(r.get("goals_for")) - num(r.get("goals_against"))
    if metric == "unbeaten":
        return num(r.get("lost"))
    if metric == "gap":
        return num(r.get("points"))
    return num(r.get("points"))


CAIRO = datetime.timezone(datetime.timedelta(hours=2))


def cairo_today():
    """The site runs on Cairo time, so a new day starts at Cairo midnight."""
    override = os.environ.get("GOALZY_DAILY_TODAY", "").strip()
    if override:
        try:
            return datetime.datetime.strptime(override, "%Y-%m-%d").date()
        except ValueError:
            pass
    return datetime.datetime.now(CAIRO).date()


def build(data):
    ls = leagues(data)
    if not ls:
        return None
    today = cairo_today()
    title, metric, intro = ANGLES[today.weekday()]
    better_low = metric in ("defence", "unbeaten")
    picked = []
    for lg in ls:
        rows = lg["rows"]
        if metric in ("gap", "race"):
            if len(rows) < 2:
                continue
            gap = num(rows[0].get("points")) - num(rows[1].get("points"))
            picked.append((gap, lg["label"], rows[0], rows[1], gap))
        elif metric == "unbeaten":
            clean = [r for r in rows if num(r.get("lost")) == 0]
            if not clean:
                continue
            picked.append((num(clean[0].get("lost")), lg["label"], clean[0], rows[1], 0))
        else:
            best = min(rows, key=lambda r: metric_row(r, metric)) if better_low else max(rows, key=lambda r: metric_row(r, metric))
            picked.append((metric_row(best, metric), lg["label"], best, rows[1], 0))
    if not picked:
        return None
    if metric in ("gap", "race"):
        picked.sort(key=lambda x: x[0])
    elif better_low:
        picked.sort(key=lambda x: x[0])
    else:
        picked.sort(key=lambda x: -x[0])

    body = [u'<div class="wrap">',
            u'<p class="crumbs"><a href="/">الرئيسية</a> / <a href="/blog/">المدونة</a></p>',
            u"<h1>%s</h1>" % esc(title),
            u'<p class="meta">نُشر في %s — الأرقام محسوبة من جداول الدوريات على الموقع في نفس يوم النشر.</p>'
            % esc(u"%d %s %d" % (today.day, MONTHS[today.month - 1], today.year)),
            u"<p>%s</p>" % esc(intro)]
    head, unit = {
        "defence": (u"الأهداف المستقبَلة لكل مباراة (الأقل أفضل)", u"هدف/مباراة"),
        "attack": (u"الأهداف المسجَّلة لكل مباراة (الأعلى أفضل)", u"هدف/مباراة"),
        "ppg": (u"النقاط لكل مباراة (الأعلى أفضل)", u"نقطة/مباراة"),
        "balance": (u"فارق الأهداف (الأعلى أفضل)", u"فارق أهداف"),
        "unbeaten": (u"الفرق التي لم تخسر بعد", u"خسارة"),
        "gap": (u"الفارق بين المتصدر والوصيف (الأقل يعني صراعًا أقرب)", u"نقطة"),
        "race": (u"الفارق بين المتصدر والوصيف (الأقل يعني صراعًا أقرب)", u"نقطة"),
    }[metric]
    per_match = metric in ("defence", "attack", "ppg")
    body.append(u"<h2>%s</h2>" % esc(head))
    body.append(u"<table><thead><tr><th>الدوري</th><th>الفريق</th><th>المباريات</th><th>النقاط</th><th>%s</th></tr></thead><tbody>" % esc(unit))
    for value, label, first, second, _gap in picked:
        shown = (u"%.2f" % value) if per_match else (u"%d" % int(round(value)))
        body.append(u"<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                    % (esc(label), esc(first.get("team")), esc(first.get("played")), esc(first.get("points")), shown))
    body.append(u"</tbody></table>")
    body.append(u"<h2>دوري بدوري</h2>")
    for value, label, first, second, gap in picked:
        played = num(first.get("played"), 1) or 1
        if metric in ("gap", "race"):
            body.append(u"<p><b>%s</b>: %s في الصدارة بـ%s نقطة، و%s ثانيًا بـ%s نقطة. "
                        u"الفارق %s نقطة%s.</p>"
                        % (esc(label), esc(first.get("team")), esc(first.get("points")),
                           esc(second.get("team")), esc(second.get("points")), esc(int(gap)),
                           u"، أي أقل من مباراة واحدة" if gap < 3 else u""))
        else:
            if per_match:
                detail = u"المعدل هنا %.2f لكل مباراة" % value
            elif metric == "balance":
                detail = u"فارق أهدافه %d في %s مباريات" % (int(round(value)), esc(first.get("played")))
            else:
                detail = u"عدد الخسائر %d" % int(round(value))
            body.append(u"<p><b>%s</b>: %s بـ%s نقطة، سجّل %s واستقبل %s. %s، والوصيف %s بـ%s نقطة.</p>"
                        % (esc(label), esc(first.get("team")), esc(first.get("points")),
                           esc(first.get("goals_for")), esc(first.get("goals_against")), detail,
                           esc(second.get("team")), esc(second.get("points"))))
    body.append(u"<h2>كيف نقرأ هذا</h2>")
    body.append(u"<p>%s</p>" % esc(
        u"كل رقم في هذا المقال مأخوذ من جدول الدوري كما هو على الموقع في يوم النشر، وليس من تقدير أو توقع. "
        u"المعدلات محسوبة بقسمة الرقم على عدد المباريات الملعوبة، وهي الطريقة الوحيدة لمقارنة فريق لعب تسع مباريات "
        u"بفريق لعب خمس عشرة. الجداول تُحدَّث مع كل بناء، فإن تغيّر رقم بعد نشر المقال فالسبب مباراة لُعبت بعده."))
    body.append(u'<p class="meta"><a href="/standings/">كل الجداول</a> · <a href="/blog/">بقية المقالات</a></p>')
    body.append(u"</div>")
    desc = u"%s — أرقام محسوبة من جداول خمس دوريات عربية، مع مقارنة المعدلات لا المجاميع." % title
    return title, desc, u"".join(body)


MONTHS = [u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو", u"يوليو",
          u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"]


def page_html(tpl, title, desc, slug, body):
    out = tpl
    out = re.sub(r"<title>[\s\S]*?</title>", u"<title>%s | Goalzy</title>" % esc(title), out, count=1)
    out = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), out, count=1)
    url = u"%s/blog/%s/" % (BASE, slug)
    out = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), out, count=1)
    out = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), out, count=1)
    out = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), out, count=1)
    out = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), out, count=1)
    i = out.find("<main")
    j = out.find("</main>")
    if i < 0 or j < 0:
        return None
    return out[:i] + u"<main>" + body + u"</main>" + out[j + 7:]


def unesc(text):
    import html
    return html.unescape(text)


def add_to_index(slug, title, desc):
    path = os.path.join(SITE, "blog", "index.html")
    if not os.path.isfile(path):
        return 0
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    url = u"/blog/%s/" % slug
    if url in src:
        return 0
    m = re.search(r'<article class="card">[\s\S]*?</article>', src)
    if not m:
        return -2
    card = m.group(0)
    card = re.sub(r'href="[^"]*"', 'href="%s"' % url, card, count=1)
    card = re.sub(r"<img[^>]*>", "", card, count=1)
    card = re.sub(r"<h3>[\s\S]*?</h3>", u'<h3><a href="%s">%s</a></h3>' % (url, esc(title)), card, count=1)
    card = re.sub(r"<p[^>]*>[\s\S]*?</p>", u"<p>%s</p>" % esc(desc), card, count=1)
    out = src[:m.start()] + card + src[m.start():]
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1


def add_to_sitemap(slug):
    path = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(path):
        return 0
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    url = u"%s/blog/%s/" % (BASE, slug)
    if url in src:
        return 0
    if "</urlset>" not in src:
        return -2
    block = u"<url><loc>%s</loc><changefreq>daily</changefreq></url>\n" % url
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(src.replace("</urlset>", block + "</urlset>", 1))
    return 1


def main():
    today = cairo_today()
    slug = u"daily-%s" % today.isoformat()
    page = os.path.join(SITE, "blog", slug, "index.html")
    if os.path.isfile(page):
        # The page is already written: keep the index card and the sitemap
        # entry in step with it, then stop.
        with io.open(page, encoding="utf-8") as fh:
            src = fh.read()
        tm = re.search(r"<title>([\s\S]*?)</title>", src)
        dm = re.search(r'<meta name="description" content="([^"]*)"', src)
        title = re.sub(r"\s*\|\s*Goalzy\s*$", "", tm.group(1)).strip() if tm else slug
        desc = dm.group(1) if dm else title
        idx = add_to_index(slug, unesc(title), unesc(desc))
        sm = add_to_sitemap(slug)
        print("daily article: %s already published, index card=%d, sitemap=%d" % (slug, idx, sm))
        return
    if not os.path.isfile(DATA):
        print("daily article: %s missing, skipped" % DATA)
        return
    try:
        with io.open(DATA, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as e:  # noqa: BLE001
        print("daily article: bad json (%s), skipped" % e)
        return
    built = build(data)
    if not built:
        print("daily article: no league table with enough rows, skipped")
        return
    title, desc, body = built
    tpl_path = os.path.join(SITE, "blog", TEMPLATE, "index.html")
    if not os.path.isfile(tpl_path):
        print("daily article: template page missing, skipped")
        return
    with io.open(tpl_path, encoding="utf-8") as fh:
        tpl = fh.read()
    out = page_html(tpl, title, desc, slug, body)
    if not out:
        print("daily article: template has no main block, skipped")
        return
    d = os.path.join(SITE, "blog", slug)
    if not os.path.isdir(d):
        os.makedirs(d)
    with io.open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(out)
    idx = add_to_index(slug, title, desc)
    sm = add_to_sitemap(slug)
    print("daily article: published /blog/%s/ (%d chars), index card=%d, sitemap=%d" % (slug, len(out), idx, sm))


if __name__ == "__main__":
    main()

try:
    import fresh_html_patch as _fhp
    _fhp.main()
except Exception as _e:
    print("fresh_html_patch skipped: %s" % _e)

try:
    import news_clean_patch as _ncp
    _ncp.main()
except Exception as _e:
    print("news_clean_patch skipped: %s" % _e)

try:
    import iraq_league_page as _irq
    _irq.main()
except Exception as _e:
    print("iraq_league_page skipped: %s" % _e)
