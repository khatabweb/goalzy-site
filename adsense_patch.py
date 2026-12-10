# -*- coding: utf-8 -*-
"""Goalzy: AdSense readiness patch (runs on the built site/ directory).

Creates real policy pages (privacy, terms, cookies, contact) in Arabic and English,
links them in the footer of every page, removes the "no ads" claim from the meta
descriptions, repairs the garbled English footer paragraph, and adds the policy
pages to sitemap.xml.

Runs after the build and before the Cloudflare Pages deploy.
"""
import os
import re
import sys
import glob
import hashlib
import unicodedata
from urllib.parse import unquote

BASE = "https://goalzy.kw4s.com"
SITE = "site"
TPL_AR = os.path.join(SITE, "about", "index.html")
TPL_EN = os.path.join(SITE, "en", "about", "index.html")

EMAIL = "kw4s.com@gmail.com"
WHATSAPP = "+966543861163"
WA_LINK = "https://wa.me/966543861163"
DATE_AR = u"7 ديسمبر 2026"
DATE_EN = u"7 December 2026"

GOOGLE_ADS_SETTINGS = "https://www.google.com/settings/ads"
ABOUT_ADS = "https://www.aboutads.info/choices/"
GOOGLE_PARTNER_DATA = "https://policies.google.com/technologies/partner-sites"
GOOGLE_PRIVACY = "https://policies.google.com/privacy"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


# ---------------------------------------------------------------- page builder

def build_page(tpl, title, desc, url, body_html, lang, pair_url):
    t = tpl
    t = re.sub(r"<title>.*?</title>", lambda m: "<title>" + esc(title) + "</title>",
               t, count=1, flags=re.S)
    t = re.sub(r'<meta name="description" content="[^"]*">',
               lambda m: '<meta name="description" content="' + esc(desc) + '">',
               t, count=1)
    t = re.sub(r'<link rel="canonical" href="[^"]*">',
               lambda m: '<link rel="canonical" href="' + url + '">', t, count=1)
    t = re.sub(r'<meta property="og:title" content="[^"]*">',
               lambda m: '<meta property="og:title" content="' + esc(title) + '">',
               t, count=1)
    t = re.sub(r'<meta property="og:description" content="[^"]*">',
               lambda m: '<meta property="og:description" content="' + esc(desc) + '">',
               t, count=1)
    t = re.sub(r'<meta property="og:url" content="[^"]*">',
               lambda m: '<meta property="og:url" content="' + url + '">', t, count=1)
    # policy pages must be indexable
    t = re.sub(r'<meta name="robots"[^>]*>', "", t)
    # hreflang pair for the new page instead of the template's about-page pair
    t = re.sub(r'<link rel="alternate" hreflang="[^"]*"[^>]*>\n?', "", t)
    if lang == "ar":
        hl = ('<link rel="alternate" hreflang="ar" href="' + url + '">'
              '<link rel="alternate" hreflang="en" href="' + pair_url + '">'
              '<link rel="alternate" hreflang="x-default" href="' + url + '">')
    else:
        hl = ('<link rel="alternate" hreflang="en" href="' + url + '">'
              '<link rel="alternate" hreflang="ar" href="' + pair_url + '">'
              '<link rel="alternate" hreflang="x-default" href="' + pair_url + '">')
    t = re.sub(r'(<link rel="canonical" href="[^"]*">)',
               lambda m: m.group(1) + "\n" + hl, t, count=1)
    if not re.search(r"<main>.*?</main>", t, flags=re.S):
        raise RuntimeError("no <main> in template")
    new_main = "<main><div class=\"wrap\">" + body_html + "</div></main>"
    t = re.sub(r"<main>.*?</main>", lambda m: new_main, t, count=1, flags=re.S)
    return t


def write_page(rel, html_text):
    path = os.path.join(SITE, rel, "index.html")
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_text)
    return path


# ---------------------------------------------------------------- AR content

