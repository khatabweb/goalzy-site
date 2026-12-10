#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: the four missing Arabic keyword pages.

  /results/        نتائج مباريات اليوم
  /fixtures/       مواعيد مباريات اليوم
  /clubs/al-ahly/  مباريات الأهلي
  /clubs/al-hilal/ مباريات الهلال

Every page is built from the pages this build already produced:
  * site/matches/index.html       -> shell (head, nav, footer) + the match cards
                                     of the five-day match centre
  * site/leagues/<league>/        -> the league table row of the club
  * site/sitemap.xml              -> four new <url> entries
  * every Arabic page             -> two nav links, the home page -> a block of links

Content is original Arabic written for this site; only the tables, scores,
times and table positions come from the build data. Nothing is invented: when a
list is empty the page says so and links to the league page.
"""
import html
import json
import os
import re
import sys
from datetime import datetime

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"

CARD_RE = re.compile(
    r'<a class="mc-m" data-state="(\w+)" href="([^"]*)" title="([^"]*)"[^>]*>(.*?)</a>', re.S)
SCORE_RE = re.compile(r'<span class="mc-sc">([^<]*)</span>')
TIME_RE = re.compile(r'<span class="mc-time">([^<]*)</span>')
LG_ROW_RE = re.compile(r'<tr data-tid="([^"]*)">(.*?)</tr>', re.S)
TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
LD_RE = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)


def esc(t):
    return html.escape(t or "", quote=True)


def fmt_day(d):
    return d[8:10] + "/" + d[5:7] if len(d) >= 10 else d


def strip_tags(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t or "")).strip()


# ---------------------------------------------------------------- build data
def parse_hub(path):
    """{day: [ {league, state, href, home, away, score, time} ]} from the match centre."""
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    days = {}
    for sec in h.split('<section class="mc-day-sec"')[1:]:
        m = re.search(r'data-day="([\d-]+)"', sec)
        if not m:
            continue
        day = m.group(1)
        rows = []
        for block in sec.split('<div class="mc-lg"')[1:]:
            nm = re.search(r"<h3>([^<]*)</h3>", block)
            league = nm.group(1).strip() if nm else ""
            for c in CARD_RE.finditer(block):
                state, href, title, inner = c.groups()
                parts = [p.strip() for p in title.split(" - ")]
                if len(parts) < 2:
                    continue
                sc = SCORE_RE.search(inner)
                tm = TIME_RE.search(inner)
                rows.append({
                    "league": league, "state": state, "href": href,
                    "home": parts[0], "away": parts[-1],
                    "score": (sc.group(1).strip() if sc else ""),
                    "time": (tm.group(1).strip() if tm else ""),
                })
        days[day] = rows
    return days


def parse_league(path):
    """[{pos, team, href, played, won, drawn, lost, gf, ga, gd, points}]"""
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    out = []
    for tid, body in LG_ROW_RE.findall(h):
        cells = [strip_tags(c) for c in TD_RE.findall(body)]
        link = re.search(r'href="([^"]*)"', body)
        if len(cells) < 10:
            continue
        out.append({"team": cells[1], "href": link.group(1) if link else "",
                    "pos": cells[0], "played": cells[2], "won": cells[3],
                    "drawn": cells[4], "lost": cells[5], "gf": cells[6],
                    "ga": cells[7], "gd": cells[8], "points": cells[9]})
    return out


def league_fixtures(path):
    """Rows of the league page's upcoming + recent lists: [(kind, home, away, href_home, href_away, value)]"""
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    out = []
    for row in re.findall(r'<div class="match">(.*?)</div>\s*(?=<div class="match">|</div>)', h, re.S):
        teams = re.findall(r'<a class="team (home|away)" href="([^"]*)">.*?<span>([^<]*)</span></a>', row, re.S)
        if len(teams) < 2:
            continue
        val = re.search(r'<div class="(t|n)">([^<]*)</div>', row)
        out.append({"home": teams[0][2].strip(), "away": teams[1][2].strip(),
                    "href": teams[0][1], "value": val.group(2).strip() if val else "",
                    "done": bool(val and val.group(1) == "n")})
    return out


def riyadh(t):
    """Cairo wall-clock string like '7:30 م' -> Riyadh time (GMT+3)."""
    m = re.match(r"(\d{1,2}):(\d{2})\s*([صم])", t or "")
    if not m:
        return ""
    hh, mm, ap = int(m.group(1)), m.group(2), m.group(3)
    hh24 = hh % 12 + (12 if ap == "م" else 0)
    hh24 = (hh24 + 1) % 24
    ap2 = "م" if hh24 >= 12 else "ص"
    h12 = hh24 % 12 or 12
    return "%d:%s %s" % (h12, mm, ap2)


# ---------------------------------------------------------------- page shell
class Shell:
    def __init__(self, path):
        with open(path, encoding="utf-8") as fh:
            h = fh.read()
        self.head = h[h.index("<head>") + 6:h.index("</head>")]
        self.body_open = h[h.index("<body"):h.index("<main>")]
        self.body_close = h[h.index("</main>"):]

    def page(self, title, desc, path, main, ld):
        head = LD_RE.sub("", self.head)
        head = re.sub(r"<title>.*?</title>", "<title>%s</title>" % esc(title), head, flags=re.S)
        head = re.sub(r'<meta name="description" content="[^"]*">',
                      '<meta name="description" content="%s">' % esc(desc), head)
        head = re.sub(r'<link rel="canonical" href="[^"]*">',
                      '<link rel="canonical" href="%s%s">' % (BASE, path), head)
        head = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\s*', "", head)
        head = re.sub(r'<meta property="og:title" content="[^"]*">',
                      '<meta property="og:title" content="%s">' % esc(title), head)
        head = re.sub(r'<meta property="og:description" content="[^"]*">',
                      '<meta property="og:description" content="%s">' % esc(desc), head)
        head = re.sub(r'<meta property="og:url" content="[^"]*">',
                      '<meta property="og:url" content="%s%s">' % (BASE, path), head)
        lds = "".join('<script type="application/ld+json">%s</script>'
                      % json.dumps(x, ensure_ascii=False) for x in ld)
        body_open = self.body_open
        return ("<!DOCTYPE html>\n<html lang=\"ar\" dir=\"rtl\"><head>" + head + lds + "</head>"
                + body_open + "<main><div class=\"wrap\">" + main + "</div></main>" + self.body_close)


def write_page(rel, text):
    p = os.path.join(ROOT, rel, "index.html")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n,
                                 "item": BASE + u} for i, (n, u) in enumerate(items)]}


def faq_ld(pairs):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def sports_events(rows, day):
    out = []
    for r in rows:
        ev = {"@context": "https://schema.org", "@type": "SportsEvent",
              "name": "%s ضد %s" % (r["home"], r["away"]),
              "startDate": day,
              "eventStatus": "https://schema.org/EventScheduled",
              "inLanguage": "ar",
              "competitor": [{"@type": "SportsTeam", "name": r["home"]},
                             {"@type": "SportsTeam", "name": r["away"]}],
              "organizer": {"@type": "Organization", "name": r["league"]},
              "url": BASE + r["href"]}
        out.append(ev)
    return out


# ---------------------------------------------------------------- /results/
def results_rows(days, today):
    order = sorted(days)
    if today in days and [r for r in days[today] if r["state"] in ("post", "in")]:
        return today, [r for r in days[today] if r["state"] in ("post", "in")]
    for d in reversed([x for x in order if x < today]):
        rows = [r for r in days[d] if r["state"] == "post"]
        if rows:
            return d, rows
    return today, []


