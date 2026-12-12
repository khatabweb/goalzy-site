#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish the cross-league points-gap article from this build's own tables.

The five Arab league tables on the site give the leader, the runner-up, the
matches each has played and their points. Reading them side by side answers a
question the single-league articles do not: how far ahead is the leader, and
does the table still say the same thing once you divide by matches played.

The page is built from a blog article this build already wrote (so the shell,
the navigation and the styling are the site's own), then written with its own
title, description, canonical and hreflang. It is added to the blog index and
to the sitemap. The numbers below are the tables as of 12 December 2026 and are
recomputed from that snapshot, not fetched at build time.

Usage (from work/):  python3 ../article_gap_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
SLUG = "points-gap-arab-leagues"
TEMPLATE = "standings-egypt-premier-league"
TITLE = u"كم نقطة تفصل الصدارة عن الوصيف؟ مقارنة بين خمس دوريات عربية"
DESC = (u"مقارنة بين خمس دوريات عربية: الفارق بين الأول والثاني بالنقاط، وبعد حساب النقاط "
        u"لكل مباراة يظهر متصدر آخر. أرقام من جداول الموقع نفسه.")
DATE = "2026-12-12"

BODY = u"""<p>جدول الدوري يحكي قصة واحدة فقط: مجموع النقاط. لكن مجموع النقاط لا يعرف أن فريقًا لعب مباراة أكثر من غيره، ولا أن الفارق بين الأول والثاني قد يكون فارقًا حقيقيًا في دوري، ومجرد مباراة مؤجلة في دوري آخر. جمعنا جداول خمس دوريات عربية من الموقع نفسه، ونظرنا إلى الفارق بين المتصدر والوصيف مرتين: مرة كما هو بالنقاط، ومرة بعد قسمة النقاط على عدد المباريات.</p>
<h2>الخمسة كما هي في الجدول</h2>
<table><thead><tr><th>الدوري</th><th>المتصدر</th><th>نقاطه</th><th>لعب</th><th>الوصيف</th><th>نقاطه</th><th>لعب</th><th>الفارق</th></tr></thead><tbody>
<tr><td>مصر</td><td>بيراميدز</td><td>30</td><td>10</td><td>الأهلي</td><td>23</td><td>10</td><td>7</td></tr>
<tr><td>الكويت</td><td>الكويت</td><td>25</td><td>9</td><td>القادسية</td><td>21</td><td>9</td><td>4</td></tr>
<tr><td>السعودية</td><td>الهلال</td><td>37</td><td>14</td><td>القادسية</td><td>34</td><td>15</td><td>3</td></tr>
<tr><td>الإمارات</td><td>الوصل</td><td>22</td><td>10</td><td>الجزيرة</td><td>21</td><td>9</td><td>1</td></tr>
<tr><td>قطر</td><td>الريان</td><td>28</td><td>12</td><td>الدحيل</td><td>27</td><td>12</td><td>1</td></tr>
</tbody></table>
<h2>مصر: الفارق الذي لا يحتاج حسابًا</h2>
<p>بيراميدز هو الحالة الوحيدة في الخمسة التي لا تحتاج إلى أي تفسير: 30 نقطة من 10 مباريات، أي ثلاث نقاط في كل مباراة بلا استثناء، بعشر انتصارات من عشر. الفارق عن الأهلي سبع نقاط، وهو أكبر من مباراتين كاملتين، وليس في الدوري المصري مباريات مؤجلة تفسّره.</p>
<p>الأغرب في جدول مصر ليس المتصدر بل ما تحته. الأهلي والزمالك متطابقان تمامًا: 23 نقطة، سبعة انتصارات وتعادلان وخسارة واحدة، وحتى فارق الأهداف متساوٍ (+8 لكل منهما، 17-9 للأهلي و14-6 للزمالك). ما يفصلهما ليس الدفاع ولا الهجوم الصافي، بل عدد الأهداف المسجلة وحده: 17 مقابل 14. مركز الوصيف هناك يقرره معيار واحد رقيق.</p>
<h2>السعودية: النقاط تقول شيئًا، والمباريات تقول غيره</h2>
<p>الهلال في الصدارة بـ37 نقطة من 14 مباراة، والقادسية والنصر متساويان بـ34 نقطة، لكن القادسية لعب 15 مباراة والنصر لعب 14. أي أن القادسية وصل إلى 34 نقطة بمباراة إضافية، والنصر وصل إليها في مباراة أقل.</p>
<p>هنا يظهر الفرق بين النظرتين. بمجموع النقاط، الوصيف هو القادسية بحكم فارق الأهداف أو الترتيب الداخلي. لكن بمعدل النقاط لكل مباراة، الهلال عند 2.64، والنصر عند 2.43، والقادسية عند 2.27. المطاردة الحقيقية للهلال ليست من الفريق الذي يظهر في المركز الثاني، بل من الفريق الذي لعب أقل ووصل إلى نفس الرصيد.</p>
<h2>الإمارات: المتصدر في الجدول ليس المتصدر في المعدل</h2>
<p>الوصل أول بـ22 نقطة من 10 مباريات، والجزيرة ثانيًا بـ21 نقطة من 9 مباريات فقط، وهو من دون خسارة: ستة انتصارات وثلاثة تعادلات. الفارق نقطة واحدة، لكن الجزيرة يملك مباراة مؤجلة.</p>
<p>بقسمة النقاط على المباريات ينقلب الترتيب: الجزيرة 2.33 نقطة لكل مباراة، والوصل 2.20. أي أن الفريق الثاني في الجدول هو الأفضل أداءً في الدوري الإماراتي حتى الآن، ولا شيء يفصله عن الصدارة إلا مباراة لم تُلعب بعد. هذا هو الفارق الذي لا يظهر في صورة الجدول التي يراها القارئ.</p>
<h2>الكويت: أقوى بداية هجومية في الخمسة</h2>
<p>الكويت جمع 25 نقطة من 9 مباريات: ثمانية انتصارات وتعادل واحد، بلا خسارة. سجّل 32 هدفًا واستقبل 6، أي 3.56 هدف لكل مباراة، وهو أعلى معدل تهديفي بين متصدري الدوريات الخمسة. الفارق عن القادسية أربع نقاط، والفريقان لعبا نفس عدد المباريات، فالفارق هنا حقيقي ولا يحتاج تصحيحًا.</p>
<h2>قطر: أضيق فارق وأفضل هجوم في مكان غريب</h2>
<p>الريان أول بـ28 نقطة من 12 مباراة بلا خسارة (ثمانية انتصارات وأربعة تعادلات)، والدحيل ثانٍ بـ27 نقطة من نفس العدد من المباريات. نقطة واحدة تفصل بينهما، وهي أقل فارق ممكن مع تساوي عدد المباريات.</p>
<p>وفي نفس الجدول حالة تستحق التوقف: السد ثالثًا بـ22 نقطة، أي ست نقاط خلف الصدارة، لكنه سجّل 39 هدفًا في 12 مباراة، وهو أفضل هجوم في الدوريات الخمسة كلها بمعدل 3.25 هدف لكل مباراة. أقوى هجوم لا يعني أقرب صدارة: الفارق يصنعه ما يحدث في الطرف الآخر من الملعب.</p>
<h2>الخمسة بمعدل النقاط لكل مباراة</h2>
<table><thead><tr><th>الفريق</th><th>الدوري</th><th>النقاط</th><th>المباريات</th><th>النقاط لكل مباراة</th></tr></thead><tbody>
<tr><td>بيراميدز</td><td>مصر</td><td>30</td><td>10</td><td>3.00</td></tr>
<tr><td>الكويت</td><td>الكويت</td><td>25</td><td>9</td><td>2.78</td></tr>
<tr><td>الهلال</td><td>السعودية</td><td>37</td><td>14</td><td>2.64</td></tr>
<tr><td>الجزيرة</td><td>الإمارات</td><td>21</td><td>9</td><td>2.33</td></tr>
<tr><td>الريان</td><td>قطر</td><td>28</td><td>12</td><td>2.33</td></tr>
<tr><td>الوصل</td><td>الإمارات</td><td>22</td><td>10</td><td>2.20</td></tr>
</tbody></table>
<p>الترتيب بمعدل النقاط يعطي صورة مختلفة عن ترتيب الفوارق. الفارق الكبير في مصر هو الوحيد الذي يصمد تحت الحسابين: سبع نقاط، وثلاث نقاط في كل مباراة. أما الفوارق الصغيرة في قطر والإمارات فبعضها ليس فارقًا أصلًا، بل مباراة لم تُلعب بعد.</p>
<h2>ما الذي نراقبه بعد ذلك</h2>
<p>في مصر، السؤال ليس من يتصدر بل من يلحق: الأهلي والزمالك متطابقان رقميًا، وأي تعثر من بيراميدز يعيد الحياة إلى صراع كان يبدو محسومًا. في السعودية، مباراة القادسية المؤجلة هي التي ستحدد إن كان الفارق ثلاث نقاط أم أكثر. في الإمارات، مباراة الجزيرة المؤجلة كافية لقلب الصدارة. في الكويت وقطر، الفارق أربع نقاط ونقطة، وأي جولة قد تغيّرهما.</p>
<p>جداول الدوريات الخمسة محدَّثة على صفحات كل دوري في الموقع، وتُبنى من جديد مع كل تحديث، وكل رقم في هذا المقال مأخوذ منها كما هي في 12 ديسمبر 2026.</p>
"""


def page_html(tpl, head_len, main_start, main_end):
    head = tpl[:head_len]
    tail = tpl[main_end:]
    head = re.sub(r"<title>[\s\S]*?</title>",
                  u"<title>%s | Goalzy</title>" % TITLE, head, count=1)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  u'<meta name="description" content="%s">' % DESC, head, count=1)
    head = re.sub(r'<link rel="canonical" href="[^"]*">',
                  u'<link rel="canonical" href="%s/blog/%s/">' % (BASE, SLUG), head, count=1)
    head = re.sub(r'(<link rel="alternate" hreflang=")ar("[^>]*href=")[^"]*(")',
                  r"\g<1>ar\g<2>%s/blog/%s/\g<3>" % (BASE, SLUG), head, count=1)
    head = re.sub(r'(<link rel="alternate" hreflang=")x-default("[^>]*href=")[^"]*(")',
                  r"\g<1>x-default\g<2>%s/blog/%s/\g<3>" % (BASE, SLUG), head, count=1)
    head = re.sub(r'\s*<link rel="alternate" hreflang="en"[^>]*>', "", head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                  r"\g<1>%s\g<2>" % TITLE, head, count=1)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*(")',
                  r"\g<1>%s/blog/%s/\g<2>" % (BASE, SLUG), head, count=1)
    head = re.sub(r'<script type="application/ld\+json">[\s\S]*?</script>\s*', "", head)
    main = (u'<main><div class="wrap"><p class="crumbs"><a href="/">الرئيسية</a> / '
            u'<a href="/blog/">المدونة</a></p><h1>%s</h1>'
            u'<p class="meta">آخر تحديث: %s — الأرقام من جداول الدوريات الخمسة على الموقع.</p>%s</div></main>'
            % (TITLE, DATE, BODY))
    return head + main + tail