def ar_privacy():
    return u"""
<div class="crumbs"><a href="/">الرئيسية</a> / سياسة الخصوصية</div>
<article class="post">
<h1>سياسة الخصوصية</h1>
<div class="post-body">
<p class="lead">توضّح هذه السياسة ما يجمعه موقع Goalzy (جولزي) من بيانات عند زيارتك له، وكيف نستخدمها، ومن يشاركها، وكيف تتحكّم فيها. آخر تحديث: """ + DATE_AR + u""".</p>

<h3>من نحن</h3>
<p>Goalzy (جولزي) موقع رياضي عربي مستقل يعرض أخبار كرة القدم ونتائج المباريات وترتيب الدوريات وملخصاتها. الموقع مجاني ولا يتطلّب تسجيل حساب أو تسجيل دخول لاستخدام أي صفحة فيه.</p>

<h3>البيانات التي نجمعها</h3>
<ul>
<li><b>بيانات لا نجمعها:</b> لا نطلب اسمك أو بريدك أو رقم هاتفك لتصفّح الموقع، ولا ننشئ ملفًا شخصيًا عنك.</li>
<li><b>سجلات الخادم:</b> يحتفظ مزوّد الاستضافة (Cloudflare) بسجلات تقنية اعتيادية تشمل عنوان IP ونوع المتصفح والصفحة المطلوبة ووقت الطلب، وتُستخدم لحماية الموقع من الهجمات ولتشخيص الأعطال.</li>
<li><b>إحصاءات الاستخدام:</b> قد نستخدم إحصاءات مجمّعة عن عدد الزيارات والصفحات الأكثر قراءة لتحسين الموقع. هذه الإحصاءات لا تُستخدم لتحديد هويتك.</li>
<li><b>ما ترسله إلينا بنفسك:</b> إذا راسلتنا بالبريد أو واتساب فإننا نحتفظ بالرسالة لمعالجتها والرد عليها.</li>
</ul>

<h3>ملفات تعريف الارتباط (الكوكيز)</h3>
<p>نستخدم ملفات تعريف الارتباط وتقنيات مشابهة (مثل معرفات الإعلانات) لتشغيل الموقع وقياس استخدامه وعرض الإعلانات. التفاصيل الكاملة في <a href="/cookies/">سياسة ملفات تعريف الارتباط</a>.</p>

<h3>الإعلانات وموردون خارجيون</h3>
<p>يعتمد الموقع في تمويله على الإعلانات. وقد يستخدم موردون خارجيون، ومنهم Google، ملفات تعريف الارتباط لعرض إعلانات بناءً على زيارات المستخدم السابقة لهذا الموقع أو لمواقع أخرى. ويتيح استخدام Google لملفات تعريف الارتباط الإعلانية لها ولشركائها عرض إعلانات لمستخدمي هذا الموقع بناءً على زيارتهم له و/أو لمواقع أخرى على الإنترنت.</p>

<h3>شريك الإعلانات: Adsterra</h3>
<p>جزء من إعلانات الموقع يقدّمه شريك إعلاني خارجي اسمه <b>Adsterra</b> (Adsterra Network). تستخدم Adsterra ملفات تعريف الارتباط ومعرّفات مشابهة لقياس مرات الظهور والنقرات ولعرض إعلانات تناسب اهتمامات الزائر، وقد تصل إلى معلومات تقنية مثل عنوان IP ونوع الجهاز والمتصفح. لا نرسل إلى Adsterra اسمك أو بريدك أو رقم هاتفك، ولا نبيع بياناتك الشخصية. تفاصيل ممارسات Adsterra في سياسة الخصوصية على موقعها، ويمكنك حظر ملفات تعريف الارتباط الإعلانية من إعدادات متصفحك.</p>
<ul>
<li>يمكنك إلغاء الاشتراك في الإعلانات المخصصة من <a href=\"""" + GOOGLE_ADS_SETTINGS + u"""\" rel="nofollow noopener" target="_blank">إعدادات إعلانات Google</a>.</li>
<li>ويمكنك إلغاء الاشتراك في استخدام موردين خارجيين آخرين لملفات تعريف الارتباط في الإعلانات المخصصة عبر <a href=\"""" + ABOUT_ADS + u"""\" rel="nofollow noopener" target="_blank">www.aboutads.info</a>.</li>
<li>لمعرفة كيف تستخدم Google البيانات التي تجمعها من المواقع الشريكة، راجع <a href=\"""" + GOOGLE_PARTNER_DATA + u"""\" rel="nofollow noopener" target="_blank">هذه الصفحة من Google</a>.</li>
<li>إذا عرض الموقع إعلانات من شبكات أخرى، فسيظهر مزوّدو الإعلانات المعتمدون في ملف <a href="/ads.txt">ads.txt</a> الخاص بالموقع، ويمكنك إلغاء التخصيص من مواقعهم مباشرة.</li>
</ul>
<p>لا نبيع بياناتك الشخصية ولا نشاركها مع معلنين بهدف تحديد هويتك.</p>

<h3>الصور والمصادر وروابط خارجية</h3>
<p>نعرض في بعض الأخبار صورة الخبر من مصدره مع ذكر اسم المصدر ورابط القراءة، وقد تُستبدل بصور من إنتاج الموقع. الموقع يضمّن مقاطع الملخصات من القنوات الرسمية لأصحاب الحقوق عبر مشغّل يوتيوب الرسمي، ولا يستضيف أي مقطع فيديو. عند الضغط على رابط خارجي تنطبق سياسة خصوصية ذلك الموقع لا سياستنا. لأي طلب إزالة محتوى راجع <a href="/contact/">صفحة التواصل</a>.</p>

<h3>الأطفال</h3>
<p>الموقع موجّه لجمهور عام ولا يستهدف الأطفال دون 13 عامًا، ولا نجمع بياناتهم عن قصد. إذا اعتقدت أن طفلًا أرسل إلينا بيانات، راسلنا وسنحذفها.</p>

<h3>الاحتفاظ بالبيانات وأمنها</h3>
<p>تُحفظ سجلات الخادم لدى مزوّد الاستضافة للمدة التي تفرضها حاجتنا التقنية والأمنية، ثم تُحذف. نستخدم اتصالًا مشفّرًا (HTTPS) في كل صفحات الموقع.</p>

<h3>حقوقك</h3>
<p>يمكنك مراسلتنا لطلب الاطلاع على ما وصلنا منك أو تصحيحه أو حذفه، وللاعتراض على معالجة معيّنة. سنستجيب في حدود ما يسمح به القانون المعمول به، وقد نحتاج ما يثبت أن الطلب يخصّك.</p>

<h3>أدوات داخلية تعمل بحساب Google</h3>
<p>يستخدم فريق Goalzy أداة داخلية باسم Goalzy Upload لرفع فيديوهات الملخصات التي ينتجها الموقع إلى قناة Goalzy على يوتيوب. هذه الأداة لا تخصّ زوّار الموقع ولا تجمع عنهم أي بيانات:</p>
<ul>
<li>الإذن المطلوب هو إذن رفع الفيديوهات (youtube.upload) على القناة التي يوافق عليها صاحب الحساب فقط.</li>
<li>لا نقرأ المشتركين ولا التعليقات ولا الإحصاءات ولا أي بيانات أخرى من الحساب.</li>
<li>يُخزَّن رمز التفويض في حساب Cloudflare الخاص بمالك الموقع، ولا يُشارك مع أي طرف ثالث.</li>
<li>كل فيديو يُرفع بحالة «خاص» أولًا، ولا يُنشر علنًا إلا بقرار يدوي من صاحب القناة.</li>
<li>يمكن لصاحب الحساب إلغاء الوصول في أي وقت من صفحة أذونات حساب Google، أو بمراسلتنا.</li>
</ul>

<h3>تغييرات على هذه السياسة</h3>
<p>قد نحدّث هذه الصفحة عند تغيّر الخدمات أو الأنظمة المعمول بها، ويظهر تاريخ آخر تحديث أعلى الصفحة.</p>

<h3>التواصل</h3>
<p>لأي سؤال عن الخصوصية: <a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> أو واتساب <a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a>.</p>
</div>
</article>
"""