def table_block(rows, with_score=True):
    if not rows:
        return ""
    out = ['<table class="standings"><thead><tr><th style="text-align:right">المباراة</th>'
           "<th>البطولة</th><th>النتيجة</th><th>الحالة</th></tr></thead><tbody>"]
    for r in rows:
        score = r["score"] or "—"
        pill = {"post": "انتهت", "in": "مباشر", "pre": "لم تبدأ"}.get(r["state"], "")
        out.append('<tr><td style="text-align:right"><a href="%s">%s - %s</a></td><td>%s</td>'
                   "<td><b>%s</b></td><td>%s</td></tr>"
                   % (esc(r["href"]), esc(r["home"]), esc(r["away"]), esc(r["league"]),
                      esc(score) if with_score else "—", esc(pill)))
    out.append("</tbody></table>")
    return "".join(out)


def page_results(shell, days, today):
    day, rows = results_rows(days, today)
    when = day
    # headline numbers computed from today's finished matches
    goals = 0
    big = None
    for r in rows:
        if r["state"] != "post" or " - " not in (r["score"] or ""):
            continue
        try:
            a, b = [int(x.strip()) for x in r["score"].split("-")]
        except ValueError:
            continue
        goals += a + b
        if big is None or abs(a - b) > big[0]:
            big = (abs(a - b), r, a, b)
    top = max(rows, key=lambda r: sum(int(x) for x in r["score"].replace(" ", "").split("-"))
              if r["score"].count("-") == 1 and all(p.strip().isdigit() for p in r["score"].split("-")) else -1) if rows else None

    stats = ""
    if rows:
        stats = ('<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">'
                 "حصيلة اليوم في سطور</h2><ul>"
                 "<li>عدد المباريات المنتهية على الصفحة: <b>%d</b>.</li>"
                 "<li>مجموع الأهداف المسجلة فيها: <b>%d</b> هدفًا.</li>" % (len(rows), goals))
        if big:
            stats += ("<li>أكبر فارق في النتيجة: <b>%s %s - %s %s</b> بفارق %d أهداف.</li>"
                      % (esc(big[1]["home"]), big[2], big[3], esc(big[1]["away"]), big[0]))
        if top:
            stats += ("<li>أكثر مباراة أهدافًا: <b>%s - %s</b> بنتيجة %s.</li>"
                      % (esc(top["home"]), esc(top["away"]), esc(top["score"])))
        stats += "</ul></div>"

    main = f'''<div class="crumbs"><a href="/">الرئيسية</a> / نتائج مباريات اليوم</div>
<h1 style="margin:0 0 14px;font-size:26px;line-height:1.5">نتائج مباريات اليوم: كل النتائج النهائية بترتيب البطولات</h1>
<div class="panel" style="margin-bottom:16px">
<p style="margin:0 0 10px;line-height:1.9">في هذه الصفحة نجمع نتائج مباريات اليوم التي انتهت فعليًا، مرتبة حسب البطولة، مع النتيجة النهائية وحالة المباراة ورابط كل مباراة لتفاصيلها. الصفحة تُبنى من جديد مع كل تحديث للموقع، فالنتيجة التي تراها هنا هي آخر نتيجة وصلتنا، وليست نتيجة محفوظة من يوم سابق. التوقيت المستخدم في كل الصفحات هو توقيت القاهرة، ونضيف توقيت الرياض في صفحة المواعيد لأن كثيرًا من متابعينا في الخليج يفضّل القراءة بتوقيته المحلي.</p>
<p style="margin:0;line-height:1.9">النتائج هنا لا تقتصر على دوري واحد. تجد نتائج الدوري المصري ودوري روشن السعودي وباقي البطولات العربية، ومعها الدوريات الأوروبية الكبرى والبطولات القارية، لأن متابع الكرة العربية يتابع الاثنين في نفس الليلة. ولو كانت مباراتك لم تنته بعد، انتقل إلى صفحة <a href="/fixtures/">مواعيد مباريات اليوم</a> لتعرف وقت انطلاقها، أو إلى <a href="/live/">صفحة المباشر</a> لمتابعة النتيجة أثناء اللعب.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">نتائج مباريات {esc(fmt_day(when))}</h2>
{table_block(rows) if rows else '<p class="meta">لم تُسجَّل نتائج نهائية بعد على هذه الصفحة في هذا التحديث. تابع صفحة <a href="/fixtures/">المواعيد</a> لمعرفة المباريات القادمة، أو تصفّح <a href="/leagues/">صفحات الدوريات</a> لنتائج الجولات السابقة.</p>'}
</div>
{stats}
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">إزاي تقرا النتيجة بسرعة</h2>
<p style="margin:0 0 10px;line-height:1.9">النتيجة تُكتب دائمًا بترتيب صاحب الأرض أولًا ثم صاحب الضيافة، حتى لو كانت المباراة على ملعب محايد. كلمة «انتهت» تعني أن الحكم أطلق صافرة النهاية والنتيجة نهائية، وكلمة «مباشر» تعني أن المباراة شغالة الآن والرقم يتغيّر مع كل هدف، أما «لم تبدأ» فمعناها أننا نعرض الموعد فقط. لو شفت شرطة بدل الرقم، فالمعنى أن النتيجة لم تصلنا بعد في هذا التحديث وستظهر في التحديث اللي بعده.</p>
<p style="margin:0;line-height:1.9">ونفرّق بين النتيجة النهائية ونتيجة الشوط الأول. نحن نعرض النتيجة النهائية فقط في الجدول، أما تفاصيل الأهداف ودقائقها فمكانها صفحة المباراة نفسها، وهي الصفحة التي تفتحها بالضغط على اسم المباراة في الجدول. وفيها تجد أيضًا التشكيل وأحداث المباراة كاملة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">النتيجة لوحدها مش الحكاية</h2>
<p style="margin:0 0 10px;line-height:1.9">النتيجة تخبرك مين كسب، لكنها لا تخبرك ليه. عشان كده كل نتيجة في الجدول مربوطة بصفحة المباراة، وصفحة المباراة مربوطة بجدول الدوري اللي بتلعب فيه. لو النتيجة غيّرت مركز فريق في الجدول، هتلاقي الترتيب الجديد في صفحة <a href="/standings/">الترتيب</a>، ولو المباراة كانت قوية وتحب تشوفها مضغوطة، صفحة <a href="/summaries/">ملخص المباريات</a> فيها الملخصات المنشورة عندنا.</p>
<p style="margin:0;line-height:1.9">ونضيف كذلك صفحات الدوريات: <a href="/leagues/egyptian-league/">الدوري المصري</a> و<a href="/leagues/saudi-league/">دوري روشن السعودي</a> و<a href="/leagues/">بقية الدوريات</a>، وكل صفحة فيها الترتيب والنتائج الأخيرة والمباريات القادمة والهدافين. ولو كنت متابع فريق واحد، صفحات <a href="/clubs/al-ahly/">مباريات الأهلي</a> و<a href="/clubs/al-hilal/">مباريات الهلال</a> تجمع لك كل حاجة عن الفريق في مكان واحد.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">من وين بتجي النتائج وإمتى بتتحدّث</h2>
<p style="margin:0 0 10px;line-height:1.9">النتائج والأوقات تأتي من مزوّدي بيانات رياضيين نتعامل معهم، ونحن نعيد بناء الصفحة على فترات منتظمة خلال اليوم، فالتحديث لا يحتاج منك إعادة تحميل يدوية لأي شيء. الترتيب الزمني للأحداث داخل المباراة يُسحب مع النتيجة، لكن في بعض الأحيان يتأخر وصول حدث صغير مثل بطاقة أو تبديل، وهذا لا يغيّر النتيجة النهائية. لو لقيت تعارضًا بين رقم هنا ورقم في صفحة أخرى، فالأقرب زمنيًا هو الأصح، وصفحة المباراة هي المرجع.</p>
<p style="margin:0;line-height:1.9">لا نعرض بثًا مباشرًا لأي مباراة محمية بحقوق، ولا ننشر لقطات من البث. اللي نقدمه هو الأرقام والنصوص: النتيجة، والموعد، والترتيب، وأحداث المباراة المكتوبة. ولو كنت بتدور على القناة الناقلة، اقرأ صفحة <a href="/where-to-watch/">القنوات الناقلة</a> لأن حقوق البث تختلف من بلد لبلد ومن موسم لموسم.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">أسئلة شائعة عن نتائج مباريات اليوم</h2>
<p style="margin:0 0 6px"><b>هل النتائج على الصفحة نهائية؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">النتيجة المكتوب جانبها «انتهت» نهائية. النتيجة المكتوب جانبها «مباشر» قابلة للتغيير لحد صافرة النهاية، وسنحدّثها في البناء اللي بعده.</p>
<p style="margin:0 0 6px"><b>ليه مفيش مباراة معيّنة في الجدول؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">الجدول يعرض المباريات اللي وصلتنا بياناتها في هذا التحديث فقط. لو المباراة لسه ما بدأتش، هتلاقيها في صفحة المواعيد. ولو انتهت من أيام، هتلاقيها في صفحة الدوري الخاصة ببطولتها.</p>
<p style="margin:0 0 6px"><b>هل النتيجة بتتحدّث أثناء المباراة؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">نعم، الصفحة تُعاد بناؤها على فترات، والنتيجة الجارية تظهر بحالة «مباشر». لكن التحديث ليس لحظيًا بالثانية، فلو مرت دقيقة أو دقيقتان على هدف، انتظر التحديث القادم.</p>
<p style="margin:0 0 6px"><b>أقدر أشوف تشكيل الفريقين من هنا؟</b></p>
<p style="margin:0;line-height:1.9">اضغط على اسم المباراة في الجدول. صفحة المباراة فيها التشكيل وأحداث المباراة، ولو التشكيل لم يُعلن رسميًا بعد فلن نعرض تشكيلًا تخمينيًا.</p>
</div>
<div class="panel"><h2 style="margin:0 0 10px;font-size:18px">صفحات مرتبطة</h2>
<p style="margin:0;line-height:2"><a href="/fixtures/">مواعيد مباريات اليوم</a> · <a href="/matches/">مركز المباريات</a> · <a href="/live/">النتائج المباشرة</a> · <a href="/standings/">جداول الترتيب</a> · <a href="/scorers/">الهدافون</a> · <a href="/clubs/al-ahly/">مباريات الأهلي</a> · <a href="/clubs/al-hilal/">مباريات الهلال</a> · <a href="/summaries/">ملخص المباريات</a></p></div>'''

    title = "نتائج مباريات اليوم: النتائج النهائية بترتيب البطولات — Goalzy"
    desc = ("نتائج مباريات اليوم كاملة بترتيب البطولات، مع النتيجة النهائية وحالة كل مباراة "
            "وروابط التفاصيل، بتوقيت القاهرة والرياض وتُحدَّث مع كل بناء.")
    ld = [sports_events(rows[:12], when),
          faq_ld([("هل النتائج على الصفحة نهائية؟",
                   "النتيجة المكتوب جانبها «انتهت» نهائية، والنتيجة المكتوب جانبها «مباشر» قابلة للتغيير حتى صافرة النهاية."),
                  ("ليه مفيش مباراة معيّنة في الجدول؟",
                   "الجدول يعرض المباريات التي وصلت بياناتها في هذا التحديث. المباريات القادمة في صفحة المواعيد، ومباريات الأيام السابقة في صفحة الدوري."),
                  ("هل النتيجة بتتحدّث أثناء المباراة؟",
                   "نعم، الصفحة تُعاد بناؤها على فترات وتظهر النتيجة الجارية بحالة «مباشر»، لكن التحديث ليس لحظيًا بالثانية."),
                  ("أقدر أشوف تشكيل الفريقين من هنا؟",
                   "اضغط على اسم المباراة في الجدول؛ صفحة المباراة فيها التشكيل وأحداث المباراة، ولا نعرض تشكيلًا تخمينيًا.")]),
          breadcrumb([("الرئيسية", "/"), ("نتائج مباريات اليوم", "/results/")])]
    return shell.page(title, desc, "/results/", main, ld)