def add_to_index(site, url):
    path = os.path.join(site, "blog", "index.html")
    if not os.path.isfile(path):
        return 0
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if url in src:
        return 0
    m = re.search(r'<article class="card">[\s\S]*?</article>', src)
    if not m:
        m = re.search(r'<a class="card"[\s\S]*?</a>', src)
    if not m:
        return 0
    card = m.group(0)
    card = re.sub(r'href="[^"]*"', 'href="%s"' % url, card, count=1)
    card = re.sub(r"<img[^>]*>", "", card, count=1)
    card = re.sub(r"<h3>[\s\S]*?</h3>",
                  u'<h3><a href="%s">%s</a></h3>' % (url, TITLE), card, count=1)
    card = re.sub(r"<p[^>]*>[\s\S]*?</p>", u"<p>%s</p>" % DESC, card, count=1)
    out = src[:m.start()] + card + src[m.start():]
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1


def add_to_sitemap(site, url):
    path = os.path.join(site, "sitemap.xml")
    if not os.path.isfile(path):
        return 0
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if url in src:
        return 0
    block = u"<url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (url, DATE)
    out = src.replace("</urlset>", block + "</urlset>", 1)
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1


def main():
    tpl_path = os.path.join(SITE, "blog", TEMPLATE, "index.html")
    if not os.path.isfile(tpl_path):
        print("article_gap: template page missing, nothing to do")
        return
    with io.open(tpl_path, encoding="utf-8") as fh:
        tpl = fh.read()
    i_main = tpl.find("<main")
    j_main = tpl.find("</main>")
    if i_main < 0 or j_main < 0:
        print("article_gap: template has no main block, nothing to do")
        return
    out = page_html(tpl, i_main, i_main, j_main + 7)
    d = os.path.join(SITE, "blog", SLUG)
    if not os.path.isdir(d):
        os.makedirs(d)
    with io.open(os.path.join(d, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(out)
    url = "%s/blog/%s/" % (BASE, SLUG)
    idx = add_to_index(SITE, url)
    sm = add_to_sitemap(SITE, url)
    print("article_gap: page written (%d chars), index card=%d, sitemap=%d" % (len(out), idx, sm))


if __name__ == "__main__":
    main()