def ar_terms():
    return u"""
<div class="crumbs"><a href="/">الرئيسية</a> / شروط الاستخدام</div>
<article class="post">
<h1>شروط الاستخدام</h1>
<div class="post-body">
<p class="lead">باستخدامك موقع Goalzy (جولزي) فإنك توافق على هذه الشروط. إن لم توافق عليها، يُرجى عدم استخدام الموقع. آخر تحديث: """ + DATE_AR + u""".</p>

<h3>1. الخدمة</h3>
<p>Goalzy موقع إخباري رياضي يعرض أخبار كرة القدم ومواعيد المباريات ونتائجها المباشرة وترتيب الدوريات والهدافين وملخصات المباريات. الخدمة مجانية، ويجوز لنا تعديلها أو إيقاف أي جزء منها في أي وقت.</p>

<h3>2. طبيعة المحتوى</h3>
<ul>
<li>الأخبار تُصاغ بالعربية بأسلوبنا اعتمادًا على مصادر صحفية معلنة، مع ذكر المصدر ورابط القراءة الأصلية.</li>
<li>النتائج والمواعيد والجداول تأتي من مزوّدي بيانات رياضية عامة، وقد تتأخر أو تخطئ، ولا تصلح أساسًا لأي قرار مالي أو رهان.</li>
<li>الموقع لا يعرض بثًا مباشرًا لأي مباراة. مشغّل الفيديو يعرض مقاطع مضمّنة من القنوات الرسمية لأصحاب الحقوق فقط، والحقوق محفوظة لأصحابها.</li>
<li>الصور في صفحات الأخبار قد تكون من المصدر مع نسبتها إليه، وقد تُستبدل بصور من إنتاج الموقع.</li>
</ul>

<h3>3. استخدام مسموح</h3>
<p>يمكنك قراءة الصفحات ومشاركة روابطها. ولا يجوز:</p>
<ul>
<li>نسخ المحتوى أو إعادة نشره تجاريًا دون إذن كتابي منّا.</li>
<li>استخدام أدوات آلية لسحب الموقع أو تحميله بشكل مكثّف يضرّ بالخدمة.</li>
<li>محاولة الوصول إلى أنظمة الموقع أو تعطيلها أو تجاوز حمايتها.</li>
<li>استخدام علامة Goalzy أو شعارها بما يوحي برعاية أو شراكة غير قائمة.</li>
</ul>

<h3>4. الملكية الفكرية</h3>
<p>تصميم الموقع ونصوصه المحرّرة وصوره المنتجة داخليًا مملوكة لـ Goalzy. أما الأخبار الأصلية والصور ومقاطع الفيديو فحقوقها لأصحابها، وتُنشر هنا في حدود الاقتباس والنسبة أو التضمين الرسمي. إذا كنت صاحب حق وترى أن محتوى يستخدم دون إذن، راسلنا عبر <a href="/contact/">صفحة التواصل</a> مع رابط الصفحة وسنراجع الطلب ونزيل المحتوى عند اللزوم في أقرب تحديث.</p>

<h3>5. الإعلانات</h3>
<p>يعرض الموقع إعلانات من شبكات إعلانية، ومنها Google AdSense، لتمويل الخدمة. الإعلانات يقدّمها المعلنون ولا نتحكّم في محتواها ولا نتبنّاه، ولا نتحمّل مسؤولية أي تعامل بينك وبين معلن. تفاصيل ملفات تعريف الارتباط في <a href="/cookies/">سياسة ملفات تعريف الارتباط</a>.</p>

<h3>6. روابط لمواقع أخرى</h3>
<p>يحتوي الموقع على روابط لمواقع ومصادر خارجية. لا نتحكّم في هذه المواقع ولا نضمن محتواها أو استمرارها، وتنطبق عليها شروطها وسياساتها.</p>

<h3>7. إخلاء المسؤولية</h3>
<p>يُقدَّم الموقع ومحتواه «كما هو». لا نضمن دقة كل خبر أو نتيجة في كل لحظة، ولا نضمن انقطاع الخدمة أو خلوّها من الأخطاء، ولا نتحمّل أي مسؤولية عن أضرار مباشرة أو غير مباشرة تنشأ عن استخدام الموقع أو الاعتماد على بياناته.</p>

<h3>8. تعديل الشروط</h3>
<p>قد نحدّث هذه الشروط، ويُعدّ استمرارك في استخدام الموقع بعد نشر التحديث موافقة عليه. تاريخ آخر تحديث أعلى الصفحة.</p>

<h3>9. القانون المعمول به</h3>
<p>تخضع هذه الشروط لأحكام القانون المصري، وتختص محاكمها بأي نزاع ينشأ عنها، دون الإخلال بأي حماية إلزامية يمنحها قانون بلد إقامتك.</p>

<h3>10. التواصل</h3>
<p><a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> أو واتساب <a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a>.</p>
</div>
</article>
"""


def ar_cookies():
    return u"""
<div class="crumbs"><a href="/">الرئيسية</a> / ملفات تعريف الارتباط</div>
<article class="post">
<h1>سياسة ملفات تعريف الارتباط</h1>
<div class="post-body">
<p class="lead">تشرح هذه الصفحة ملفات تعريف الارتباط (الكوكيز) التي يستخدمها Goalzy (جولزي) وكيف تتحكّم بها. آخر تحديث: """ + DATE_AR + u""".</p>

<h3>ما هي ملفات تعريف الارتباط</h3>
<p>ملف صغير يضعه الموقع في متصفحك ليحفظ إعدادات أو معلومات تقنية عن زيارتك. بعضها ضروري لعمل الصفحة، وبعضها لقياس الاستخدام، وبعضها لعرض الإعلانات.</p>

<h3>الأنواع التي قد نستخدمها</h3>
<ul>
<li><b>ضرورية:</b> تُبقي الصفحة تعمل بشكل صحيح (مثل تفضيل اللغة بين النسخة العربية والإنجليزية وحماية النماذج من الإساءة). لا تحتاج موافقة لأن الموقع لا يعمل بدونها.</li>
<li><b>قياس الاستخدام:</b> أرقام مجمّعة عن الزيارات والصفحات الأكثر قراءة، لتحسين المحتوى والسرعة.</li>
<li><b>إعلانات:</b> يضعها موردون خارجيون، ومنهم Google، لعرض إعلانات مناسبة ولقياس أدائها، وقد تعتمد على زياراتك السابقة لهذا الموقع أو لمواقع أخرى.</li>
<li><b>Adsterra:</b> شبكة إعلانية خارجية تعرض جزءًا من إعلانات الموقع، وتستخدم ملفات تعريف ارتباط لقياس الظهور والنقر ولتخصيص الإعلانات.</li>
</ul>

<h3>ملفات Google الإعلانية</h3>
<p>قد تستخدم Google وشركاؤها ملفات تعريف ارتباط لعرض إعلانات مخصّصة. يمكنك:</p>
<ul>
<li>إلغاء تخصيص إعلانات Google من <a href=\"""" + GOOGLE_ADS_SETTINGS + u"""\" rel="nofollow noopener" target="_blank">إعدادات الإعلانات</a>.</li>
<li>إلغاء التخصيص لدى موردين آخرين عبر <a href=\"""" + ABOUT_ADS + u"""\" rel="nofollow noopener" target="_blank">www.aboutads.info</a>.</li>
<li>مراجعة <a href=\"""" + GOOGLE_PARTNER_DATA + u"""\" rel="nofollow noopener" target="_blank">كيف تستخدم Google البيانات من مواقع شركائها</a>.</li>
</ul>

<h3>الموافقة في أوروبا والمملكة المتحدة وسويسرا</h3>
<p>إذا كنت تزور الموقع من المنطقة الاقتصادية الأوروبية أو المملكة المتحدة أو سويسرا، فسيُطلب منك الاختيار قبل استخدام ملفات تعريف الارتباط الإعلانية عبر رسالة الموافقة التي تعرضها منصة إدارة الموافقة المعتمدة من Google، ويمكنك تغيير اختيارك لاحقًا من زر «إعدادات الخصوصية» في الصفحة إن ظهر. عدم موافقتك لا يمنعك من قراءة الموقع، لكنه قد يجعل الإعلانات غير مخصّصة.</p>

<h3>كيف تتحكّم من متصفحك</h3>
<p>يمكنك حذف ملفات تعريف الارتباط أو منعها من إعدادات متصفحك، وستجد الإعداد في قسم الخصوصية أو الأمان. الروابط الرسمية:</p>
<ul>
<li><a href="https://support.google.com/chrome/answer/95647" rel="nofollow noopener" target="_blank">Google Chrome</a></li>
<li><a href="https://support.mozilla.org/ar/kb/cookies-information-websites-store-on-your-computer" rel="nofollow noopener" target="_blank">Mozilla Firefox</a></li>
<li><a href="https://support.apple.com/ar-sa/guide/safari/sfri11471/mac" rel="nofollow noopener" target="_blank">Safari</a></li>
<li><a href="https://support.microsoft.com/ar-sa/microsoft-edge" rel="nofollow noopener" target="_blank">Microsoft Edge</a></li>
</ul>
<p>منع كل ملفات تعريف الارتباط قد يؤثر في عمل بعض الصفحات.</p>

<h3>التواصل</h3>
<p>لأي سؤال: <a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a>.</p>
</div>
</article>
"""


