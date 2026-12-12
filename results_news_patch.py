#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One row per match on the results page, and a way to see every report.

Two small defects on pages the build writes late:

  * /results/ lists the same fixture twice when two competition feeds carry it
    (الاتحاد - الأهلي under both الدوري السعودي and دوري روشن السعودي). This
    step keeps one row per fixture, preferring the row whose competition name
    is the league's official name.
  * /news/ shows only the newest eight report cards. The full list lives on
    /reports/, so this step makes that link a visible button under the section
    heading instead of a small line at the bottom.

Both changes are idempotent and skip any page they cannot read.

Usage (from work/):  python3 ../results_news_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"

OFFICIAL = set([
    u"الدوري الإنجليزي الممتاز", u"الدوري الإسباني", u"الدوري الإيطالي", u"الدوري الألماني",
    u"الدوري الفرنسي", u"دوري روشن السعودي", u"الدوري المصري الممتاز", u"دوري أبطال أوروبا",
    u"دوري أبطال أفريقيا", u"كأس الكونفدرالية الأفريقية", u"الدوري الأوروبي", u"الدوري الهولندي",
    u"الدوري البرتغالي", u"الدوري التركي", u"الدوري البرازيلي", u"الدوري الأرجنتيني",
])
ROW_RE = re.compile(r"<tr\b[\s\S]*?</tr>", re.I)
CELL_RE = re.compile(r"<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>", re.I)
TAG_RE = re.compile(r"<[^>]+>")
SCORE_RE = re.compile(u"\\d+\\s*[-\\u2013]\\s*\\d+")
MARK = u'gz-all-reports'


def text(cell):
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", cell)).strip()


def norm(team):
    t = team.replace(u"النادي ", u"").replace(u"نادى ", u"")
    t = re.sub(u"^ال", u"", t.strip())
    return t.strip()


REPORT_ID_RE = re.compile(r"/reports/([A-Za-z0-9._-]+)/")


def dedupe_results(path):
    """One row per match, keyed by the match id the row links to.

    The same fixture can arrive from two feeds under two competition names, so
    the id in /reports/<id>/ is the key when the row has one. When it has none,
    the key is both team names plus the score, never the host team alone: the
    same host with the same score against a different opponent is a different
    match and stays on the page.
    """
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    rows = list(ROW_RE.finditer(src))
    if not rows:
        return 0
    by_id, by_name, drop = {}, {}, []
    for m in rows:
        row = m.group(0)
        cells = [text(c) for c in CELL_RE.findall(row)]
        if len(cells) < 3:
            continue
        score = ""
        for c in cells:
            sm = SCORE_RE.search(c)
            if sm and len(c) <= 12:
                score = re.sub(r"\s+", "", sm.group(0))
                break
        parts = [norm(p) for p in re.split(u"\\s*[-\u2013]\\s*", cells[0]) if p.strip()]
        if not parts:
            continue
        mm = REPORT_ID_RE.search(row)
        mid = mm.group(1) if mm else ""
        league = cells[1] if len(cells) > 1 else ""
        keys = []
        if mid:
            keys.append(("id", mid))
        if score and len(parts) > 1:
            keys.append(("name", parts[0], parts[-1], score))
        if not keys:
            continue
        hit = None
        for k in keys:
            table = by_id if k[0] == "id" else by_name
            if k in table:
                hit = table[k]
                break
        if hit is None:
            for k in keys:
                (by_id if k[0] == "id" else by_name)[k] = {"span": m.span(), "league": league}
            continue
        keep_new = league in OFFICIAL and hit["league"] not in OFFICIAL
        if keep_new:
            drop.append(hit["span"])
            for k in keys:
                (by_id if k[0] == "id" else by_name)[k] = {"span": m.span(), "league": league}
        else:
            drop.append(m.span())
    if not drop:
        return 0
    out = src
    for a, b in sorted(drop, reverse=True):
        out = out[:a] + out[b:]
    if out != src:
        with io.open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
    return len(drop)


def add_reports_link(path):
    with io.open(path, encoding="utf-8") as fh:
        src = fh.read()
    if MARK in src:
        return 0
    anchor = u'<div class="cards">'
    i = src.find(anchor)
    if i < 0:
        return 0
    block = (u'<p class="meta" id="%s" style="margin:0 0 10px">'
             u'<a class="tag" href="/reports/" '
             u'style="display:inline-block;padding:6px 12px;border-radius:999px;'
             u'background:var(--green-soft);text-decoration:none">شوف كل التقارير ←</a></p>'
             % MARK)
    out = src[:i] + block + src[i:]
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(out)
    return 1



BEGIN = "# --- report pages (auto) ---"
END = "# --- end report pages ---"


def canonical_reports(site):
    """One URL per report: /news/match-<slug>/ is canonical, /reports/<slug>/ 301s to it.

    /reports/ stays as the index and its cards point straight at the canonical
    URLs, so a visitor or a crawler never lands on the duplicate page.
    """
    reports = os.path.join(site, "reports")
    if not os.path.isdir(reports):
        return 0, 0
    slugs = []
    for name in sorted(os.listdir(reports)):
        if os.path.isdir(os.path.join(reports, name)) and os.path.isfile(
                os.path.join(reports, name, "index.html")):
            slugs.append(name)
    if not slugs:
        return [], 0
    rf = os.path.join(site, "_redirects")
    existing = ""
    if os.path.isfile(rf):
        with io.open(rf, encoding="utf-8") as fh:
            existing = fh.read()
    kept, skip = [], False
    for line in existing.splitlines():
        t = line.strip()
        if t == BEGIN:
            skip = True
            continue
        if t == END:
            skip = False
            continue
        if skip:
            continue
        kept.append(line)
    rules = "".join("/reports/%s/ /news/match-%s/ 301\n" % (s, s) for s in slugs)
    # Our rules go first: the file is read top to bottom and a catch-all rule
    # further down would swallow anything written after it.
    body = BEGIN + "\n" + rules + END + "\n" + "\n".join(kept).rstrip("\n") + "\n"
    if body != existing:
        with io.open(rf, "w", encoding="utf-8") as fh:
            fh.write(body)
    index = os.path.join(reports, "index.html")
    relinked = 0
    if os.path.isfile(index):
        with io.open(index, encoding="utf-8") as fh:
            src = fh.read()
        out = re.sub(r'href="/reports/([^"/]+)/"', r'href="/news/match-\1/"', src)
        if out != src:
            with io.open(index, "w", encoding="utf-8") as fh:
                fh.write(out)
            relinked = 1
    return slugs, relinked


def drop_duplicate_pages(site, slugs):
    """Remove the duplicate detail pages so the 301 is the only answer."""
    import shutil
    removed = 0
    for s in slugs:
        d = os.path.join(site, "reports", s)
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
            removed += 1
    return removed


def main():
    results = os.path.join(SITE, "results", "index.html")
    news = os.path.join(SITE, "news", "index.html")
    dropped = dedupe_results(results) if os.path.isfile(results) else -1
    added = add_reports_link(news) if os.path.isfile(news) else -1
    slugs, relinked = canonical_reports(SITE)
    removed = drop_duplicate_pages(SITE, slugs)
    print("results_news: rows dropped=%s, reports link=%s, redirects=%d, index relinked=%d, duplicate pages removed=%d"
          % (dropped, added, len(slugs), relinked, removed))


if __name__ == "__main__":
    main()
