#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: match pages get a real H1, and pre-match pages that have
no events and no line-ups get noindex,follow.

Rules:
  * every match page (ar + en) gets an <h1> built from its <title>.
  * a match page is "thin" when it has no events and no line-ups:
      - English pages still carry the two placeholder panels
        ("Events are pulled from the data provider ...",
         "Line-ups are published when officially announced ...")
      - Arabic pages render an empty  <div class="grid"> </div>
    Thin pages: robots noindex,follow + placeholder panels removed.
    They stay in sitemap.xml (lastmod = build date) so Google recrawls them
    as soon as the match is played and the page becomes indexable again.
  * pages with real events or line-ups stay indexable.
Idempotent: a page already carrying <h1> and the right robots meta is skipped.
"""
import html
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"

EN_EVENTS_PH = "Events are pulled from the data provider"
EN_LINEUPS_PH = "Line-ups are published when officially"
AR_EMPTY_GRID = re.compile(r'<div class="grid">\s*</div>')

RE_EN_EVENTS_PANEL = re.compile(
    r'<div class="panel"><h3>Match events</h3><ul><li class="meta">Events are pulled[^<]*</li></ul></div>\s*')
RE_EN_LINEUPS_PANEL = re.compile(
    r'<div class="panel"><h3>Line-ups</h3>\s*<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;font-size:13px">\s*'
    r'<div><b>[^<]*</b><ul><li class="meta">Line-ups are published[^<]*</li></ul></div>\s*'
    r'<div><b>[^<]*</b><ul><li class="meta">Line-ups are published[^<]*</li></ul></div>\s*</div></div>\s*')
RE_EMPTY_GRID = re.compile(r'<div class="grid">\s*</div>\s*')


def clean_title(t):
    t = html.unescape(t or "").strip()
    for suf in (" | Goalzy", " — Goalzy", " - Goalzy"):
        if t.endswith(suf):
            t = t[: -len(suf)].strip()
    return t


def process(path, lang):
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    orig = h
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    h1_text = clean_title(m.group(1)) if m else ""

    if lang == "en":
        thin = (EN_EVENTS_PH in h) and (EN_LINEUPS_PH in h)
    else:
        thin = bool(AR_EMPTY_GRID.search(h))

    if h1_text and "<h1" not in h:
        anchor = '<div class="panel" style="margin-bottom:16px">'
        i = h.find(anchor)
        if i > 0:
            h = (h[:i] +
                 '<h1 class="match-h1" style="font-size:22px;margin:0 0 12px;line-height:1.5">'
                 + html.escape(h1_text) + "</h1>" + h[i:])

    if thin:
        h = re.sub(r'<meta name="robots"[^>]*>\s*', "", h)
        if '<meta name="viewport"' in h:
            h = h.replace('<meta name="viewport"',
                          '<meta name="robots" content="noindex,follow">\n<meta name="viewport"', 1)
        if lang == "en":
            h = RE_EN_EVENTS_PANEL.sub("", h)
            h = RE_EN_LINEUPS_PANEL.sub("", h)
        h = RE_EMPTY_GRID.sub("", h)

    if h != orig:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(h)
        return True, thin
    return False, thin


def main():
    stats = {"en": [0, 0], "ar": [0, 0], "changed": 0}
    for lang, sub in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        d = os.path.join(ROOT, sub)
        if not os.path.isdir(d):
            print("thin_patch: missing dir", d)
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            changed, thin = process(p, lang)
            stats[lang][0] += 1
            stats[lang][1] += 1 if thin else 0
            stats["changed"] += 1 if changed else 0
    print("thin_patch: ar pages %d (noindex %d) | en pages %d (noindex %d) | files changed %d"
          % (stats["ar"][0], stats["ar"][1], stats["en"][0], stats["en"][1], stats["changed"]))


if __name__ == "__main__":
    main()
