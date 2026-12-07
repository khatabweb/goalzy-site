# -*- coding: utf-8 -*-
"""Fix the language pairing of the two homepages and the empty language switch.

Three defects this repairs, all in generated HTML:

1. goalzy.py writes ar/en/x-default alternates on every inner page, but the
   Arabic homepage ships without them.
2. site/en/index.html (written by the English homepage guard) carries the
   matches page's alternates, telling Google the English homepage is a copy of
   /en/matches/.
3. The header language switch on English pages is an empty anchor, and on the
   English homepage it points at /matches/ instead of the Arabic homepage, so
   there is nothing to click back to Arabic.

Safe on every build: alternates are stripped and re-inserted, and the switch is
only filled when its body is empty.
"""
import os
import re

BASE = "https://goalzy.kw4s.com"
HOMES = ("site/index.html", "site/en/index.html")
EN_ROOT = "site/en"

BLOCK = (
    '<link rel="alternate" hreflang="ar" href="%s/">\n'
    '<link rel="alternate" hreflang="en" href="%s/en/">\n'
    '<link rel="alternate" hreflang="x-default" href="%s/">\n'
) % (BASE, BASE, BASE)

LANG_EMPTY = re.compile(r'(<a class="lang"[^>]*hreflang="ar"[^>]*>)(\s*)(</a>)')
LANG_EN_HOME = re.compile(r'<a class="lang"[^>]*hreflang="ar"[^>]*>(?:\s*)</a>')


def fix_home(path):
    if not os.path.isfile(path):
        return "missing"
    with open(path, encoding="utf-8") as f:
        t = f.read()
    was = len(re.findall(r'<link[^>]+hreflang="[^"]+"[^>]*>', t))
    t = re.sub(r'<link[^>]+hreflang="[^"]+"[^>]*>\s*', "", t)
    if "</head>" not in t:
        return "no head"
    t = t.replace("</head>", BLOCK + "</head>", 1)
    if path == "site/en/index.html":
        t = LANG_EN_HOME.sub('<a class="lang" href="/" hreflang="ar" lang="ar">Arabic</a>', t, count=1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(t)
    return "alternates %d -> 3" % was


def fill_switch(root):
    """Give every English page a visible label on its language switch."""
    filled = 0
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".html"):
                continue
            p = os.path.join(dirpath, name)
            with open(p, encoding="utf-8") as f:
                t = f.read()
            new = LANG_EMPTY.sub(r'\1Arabic\3', t, count=1)
            if new != t:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(new)
                filled += 1
    return filled


def main():
    for p in HOMES:
        print("hreflang_home_patch: %s %s" % (p, fix_home(p)))
    print("hreflang_home_patch: language switch filled on %d English pages" % fill_switch(EN_ROOT))


if __name__ == "__main__":
    main()