# ---------------------------------------------------------------- /fixtures/
def fixture_rows(days, today):
    order = sorted(days)
    idx = order.index(today) if today in order else -1
    wanted = []
    if idx >= 0:
        wanted = order[idx:idx + 2]
    rows = []
    for d in wanted:
        for r in days.get(d, []):
            if r["state"] == "pre":
                rows.append(dict(r, day=d))
    return _dedupe(rows)


def _dedupe(rows):
    """Drop the same fixture twice when two providers carry it (different spellings)."""
    seen = {}
    order = []
    for r in rows:
        a, b = norm(r["home"]), norm(r["away"])
        k1, k2 = (a, b, r["day"]), (b, a, r["day"])
        k = k1 if k1 in seen or k2 not in seen else k2
        if k in seen:
            prev = seen[k]
            if not prev["href"].startswith(("/matches/", "/reports/")) and r["href"].startswith(("/matches/", "/reports/")):
                seen[k] = r
            continue
        seen[k] = r
        order.append(k)
    return [seen[k] for k in order]

def fixtures_table(rows):
    if not rows:
        return ('<p class="meta">لا توجد مباريات قادمة مسجّلة في هذا التحديث. '
                'تصفّح <a href="/leagues/">صفحات الدوريات</a> لمباريات كل بطولة، '
                'أو <a href="/results/">نتائج مباريات اليوم</a> لمعرفة ما انتهى.</p>')
    out = ['<table class="standings"><thead><tr><th style="text-align:right">المباراة</th>'
           "<th>البطولة</th><th>اليوم</th><th>القاهرة</th><th>الرياض</th></tr></thead><tbody>"]
    for r in rows:
        out.append('<tr><td style="text-align:right"><a href="%s">%s - %s</a></td><td>%s</td><td>%s</td>'
                   "<td><b>%s</b></td><td>%s</td></tr>"
                   % (esc(r["href"]), esc(r["home"]), esc(r["away"]), esc(r["league"]),
                      esc(fmt_day(r["day"])), esc(r["time"]), esc(riyadh(r["time"]))))
    out.append("</tbody></table>")
    return "".join(out)