def ar_contact():
    return u"""
<div class="crumbs"><a href="/">الرئيسية</a> / اتصل بنا</div>
<article class="post">
<h1>اتصل بنا</h1>
<div class="post-body">
<p class="lead">يسعدنا أن نسمع منك: تصحيح خبر، طلب إزالة محتوى، ملاحظة على الموقع، أو استفسار عن الإعلان.</p>

<h3>البريد الإلكتروني</h3>
<p><a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> — الطريقة الأفضل للطلبات المكتوبة، ونرد عادة خلال يومين إلى ثلاثة أيام عمل.</p>

<h3>واتساب</h3>
<p><a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a> — للرسائل السريعة والاستفسارات العاجلة.</p>

<h3>ماذا نكتب في الرسالة</h3>
<ul>
<li>رابط الصفحة التي تتحدّث عنها على goalzy.kw4s.com.</li>
<li>وصف قصير للمشكلة أو الطلب، وصورة شاشة إن كان الخطأ مرئيًا.</li>
<li>إذا كان الطلب يتعلّق بحقوق نشر: اسم صاحب الحق، ورابط المحتوى الأصلي، ورابط صفحتنا.</li>
</ul>

<h3>من نحن</h3>
<p>Goalzy (جولزي) موقع رياضي عربي مستقل يغطّي أخبار الكرة المصرية والعربية والعالمية، وينشر النتائج والجداول وملخصات المباريات. تعرّف على طريقة عملنا في <a href="/about/">سياسة التحرير والمصادر</a>.</p>

<h3>الإعلان معنا</h3>
<p>للاستفسار عن المساحات الإعلانية المباشرة أو الرعاية، اكتب إلينا على البريد نفسه بعنوان يبدأ بـ «إعلان».</p>
</div>
</article>
"""


# ---------------------------------------------------------------- EN content

def en_privacy():
    return u"""
<div class="crumbs"><a href="/en/">Home</a> / Privacy policy</div>
<article class="post">
<h1>Privacy policy</h1>
<div class="post-body">
<p class="lead">This policy explains what Goalzy collects when you visit the site, how we use it, who we share it with, and how you can control it. Last updated: """ + DATE_EN + u""".</p>

<h3>Who we are</h3>
<p>Goalzy is an independent Arabic sports site covering football news, fixtures, live scores, tables and match summaries. The site is free and needs no account or sign-in to read.</p>

<h3>What we collect</h3>
<ul>
<li><b>What we do not collect:</b> we do not ask for your name, email or phone number to browse, and we do not build a profile of you.</li>
<li><b>Server logs:</b> our hosting provider (Cloudflare) keeps ordinary technical logs including IP address, browser type, requested page and time. We use them to defend the site against attacks and to diagnose faults.</li>
<li><b>Usage statistics:</b> we may use aggregate numbers about visits and the most-read pages to improve the site. These are not used to identify you.</li>
<li><b>What you send us:</b> if you email or message us, we keep the message to handle it and reply.</li>
</ul>

<h3>Cookies</h3>
<p>We use cookies and similar technologies (such as advertising identifiers) to run the site, measure usage and serve ads. The detail is in our <a href="/en/cookies/">cookie policy</a>.</p>

<h3>Advertising and third-party vendors</h3>
<p>The site is funded by advertising. Third-party vendors, including Google, may use cookies to serve ads based on a user's prior visits to this website or other websites. Google's use of advertising cookies enables it and its partners to serve ads to our users based on their visit to our site and/or other sites on the Internet.</p>

<h3>Advertising partner: Adsterra</h3>
<p>Part of the site's advertising is delivered by an external ad network, <b>Adsterra</b> (Adsterra Network). Adsterra uses cookies and similar identifiers to measure impressions and clicks and to show ads that fit a visitor's interests, and it may receive technical information such as IP address, device type and browser. We do not send Adsterra your name, email address or phone number, and we do not sell your personal data. Adsterra's own privacy policy on its website explains its practices, and you can block advertising cookies in your browser settings.</p>
<ul>
<li>You may opt out of personalised advertising by visiting <a href=\"""" + GOOGLE_ADS_SETTINGS + u"""\" rel="nofollow noopener" target="_blank">Google Ads Settings</a>.</li>
<li>You may opt out of a third-party vendor's use of cookies for personalised advertising by visiting <a href=\"""" + ABOUT_ADS + u"""\" rel="nofollow noopener" target="_blank">www.aboutads.info</a>.</li>
<li>For how Google uses data collected on partner sites, see <a href=\"""" + GOOGLE_PARTNER_DATA + u"""\" rel="nofollow noopener" target="_blank">this Google page</a>.</li>
<li>If other ad networks serve ads here, the authorised sellers appear in our <a href="/ads.txt">ads.txt</a> file, and you can opt out on those vendors' own sites.</li>
</ul>
<p>We do not sell your personal data and do not share it with advertisers to identify you.</p>

<h3>Images, sources and outbound links</h3>
<p>Some news items show the story image from their source, credited and linked, and it may be replaced by an image produced by the site. Match summary videos are embedded from the official channels of the rights holders through the official YouTube player; the site hosts no video. Following an outbound link takes you to another site whose privacy policy applies. For removal requests see the <a href="/en/contact/">contact page</a>.</p>

<h3>Children</h3>
<p>The site is aimed at a general audience, is not directed at children under 13, and we do not knowingly collect their data. If you believe a child has sent us data, contact us and we will delete it.</p>

<h3>Retention and security</h3>
<p>Server logs stay with our hosting provider for as long as our technical and security needs require, then are deleted. Every page is served over HTTPS.</p>

<h3>Your rights</h3>
<p>You can contact us to ask what we hold about you, to correct it, to delete it, or to object to a particular use. We respond within the limits of applicable law and may need proof that the request is yours.</p>

<h3>Internal tool that uses a Google account</h3>
<p>The Goalzy team uses an internal tool called Goalzy Upload to publish the site's own match-summary videos to the Goalzy YouTube channel. The tool is not used by visitors and collects no visitor data:</p>
<ul>
<li>It requests only the video upload permission (youtube.upload) on the channel whose owner approves it.</li>
<li>It does not read subscribers, comments, analytics or any other account data.</li>
<li>The refresh token is stored in the site owner's own Cloudflare account and is not shared with any third party.</li>
<li>Every upload starts as Private and is published only by a manual decision of the channel owner.</li>
<li>The account owner can revoke access at any time from the Google Account permissions page, or by contacting us.</li>
</ul>

<h3>Changes</h3>
<p>We may update this page as the services or applicable rules change. The update date at the top shows the current version.</p>

<h3>Contact</h3>
<p>Privacy questions: <a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> or WhatsApp <a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a>.</p>
</div>
</article>
"""


