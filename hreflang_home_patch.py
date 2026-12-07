# -*- coding: utf-8 -*-
"""Fix the language pairing of the site's two homepages and its language switch.

Defects this repairs, all in generated HTML:

1. goalzy.py writes ar/en/x-default alternates on inner pages, but the Arabic
   homepage ships without them.
2. site/en/index.html (written by the English homepage guard) carries the
   matches page's alternates, telling Google the English homepage is a copy of
   /en/matches/.
3. The header language switch on English pages is an empty anchor, and on some
   pages (the homepage, the country pages) it points at a different section
   than the page itself, so it sends readers to the wrong Arabic page.

Safe on every build: alternates are stripped and re-inserted; the switch is
only rewritten when the Arabic twin page actually exists in this build.
"""
import os
import re

BASE = "https://goalzy.kw4s.com"
SITE = "site"
HOMES = ("site/index.html", "site/en/index.html")
EN_ROOT = "site/en"

BLOCK = (
    '<link rel="alternate" hreflang="ar" href="%s/">\n'
    '<link rel="alternate" hreflang="en" href="%s/en/">\n'
    '<link rel="alternate" hreflang="x-default" href="%s/">\n'
) % (BASE, BASE, BASE)

LANG_ANY = re.compile(r'<a class="lang"[^>]*hreflang="ar"[^>]*>.*?</a>')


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
    t = LANG_ANY.sub('<a class="lang" href="/" hreflang="ar" lang="ar">Arabic</a>', t, count=1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(t)
    return "alternates %d -> 3" % was


def arabic_twin(rel):
    """site-relative path of the Arabic page for an English page."""
    if not rel.startswith("en/"):
        return None
    ar = rel[3:]
    if ar == "index.html":
        return ""
    if ar.endswith("/index.html"):
        return ar[: -len("index.html")]
    return None


def fix_switches():
    fixed = 0
    skipped = 0
    for dirpath, _dirs, files in os.walk(EN_ROOT):
        for name in sorted(files):
            if not name.endswith(".html"):
                continue
            p = os.path.join(dirpath, name)
            rel = os.path.relpath(p, SITE).replace(os.sep, "/")
            twin = arabic_twin(rel)
            if twin is None or not os.path.isfile(os.path.join(SITE, twin + "index.html")):
                skipped += 1
                continue
            url = "/" + twin
            with open(p, encoding="utf-8") as f:
                t = f.read()
            new = LANG_ANY.sub(
                '<a class="lang" href="%s" hreflang="ar" lang="ar">Arabic</a>' % url, t, count=1
            )
            if new != t:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(new)
                fixed += 1
    return fixed, skipped


def main():
    for p in HOMES:
        print("hreflang_home_patch: %s %s" % (p, fix_home(p)))
    fixed, skipped = fix_switches()
    print("hreflang_home_patch: language switch fixed on %d English pages, %d skipped (no Arabic twin)"
          % (fixed, skipped))


if __name__ == "__main__":
    main()