def page_fixtures(shell, days, today):
    rows = fixture_rows(days, today)
    count = len(rows)
    leagues = []
    for r in rows:
        if r["league"] and r["league"] not in leagues:
            leagues.append(r["league"])
    lead = ""
    if rows:
        lead = ('<p style="margin:0 0 10px;line-height:1.9">في هذا التحديث سجّلنا <b>%d</b> مباراة قادمة '
                "موزّعة على <b>%d</b> بطولة، وأقرب انطلاقة هي <b>%s - %s</b> الساعة <b>%s</b> بتوقيت القاهرة. "
                "الجدول يعرض اليوم وغدًا فقط، لأن ما بعدهما يتغيّر كثيرًا.</p>"
                % (count, len(leagues), esc(rows[0]["home"]), esc(rows[0]["away"]), esc(rows[0]["time"])))

    main = f'''<div class="crumbs"><a href="/">الرئيسية</a> / مواعيد مباريات اليوم</div>
<h1 style="margin:0 0 14px;font-size:26px;line-height:1.5">مواعيد مباريات اليوم: وقت انطلاق كل مباراة بتوقيت القاهرة والرياض</h1>
<div class="panel" style="margin-bottom:16px">
<p style="margin:0 0 10px;line-height:1.9">هذه الصفحة مخصّصة لسؤال واحد: مباريات اليوم هتبدأ الساعة كام؟ نعرض كل مباراة قادمة مع وقت انطلاقها بتوقيت القاهرة، وبجانبه نفس الوقت بتوقيت الرياض، لأن الفرق ساعة واحدة فقط بين المدينتين. الترتيب داخل الجدول حسب البطولة، وكل مباراة لها رابط يفتح صفحتها بتفاصيلها.</p>
{lead}
<p style="margin:0;line-height:1.9">المواعيد هنا هي مواعيد إعلان رسمي من الجهة المنظّمة، لكنها قابلة للتغيير: تأجيل لبضع دقائق، أو نقل المباراة ليوم آخر، أو تعديل ملعب. عشان كده الصفحة تُبنى من جديد مع كل تحديث للموقع، ولو تغيّر موعد مباراة ستجده هنا في التحديث اللي بعده. ولو المباراة بدأت بالفعل، انتقل إلى <a href="/live/">صفحة المباشر</a> أو إلى <a href="/results/">النتائج</a>.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">جدول المواعيد (اليوم وغدًا)</h2>
{fixtures_table(rows)}
<p class="meta" style="margin-top:10px">التوقيت المعروض بتوقيت القاهرة (GMT+2) وبعده بتوقيت الرياض (GMT+3). اضغط على اسم المباراة لصفحتها.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">إزاي تحوّل الموعد لتوقيتك</h2>
<p style="margin:0 0 10px;line-height:1.9">لو أنت خارج مصر والسعودية، الفرق بين توقيتك والقاهرة هو كل اللي تحتاجه. القاهرة متقدّمة ساعة عن وسط أوروبا في الشتاء، والرياض متقدّمة ساعة عن القاهرة. يعني مباراة الساعة 8 مساءً بتوقيت القاهرة تبدأ 9 مساءً في الرياض، و7 مساءً في لندن شتاءً، و10 مساءً في دبي. في الصيف تتغيّر الحسبة مع التوقيت الصيفي الأوروبي، لكن توقيت القاهرة والرياض يفضل ثابتًا طول السنة.</p>
<p style="margin:0;line-height:1.9">نصيحة عملية: لو بتتابع من الخليج، اقرأ عمود الرياض مباشرة وانسَ الحساب. ولو بتتابع من أوروبا أو أمريكا، خُد عمود القاهرة وأضف أو اطرح فرق بلدك مرة واحدة، وسجّل الفرق ده عندك بدل ما تعيد الحساب كل يوم.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">القنوات الناقلة: ليه مش مكتوبة جنب كل مباراة</h2>
<p style="margin:0 0 10px;line-height:1.9">حقوق البث تُباع لكل بلد على حدة، وأحيانًا لكل بطولة على حدة، فمفيش قناة واحدة ثابتة لكل مباراة. القناة اللي تنقل الدوري المصري في مصر مش بالضرورة هي اللي تنقله في السعودية، ونفس الأمر في الدوريات الأوروبية. عشان كده لا نكتب قناة تخمينية جنب المباراة، ونكتفي بما نعرفه بشكل مؤكد.</p>
<p style="margin:0;line-height:1.9">اللي ننصحك بيه: افتح صفحة <a href="/where-to-watch/">القنوات الناقلة</a> لتعرف المنصات الرسمية اللي نتابعها، وبعدها تأكد من موقع المنصة نفسها إنها تنقل البطولة في بلدك قبل أي اشتراك. ولا نعرض بثًا مباشرًا لأي مباراة محمية بحقوق، ولا روابط لمصادر غير رسمية.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">قبل انطلاق المباراة: تلات حاجات تشوفها</h2>
<p style="margin:0 0 10px;line-height:1.9">الأولى، مركز الفريقين في الجدول: صفحة <a href="/standings/">الترتيب</a> تعطيك النقاط والفارق قبل المباراة، وده اللي يفسّر ليه مباراة معيّنة مهمة لفريق ومنخفضة الأهمية لفريق تاني. الثانية، آخر نتائج كل فريق: صفحة الدوري فيها «نتائج الجولة الأخيرة» بشكل مختصر. الثالثة، الهدافين: صفحة <a href="/scorers/">الهدافون</a> تعرض من يسجّل بانتظام، وهي مؤشر أفضل من اسم كبير على ورق.</p>
<p style="margin:0;line-height:1.9">ولو المباراة قوية، تابع صفحتها: بعد صافرة النهاية نعرض أحداث المباراة والتشكيل والنتيجة النهائية في نفس الصفحة، بدون ما تحتاج تفتح أكثر من رابط.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">أسئلة شائعة عن مواعيد المباريات</h2>
<p style="margin:0 0 6px"><b>المواعيد بتوقيت إيه بالظبط؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">عمود «القاهرة» بتوقيت القاهرة (GMT+2)، وعمود «الرياض» بتوقيت الرياض (GMT+3)، والاثنان ثابتان طول السنة بدون توقيت صيفي.</p>
<p style="margin:0 0 6px"><b>ليه مفيش مواعيد لأكثر من يومين؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">لأن مواعيد الجولات البعيدة تتغيّر كثيرًا، ونفضّل نعرض ما هو مؤكد فعليًا. مواعيد الجولات القادمة موجودة في صفحة كل دوري.</p>
<p style="margin:0 0 6px"><b>المباراة اتأجلت، الصفحة هتتحدّث إمتى؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">مع أول تحديث بعد وصول الموعد الجديد إلينا. الصفحة تُعاد بناؤها على فترات منتظمة خلال اليوم.</p>
<p style="margin:0 0 6px"><b>أقدر أعرف القناة الناقلة لمباراة معيّنة؟</b></p>
<p style="margin:0;line-height:1.9">صفحة <a href="/where-to-watch/">القنوات الناقلة</a> تشرح المنصات الرسمية لكل بطولة، لكن التأكيد النهائي دائمًا من موقع المنصة نفسها في بلدك.</p>
</div>
<div class="panel"><h2 style="margin:0 0 10px;font-size:18px">صفحات مرتبطة</h2>
<p style="margin:0;line-height:2"><a href="/results/">نتائج مباريات اليوم</a> · <a href="/matches/">مركز المباريات</a> · <a href="/live/">المباشر</a> · <a href="/standings/">الترتيب</a> · <a href="/leagues/egyptian-league/">الدوري المصري</a> · <a href="/leagues/saudi-league/">دوري روشن السعودي</a> · <a href="/clubs/al-ahly/">مباريات الأهلي</a> · <a href="/clubs/al-hilal/">مباريات الهلال</a></p></div>'''

    title = "مواعيد مباريات اليوم بتوقيت القاهرة والرياض — Goalzy"
    desc = ("مواعيد مباريات اليوم وغدًا مع وقت انطلاق كل مباراة بتوقيت القاهرة والرياض، "
            "مرتبة حسب البطولة ومربوطة بصفحة كل مباراة.")
    ld = [sports_events(rows[:12], rows[0]["day"] if rows else today),
          faq_ld([("المواعيد بتوقيت إيه بالظبط؟",
                   "عمود القاهرة بتوقيت القاهرة (GMT+2) وعمود الرياض بتوقيت الرياض (GMT+3)، وكلاهما ثابت طول السنة."),
                  ("ليه مفيش مواعيد لأكثر من يومين؟",
                   "لأن مواعيد الجولات البعيدة تتغير كثيرًا؛ نعرض المؤكد فقط، ومواعيد كل دوري في صفحته."),
                  ("المباراة اتأجلت، الصفحة هتتحدّث إمتى؟",
                   "مع أول تحديث بعد وصول الموعد الجديد، لأن الصفحة تُعاد بناؤها على فترات خلال اليوم."),
                  ("أقدر أعرف القناة الناقلة لمباراة معيّنة؟",
                   "صفحة القنوات الناقلة تشرح المنصات الرسمية لكل بطولة، والتأكيد النهائي من موقع المنصة في بلدك.")]),
          breadcrumb([("الرئيسية", "/"), ("مواعيد مباريات اليوم", "/fixtures/")])]
    return shell.page(title, desc, "/fixtures/", main, ld)


# ---------------------------------------------------------------- /clubs/*
def norm(name):
    n = (name or "").replace("النادي ", "").replace("  ", " ").strip()
    return n


def club_matches(days, league_keys, team_name):
    """Every match in the five-day window that involves the club, oldest first."""
    out = []
    for day in sorted(days):
        for r in days[day]:
            if not any(k in r["href"] or k == r["league"] for k in league_keys):
                continue
            if team_name in (norm(r["home"]), norm(r["away"])):
                out.append(dict(r, day=day))
    return _dedupe(out)


