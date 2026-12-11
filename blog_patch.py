#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Arabic blog articles written from the site's own league data.

Every number in an article comes from arab-leagues.json (the 365scores
adapter output the build already produces) or from the built pages
themselves. Nothing is typed by hand: if a competition has no table, no
article is written for it, and a page is never published half-filled.

Usage (from work/):  python3 ../blog_patch.py [site] [arab-leagues.json]
"""
import datetime
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"
BLOG = os.path.join(SITE, "blog")
INDEX = os.path.join(BLOG, "index.html")
MARK_OPEN = "<!--blog:auto-->"
MARK_CLOSE = "<!--/blog:auto-->"
BASE = "https://goalzy.kw4s.com"

# slug -> (article slug, short label, league page)
LEAGUES = [
    ("egypt-premier-league", "standings-egypt-premier-league", u"الدوري المصري الممتاز", "leagues/egyptian-league"),
    ("saudi-pro-league", "standings-saudi-pro-league", u"دوري روشن السعودي", "leagues/saudi-league"),
    ("uae-pro-league", "standings-uae-pro-league", u"دوري أدنوك الإماراتي", "countries/uae"),
    ("kuwait-premier-league", "standings-kuwait-premier-league", u"الدوري الكويتي", "countries/kuwait"),
    ("qatar-stars-league", "standings-qatar-stars-league", u"دوري نجوم قطر", "countries/qatar"),
]


def esc(s):
    return (u"%s" % (s if s is not None else "")).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def form_text(form):
    if not form:
        return u""
    out = []
    for v in form[-5:]:
        try:
            n = int(v)
        except Exception:
            continue
        out.append(u"فوز" if n == 1 else u"تعادل")
    return u"، ".join(out)


def split_shell(html):
    m = re.search(r"<main[\s\S]*?</main>", html)
    if not m:
        return None, None
    return html[:m.start()], html[m.end():]


def fix_shell(prefix, suffix, title, desc, slug):
    p = re.sub(r"<title>[\s\S]*?</title>", u"<title>%s | Goalzy</title>" % esc(title), prefix, count=1)
    p = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), p, count=1)
    p = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + BASE + "/blog/" + slug + "/" + m.group(2), p, count=1)
    p = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(title) + m.group(2), p, count=1)
    p = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + BASE + "/blog/" + slug + "/" + m.group(2), p, count=1)
    return p, suffix


def table_html(rows):
    out = [u'<div class="panel"><table class="tbl"><thead><tr>'
           u'<th>#</th><th>الفريق</th><th>لعب</th><th>فوز</th><th>تعادل</th><th>خسارة</th>'
           u'<th>له</th><th>عليه</th><th>النقاط</th></tr></thead><tbody>']
    for r in rows:
        out.append(
            u'<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td></tr>'
            % (esc(r.get("rank")), esc(r.get("team")), esc(r.get("played")), esc(r.get("won")),
               esc(r.get("drawn")), esc(r.get("lost")), esc(r.get("goals_for")),
               esc(r.get("goals_against")), esc(r.get("points"))))
    out.append(u"</tbody></table></div>")
    return u"".join(out)


def article(comp, slug, label, league_path):
    rows = [r for r in (comp.get("table") or []) if r.get("team") and r.get("points") is not None]
    if len(rows) < 6:
        return None
    rows.sort(key=lambda r: (r.get("rank") or 99))
    leader, second = rows[0], rows[1]
    gap = (leader.get("points") or 0) - (second.get("points") or 0)
    attack = max(rows, key=lambda r: r.get("goals_for") or 0)
    defence = min(rows, key=lambda r: r.get("goals_against") or 0)
    played = leader.get("played")
    title = u"ترتيب %s: %s في الصدارة بـ%s نقطة" % (label, leader.get("team"), leader.get("points"))
    desc = u"جدول %s كاملًا بعد %s جولة، مع فارق النقاط وأقوى هجوم وأفضل دفاع، وأرقام مأخوذة من جدول الدوري نفسه." % (label, played)
    body = [u'<div class="wrap">',
            u'<p class="crumbs"><a href="/">الرئيسية</a> / <a href="/blog/">المدونة</a></p>',
            u"<h1>%s</h1>" % esc(title),
            u'<p class="meta">آخر تحديث: %s — الأرقام من جدول الدوري الرسمي.</p>' % esc(datetime.date.today().isoformat()),
            u"<p>%s</p>" % esc(u"يتصدّر %s جدول %s برصيد %s نقطة من %s مباراة، بفارق %s نقطة عن %s صاحب المركز الثاني. "
                               u"سجّل %s هدفًا واستقبل %s، ولعب آخر مبارياته على النحو التالي: %s."
                               % (leader.get("team"), label, leader.get("points"), played, gap,
                                  second.get("team"), leader.get("goals_for"), leader.get("goals_against"),
                                  form_text(leader.get("form")) or u"لا تتوفر بيانات النتائج الأخيرة")),
            u"<h2>الجدول كاملًا</h2>",
            table_html(rows),
            u"<h2>أرقام من الجدول</h2>",
            u"<ul>",
            u"<li>أقوى هجوم: %s بـ%s هدفًا في %s مباراة.</li>" % (esc(attack.get("team")), esc(attack.get("goals_for")), esc(attack.get("played"))),
            u"<li>أفضل دفاع: %s استقبل %s هدفًا فقط.</li>" % (esc(defence.get("team")), esc(defence.get("goals_against"))),
            u"<li>فارق الصدارة: %s نقطة بين %s و%s.</li>" % (esc(gap), esc(leader.get("team")), esc(second.get("team"))),
            u"</ul>"]
    body.append(u"<h2>آخر النتائج</h2><ul>")
    done = [m for m in (comp.get("matches") or []) if m.get("status") == "finished"
            and (m.get("home") or {}).get("score") is not None and (m.get("away") or {}).get("score") is not None]
    done.sort(key=lambda m: (m.get("kickoff") or m.get("date") or ""))
    for m in done[-6:][::-1]:
        body.append(u"<li>%s — %s %s - %s %s</li>"
                    % (esc(m.get("date")), esc((m.get("home") or {}).get("name")),
                       esc((m.get("home") or {}).get("score")), esc((m.get("away") or {}).get("score")),
                       esc((m.get("away") or {}).get("name"))))
    body.append(u"</ul>")
    body.append(u"<h2>قراءة في أرقام الفرق</h2>")
    for r in rows[:10]:
        diff = (r.get("goals_for") or 0) - (r.get("goals_against") or 0)
        body.append(
            u"<p><b>%s</b> (المركز %s): %s نقطة من %s مباراة، فوز %s وتعادل %s وخسارة %s، سجّل %s واستقبل %s، "
            u"بفارق أهداف %s%s.</p>"
            % (esc(r.get("team")), esc(r.get("rank")), esc(r.get("points")), esc(r.get("played")),
               esc(r.get("won")), esc(r.get("drawn")), esc(r.get("lost")), esc(r.get("goals_for")),
               esc(r.get("goals_against")), (u"+" if diff > 0 else u""), esc(diff)))
    # Numbers a reader can act on: how efficiently each side turns games into
    # points, where the table actually breaks, and who is losing ground.
    played_all = [r for r in rows if r.get("played")]
    if len(played_all) >= 6:
        def ppg(r):
            return (r.get("points") or 0) / float(r.get("played") or 1)
        def gpg(r):
            return (r.get("goals_for") or 0) / float(r.get("played") or 1)
        def cpg(r):
            return (r.get("goals_against") or 0) / float(r.get("played") or 1)
        best_ppg = sorted(played_all, key=ppg, reverse=True)[:3]
        worst_ppg = sorted(played_all, key=ppg)[:3]
        body.append(u"<h2>معدل النقاط: من يحوّل مبارياته إلى نقاط؟</h2>")
        body.append(u"<p>النقاط الخام لا تقول كل شيء، لأن فريقًا لعب مباريات أكثر من غيره. "
                    u"بمعدل النقاط لكل مباراة يتضح من يستحق موقعه:</p><ul>")
        for r in best_ppg:
            body.append(u"<li><b>%s</b>: %.2f نقطة لكل مباراة (%s من %s).</li>"
                        % (esc(r.get("team")), ppg(r), esc(r.get("points")), esc(r.get("played"))))
        body.append(u"</ul><p>وفي الطرف الآخر:</p><ul>")
        for r in worst_ppg:
            body.append(u"<li><b>%s</b>: %.2f نقطة لكل مباراة (%s من %s).</li>"
                        % (esc(r.get("team")), ppg(r), esc(r.get("points")), esc(r.get("played"))))
        body.append(u"</ul>")
        body.append(u"<h2>الأهداف لكل مباراة: الهجوم مقابل الدفاع</h2>")
        body.append(u"<p>مقارنة الأهداف المسجلة والمستقبلة لكل مباراة تحدد شكل الفريق الحقيقي، "
                    u"بعيدًا عن مركزه في الجدول:</p><ul>")
        for r in sorted(played_all, key=gpg, reverse=True)[:3]:
            body.append(u"<li><b>%s</b>: يسجّل %.2f هدف لكل مباراة ويستقبل %.2f.</li>"
                        % (esc(r.get("team")), gpg(r), cpg(r)))
        body.append(u"</ul><p>وأفضل الدفاعات بمعدل الأهداف المستقبلة:</p><ul>")
        for r in sorted(played_all, key=cpg)[:3]:
            body.append(u"<li><b>%s</b>: يستقبل %.2f هدف لكل مباراة، ويسجّل %.2f.</li>"
                        % (esc(r.get("team")), cpg(r), gpg(r)))
        body.append(u"</ul>")
        body.append(u"<h2>أين تُفقد النقاط؟</h2>")
        dropped = [(r, (r.get("played") or 0) * 3 - (r.get("points") or 0)) for r in played_all]
        dropped.sort(key=lambda x: x[1], reverse=True)
        body.append(u"<p>أكبر قدر من النقاط المهدرة (الفرق بين أقصى نقاط ممكنة والنقاط المحصّلة):</p><ul>")
        for r, d in dropped[:3]:
            body.append(u"<li><b>%s</b>: %s نقطة مهدرة من %s مباراة، بتعادل %s وخسارة %s.</li>"
                        % (esc(r.get("team")), esc(d), esc(r.get("played")), esc(r.get("drawn")), esc(r.get("lost"))))
        body.append(u"</ul>")
        body.append(u"<p>أقل الفرق إهدارًا للنقاط:</p><ul>")
        for r, d in dropped[-3:][::-1]:
            body.append(u"<li><b>%s</b>: %s نقطة مهدرة فقط من %s مباراة.</li>"
                        % (esc(r.get("team")), esc(d), esc(r.get("played"))))
        body.append(u"</ul>")
        if len(rows) >= 10:
            top, fourth, tenth, last = rows[0], rows[3], rows[9], rows[-1]
            body.append(u"<h2>شكل الجدول: أين تنكسر المسافات؟</h2>")
            body.append(u"<p>بين الأول (%s) والرابع (%s) فارق %s نقطة، وبين الرابع والعاشر (%s) فارق %s نقطة، "
                        u"وبين العاشر والأخير (%s) فارق %s نقطة.</p>"
                        % (esc(top.get("team")), esc(fourth.get("team")),
                           esc((top.get("points") or 0) - (fourth.get("points") or 0)),
                           esc(tenth.get("team")),
                           esc((fourth.get("points") or 0) - (tenth.get("points") or 0)),
                           esc(last.get("team")),
                           esc((tenth.get("points") or 0) - (last.get("points") or 0))))
    scorers = [s for s in (comp.get("top_scorers") or []) if s.get("player")][:5]
    if scorers:
        body.append(u"<h2>هدافو %s</h2><ul>" % esc(label))
        for s in scorers:
            body.append(u"<li>%s — %s (%s هدفًا)</li>" % (esc(s.get("player")), esc(s.get("team")), esc(s.get("goals"))))
        body.append(u"</ul>")
    body.append(u'<p>تابع <a href="/%s/">صفحة %s</a> للترتيب والمباريات، و<a href="/matches/">مواعيد المباريات</a>، '
                u'و<a href="/scorers/">قائمة الهدافين</a>.</p>' % (league_path, esc(label)))
    body.append(u"</div>")
    return title, desc, u"".join(body)


def other_articles():
    """Every other article already on the site, newest first, so the index links them all."""
    if not os.path.isdir(BLOG):
        return []
    cur = set(s for _src, s, _l, _p in LEAGUES)
    out = []
    for name in sorted(os.listdir(BLOG)):
        d = os.path.join(BLOG, name)
        if name in cur or not os.path.isdir(d):
            continue
        f = os.path.join(d, "index.html")
        if not os.path.isfile(f):
            continue
        try:
            h = io.open(f, encoding="utf-8").read()
        except Exception:
            continue
        m = re.search(r"<title>([\s\S]*?)</title>", h)
        title = re.sub(r"\s+", " ", m.group(1)).strip() if m else name
        title = re.sub(r"\s*[|\-]\s*Goalzy\s*$", "", title)
        md = re.search(r'<meta name="description" content="([^"]*)"', h)
        desc = re.sub(r"\s+", " ", md.group(1)).strip() if md else u""
        if len(desc) > 165:
            desc = desc[:162].rstrip() + u"…"
        dt = re.search(r"(\d{4}-\d{2}-\d{2})", name)
        out.append((dt.group(1) if dt else u"", name, title, desc))
    out.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return out


def main():
    if not os.path.isfile(INDEX):
        print("blog_patch: %s not found, skipped" % INDEX)
        return 0
    if not os.path.isfile(DATA):
        print("blog_patch: %s not found, skipped" % DATA)
        return 0
    index = io.open(INDEX, encoding="utf-8").read()
    prefix, suffix = split_shell(index)
    if prefix is None:
        print("blog_patch: blog index has no <main>, skipped")
        return 0
    try:
        data = json.load(io.open(DATA, encoding="utf-8"))
    except Exception as e:
        print("blog_patch: bad json (%s), skipped" % e)
        return 0
    comps = {c.get("slug"): c for c in data.get("competitions") or []}
    written = []
    for src_slug, slug, label, league_path in LEAGUES:
        comp = comps.get(src_slug)
        if not comp:
            continue
        built = article(comp, slug, label, league_path)
        if not built:
            continue
        title, desc, body = built
        p, s = fix_shell(prefix, suffix, title, desc, slug)
        d = os.path.join(BLOG, slug)
        if not os.path.isdir(d):
            os.makedirs(d)
        io.open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(p + u"<main>" + body + u"</main>" + s)
        written.append((slug, title, desc))
    if not written:
        print("blog_patch: no competition had a usable table, nothing written")
        return 0
    cards = [u'<section class="panel"><h2>مقالات بالأرقام</h2><div class="grid">']
    for slug, title, desc in written:
        cards.append(u'<article class="card"><h3><a href="/blog/%s/">%s</a></h3><p>%s</p></article>'
                     % (slug, esc(title), esc(desc)))
    cards.append(u"</div></section>")
    olds = other_articles()
    if olds:
        cards.append(u'<section class="panel"><h2>مقالات أخرى</h2><div class="grid">')
        for _dt, name, title, desc in olds:
            cards.append(u'<article class="card"><h3><a href="/blog/%s/">%s</a></h3><p>%s</p></article>'
                         % (name, esc(title), esc(desc)))
        cards.append(u"</div></section>")
    block = MARK_OPEN + u"".join(cards) + MARK_CLOSE
    if MARK_OPEN in index:
        new = re.sub(re.escape(MARK_OPEN) + r"[\s\S]*?" + re.escape(MARK_CLOSE), lambda m: block, index, count=1)
    else:
        new = index.replace(u"</main>", block + u"</main>", 1)
    if new != index:
        io.open(INDEX, "w", encoding="utf-8").write(new)
    sm = os.path.join(SITE, "sitemap.xml")
    if os.path.isfile(sm):
        src = io.open(sm, encoding="utf-8").read()
        add = []
        for slug, _t, _d in written:
            u = BASE + "/blog/" + slug + "/"
            if u not in src:
                add.append(u"<url><loc>%s</loc><changefreq>daily</changefreq></url>" % u)
        if add:
            io.open(sm, "w", encoding="utf-8").write(src.replace(u"</urlset>", u"".join(add) + u"</urlset>", 1))
    print("blog_patch: wrote %d articles: %s" % (len(written), ", ".join(s for s, _t, _d in written)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
