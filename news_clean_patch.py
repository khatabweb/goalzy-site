#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Late build step: no other site's name on a Goalzy page, and the real cadence.

The generator credits the RSS source inside every news item ("المصدر: ...") and
names it again in the first sentence and in a quoted line. Sayed's rule is that
no other site's name appears on Goalzy, and a credited copy is an AdSense risk,
so this step removes the name from the built pages and keeps the rephrased body.

It also fixes the refresh claim: the workflow runs `17 */2 * * *`, so the site
is rebuilt every two hours (twelve times a day), not every three hours.

Usage (from work/):  python3 ../news_clean_patch.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"

SOURCES = [
    u"اليوم السابع - رياضة", u"اليوم السابع", u"المنتخب", u"هي كورة",
    u"BBC Sport", u"ESPN FC", u"ESPN", u"CBS Sports", u"Daily News Egypt",
    u"Sky Sports", u"The Guardian", u"Reuters",
]

SRC_ALT = "|".join(re.escape(s) for s in sorted(SOURCES, key=len, reverse=True))

PATTERNS = [
    # the fact-box lines
    (re.compile(r"<li>[^<]*المصدر: *[^<]*</li>"), u""),
    (re.compile(r"<li>وقت النشر عند المصدر: *([^<]*)</li>"), u"<li>وقت النشر: \\1</li>"),
    # "أفادت <source> بأن <core>." -> "<core>."
    (re.compile(u"أفادت (?:%s) بأن " % SRC_ALT), u""),
    # "<core> — هذا ما أوردته <source> في تقريرها اليوم."
    (re.compile(u"\\s*—\\s*هذا ما أوردته (?:%s) في تقريرها اليوم\\." % SRC_ALT), u"."),
    (re.compile(u"\\s*هذا ما أوردته (?:%s) في تقريرها اليوم\\." % SRC_ALT), u"."),
    # the quoted line lifted from the source
    (re.compile(u"<p>وجاء في التقرير الأصلي: «[^»]*»</p>"), u""),
    (re.compile(u"وجاء في التقرير الأصلي: «[^»]*»"), u""),
    # any leftover plain credit
    (re.compile(u"المصدر: *(?:%s)" % SRC_ALT), u""),
    (re.compile(u"وفقًا لـ(?:%s)" % SRC_ALT), u""),
    # cadence: the workflow is `17 */2 * * *`
    (re.compile(u"كل ثلاث ساعات تقريبًا"), u"كل ساعتين"),
    (re.compile(u"كل ثلاث ساعات"), u"كل ساعتين"),
    (re.compile(u"about every three hours"), u"about every two hours"),
    (re.compile(u"every three hours"), u"every two hours"),
]

TIDY = [
    (re.compile(u"<p>\\.\\s*</p>"), u""),
    (re.compile(u"\\.\\s*\\.\\s*"), u". "),
    (re.compile(u"<p>\\s+"), u"<p>"),
    (re.compile(u"\\s+</p>"), u"</p>"),
    (re.compile(u"<p>\\."), u"<p>"),
]


def main():
    if not os.path.isdir(SITE):
        print("news_clean: no site/ directory")
        return 1
    pages = hits = 0
    for root, _dirs, files in os.walk(SITE):
        for f in files:
            if not f.endswith(".html"):
                continue
            p = os.path.join(root, f)
            try:
                with io.open(p, encoding="utf-8") as fh:
                    t = fh.read()
            except Exception:
                continue
            if not re.search(u"المصدر|ثلاث ساعات|three hours", t):
                continue
            before = t
            n = 0
            for rx, rep in PATTERNS:
                t, k = rx.subn(rep, t)
                n += k
            for rx, rep in TIDY:
                t = rx.sub(rep, t)
            if t != before:
                with io.open(p, "w", encoding="utf-8") as fh:
                    fh.write(t)
                pages += 1
                hits += n
    print("news_clean: pages rewritten %d, replacements %d" % (pages, hits))
    return 0


if __name__ == "__main__":
    sys.exit(main())