def club_league_rows(path, team_href):
    for row in parse_league(path):
        if row["href"] == team_href:
            return row
    return None


def club_table(rows):
    if not rows:
        return ('<p class="meta">لا توجد مباريات للفريق مسجّلة في نافذة التحديث الحالية. '
                'صفحة الدوري فيها جدول المباريات الكامل، وستظهر هنا أول ما يدخل موعد جديد.</p>')
    out = ['<table class="standings"><thead><tr><th>اليوم</th>'
           '<th style="text-align:right">المباراة</th><th>الحالة</th><th>النتيجة / الموعد</th></tr></thead><tbody>']
    for r in rows:
        pill = {"post": "انتهت", "in": "مباشر", "pre": "لم تبدأ"}.get(r["state"], "")
        val = r["score"] if r["state"] in ("post", "in") else (r["time"] + " — القاهرة")
        out.append('<tr><td>%s</td><td style="text-align:right"><a href="%s">%s - %s</a></td>'
                   "<td>%s</td><td><b>%s</b></td></tr>"
                   % (esc(fmt_day(r["day"])), esc(r["href"]), esc(r["home"]), esc(r["away"]),
                      esc(pill), esc(val)))
    out.append("</tbody></table>")
    return "".join(out)


def club_row_html(row, team_name):
    if not row:
        return '<p class="meta">جدول الدوري غير متاح في هذا التحديث.</p>'
    return ('<table class="standings"><thead><tr><th>المركز</th>'
            '<th style="text-align:right">الفريق</th><th>لعب</th><th>فوز</th><th>تعادل</th>'
            "<th>خسارة</th><th>له</th><th>عليه</th><th>الفارق</th><th>النقاط</th></tr></thead><tbody>"
            '<tr><td>%s</td><td class="tm" style="text-align:right"><a href="%s">%s</a></td>'
            "<td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><b>%s</b></td></tr>"
            "</tbody></table>"
            % (esc(row["pos"]), esc(row["href"]), esc(row["team"]), esc(row["played"]),
               esc(row["won"]), esc(row["drawn"]), esc(row["lost"]), esc(row["gf"]),
               esc(row["ga"]), esc(row["gd"]), esc(row["points"])))