def en_terms():
    return u"""
<div class="crumbs"><a href="/en/">Home</a> / Terms of use</div>
<article class="post">
<h1>Terms of use</h1>
<div class="post-body">
<p class="lead">By using Goalzy you agree to these terms. If you do not agree, please do not use the site. Last updated: """ + DATE_EN + u""".</p>

<h3>1. The service</h3>
<p>Goalzy is a sports news site showing football news, fixtures, live scores, league tables, top scorers and match summaries. The service is free and we may change or stop any part of it at any time.</p>

<h3>2. What the content is</h3>
<ul>
<li>News is written in our own words from published press sources, with the source named and a link to the original reading.</li>
<li>Results, fixtures and tables come from public sports data providers. They can be late or wrong and are not a basis for any financial decision or bet.</li>
<li>The site does not stream any match. The video player shows embeds from the official channels of the rights holders only, and their rights remain theirs.</li>
<li>News images may come from the source, credited and linked, and may be replaced by images produced by the site.</li>
</ul>

<h3>3. Permitted use</h3>
<p>You may read the pages and share their links. You may not:</p>
<ul>
<li>copy or republish the content commercially without our written permission;</li>
<li>scrape or load the site with automated tools at a rate that harms the service;</li>
<li>try to reach, break or bypass the site's systems or protection;</li>
<li>use the Goalzy name or logo in a way that suggests sponsorship or a partnership that does not exist.</li>
</ul>

<h3>4. Intellectual property</h3>
<p>The design, our own edited text and images we produce belong to Goalzy. Original news, photographs and videos belong to their owners and appear here within quotation and attribution, or as official embeds. If you hold a right and believe content is used without permission, write to us through the <a href="/en/contact/">contact page</a> with the page link, and we will review the request and remove the content where needed in the next update.</p>

<h3>5. Advertising</h3>
<p>The site shows ads from ad networks, including Google AdSense, to fund the service. Ads are supplied by advertisers: we do not control or endorse their content and are not responsible for any dealing between you and an advertiser. Cookie details are in the <a href="/en/cookies/">cookie policy</a>.</p>

<h3>6. Links to other sites</h3>
<p>The site links to external sources. We do not control those sites, do not guarantee their content or availability, and their own terms and policies apply.</p>

<h3>7. Disclaimer</h3>
<p>The site and its content are provided "as is". We do not guarantee that every story or score is accurate at every moment, that the service will not be interrupted, or that it is free of errors, and we accept no liability for direct or indirect loss arising from use of the site or reliance on its data.</p>

<h3>8. Changes</h3>
<p>We may update these terms, and continuing to use the site after an update is published means you accept it. The date at the top shows the current version.</p>

<h3>9. Governing law</h3>
<p>These terms are governed by the laws of Egypt and its courts have jurisdiction over any dispute arising from them, without affecting any mandatory protection granted by the law of your country of residence.</p>

<h3>10. Contact</h3>
<p><a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> or WhatsApp <a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a>.</p>
</div>
</article>
"""


def en_cookies():
    return u"""
<div class="crumbs"><a href="/en/">Home</a> / Cookie policy</div>
<article class="post">
<h1>Cookie policy</h1>
<div class="post-body">
<p class="lead">This page explains the cookies Goalzy uses and how to control them. Last updated: """ + DATE_EN + u""".</p>

<h3>What a cookie is</h3>
<p>A small file a site places in your browser to remember a setting or a technical fact about your visit. Some are needed for the page to work, some measure usage, and some serve ads.</p>

<h3>The kinds we may use</h3>
<ul>
<li><b>Essential:</b> keep the page working correctly, such as remembering the Arabic or English version and protecting forms from abuse. These need no consent because the site cannot work without them.</li>
<li><b>Measurement:</b> aggregate numbers about visits and the most-read pages, used to improve content and speed.</li>
<li><b>Advertising:</b> set by third-party vendors, including Google, to show relevant ads and measure their performance, and they may rely on your earlier visits to this or other sites.</li>
<li><b>Adsterra:</b> an external ad network that serves part of the site's ads and uses cookies to measure impressions and clicks and to personalise advertising.</li>
</ul>

<h3>Google advertising cookies</h3>
<p>Google and its partners may use cookies to serve personalised ads. You can:</p>
<ul>
<li>opt out of personalisation in <a href=\"""" + GOOGLE_ADS_SETTINGS + u"""\" rel="nofollow noopener" target="_blank">Google Ads Settings</a>;</li>
<li>opt out with other vendors at <a href=\"""" + ABOUT_ADS + u"""\" rel="nofollow noopener" target="_blank">www.aboutads.info</a>;</li>
<li>read <a href=\"""" + GOOGLE_PARTNER_DATA + u"""\" rel="nofollow noopener" target="_blank">how Google uses data from partner sites</a>.</li>
</ul>

<h3>Consent in the EEA, the UK and Switzerland</h3>
<p>If you visit from the European Economic Area, the UK or Switzerland, you are asked to choose before advertising cookies are used, through the consent message served by Google's certified consent management platform, and you can change that choice later from the privacy settings control if it is shown. Declining does not stop you reading the site, though ads may be non-personalised.</p>

<h3>Controlling cookies in your browser</h3>
<p>You can delete or block cookies in your browser's privacy or security settings. Official guides:</p>
<ul>
<li><a href="https://support.google.com/chrome/answer/95647" rel="nofollow noopener" target="_blank">Google Chrome</a></li>
<li><a href="https://support.mozilla.org/en-US/kb/cookies-information-websites-store-on-your-computer" rel="nofollow noopener" target="_blank">Mozilla Firefox</a></li>
<li><a href="https://support.apple.com/guide/safari/sfri11471/mac" rel="nofollow noopener" target="_blank">Safari</a></li>
<li><a href="https://support.microsoft.com/microsoft-edge" rel="nofollow noopener" target="_blank">Microsoft Edge</a></li>
</ul>
<p>Blocking all cookies may affect how some pages work.</p>

<h3>Contact</h3>
<p>Questions: <a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a>.</p>
</div>
</article>
"""


def en_contact():
    return u"""
<div class="crumbs"><a href="/en/">Home</a> / Contact</div>
<article class="post">
<h1>Contact</h1>
<div class="post-body">
<p class="lead">Corrections, removal requests, feedback on the site, or an advertising enquiry: we read everything.</p>

<h3>Email</h3>
<p><a href="mailto:""" + EMAIL + u"""">""" + EMAIL + u"""</a> is best for anything written. We usually reply within two to three working days.</p>

<h3>WhatsApp</h3>
<p><a href=\"""" + WA_LINK + u"""\" rel="nofollow noopener">""" + WHATSAPP + u"""</a> for short messages and urgent questions.</p>

<h3>What to include</h3>
<ul>
<li>The goalzy.kw4s.com page link you are writing about.</li>
<li>A short description of the problem or request, plus a screenshot if the fault is visible.</li>
<li>For a rights request: the rights holder, a link to the original content, and a link to our page.</li>
</ul>

<h3>Who we are</h3>
<p>Goalzy is an independent Arabic sports site covering Egyptian, Arab and world football, publishing results, tables and match summaries. Our editorial approach is set out in the <a href="/en/about/">editorial policy and sources</a> page.</p>

<h3>Advertise with us</h3>
<p>For direct ad space or sponsorship, write to the same address with "Advertising" in the subject.</p>
</div>
</article>
"""


