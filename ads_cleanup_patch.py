# -*- coding: utf-8 -*-
"""Remove third-party ad-network injection (Adsterra/Adcash chain) and the
stray topbar badge from every generated HTML page.

Idempotent: safe on pages that never carried the ad slot.
"""
import io
import os
import re
import sys

SCRIPT_RE = re.compile(
    r"<script(?![^>]*\bsrc=)[^>]*>(?:(?!</script>)[\s\S])*?"
    r"(?:atOptions|aclib|czernik\.org|acscdn\.com)"
    r"(?:(?!</script>)[\s\S])*?</script>",
    re.I,
)
SLOT_RE = re.compile(r'<div class="gz-ad"[^>]*>\s*</div>', re.I)
CSS_RE = re.compile(r'<style id="gz-ad-css">[\s\S]*?</style>', re.I)
BADGE_AR = re.compile(r'<span class="badge">\s*أخبار ونتائج\s*</span>')
BADGE_EN = re.compile(r'<span class="badge">\s*News\s*(?:&amp;|&|and)?\s*results\s*</span>', re.I)


def clean(path):
    h = io.open(path, encoding="utf-8").read()
    orig = h
    h, n_script = SCRIPT_RE.subn("", h)
    h, n_slot = SLOT_RE.subn("", h)
    h, n_css = CSS_RE.subn("", h)
    h, n_badge = BADGE_AR.subn("", h)
    h, n_badge2 = BADGE_EN.subn("", h)
    if h != orig:
        io.open(path, "w", encoding="utf-8").write(h)
        return (n_script, n_slot, n_css, n_badge + n_badge2)
    return None


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    pages = scripts = slots = badges = 0
    for dirpath, _d, filenames in os.walk(root):
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            res = clean(os.path.join(dirpath, fn))
            pages += 1
            if res:
                scripts += res[0]
                slots += res[1]
                badges += res[3]
    print("ads_cleanup: %d pages scanned, %d ad scripts removed, %d slots removed, %d badges removed"
          % (pages, scripts, slots, badges))


if __name__ == "__main__":
    main()