def page_club_ahly(shell, days, today, table_rows, league_rows):
    matches = club_matches(days, ["egyptian-league", "الدوري المصري"], "الأهلي")
    upcoming = [m for m in matches if m["state"] == "pre"]
    done = [m for m in matches if m["state"] == "post"]
    row = club_league_rows(os.path.join(ROOT, "leagues", "egyptian-league", "index.html"),
                           "/teams/al-ahly-sc/")
    nteams = len(league_rows)
    pos = row["pos"] if row else ""
    pts = row["points"] if row else ""
    played = row["played"] if row else ""

    lead = ""
    if row:
        lead = ('<p style="margin:0 0 10px;line-height:1.9">آخر تحديث لجدول الدوري يضع الأهلي في المركز <b>%s</b> '
                "برصيد <b>%s</b> نقطة من <b>%s</b> مباراة، والجدول كامل (%d فريقًا) موجود في صفحة "
                '<a href="/leagues/egyptian-league/">الدوري المصري</a>.</p>'
                % (esc(pos), esc(pts), esc(played), nteams))

    main = f'''<div class="crumbs"><a href="/">الرئيسية</a> / <a href="/leagues/egyptian-league/">الدوري المصري</a> / مباريات الأهلي</div>
<h1 style="margin:0 0 14px;font-size:26px;line-height:1.5">مباريات الأهلي: المواعيد والنتائج ومركزه في الدوري المصري</h1>
<div class="panel" style="margin-bottom:16px">
<p style="margin:0 0 10px;line-height:1.9">صفحة واحدة تجمع كل ما يهم متابع الأهلي: مباريات الفريق القادمة ومواعيدها بتوقيت القاهرة، وآخر نتائجه، ومركزه في جدول الدوري المصري بالنقاط والفارق. الصفحة تُبنى من جديد مع كل تحديث للموقع، فالأرقام اللي تشوفها هي آخر ما وصلنا، مش صورة محفوظة من بداية الموسم.</p>
{lead}
<p style="margin:0;line-height:1.9">لو بتدور على تفاصيل مباراة معيّنة، اضغط على اسمها في الجدول. صفحة المباراة فيها النتيجة النهائية وأحداث المباراة، ولو المباراة لسه ما بدأتش هتلاقي فيها الموعد والملعب. ولو المباراة مش موجودة في نافذة التحديث الحالية، هتلاقيها في صفحة الدوري مع بقية الجولة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">مركز الأهلي في جدول الدوري المصري</h2>
{club_row_html(row, "الأهلي")}
<p class="meta" style="margin-top:10px">الأرقام من جدول الدوري كما وصلنا في هذا التحديث: المركز، المباريات الملعوبة، الفوز والتعادل والخسارة، الأهداف له وعليه، الفارق، والنقاط.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">مباريات الأهلي القادمة ونتائجه الأخيرة</h2>
{club_table(matches)}
<p class="meta" style="margin-top:10px">الجدول يعرض المباريات المتاحة في نافذة التحديث (خمسة أيام حول اليوم). المواعيد بتوقيت القاهرة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">إزاي تتابع الأهلي على جولزي</h2>
<p style="margin:0 0 10px;line-height:1.9">في يوم المباراة، ابدأ من <a href="/fixtures/">مواعيد مباريات اليوم</a> لتعرف الساعة بالظبط، وبعد صافرة البداية تابع <a href="/live/">صفحة المباشر</a> للنتيجة الجارية، وبعد النهاية افتح <a href="/results/">النتائج</a> لنتيجة نهائية مرتبة مع بقية مباريات اليوم. ولو المباراة كانت قوية وفيها لقطات مشروعة، صفحة <a href="/summaries/">ملخص المباريات</a> تجمع الملخصات المنشورة.</p>
<p style="margin:0 0 10px;line-height:1.9">ومع كل مباراة يلعبها الأهلي، الترتيب بيتغيّر. لذلك نحدّث جدول الدوري في نفس البناء، ولو حابب تعرف مركز الفريق قبل المباراة وبعدها، صفحة <a href="/standings/">جداول الترتيب</a> هي المكان الأسرع. وللتفاصيل الكاملة للبطولة، من الهدافين إلى نتائج الجولات، صفحة <a href="/leagues/egyptian-league/">الدوري المصري الممتاز</a> فيها كل حاجة في مكان واحد.</p>
<p style="margin:0;line-height:1.9">ولا نعرض بثًا مباشرًا لأي مباراة محمية بحقوق. لو بتدور على القناة الناقلة، صفحة <a href="/where-to-watch/">القنوات الناقلة</a> تشرح المنصات الرسمية، والتأكيد النهائي من موقع المنصة في بلدك.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">حاجات تتابعها مع الأهلي في كل جولة</h2>
<p style="margin:0 0 10px;line-height:1.9">أول رقم يستاهل المتابعة هو عدد المباريات الملعوبة. الفريق في بداية الموسم يلعب أقل، فمقارنته بفريق لعب مباريات أكثر تُضلّلك. الرقم الثاني هو النقاط لكل مباراة: اقسم النقاط على عدد المباريات، وده يوريك المعدل الحقيقي بعيدًا عن رقم النقاط الخام. الرقم الثالث هو الفارق، لأن فارقًا كبيرًا معناه أن الفريق يسجّل بغزارة أو يستقبل قليلًا، وفارقًا قريبًا من الصفر معناه مباريات متكافئة حتى لو النقاط عالية.</p>
<p style="margin:0;line-height:1.9">وبعد كل جولة، افتح <a href="/leagues/egyptian-league/">صفحة الدوري المصري</a> لتشوف الجدول كامل بعد التحديث، وصفحة <a href="/scorers/">الهدافون</a> لتعرف إذا كان أحد لاعبي الفريق يقترب من قمة الهدافين. ولو عايز تشوف نتائج بقية الفرق في نفس الجولة، <a href="/results/">نتائج مباريات اليوم</a> تجمعها بترتيب البطولات.</p>
<p style="margin:0;line-height:1.9">وحاجة أخيرة تستاهل الانتباه: مواعيد المباريات نفسها. الفريق قد يلعب في الدوري ثم في بطولة أخرى في نفس الأسبوع، فمتوقع أن ترى في جدول مبارياته مباريات من أكثر من مسابقة. في الحالة دي ركّز على عمود البطولة في صفحة <a href="/fixtures/">المواعيد</a> قبل ما تحسب الترتيب، لأن ترتيب الدوري لا يتأثر بنتيجة أي مسابقة أخرى.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">إزاي بنحدّث أرقام الأهلي</h2>
<p style="margin:0 0 10px;line-height:1.9">الصفحة ليست محرَّرة يدويًا: تُبنى آليًا من نفس البيانات التي تبني جدول الدوري وصفحات المباريات، ولذلك لن تجد هنا رقمًا يخالف صفحة الدوري في نفس التحديث. نأخذ صف الأهلي من جدول البطولة كما وصل، ونأخذ مبارياته من نافذة المباريات، ونعرضها كما هي بدون تعديل أو تقدير. وإذا لم يصل موعد مباراة قادمة، لا نكتب موعدًا تقديريًا، بل نترك مكانه للبيانات القادمة.</p>
<p style="margin:0;line-height:1.9">هذا يعني أيضًا أن الصفحة تتغيّر تلقائيًا بعد كل جولة: النقاط والمركز والفارق يتحركون مع الجدول، والمباريات القديمة تخرج من نافذة العرض بعد أيام، وتحلّ محلها المباريات القادمة. ولو لاحظت رقمًا غريبًا، راجع صفحة الدوري أولًا، لأنها المصدر المباشر للجدول، ثم صفحة المباراة للتفاصيل.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">الدوري المصري: إزاي تقرا الجدول</h2>
<p style="margin:0 0 10px;line-height:1.9">جدول الدوري المصري يعرض {nteams} فريقًا، وكل فريق يلعب مباراة واحدة ضد كل منافس في الدور الأول، ثم يلتقي الجميع مرة أخرى في الدور الثاني. النقاط هي الفيصل: ٣ نقاط للفوز، نقطة للتعادل، ولا شيء للخسارة. ولو تساوى فريقان في النقاط، يُنظر إلى فارق الأهداف أولًا، ثم الأهداف المسجّلة، ثم النتائج المباشرة بينهما حسب لائحة المسابقة.</p>
<p style="margin:0;line-height:1.9">الفارق في الجدول هو الأهداف له ناقص الأهداف عليه، وتراه في عمود «الفارق» بإشارة موجبة أو سالبة. فريق بفارق كبير لكن بنقاط قليلة يعني أنه يسجّل كثيرًا ويستقبل أكثر، أو أن مبارياته قليلة العدد. وعشان كده نعرض عدد المباريات الملعوبة جنب كل فريق: مقارنة فريقين بلعب مختلف لا تعني شيئًا.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">أسئلة شائعة عن مباريات الأهلي</h2>
<p style="margin:0 0 6px"><b>مباراة الأهلي الجاية إمتى؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">الموعد يظهر في جدول «مباريات الأهلي القادمة» في أعلى الصفحة بحالة «لم تبدأ». لو الجدول فاضي، فمعناه أن موعد المباراة القادمة لم يصلنا في هذا التحديث بعد.</p>
<p style="margin:0 0 6px"><b>النتيجة هنا نهائية؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">النتيجة المكتوب جانبها «انتهت» نهائية. أما «مباشر» فقابلة للتغيير حتى صافرة النهاية، وستُحدَّث في البناء التالي.</p>
<p style="margin:0 0 6px"><b>ليه مركز الأهلي مختلف عن جدول شفته في مكان تاني؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">لأن الجداول تُحدَّث في أوقات مختلفة. جدولنا يُبنى من جديد مع كل تحديث للموقع، وصفحة الدوري هي المرجع عند أي تعارض.</p>
<p style="margin:0 0 6px"><b>هل بتعرضوا تشكيل الأهلي قبل المباراة؟</b></p>
<p style="margin:0;line-height:1.9">نعرض التشكيل في صفحة المباراة عندما يُعلن رسميًا فقط. لا ننشر تشكيلًا متوقعًا أو مُخمَّنًا.</p>
</div>
<div class="panel"><h2 style="margin:0 0 10px;font-size:18px">صفحات مرتبطة</h2>
<p style="margin:0;line-height:2"><a href="/leagues/egyptian-league/">الدوري المصري الممتاز</a> · <a href="/fixtures/">مواعيد مباريات اليوم</a> · <a href="/results/">نتائج مباريات اليوم</a> · <a href="/standings/">الترتيب</a> · <a href="/scorers/">الهدافون</a> · <a href="/clubs/al-hilal/">مباريات الهلال</a> · <a href="/matches/">مركز المباريات</a></p></div>'''

    title = "مباريات الأهلي: المواعيد والنتائج وترتيب الدوري المصري — Goalzy"
    desc = ("مباريات الأهلي القادمة ومواعيدها بتوقيت القاهرة، وآخر نتائجه، ومركزه في جدول "
            "الدوري المصري بالنقاط والفارق، تُحدَّث مع كل بناء.")
    ld = [sports_events([m for m in matches if m["href"].startswith("/matches/") or m["href"].startswith("/reports/")][:8],
                        upcoming[0]["day"] if upcoming else today),
          faq_ld([("مباراة الأهلي الجاية إمتى؟",
                   "الموعد يظهر في جدول مباريات الأهلي القادمة بحالة «لم تبدأ»؛ ولو الجدول فاضي فموعد المباراة القادمة لم يصل في هذا التحديث."),
                  ("النتيجة هنا نهائية؟",
                   "النتيجة المكتوب جانبها «انتهت» نهائية، و«مباشر» قابلة للتغيير حتى صافرة النهاية."),
                  ("ليه مركز الأهلي مختلف عن جدول في مكان تاني؟",
                   "لأن الجداول تُحدَّث في أوقات مختلفة؛ جدولنا يُبنى مع كل تحديث وصفحة الدوري هي المرجع."),
                  ("هل بتعرضوا تشكيل الأهلي قبل المباراة؟",
                   "نعرض التشكيل في صفحة المباراة عندما يُعلن رسميًا فقط، ولا ننشر تشكيلًا متوقعًا.")]),
          breadcrumb([("الرئيسية", "/"), ("الدوري المصري", "/leagues/egyptian-league/"),
                      ("مباريات الأهلي", "/clubs/al-ahly/")])]
    return shell.page(title, desc, "/clubs/al-ahly/", main, ld)


