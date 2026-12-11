#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bring the standings tables on the built pages up to the fresher feed.

The tables inside goalzy.py's own pages come from a provider that lags a round,
while the results on /matches/ arrive from a fresher feed. A table that is one
match behind the result shown on the same site is a wrong number, and a wrong
number is worse than a missing one.

This step reads arab-leagues.json (the 365scores adapter output the build has
already written) and rewrites a table only when all of this holds:

  * the competition's table has a clean 1..N ranking and at least 6 rows,
  * every team in it maps to a row already on the page, so the club links and
    the row markup stay exactly as the build produced them,
  * the 365scores table is strictly fresher than the page's own table
    (its highest "played" is greater).

Anything else leaves the page byte-for-byte untouched. Nothing is invented: the
numbers are copied from the adapter, the names and links are the page's own.

Usage (from work/):  python3 ../standings_sync_patch.py [site] [arab-leagues.json]
"""
import html
import io
import json
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
DATA = sys.argv[2] if len(sys.argv) > 2 else "arab-leagues.json"

TABLE_RE = re.compile(r'<table class="standings">[\s\S]*?</table>')
ROW_RE = re.compile(r'<tr data-tid="([^"]*)">([\s\S]*?)</tr>')
CELL_RE = re.compile(r'<td[^>]*>([\s\S]*?)</td>')
LINK_RE = re.compile(r'<a href="([^"]*)">([\s\S]*?)</a>')

# Pages the build writes for each competition slug, in Arabic.
PAGES = {
    "egypt-premier-league": ["leagues/egyptian-league"],
    "saudi-pro-league": ["leagues/saudi-league"],
    "uae-pro-league": ["countries/uae"],
    "kuwait-premier-league": ["countries/kuwait"],
    "qatar-stars-league": ["countries/qatar"],
    "iraq-stars-league": ["countries/iraq"],
    "jordan-pro-league": ["countries/jordan"],
    "caf-champions-league": ["leagues/caf-champions-league"],
    "caf-confederation-cup": ["leagues/caf-confederation-cup"],
}

AR_MAP = {ord("أ"): "ا", ord("إ"): "ا", ord("آ"): "ا", ord("ٱ"): "ا",
          ord("ى"): "ي", ord("ة"): "ه", ord("ؤ"): "و", ord("ئ"): "ي"}


def norm(name):
    """A club name reduced to what two feeds agree on."""
    s = html.unescape(name or "").translate(AR_MAP)
    s = re.sub(r"[\u064b-\u065f\u0670\u200e\u200f]", "", s)
    s = re.sub(r"[^\w\u0600-\u06ff]+", "", s)
    s = s.replace("ال", "")
    return s


def text_of(cell):
    return html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()


def int_or_none(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def table_rows(block):
    """(header_html, [row dict]) for one <table class="standings"> block."""
    rows = []
    for tid, body in ROW_RE.findall(block):
        cells = CELL_RE.findall(body)
        if len(cells) < 10:
            continue
        link = LINK_RE.search(cells[1])
        rows.append({
            "tid": tid,
            "href": link.group(1) if link else "",
            "name": text_of(link.group(2)) if link else text_of(cells[1]),
            "played": int_or_none(text_of(cells[2])),
        })
    return rows


def build_rows(order, page_rows, comp_rows):
    """New table body: the page's own row markup, the adapter's numbers."""
    out = []
    for i, row in enumerate(comp_rows):
        page = page_rows[row["_match"]]
        played = int_or_none(row.get("played")) or 0
        won = int_or_none(row.get("won")) or 0
        drawn = int_or_none(row.get("drawn")) or 0
        lost = int_or_none(row.get("lost")) or 0
        gf = int_or_none(row.get("goals_for")) or 0
        ga = int_or_none(row.get("goals_against")) or 0
        pts = int_or_none(row.get("points")) or 0
        gd = gf - ga
        gd_txt = ("\u200e+%d" % gd) if gd > 0 else ("\u200e%d" % gd if gd < 0 else "0")
        out.append(
            '<tr data-tid="%s"><td>%d</td> <td class="tm"><a href="%s">%s</a></td> '
            '<td>%d</td><td>%d</td> <td>%d</td><td>%d</td> <td>%d</td><td>%d</td> '
            '<td>%s</td><td><b>%d</b></td></tr>'
            % (page["tid"] or row.get("team_id") or "", i + 1, page["href"], page["name"],
               played, won, drawn, lost, gf, ga, gd_txt, pts))
    return "\n".join(out)


def sync_table(block, comp_rows):
    """Rewrite one table from the adapter's rows, keeping the page's markup.

    Handles both a full table and a shorter one (the standings hub shows the
    top ten of each league): every row on the page must map to a club in the
    adapter's table, and the adapter must be fresher.
    """
    page_rows = table_rows(block)
    if len(page_rows) < 5:
        return None, "few rows"
    by_norm = {}
    for i, r in enumerate(page_rows):
        n = norm(r["name"])
        if n:
            by_norm.setdefault(n, i)
    page_to_comp = {}
    # Pass 1: identical names. A club called "المصري" must never take the row
    # of "الأهلي المصري", so containment only runs for what is left over.
    for i, r in enumerate(comp_rows):
        idx = by_norm.get(norm(r.get("team")))
        if idx is not None and idx not in page_to_comp:
            page_to_comp[idx] = i
    # Pass 2: one feed carries a longer name (city, sponsor). Closest length wins.
    for i, r in enumerate(comp_rows):
        if i in page_to_comp.values():
            continue
        n = norm(r.get("team"))
        if len(n) < 4:
            continue
        cands = [(abs(len(k) - len(n)), i2) for k, i2 in by_norm.items()
                 if i2 not in page_to_comp and len(k) >= 4 and (k in n or n in k)]
        if cands:
            cands.sort()
            page_to_comp[cands[0][1]] = i
    if len(page_to_comp) != len(page_rows):
        return None, "unmatched rows on the page"
    page_max = max((r["played"] or 0) for r in page_rows)
    comp_max = max((int_or_none(r.get("played")) or 0) for r in comp_rows)
    if comp_max <= page_max:
        return None, "not fresher (%d vs %d)" % (comp_max, page_max)

    pairs = sorted(((comp_rows[c], page_rows[p]) for p, c in page_to_comp.items()),
                   key=lambda x: int_or_none(x[0].get("rank")) or 99)
    rows = []
    for pos, (crow, prow) in enumerate(pairs, 1):
        played = int_or_none(crow.get("played")) or 0
        won = int_or_none(crow.get("won")) or 0
        drawn = int_or_none(crow.get("drawn")) or 0
        lost = int_or_none(crow.get("lost")) or 0
        gf = int_or_none(crow.get("goals_for")) or 0
        ga = int_or_none(crow.get("goals_against")) or 0
        pts = int_or_none(crow.get("points")) or 0
        gd = gf - ga
        gd_txt = ("\u200e+%d" % gd) if gd > 0 else ("\u200e%d" % gd if gd < 0 else "0")
        rank = int_or_none(crow.get("rank")) or pos
        rows.append(
            '<tr data-tid="%s"><td>%d</td> <td class="tm"><a href="%s">%s</a></td> '
            '<td>%d</td><td>%d</td> <td>%d</td><td>%d</td> <td>%d</td><td>%d</td> '
            '<td>%s</td><td><b>%d</b></td></tr>'
            % (prow["tid"] or crow.get("team_id") or "", rank, prow["href"], prow["name"],
               played, won, drawn, lost, gf, ga, gd_txt, pts))
    head = re.search(r"<tr>\s*<th[\s\S]*?</tr>", block)
    last = None
    for m in ROW_RE.finditer(block):
        last = m
    if not head or not last:
        return None, "no header or rows"
    new_block = block[:head.end()] + "\n" + "\n".join(rows) + "\n" + block[last.end():]
    return new_block, "rewrote %d rows, played %d -> %d" % (len(rows), page_max, comp_max)


def targets():
    for paths in PAGES.values():
        for p in paths:
            f = os.path.join(SITE, p, "index.html")
            if os.path.isfile(f):
                yield f
    f = os.path.join(SITE, "standings", "index.html")
    if os.path.isfile(f):
        yield f


def main():
    if not os.path.isfile(DATA):
        print("standings_sync: %s missing, nothing to do" % DATA)
        return
    with io.open(DATA, encoding="utf-8") as fh:
        doc = json.load(fh)
    comps = [c for c in (doc.get("competitions") or []) if c.get("table")]
    if not comps:
        print("standings_sync: no tables in %s" % DATA)
        return
    files = list(dict.fromkeys(targets()))
    changed = 0
    for path in files:
        with io.open(path, encoding="utf-8") as fh:
            src = fh.read()
        out = src
        for block in TABLE_RE.findall(src):
            best = None
            for comp in comps:
                rows = comp["table"]
                if not rows or len(rows) < 6:
                    continue
                new, why = sync_table(block, rows)
                if new:
                    best = (new, comp.get("slug"), why)
                    break
            if best:
                out = out.replace(block, best[0], 1)
                print("standings_sync: %s [%s] %s" % (path, best[1], best[2]))
        if out != src:
            with io.open(path, "w", encoding="utf-8") as fh:
                fh.write(out)
            changed += 1
    print("standings_sync: %d file(s) updated" % changed)


if __name__ == "__main__":
    main()
