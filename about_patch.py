# -*- coding: utf-8 -*-
"""يعيد كتابة صفحة /about/ بلا ذكر أسماء أي مصدر أو منصة خارجية.

يعمل على site/about/index.html داخل مجلد البناء.
"""
import os
import re
import sys

PAGE = "site/about/index.html"

SOURCES = (
    u"<h3>المصادر</h3>"
    u"<p>نستخدم تغذيات RSS المنشورة وواجهات بيانات رياضية عامة للاستخلاص فقط "
    u"(عنوان وملخص ورابط)، ولا ننشر نص أي مقال أصلي. صورة الخبر تُعرض من رابطها "
    u"المباشر مع نسبتها لصاحبها، ونلتزم بأقل قدر من المحتوى: ملخص بصياغتنا + رابط "
    u"للقراءة الأصلية. أي طلب إزالة يُنفَّذ في أقرب تحديث.</p>"
)

DATA = (
    u"<h3>بيانات المباريات والجداول</h3>"
    u"<p>النتائج والمواعيد والجداول تأتي من واجهات بيانات رياضية عامة، للاستخدام "
    u"غير التجاري، دون أي إيحاء برعاية أو شراكة رسمية.</p>"
)


def drop_section(t, head):
    m = re.search(u"<h3[^>]*>\\s*" + re.escape(head), t)
    if not m:
        return t, False
    nxt = re.search(u"<h3[^>]*>", t[m.end():])
    end = m.end() + nxt.start() if nxt else len(t)
    return t[:m.start()] + t[end:], True


def main():
    if not os.path.isfile(PAGE):
        print("about_patch: no page")
        return 0
    t = open(PAGE, encoding="utf-8").read()
    before = t

    t, a = drop_section(t, u"مصادر الأخبار المستخدمة حاليًا")
    t, b = drop_section(t, u"شروط المصادر وحدود الاستخدام")
    t, c = drop_section(t, u"بيانات المباريات والجداول")

    anchor = u"<h3>ما نلتزم به</h3>"
    i = t.find(anchor)
    if i < 0:
        t = t + SOURCES + DATA
    else:
        j = re.search(u"<h3[^>]*>", t[i + len(anchor):])
        pos = i + len(anchor) + j.start() if j else len(t)
        t = t[:pos] + SOURCES + DATA + t[pos:]

    # جملة النسخة الإنجليزية تسمّي مصادرها بالاسم: نستبدلها بصيغة عامة
    t = re.sub(u"الأخبار الإنجليزية في نسخة /en/.*?بالأسلوب نفسه:",
               u"الأخبار الإنجليزية في نسخة /en/ تُجمع من المصادر نفسها وبالأسلوب نفسه:",
               t, flags=re.S)

    # بقايا أسماء قد تكون تسببت بها تعديلات سابقة
    for frag in (u"<li><b> عربية</b>", u"OpenLigaDB", u"ESPN",
                 u"BBC Sport", u"CBS Sports", u"Daily News Egypt"):
        t = t.replace(frag, u"")

    if t != before:
        open(PAGE, "w", encoding="utf-8").write(t)
        print("about_patch: rewritten (%d -> %d bytes) sections %s%s%s"
              % (len(before), len(t), a, b, c))
    else:
        print("about_patch: nothing to change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