def page_club_hilal(shell, days, today, table_rows, league_rows):
    matches = club_matches(days, ["saudi-league", "ksa.1", "دوري روشن", "الدوري السعودي"], "الهلال")
    upcoming = [m for m in matches if m["state"] == "pre"]
    row = club_league_rows(os.path.join(ROOT, "leagues", "saudi-league", "index.html"),
                           "/teams/al-hilal/")
    nteams = len(league_rows)
    lead = ""
    if row:
        lead = ('<p style="margin:0 0 10px;line-height:1.9">حسب آخر تحديث لجدول دوري روشن السعودي، الهلال في المركز '
                '<b>%s</b> برصيد <b>%s</b> نقطة بعد <b>%s</b> مباراة، وسجّل <b>%s</b> هدفًا واستقبل <b>%s</b>. '
                'الجدول الكامل (%d فريقًا) في صفحة <a href="/leagues/saudi-league/">دوري روشن السعودي</a>.</p>'
                % (esc(row["pos"]), esc(row["points"]), esc(row["played"]),
                   esc(row["gf"]), esc(row["ga"]), nteams))

    main = f'''<div class="crumbs"><a href="/">الرئيسية</a> / <a href="/leagues/saudi-league/">دوري روشن السعودي</a> / مباريات الهلال</div>
<h1 style="margin:0 0 14px;font-size:26px;line-height:1.5">مباريات الهلال: المواعيد والنتائج ومركزه في دوري روشن</h1>
<div class="panel" style="margin-bottom:16px">
<p style="margin:0 0 10px;line-height:1.9">كل ما يخص الهلال في صفحة واحدة: مبارياته القادمة ومواعيدها بتوقيت القاهرة والرياض، وآخر نتائجه، ومركزه في جدول دوري روشن السعودي بأرقامه كاملة. الصفحة تُعاد بناؤها مع كل تحديث للموقع، فالمركز والنقاط اللي تشوفها هي آخر ما وصلنا من بيانات، وليست أرقامًا محفوظة من جولة قديمة.</p>
{lead}
<p style="margin:0;line-height:1.9">اضغط على اسم أي مباراة في الجدول لتفتح صفحتها: النتيجة النهائية، أحداث المباراة، والتشكيل عندما يُعلن رسميًا. ولو المباراة لسه ما بدأتش، صفحة المباراة تعرض الموعد والملعب. المباريات خارج نافذة التحديث موجودة في صفحة الدوري مع بقية الجولة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">مركز الهلال في جدول دوري روشن</h2>
{club_row_html(row, "الهلال")}
<p class="meta" style="margin-top:10px">المركز، المباريات الملعوبة، الفوز والتعادل والخسارة، الأهداف له وعليه، الفارق، والنقاط — كما وصلتنا في هذا التحديث.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">مباريات الهلال القادمة ونتائجه الأخيرة</h2>
{club_table(matches)}
<p class="meta" style="margin-top:10px">نافذة التحديث تغطي خمسة أيام حول اليوم. المواعيد بتوقيت القاهرة، والرياض متقدّمة ساعة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">يوم مباراة الهلال: خطة المتابعة</h2>
<p style="margin:0 0 10px;line-height:1.9">ابدأ بـ<a href="/fixtures/">مواعيد مباريات اليوم</a> لتعرف ساعة الانطلاق بتوقيتك، ولو المباراة بعد ساعة أو ساعتين تقدر تشوف ترتيب الفريقين في <a href="/standings/">جدول الترتيب</a> قبل الانطلاق. أثناء اللعب، <a href="/live/">صفحة المباشر</a> تعرض النتيجة الجارية، وبعد صافرة النهاية انتقل إلى <a href="/results/">النتائج</a> لتشوف النتيجة النهائية في سياق مباريات اليوم كلها.</p>
<p style="margin:0;line-height:1.9">ولو فاتتك المباراة، صفحة <a href="/summaries/">ملخص المباريات</a> تجمع الملخصات المنشورة عندنا. ونكرّر دائمًا: لا بث مباشر ولا لقطات من بث محمي بحقوق، فقط الأرقام والنصوص والملخصات التي نملك حق نشرها.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">قبل ما تحكم على موسم الهلال</h2>
<p style="margin:0 0 10px;line-height:1.9">الجدول لا يقول كل حاجة، لكنه يقول أشياء مهمة لو قريته صح. أولًا، عدد المباريات: فريق في الجولة العاشرة لا يقارن بفريق في الجولة الخامسة عشرة، حتى لو النقاط متقاربة. ثانيًا، الفارق: فريق بفارق أهداف كبير غالبًا يخلق فرصًا أكثر ويستقبل أقل، وفريقي بفارق قريب من الصفر يعيش على مباريات متكافئة. ثالثًا، النقاط لكل مباراة، وهي الرقم الأنسب للمقارنة بين فريقين لعبا عددًا مختلفًا من المباريات.</p>
<p style="margin:0;line-height:1.9">ولا نعرض جدول المباريات على أرضه وخارجها في هذه الصفحة. لو محتاج التقسيم الكامل، صفحة <a href="/leagues/saudi-league/">دوري روشن</a> فيها نتائج الجولات والمباريات القادمة، وصفحة <a href="/standings/">جداول الترتيب</a> تجمع جداول البطولات في مكان واحد.</p>
<p style="margin:0;line-height:1.9">ولاحظ كذلك أن جدول مباريات الهلال قد يجمع مباريات من أكثر من مسابقة في نفس الأسبوع. لو لقيت مباراة في جدول الفريق مش في الدوري، دي غالبًا مباراة في بطولة أخرى، ونتيجتها لا تدخل في حساب نقاط دوري روشن. عشان كده بنعرض اسم البطولة في جدول المواعيد، وتقدر تتحقق من الترتيب من صفحة الدوري فقط.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">مصادر أرقام الهلال وإزاي تتحقق منها</h2>
<p style="margin:0 0 10px;line-height:1.9">كل رقم في هذه الصفحة يخرج من نفس البناء الذي ينتج جدول الدوري وصفحات المباريات، فلا يوجد إدخال يدوي ولا تقدير. نأخذ صف الهلال من جدول البطولة كما وصل من مزوّد البيانات، ونأخذ مبارياته من نافذة المباريات المتاحة، ونعرض الاثنين في جدولين منفصلين عشان ما تخلطش بين ترتيب الفريق ونتائجه. ولو لم يصل موعد المباراة القادمة، نتركه للبيانات ولا نكتب تاريخًا من عندنا.</p>
<p style="margin:0;line-height:1.9">التحقق سهل: افتح <a href="/leagues/saudi-league/">صفحة الدوري</a> في نفس التحديث وقارن صف الهلال؛ لو لقيت اختلافًا فالصفحة التابعة للدوري هي المرجع لأنها تُبنى مباشرة من الجدول. ولو الاختلاف في نتيجة مباراة، فصفحة المباراة هي المرجع لأنها تحمل أحداث المباراة نفسها. ونحدّث الصفحة بعد كل جولة، فالمباريات القديمة تخرج من الجدول تدريجيًا وتحل مكانها المباريات القادمة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">دوري روشن السعودي: إزاي تقرا الأرقام</h2>
<p style="margin:0 0 10px;line-height:1.9">الجدول السعودي يعرض {nteams} فريقًا، وكل فريق يلعب ضد الآخرين ذهابًا وإيابًا على مدار الموسم. عمود «لعب» هو عدد المباريات التي خاضها الفريق فعلًا، وهو أهم عمود عند المقارنة: فريق بـ٣٠ نقطة من ١٢ مباراة أفضل من فريق بـ٣١ نقطة من ١٥ مباراة، لأن الثاني لعب أكثر ونجمعه أقل لكل مباراة.</p>
<p style="margin:0 0 10px;line-height:1.9">عمود «الفارق» هو الأهداف له ناقص الأهداف عليه، وهو أول معيار فاصل عند تساوي النقاط، وبعده الأهداف المسجّلة. لذلك فريق يسجّل كثيرًا ويستقبل قليلًا يبقى في مركز أعلى حتى لو تعادل في النقاط مع منافسه. ونحن نعرض الأرقام كما هي من مزوّد البيانات بدون تعديل، عشان تقدر تقارن بينها وبين أي مصدر آخر.</p>
<p style="margin:0;line-height:1.9">ولو حابب تعرف من يسجّل له الفريق، صفحة <a href="/scorers/">الهدافون</a> فيها قائمة الهدافين وصنّاع الأهداف لكل بطولة، وصفحة <a href="/leagues/saudi-league/">دوري روشن</a> فيها نتائج الجولات ومباريات الجولة القادمة.</p>
</div>
<div class="panel" style="margin-bottom:16px"><h2 style="margin:0 0 10px;font-size:18px">أسئلة شائعة عن مباريات الهلال</h2>
<p style="margin:0 0 6px"><b>مباراة الهلال القادمة إمتى؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">تظهر في جدول «مباريات الهلال القادمة» بحالة «لم تبدأ»، مع الوقت بتوقيت القاهرة. لو الجدول فاضي فموعد المباراة القادمة لم يصلنا في هذا التحديث بعد.</p>
<p style="margin:0 0 6px"><b>الهلال بيلعب في أي بطولة؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">الدوري المحلي هو دوري روشن السعودي، وصفحته عندنا هي المرجع لجدول البطولة. أما البطولات القارية والمحلية الأخرى فتظهر مبارياتها في نفس صفحة المباريات عندما تكون بياناتها متاحة.</p>
<p style="margin:0 0 6px"><b>النتيجة بتتحدّث أثناء المباراة؟</b></p>
<p style="margin:0 0 12px;line-height:1.9">الصفحة تُعاد بناؤها على فترات، والنتيجة الجارية تظهر بحالة «مباشر». التحديث ليس لحظيًا بالثانية، فانتظر البناء التالي بعد أي هدف.</p>
<p style="margin:0 0 6px"><b>ليه مفيش تشكيل قبل المباراة؟</b></p>
<p style="margin:0;line-height:1.9">لأننا لا ننشر تشكيلًا تخمينيًا. التشكيل يظهر في صفحة المباراة بعد إعلانه رسميًا فقط.</p>
</div>
<div class="panel"><h2 style="margin:0 0 10px;font-size:18px">صفحات مرتبطة</h2>
<p style="margin:0;line-height:2"><a href="/leagues/saudi-league/">دوري روشن السعودي</a> · <a href="/fixtures/">مواعيد مباريات اليوم</a> · <a href="/results/">نتائج مباريات اليوم</a> · <a href="/standings/">الترتيب</a> · <a href="/scorers/">الهدافون</a> · <a href="/clubs/al-ahly/">مباريات الأهلي</a> · <a href="/matches/">مركز المباريات</a></p></div>'''

    title = "مباريات الهلال: المواعيد والنتائج وترتيب دوري روشن — Goalzy"
    desc = ("مباريات الهلال القادمة ومواعيدها بتوقيت القاهرة والرياض، وآخر نتائجه، ومركزه في "
            "جدول دوري روشن السعودي بالنقاط والفارق، تُحدَّث مع كل بناء.")
    ld = [sports_events([m for m in matches if m["href"].startswith("/matches/") or m["href"].startswith("/reports/")][:8],
                        upcoming[0]["day"] if upcoming else today),
          faq_ld([("مباراة الهلال القادمة إمتى؟",
                   "تظهر في جدول مباريات الهلال القادمة بحالة «لم تبدأ» مع الوقت بتوقيت القاهرة؛ ولو الجدول فاضي فالموعد لم يصل بعد."),
                  ("الهلال بيلعب في أي بطولة؟",
                   "الدوري المحلي هو دوري روشن السعودي وصفحته عندنا هي المرجع، ومباريات البطولات الأخرى تظهر عندما تتوفر بياناتها."),
                  ("النتيجة بتتحدّث أثناء المباراة؟",
                   "الصفحة تُعاد بناؤها على فترات وتظهر النتيجة الجارية بحالة «مباشر»، والتحديث ليس لحظيًا بالثانية."),
                  ("ليه مفيش تشكيل قبل المباراة؟",
                   "لأننا لا ننشر تشكيلًا تخمينيًا؛ التشكيل يظهر بعد إعلانه رسميًا فقط.")]),
          breadcrumb([("الرئيسية", "/"), ("دوري روشن السعودي", "/leagues/saudi-league/"),
                      ("مباريات الهلال", "/clubs/al-hilal/")])]
    return shell.page(title, desc, "/clubs/al-hilal/", main, ld)


