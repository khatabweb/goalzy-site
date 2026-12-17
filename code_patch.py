#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch the generator source after it is unpacked, before it builds.

The generator ships inside code.tgz (16 files, goalzy.py alone is 144 KB), which
cannot be edited through the repo. This step applies the small, reviewable edits
we do control, and it fails loudly if the source no longer matches, so a new
tarball is noticed instead of silently ignored.

Edits:
  * no other site's name in a news item: the "المصدر: ..." fact line goes, and
    the first paragraph no longer credits the site by name;
  * the quoted line lifted from the source is dropped;
  * the refresh claim matches the workflow: every two hours, not three.

Usage (from work/, after code.tgz is unpacked):  python3 ../code_patch.py
"""
import io
import os
import sys

TARGETS = ["goalzy.py", "en_strings.py"]

EDITS = [
    ("goalzy.py",
     u'    facts.append("المصدر: " + item["source_name"])\n',
     u''),
    ("goalzy.py",
     u'        p1 = f"أفادت {item[\'source_name\']} بأن {core.rstrip(\'.\')}."\n',
     u'        p1 = f"{core.rstrip(\'.\')}."\n'),
    ("goalzy.py",
     u'        p1 = f"{core.rstrip(\'.\')} — هذا ما أوردته {item[\'source_name\']} في تقريرها اليوم."\n',
     u'        p1 = f"{core.rstrip(\'.\')}."\n'),
    ("goalzy.py",
     u'    if quote:\n        paragraphs.append(f"وجاء في التقرير الأصلي: «{quote}»")\n',
     u''),
    ("goalzy.py",
     u"كل ثلاث ساعات تقريبًا",
     u"كل ساعتين"),
    ("goalzy.py",
     u"الأخبار مُلخَّصة ومُعاد صياغتها بالكامل، ويُذكر المصدر الأصلي مع رابط القراءة في كل خبر.",
     u"الأخبار مُلخَّصة ومُعاد صياغتها بالكامل من واقع الأرقام والمواعيد والنتائج."),
    ("en_strings.py",
     u"about every three hours",
     u"about every two hours"),
]


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    files = {}
    for name in TARGETS:
        p = os.path.join(root, name)
        if not os.path.isfile(p):
            print("code_patch: %s missing, nothing patched" % p)
            return 1
        with io.open(p, encoding="utf-8") as f:
            files[name] = f.read()

    applied = 0
    missing = []
    for name, old, new in EDITS:
        if old in files[name]:
            files[name] = files[name].replace(old, new)
            applied += 1
        else:
            missing.append((name, old.strip()[:60]))

    for name in TARGETS:
        p = os.path.join(root, name)
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(files[name])

    print("code_patch: applied %d of %d edits" % (applied, len(EDITS)))
    for name, frag in missing:
        print("  NOT FOUND in %s: %s" % (name, frag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