# ---------------------------------------------------------------- footer links

AR_ANCHOR = u'<a href="/about/">سياسة التحرير والمصادر</a>'
AR_EXTRA = (u'<a href="/contact/">اتصل بنا</a>'
            u'<a href="/privacy/">سياسة الخصوصية</a>'
            u'<a href="/terms/">شروط الاستخدام</a>'
            u'<a href="/cookies/">ملفات تعريف الارتباط</a>')
EN_ANCHOR = u'<a href="/en/about/">Editorial policy and sources</a>'
EN_EXTRA = (u'<a href="/en/contact/">Contact</a>'
            u'<a href="/en/privacy/">Privacy policy</a>'
            u'<a href="/en/terms/">Terms of use</a>'
            u'<a href="/en/cookies/">Cookie policy</a>')

AR_INFO_H4 = u"<h4>معلومات</h4>"
EN_INFO_H4 = u"<h4>About</h4>"


def patch_footer(t):
    if AR_ANCHOR in t:
        if u'<a href="/privacy/">' in t:
            return t, "skip"
        return t.replace(AR_ANCHOR, AR_ANCHOR + AR_EXTRA, 1), "ar"
    if EN_ANCHOR in t:
        if u'<a href="/en/privacy/">' in t:
            return t, "skip"
        return t.replace(EN_ANCHOR, EN_ANCHOR + EN_EXTRA, 1), "en"
    if AR_INFO_H4 in t and u'<a href="/privacy/">' not in t:
        return t.replace(AR_INFO_H4, AR_INFO_H4 + AR_EXTRA, 1), "ar-h4"
    if EN_INFO_H4 in t and u'<a href="/en/privacy/">' not in t:
        return t.replace(EN_INFO_H4, EN_INFO_H4 + EN_EXTRA, 1), "en-h4"
    return t, "none"


# ---------------------------------------------------------------- misc fixes

NO_ADS = [
    (u"مجاني وبلا إعلانات، ويُحدَّث تلقائيًا", u"مجاني، ويُحدَّث تلقائيًا"),
    (u"مجاني وبلا إعلانات", u"مجاني"),
    (u"وبلا إعلانات", u""),
    (u"free, no ads, updated", u"free and updated"),
    (u"free and ad-free, updated", u"free and updated"),
    (u"free with no ads", u"free"),
]

EN_FOOTER_BAD = (u"A sports site that follows local, Arab and world football news, and shows "
                 u"results and tables from public the data provider data, and the Egyptian "
                 u"Premier League league from the data provider API / the data provider.")
EN_FOOTER_GOOD = (u"A sports site that follows local, Arab and world football news, and shows "
                  u"results, fixtures and tables from public sports data feeds.")


def fix_text(t):
    n = 0
    for a, b in NO_ADS:
        if a in t:
            n += t.count(a)
            t = t.replace(a, b)
    if EN_FOOTER_BAD in t:
        t = t.replace(EN_FOOTER_BAD, EN_FOOTER_GOOD)
        n += 1
    return t, n


# ---------------------------------------------------------------- links

AR_FOLD = {0x0649: 0x064A, 0x0629: 0x0647, 0x0623: 0x0627,
           0x0625: 0x0627, 0x0622: 0x0627}


def norm_key(s):
    s = s.translate(AR_FOLD)
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[^0-9a-zA-Z\u0600-\u06FF]", "", s).lower()


def url_of(path):
    rel = os.path.relpath(path, SITE).replace(os.sep, "/")
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[:-len("index.html")]
    return "/" + rel


def _unlink(m):
    attrs = m.group(1)
    body = m.group(2)
    keep = re.findall(r'(?:class|style)="[^"]*"', attrs)
    return "<span" + ((" " + " ".join(keep)) if keep else "") + ">" + body + "</span>"


def noindex_thin(files):
    """Thin auto-generated page types stay live for users but leave the index."""
    prefixes = (os.path.join(SITE, "teams") + os.sep,
                os.path.join(SITE, "en", "teams") + os.sep,
                os.path.join(SITE, "reports") + os.sep,
                os.path.join(SITE, "en", "reports") + os.sep)
    tagged = 0
    for p in files:
        if not p.startswith(prefixes):
            continue
        with open(p, encoding="utf-8") as f:
            t = f.read()
        if 'name="robots"' in t:
            continue
        if "</head>" not in t:
            continue
        t = t.replace("</head>", '<meta name="robots" content="noindex,follow">\n</head>', 1)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t)
        tagged += 1
    return tagged


def sitemap_drop_thin():
    path = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        t = f.read()
    out = []
    dropped = 0
    for block in re.findall(r"<url>.*?</url>", t, flags=re.S):
        if "/teams/" in block or "/reports/" in block:
            dropped += 1
            continue
        out.append(block)
    if dropped:
        head = t[:t.find("<url>")] if "<url>" in t else ""
        tail = "</urlset>" if "</urlset>" in t else ""
        t = head + "".join(out) + tail
        with open(path, "w", encoding="utf-8") as f:
            f.write(t)
    return dropped


# ---------------------------------------------------------------- covers

_AR_DIGITS = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")
EXT_IMG = re.compile(r'<img\b[^>]*\bsrc="(https?://[^"]+)"[^>]*>', re.I)
FONT = "Cairo,Readex Pro,Tahoma,Arial,sans-serif"


def _xml(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def _wrap(text, max_chars, max_lines=3):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
        if len(lines) == max_lines:
            break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if not lines:
        lines = [text[:max_chars]]
    if len(lines) == max_lines:
        joined = " ".join(lines)
        if len(joined) < len(" ".join(text.split())):
            lines[-1] = lines[-1].rstrip(" ،") + "…"
    return lines


def cover_svg(headline, kicker, hue, stamp):
    lines = _wrap(headline, 30, 3)
    size = 54 if len(lines) == 1 else (46 if len(lines) == 2 else 38)
    lead = int(size * 1.32)
    block = lead * (len(lines) - 1)
    top = 268 - block // 2
    rows = []
    for i, ln in enumerate(lines):
        rows.append('<text x="744" y="%d" text-anchor="end" font-size="%d" font-weight="800" '
                    'fill="#ffffff">%s</text>' % (top + i * lead + size, size, _xml(ln)))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" width="800" height="450" '
        'role="img" aria-label="' + _xml(headline) + '" font-family="' + FONT + '">\n'
        '<defs>\n'
        '<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="hsl(%d,60%%,30%%)"/>'
        '<stop offset="0.55" stop-color="hsl(%d,55%%,18%%)"/>'
        '<stop offset="1" stop-color="hsl(%d,50%%,8%%)"/></linearGradient>\n'
        '<radialGradient id="r" cx="0.18" cy="0.12" r="0.75">'
        '<stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/>'
        '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>\n'
        '<linearGradient id="f" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#000" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#000" stop-opacity="0.55"/></linearGradient>\n'
        '<pattern id="p" width="64" height="64" patternUnits="userSpaceOnUse" patternTransform="rotate(-21)">'
        '<path d="M0 32h64" stroke="#fff" stroke-opacity="0.05" stroke-width="14"/></pattern>\n'
        '</defs>\n'
        '<rect width="800" height="450" fill="url(#g)"/>\n'
        '<rect width="800" height="450" fill="url(#r)"/>\n'
        '<rect width="800" height="450" fill="url(#p)"/>\n'
        '<rect y="290" width="800" height="160" fill="url(#f)"/>\n'
        '<rect x="688" y="%d" width="56" height="5" rx="2.5" fill="#ffffff" fill-opacity="0.8"/>\n'
        '<text x="48" y="60" font-size="31" font-weight="800" fill="#ffffff">Goalzy</text>'
        '<text x="48" y="88" font-size="17" fill="#ffffff" fill-opacity="0.55">جولزي</text>\n'
        '<rect x="636" y="32" width="116" height="32" rx="16" fill="#ffffff" fill-opacity="0.14"/>'
        '<text x="694" y="54" text-anchor="middle" font-size="16" font-weight="700" '
        'fill="#ffffff">' + _xml(kicker) + '</text>\n'
        + "\n".join(rows) + "\n"
        '<text x="744" y="412" text-anchor="end" font-size="17" fill="#e8eef1" fill-opacity="0.8">'
        + _xml(stamp.translate(_AR_DIGITS)) + '</text>\n'
        '</svg>\n'
    ) % (hue, hue, hue, top - 30)