# ---------------------------------------------------------------- site wiring
NAV_ANCHOR = re.compile(r'(<a href="/matches/"[^>]*>مباريات اليوم</a>)')
NAV_ADD = '<a href="/fixtures/">المواعيد</a><a href="/results/">النتائج</a>'


def wire_nav():
    changed = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if os.path.basename(dirpath) == "en" or os.sep + "en" + os.sep in dirpath + os.sep:
            continue
        for name in filenames:
            if not name.endswith(".html"):
                continue
            p = os.path.join(dirpath, name)
            with open(p, encoding="utf-8") as fh:
                h = fh.read()
            if 'href="/results/"' in h and 'href="/fixtures/"' in h:
                continue
            new = NAV_ANCHOR.sub(lambda m: m.group(1) + NAV_ADD, h, count=1)
            if new != h:
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(new)
                changed += 1
    return changed


HOME_BLOCK = '''<div class="panel" style="margin:16px 0"><h2 style="margin:0 0 10px;font-size:18px">النتائج والمواعيد</h2>
<p style="margin:0 0 8px;line-height:1.9">صفحتان مختصرتان لكل ما يخص اليوم: <a href="/fixtures/">مواعيد مباريات اليوم</a> بتوقيت القاهرة والرياض، و<a href="/results/">نتائج مباريات اليوم</a> مرتبة حسب البطولة.</p>
<p style="margin:0;line-height:2"><a href="/clubs/al-ahly/">مباريات الأهلي</a> · <a href="/clubs/al-hilal/">مباريات الهلال</a> · <a href="/standings/">الترتيب</a> · <a href="/scorers/">الهدافون</a> · <a href="/leagues/">كل الدوريات</a></p></div>'''


def wire_home():
    p = os.path.join(ROOT, "index.html")
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8") as fh:
        h = fh.read()
    if 'href="/fixtures/"' in h and "النتائج والمواعيد" in h:
        return False
    if "</main>" not in h:
        return False
    h = h.replace("</main>", HOME_BLOCK + "</main>", 1)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(h)
    return True


def wire_sitemap(today):
    p = os.path.join(ROOT, "sitemap.xml")
    if not os.path.isfile(p):
        return 0
    with open(p, encoding="utf-8") as fh:
        x = fh.read()
    add = []
    for path, pri, freq in (("/fixtures/", "0.9", "hourly"), ("/results/", "0.9", "hourly"),
                            ("/clubs/al-ahly/", "0.7", "daily"), ("/clubs/al-hilal/", "0.7", "daily")):
        loc = BASE + path
        if "<loc>%s</loc>" % loc in x:
            continue
        add.append("<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq>"
                   "<priority>%s</priority></url>" % (loc, today, freq, pri))
    if add:
        x = x.replace("</urlset>", "\n".join(add) + "\n</urlset>")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(x)
    return len(add)


def main():
    hub = os.path.join(ROOT, "matches", "index.html")
    if not os.path.isfile(hub):
        print("seo_pages: no matches hub, nothing to do")
        return
    with open(hub, encoding="utf-8") as fh:
        hub_html = fh.read()
    m = re.search(r'id="mc" data-day="([\d-]+)"', hub_html)
    today = m.group(1) if m else datetime.now().strftime("%Y-%m-%d")
    days = parse_hub(hub)
    shell = Shell(hub)
    eg = parse_league(os.path.join(ROOT, "leagues", "egyptian-league", "index.html"))
    sa = parse_league(os.path.join(ROOT, "leagues", "saudi-league", "index.html"))
    eg_fx = league_fixtures(os.path.join(ROOT, "leagues", "egyptian-league", "index.html"))
    sa_fx = league_fixtures(os.path.join(ROOT, "leagues", "saudi-league", "index.html"))

    pages = [("results", page_results(shell, days, today)),
             ("fixtures", page_fixtures(shell, days, today)),
             (os.path.join("clubs", "al-ahly"), page_club_ahly(shell, days, today, eg, eg)),
             (os.path.join("clubs", "al-hilal"), page_club_hilal(shell, days, today, sa, sa))]
    for rel, text in pages:
        write_page(rel, text)
    navs = wire_nav()
    home = wire_home()
    urls = wire_sitemap(today)
    print("seo_pages: today=%s days=%s | wrote 4 pages | nav patched %d | home block %s | sitemap +%d"
          % (today, len(days), navs, home, urls))


if __name__ == "__main__":
    main()
