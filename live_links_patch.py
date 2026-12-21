#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Link each match page to its live-stream page.

The live pages are only reachable from sitemap.xml today. This step puts a
"بث مباشر" link near the top of the matching match page (Arabic and English),
so the pages are one click from the page people already land on.

Usage (from work/):  python3 ../live_links_patch.py site
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
MARK = "gz-live-link"
STYLE = ("display:inline-block;margin:0 0 12px;padding:8px 14px;border-radius:8px;"
         "background:#0b6b3a;color:#fff;font-weight:700;text-decoration:none")


def live_slugs():
    out = set()
    folder = os.path.join(SITE, "live")
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        if os.path.isfile(os.path.join(folder, name, "index.html")):
            out.add(name)
    return out


def label_for(live_page, lang):
    """Match the link text to what the live page actually offers."""
    try:
        with io.open(live_page, encoding="utf-8") as fh:
            head = fh.read(4000)
    except OSError:
        head = ""
    if lang == "en":
        if "Kick-off" in head or "kick-off" in head:
            return "Kick-off time and match details"
        return "Match result"
    if "موعد مباراة" in head:
        return "موعد المباراة وبياناتها"
    if "النتيجة الآن" in head:
        return "النتيجة الآن"
    return "النتيجة النهائية"


def link_into(page, slug, lang):
    with io.open(page, encoding="utf-8") as fh:
        src = fh.read()
    if MARK in src:
        return 0
    label = label_for(os.path.join(SITE, "live", slug, "index.html"), lang)
    href = "/live/%s/" % slug
    if lang == "en":
        href = "/en" + href
    block = '<a id="%s" style="%s" href="%s">%s</a>' % (MARK, STYLE, href, label)
    m = re.search(r"(?is)<h1[^>]*>[\s\S]*?</h1>", src)
    if m:
        out = src[:m.end()] + block + src[m.end():]
    elif '<div class="panel"' in src:
        i = src.find('<div class="panel"')
        out = src[:i] + block + src[i:]
    else:
        return 0
    with io.open(page, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1


def main():
    slugs = live_slugs()
    if not slugs:
        print("live links: no live pages, skipped")
        return
    added = 0
    for lang, sub in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        folder = os.path.join(SITE, sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if name not in slugs:
                continue
            page = os.path.join(folder, name, "index.html")
            if not os.path.isfile(page):
                continue
            added += link_into(page, name, lang)
    print("live links: %d match page(s) linked to their live page (of %d live pages)"
          % (added, len(slugs)))

    try:
        import live_gone_patch
        live_gone_patch.main()
    except Exception as exc:  # noqa: BLE001
        print("live gone: skipped (%s)" % exc)

    try:
        import live_cards_times_patch
        live_cards_times_patch.main()
    except Exception as exc:  # noqa: BLE001
        print("live cards: skipped (%s)" % exc)

    try:
        import adsense_articles_18dec_patch
        adsense_articles_18dec_patch.main()
    except Exception as exc:  # noqa: BLE001
        print("articles 18dec: skipped (%s)" % exc)

    try:
        import adsense_articles_20dec_patch
        adsense_articles_20dec_patch.main()
    except Exception as exc:  # noqa: BLE001
        print("articles 20dec: skipped (%s)" % exc)

    try:
        import home_text_patch
        home_text_patch.main("site")
    except Exception as exc:  # noqa: BLE001
        print("home text: skipped (%s)" % exc)

    try:
        import match_index_patch
        match_index_patch.main()
    except Exception as exc:  # noqa: BLE001
        print("match index: skipped (%s)" % exc)

    try:
        import matches_text_patch
        matches_text_patch.main("site")
    except Exception as exc:  # noqa: BLE001
        print("matches text: skipped (%s)" % exc)

    try:
        import prematch_form_patch
        prematch_form_patch.main("site")
    except Exception as exc:  # noqa: BLE001
        print("prematch form: skipped (%s)" % exc)


if __name__ == "__main__":
    main()

try:
    import final_sitemap_clean as _fsc
    _fsc.main()
except Exception as _e:
    print("final_sitemap_clean skipped: %s" % _e)