def build_covers(files):
    """Replace every external press image with a cover generated from the story."""
    made = 0
    swapped = 0
    hosts = {}
    cache = {}
    for p in files:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        if not EXT_IMG.search(t):
            continue

        def repl(m):
            src = m.group(1)
            if "goalzy.kw4s.com" in src or src.startswith("/"):
                return m.group(0)
            start = max(0, m.start() - 4000)
            ctx = t[start:m.start()]
            slugs = re.findall(r'/news/([^"\'#?]+)/', ctx)
            slug = slugs[-1] if slugs else ""
            alt = re.search(r'alt="([^"]*)"', m.group(0))
            headline = alt.group(1).strip() if alt else ""
            if not headline and not slug:
                return m.group(0)
            key = (slug + "|" + headline)[:160]
            rel = cache.get(key)
            if not rel:
                h = hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
                hue = int(h[:4], 16) % 360
                kicker = u"مباراة" if slug.startswith("match-") else u"أخبار"
                rel = "/assets/covers/gz-%s.svg" % h
                path = os.path.join(SITE, "assets", "covers", "gz-%s.svg" % h)
                d = os.path.dirname(path)
                if not os.path.isdir(d):
                    os.makedirs(d)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(cover_svg(headline or slug, kicker, hue, DATE_AR))
                cache[key] = rel
            try:
                hosts[src.split("/")[2]] = hosts.get(src.split("/")[2], 0) + 1
            except IndexError:
                pass
            return m.group(0).replace('src="' + src + '"', 'src="' + rel + '"')

        t2 = EXT_IMG.sub(repl, t)
        if t2 != t:
            swapped += len(EXT_IMG.findall(t))
            with open(p, "w", encoding="utf-8") as f:
                f.write(t2)
    made = len(cache)
    return made, swapped, hosts


def fix_links(files):
    """Retarget internal links whose Arabic slug was normalised differently,
    and unlink internal links whose target does not exist in the build."""
    existing = set()
    norm = {}
    for p in glob.glob(os.path.join(SITE, "**", "*"), recursive=True):
        if os.path.isdir(p):
            continue
        u = url_of(p)
        existing.add(u)
        existing.add(unquote(u))
    for p in files:
        u = url_of(p)
        norm.setdefault(norm_key(u), []).append(u)
    for extra in ("rss.xml", "sitemap.xml", "robots.txt", "ads.txt"):
        existing.add("/" + extra)

    retarget = 0
    unlinked = 0
    samples = []
    for p in files:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        before = t
        hrefs = sorted(set(re.findall(r'href="(/[^"]*)"', t)))
        for h in hrefs:
            clean = h.split("#")[0].split("?")[0]
            if any(ord(ch) > 127 for ch in clean):
                pattern = re.compile(r'<a\b([^>]*href="' + re.escape(h) + r'"[^>]*)>(.*?)</a>', re.S)
                t, n = pattern.subn(_unlink, t)
                unlinked += n
                if len(samples) < 6:
                    samples.append("non-ascii " + clean[:40])
                continue
            if clean in existing or unquote(clean) in existing:
                continue
            last = clean.rstrip("/").rsplit("/", 1)[-1]
            if "." in last:
                continue
            cands = norm.get(norm_key(unquote(clean)), [])
            cands = [c for c in cands if c != clean]
            if len(cands) == 1:
                t = t.replace('href="' + h + '"', 'href="' + cands[0] + '"')
                retarget += 1
                continue
            pattern = re.compile(r'<a\b([^>]*href="' + re.escape(h) + r'"[^>]*)>(.*?)</a>', re.S)
            t, n = pattern.subn(_unlink, t)
            unlinked += n
            if len(samples) < 6:
                samples.append(clean)
        if t != before:
            with open(p, "w", encoding="utf-8") as f:
                f.write(t)
    return retarget, unlinked, samples


def fill_en_news(files):
    """The English news index is an empty listing page: give it a real intro."""
    path = os.path.join(SITE, "en", "news", "index.html")
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        t = f.read()
    if "goalzy-en-news-intro" in t:
        return 0
    intro = ('<p id="goalzy-en-news-intro">Goalzy publishes football news in Arabic, and this '
             'English edition carries the match reports and data pages that the site produces in '
             'English. Fresh stories appear here as each build adds them; the full news feed is on '
             'the <a href="/news/">Arabic news page</a>, and today\'s fixtures are on the '
             '<a href="/en/matches/">matches page</a>. We rewrite every story in our own words and '
             'name the source; see the <a href="/en/about/">editorial policy</a>.</p>')
    pos = -1
    i = t.find("<main>")
    if i >= 0:
        pos = i + len("<main>")
    else:
        m = re.search(r"</h1>", t)
        if m:
            pos = m.end()
    if pos < 0:
        return 0
    t = t[:pos] + intro + t[pos:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(t)
    return 1


# ---------------------------------------------------------------- sitemap

SITEMAP_EXTRA = [
    ("/privacy/", "0.4"), ("/terms/", "0.4"), ("/cookies/", "0.3"), ("/contact/", "0.5"),
    ("/en/privacy/", "0.4"), ("/en/terms/", "0.4"), ("/en/cookies/", "0.3"), ("/en/contact/", "0.5"),
]


def patch_sitemap():
    path = os.path.join(SITE, "sitemap.xml")
    if not os.path.isfile(path):
        return "no sitemap"
    with open(path, encoding="utf-8") as f:
        t = f.read()
    added = 0
    for rel, prio in SITEMAP_EXTRA:
        url = BASE + rel
        if url in t:
            continue
        entry = (u"<url><loc>" + url + u"</loc><lastmod>2026-12-07</lastmod>"
                 u"<changefreq>monthly</changefreq><priority>" + prio + u"</priority></url>")
        if "</urlset>" in t:
            t = t.replace("</urlset>", entry + "</urlset>", 1)
            added += 1
    if added:
        with open(path, "w", encoding="utf-8") as f:
            f.write(t)
    return "sitemap +%d" % added


# ---------------------------------------------------------------- main

# Master switch: the AdSense account is still in review, so the loader stays off
# until GOALZY_ADSENSE=1 is set in the build environment.
ADSENSE_ON = os.environ.get("GOALZY_ADSENSE", "0") == "1"

ADS_PUB = "ca-pub-8676438861052314"
ADS_SCRIPT = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s"'
              ' crossorigin="anonymous"></script>' % ADS_PUB)


