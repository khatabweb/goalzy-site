# -*- coding: utf-8 -*-
"""Goalzy: Adsterra banner slots (runs on the built site/ directory).

Two banner units were created in the Adsterra publisher account for
goalzy.kw4s.com:
  300x250  key 12e04fe7cb16ef3274de8dc250a53690
  728x90   key 1743d76d0dbd288ad030ea14f8c2de25

One unit per page (Adsterra's atOptions is a page-level global, so two units on
the same page would collide):
  * article pages  -> 300x250 after the intro, in the flow of the text
  * every other page -> one slot just before </main>: 728x90 on wide screens,
    300x250 on narrow screens, chosen at runtime

No popunder, no social bar, no overlay: banners only, and the slot reserves its
height so the layout does not jump.
"""
import glob
import os
import re

SITE = "site"

KEY_300 = "12e04fe7cb16ef3274de8dc250a53690"
KEY_728 = "1743d76d0dbd288ad030ea14f8c2de25"
HOST = "https://czernik.org/22/"

CSS = (
    "<style id=\"gz-ad-css\">"
    ".gz-ad{display:flex;justify-content:center;align-items:center;margin:26px auto;"
    "max-width:100%;overflow:hidden}"
    ".gz-ad[data-slot=\"inarticle\"]{min-height:250px}"
    ".gz-ad[data-slot=\"bottom\"]{min-height:90px}"
    "@media(max-width:759px){.gz-ad[data-slot=\"bottom\"]{min-height:250px}}"
    "</style>"
)

COLLAPSE_INARTICLE = (
    "<script>setTimeout(function(){var c=document.getElementById('gz-ad-inarticle');"
    "if(c&&!c.querySelector('iframe')&&!c.querySelector('img')){c.style.display='none';}},6000);</script>"
)

COLLAPSE_BOTTOM = (
    "<script>setTimeout(function(){var c=document.getElementById('gz-ad-bottom');"
    "if(c&&!c.querySelector('iframe')&&!c.querySelector('img')){c.style.display='none';}},6000);</script>"
)

INARTICLE = (
    "<div class=\"gz-ad\" data-gz-ad=\"1\" data-slot=\"inarticle\" id=\"gz-ad-inarticle\">"
    "<script>atOptions={'key':'%s','format':'iframe','height':250,'width':300,'params':{}};</script>"
    "<script data-cfasync=\"false\" src=\"%s%s\"></script>"
    "</div>"
    "%s" % (KEY_300, HOST, KEY_300, COLLAPSE_INARTICLE)
)

BOTTOM = (
    "<div class=\"gz-ad\" data-gz-ad=\"1\" data-slot=\"bottom\" id=\"gz-ad-bottom\"></div>"
    "<script>(function(){var c=document.getElementById('gz-ad-bottom');if(!c)return;"
    "var wide=window.innerWidth>=760;"
    "var a=document.createElement('script');"
    "a.text=wide?\"atOptions={'key':'%s','format':'iframe','height':90,'width':728,'params':{}};\""
    ":\"atOptions={'key':'%s','format':'iframe','height':250,'width':300,'params':{}};\";"
    "c.appendChild(a);"
    "var s=document.createElement('script');s.async=true;"
    "s.src='%s'+(wide?'%s':'%s');c.appendChild(s);})();</script>"
    "%s"
    % (KEY_728, KEY_300, HOST, KEY_728, KEY_300, COLLAPSE_BOTTOM)
)


def is_article(path):
    p = path.replace(os.sep, "/")
    return "/blog/" in p and p.count("/blog/") == 1 and p.endswith("/index.html") \
        and not p.endswith("/blog/index.html")


def add_css(t):
    if "gz-ad-css" in t:
        return t
    if "</head>" in t:
        return t.replace("</head>", CSS + "</head>", 1)
    return t


def insert_after_intro(t, block):
    """Put the in-article unit after the intro paragraph that follows the cover."""
    m = re.search(r"(?is)<main[^>]*>", t)
    if not m:
        return None
    start = m.end()
    fig = t.find("</figure>", start)
    if fig != -1:
        nxt = t.find("</p>", fig)
        if nxt != -1:
            idx = nxt + 4
            return t[:idx] + "\n" + block + t[idx:]
    idx = -1
    for _ in range(2):
        nxt = t.find("</p>", start)
        if nxt == -1:
            break
        idx = nxt + 4
        start = idx
    if idx == -1:
        return None
    return t[:idx] + "\n" + block + t[idx:]


def insert_before_main_end(t, block):
    m = None
    for m in re.finditer(r"(?i)</main>", t):
        pass
    if m is None:
        return None
    return t[:m.start()] + block + "\n" + t[m.start():]


def main():
    if not os.path.isdir(SITE):
        print("adsterra_patch: no site/ directory")
        return 1
    files = glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True)
    inart = 0
    bottom = 0
    skipped = 0
    for p in files:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        if "data-gz-ad" in t:
            skipped += 1
            continue
        t = add_css(t)
        out = None
        if is_article(p):
            out = insert_after_intro(t, INARTICLE)
            if out is not None:
                inart += 1
        if out is None:
            out = insert_before_main_end(t, BOTTOM)
            if out is not None:
                bottom += 1
        if out is None:
            skipped += 1
            continue
        with open(p, "w", encoding="utf-8") as f:
            f.write(out)
    print("adsterra_patch: html %d, in-article 300x250 %d, bottom banner %d, skipped %d"
          % (len(files), inart, bottom, skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