MONETAG_META = '<meta name="monetag" content="6f0d993872c2caa53cbc09869500e2c9">'


def inject_adsense():
    """Put the AdSense loader in <head> of every Goalzy page. Goalzy pages only:
    this script runs on the built site/ directory, which is goalzy.kw4s.com alone."""
    files = glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True)
    if not ADSENSE_ON:
        removed = 0
        for p in files:
            try:
                t = open(p, encoding="utf-8").read()
            except Exception:
                continue
            if "pagead2.googlesyndication.com" not in t:
                continue
            t2 = re.sub(r'<script[^>]*pagead2\.googlesyndication\.com[^>]*>\s*</script>\s*', "", t)
            if t2 != t:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(t2)
                removed += 1
        print("adsense_patch: AdSense loader OFF (account in review), removed from %d pages" % removed)
        return 0
    added = 0
    for p in files:
        try:
            t = open(p, encoding="utf-8").read()
        except Exception:
            continue
        if "</head>" not in t:
            continue
        if 'name="monetag"' not in t:
            t = t.replace("</head>", "  " + MONETAG_META + "\n</head>", 1)
        if "pagead2.googlesyndication.com" in t:
            with open(p, "w", encoding="utf-8") as f:
                f.write(t)
            continue
        t = t.replace("</head>", "  " + ADS_SCRIPT + "\n</head>", 1)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t)
        added += 1
    return added


def main():
    if not os.path.isdir(SITE):
        print("adsense_patch: no site/ directory")
        return 1
    if not os.path.isfile(TPL_AR):
        print("adsense_patch: missing %s" % TPL_AR)
        return 1
    tpl_ar = open(TPL_AR, encoding="utf-8").read()
    tpl_en = None
    if os.path.isfile(TPL_EN):
        tpl_en = open(TPL_EN, encoding="utf-8").read()
    else:
        print("adsense_patch: WARNING missing %s - English policy pages skipped this run" % TPL_EN)

    pages = [
        ("privacy", tpl_ar, u"سياسة الخصوصية | Goalzy جولزي",
         u"ما يجمعه موقع Goalzy من بيانات، وملفات تعريف الارتباط، وإعلانات Google، وحقوقك، وطريقة التواصل.",
         BASE + "/privacy/", ar_privacy(), "ar", BASE + "/en/privacy/"),
        ("terms", tpl_ar, u"شروط الاستخدام | Goalzy جولزي",
         u"شروط استخدام موقع Goalzy: المحتوى، والملكية الفكرية، والاستخدام المسموح، والإعلانات، وإخلاء المسؤولية.",
         BASE + "/terms/", ar_terms(), "ar", BASE + "/en/terms/"),
        ("cookies", tpl_ar, u"سياسة ملفات تعريف الارتباط | Goalzy جولزي",
         u"ملفات تعريف الارتباط التي يستخدمها Goalzy: الضرورية وقياس الاستخدام وإعلانات Google، وكيفية التحكم بها.",
         BASE + "/cookies/", ar_cookies(), "ar", BASE + "/en/cookies/"),
        ("contact", tpl_ar, u"اتصل بنا | Goalzy جولزي",
         u"تواصل مع فريق Goalzy للتصحيح أو طلب إزالة محتوى أو الاستفسار عن الإعلان.",
         BASE + "/contact/", ar_contact(), "ar", BASE + "/en/contact/"),
    ]
    if tpl_en is not None:
        pages += [
        ("en/privacy", tpl_en, u"Privacy policy | Goalzy",
         u"What Goalzy collects, cookies, Google advertising, your rights and how to contact us.",
         BASE + "/en/privacy/", en_privacy(), "en", BASE + "/privacy/"),
        ("en/terms", tpl_en, u"Terms of use | Goalzy",
         u"Terms for using Goalzy: content, intellectual property, permitted use, advertising and liability.",
         BASE + "/en/terms/", en_terms(), "en", BASE + "/terms/"),
        ("en/cookies", tpl_en, u"Cookie policy | Goalzy",
         u"The cookies Goalzy uses: essential, measurement and Google advertising, and how to control them.",
         BASE + "/en/cookies/", en_cookies(), "en", BASE + "/cookies/"),
        ("en/contact", tpl_en, u"Contact | Goalzy",
         u"Contact the Goalzy team for corrections, removal requests or advertising enquiries.",
         BASE + "/en/contact/", en_contact(), "en", BASE + "/contact/"),
        ]

    written = []
    for rel, tpl, title, desc, url, body, lang, pair in pages:
        html_text = build_page(tpl, title, desc, url, body, lang, pair)
        written.append(write_page(rel, html_text))

    # footer links + text fixes on every page
    files = glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True)
    counts = {"ar": 0, "en": 0, "ar-h4": 0, "en-h4": 0, "none": 0, "skip": 0}
    textfix = 0
    changed = 0
    for p in files:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        before = t
        t, kind = patch_footer(t)
        counts[kind] = counts.get(kind, 0) + 1
        t, n = fix_text(t)
        textfix += n
        if t != before:
            with open(p, "w", encoding="utf-8") as f:
                f.write(t)
            changed += 1

    sm = patch_sitemap()

    made, swapped, hosts = build_covers(files)
    retarget, unlinked, samples = fix_links(files)
    tagged = noindex_thin(files)
    dropped = sitemap_drop_thin()
    en_news = fill_en_news(files)

    print("adsense_patch: pages written %d" % len(written))
    for w in written:
        print("  %s" % w)
    print("adsense_patch: html files %d, changed %d, footer %s, text fixes %d, %s"
          % (len(files), changed, counts, textfix, sm))
    print("adsense_patch: links retargeted %d, unlinked %d, en_news intro %d, samples %s"
          % (retarget, unlinked, en_news, samples))
    print("adsense_patch: thin pages noindexed %d, sitemap entries dropped %d"
          % (tagged, dropped))
    print("adsense_patch: covers built %d, external images replaced %d, hosts %s"
          % (made, swapped, hosts))

    # content core: original long-form Arabic analyses built from the site's own tables
    try:
        import content_patch
        content_patch.main()
    except Exception as exc:  # keep the deploy alive, but say so loudly in the log
        print("content_patch: FAILED %r" % (exc,))

    # AdSense loader in <head> of Goalzy pages only (new article pages included)
    ads = inject_adsense()
    print("adsense_patch: adsense code added to %d pages (pub %s)" % (ads, ADS_PUB))

    return 0


if __name__ == "__main__":
    sys.exit(main())
