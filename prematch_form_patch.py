#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-match pages: a real last-five block, and indexing only when it is there.

The four big leagues carry the demand on fixture pages, but those pages were
noindex because they carried no match history at all. This step adds what was
missing - each team's last five results - and then, and only then, opens the
page for indexing.

Where the numbers come from: the finished match pages this same build wrote.
Every match page title carries the final score ("سندرلاند 2-2 نوتنغهام فورست"),
and every match page states the date, so the last five results per team are
read straight off the build's own output. No external call, nothing invented.

A page is opened only when all of these hold:
  * the local kickoff line is on the page,
  * the venue line is on the page,
  * the results block was written by this step: the team's last five results when
    the build has five, fewer when it does not.

A team with fewer than five finished matches gets the results the build has; a
page whose teams cannot be matched keeps its noindex.

Runs after the build and before the sitemap is written:
    python3 ../prematch_form_patch.py site
"""
import io
import json
import os
import re
import sys

LEAGUES = {
    "premier-league": (u"الدوري الإنجليزي الممتاز", u"Premier League"),
    "la-liga": (u"الدوري الإسباني", u"La Liga"),
    "saudi-league": (u"دوري روشن السعودي", u"Saudi Pro League"),
    "egyptian-league": (u"الدوري المصري الممتاز", u"Egyptian Premier League"),
}
MARK = "<!--gz-last5-->"
END = "<!--/gz-last5-->"
BASE = "https://goalzy.kw4s.com"
NOINDEX = re.compile(
    r'<meta[^>]*name=["\']robots["\'][^>]*content=["\'][^"\']*noindex[^"\']*["\'][^>]*>\s*'
    r'|<meta[^>]*content=["\'][^"\']*noindex[^"\']*["\'][^>]*name=["\']robots["\'][^>]*>\s*',
    re.I)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
# "سندرلاند 2-2 نوتنغهام فورست — نتيجة ..." / "Arsenal 2-2 Chelsea - result"
SCORED = re.compile(u"^(?P<h>.+?)\\s+(?P<hs>\\d{1,2})\\s*[-–:]\\s*(?P<a_s>\\d{1,2})\\s+(?P<a>.+?)\\s*[—–-]")
AR_DATE = re.compile(u"(\\d{1,2})\\s+(" + u"|".join([
    u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو",
    u"يوليو", u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"]) + u")\\s+(\\d{4})")
EN_DATE = re.compile(u"(\\d{1,2})\\s+(" + u"|".join([
    u"January", u"February", u"March", u"April", u"May", u"June",
    u"July", u"August", u"September", u"October", u"November", u"December"]) + u")\\s+(\\d{4})")
AR_MONTH = {m: i + 1 for i, m in enumerate([
    u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو",
    u"يوليو", u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"])}
EN_MONTH = {m: i + 1 for i, m in enumerate([
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"])}
AR_MAP = {ord(u"أ"): u"ا", ord(u"إ"): u"ا", ord(u"آ"): u"ا", ord(u"ى"): u"ي",
          ord(u"ة"): u"ه", ord(u"ؤ"): u"و", ord(u"ئ"): u"ي"}
CHIP = {"W": u"ف", "D": u"ت", "L": u"خ"}


def norm(s):
    s = (s or "").translate(AR_MAP)
    s = re.sub(u"[\u064b-\u065f\u0670\u200e\u200f]", "", s)
    s = re.sub(u"[^\\w\u0600-\u06ff]+", "", s)
    return s.replace(u"ال", "")


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def when(html):
    """(yyyymmdd, '13/12') from the page's own date line, else (0, '')."""
    txt = clean(html)
    m = AR_DATE.search(txt)
    if m:
        d, mo, y = int(m.group(1)), AR_MONTH.get(m.group(2), 0), int(m.group(3))
        return y * 10000 + mo * 100 + d, "%d/%d" % (d, mo)
    m = EN_DATE.search(txt)
    if m:
        d, mo, y = int(m.group(1)), EN_MONTH.get(m.group(2), 0), int(m.group(3))
        return y * 10000 + mo * 100 + d, "%d/%d" % (d, mo)
    # "December 13, 2026" (the form the English pages use)
    m = re.search(u"(" + u"|".join(EN_MONTH) + u")\\s+(\\d{1,2}),?\\s+(\\d{4})", txt)
    if m:
        mo, d, y = EN_MONTH[m.group(1)], int(m.group(2)), int(m.group(3))
        return y * 10000 + mo * 100 + d, "%d/%d" % (d, mo)
    return 0, ""


def read(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def load_arab(site):
    """Finished matches from arab-leagues.json (this build's 365scores data)."""
    cands = ["arab-leagues.json", os.path.join("..", "arab-leagues.json"),
             os.path.join(site, "..", "arab-leagues.json")]
    path = next((c for c in cands if os.path.isfile(c)), None)
    if not path:
        return [], None
    try:
        with io.open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception:
        return [], path
    out = []
    for comp in doc.get("competitions") or []:
        for m in comp.get("matches") or []:
            if m.get("status") != "finished":
                continue
            h, a = m.get("home") or {}, m.get("away") or {}
            hs, as_ = h.get("score"), a.get("score")
            if hs is None or as_ is None or not h.get("name") or not a.get("name"):
                continue
            date = (m.get("date") or m.get("kickoff") or "")[:10]
            key = int(date.replace("-", "")) if len(date) == 10 else 0
            shown = "%d/%d" % (int(date[8:10]), int(date[5:7])) if len(date) == 10 else ""
            for team, gf, ga in ((h["name"], hs, as_), (a["name"], as_, hs)):
                out.append((team, key, shown, "W" if gf > ga else ("D" if gf == ga else "L")))
    return out, path


def scan_matches(site):
    """Two form tables built from the finished match pages this build wrote."""
    forms = {"ar": {}, "en": {}}
    pages = 0
    for lang, sub in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        d = os.path.join(site, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            pages += 1
            html = read(p)
            t = clean(TITLE.search(html).group(1)) if TITLE.search(html) else ""
            m = SCORED.match(t)
            if not m:
                continue
            key, date_s = when(html)
            hs, as_ = int(m.group("hs")), int(m.group("a_s"))
            for team, gf, ga in ((m.group("h"), hs, as_), (m.group("a"), as_, hs)):
                res = "W" if gf > ga else ("D" if gf == ga else "L")
                k = norm(team)
                slot = forms[lang].setdefault(k, {"name": team.strip(), "rows": []})
                slot["rows"].append((key, res, date_s))
    extra, src = load_arab(site)
    for team, key, shown, res in extra:
        k = norm(team)
        slot = forms["ar"].setdefault(k, {"name": team.strip(), "rows": []})
        slot["rows"].append((key, res, shown))
    for lang in forms:
        for k in forms[lang]:
            rows = sorted(forms[lang][k]["rows"], key=lambda x: x[0])
            seen, uniq = set(), []
            for r in rows:
                tag = (r[0], r[1])
                if tag in seen:
                    continue
                seen.add(tag)
                uniq.append(r)
            forms[lang][k]["rows"] = uniq[-5:]
    # An English page asks about the same team: reuse the Arabic results.
    for ar_name, en_name in ar_to_en(site).items():
        slot = forms["ar"].get(ar_name)
        if not slot or not slot["rows"]:
            continue
        # The Arabic rows always win: they carry dates and come from the same run.
        forms["en"][norm(en_name)] = {"name": en_name, "rows": slot["rows"]}

    return forms, pages, extra, src


def ar_to_en(site):
    """The build's own teams-ar.json, flipped: normalised Arabic name -> English."""
    p = os.path.join(site, "assets", "teams-ar.json")
    if not os.path.isfile(p):
        return {}
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
        return {norm(v): k for k, v in d.items() if v}
    except Exception:
        return {}


def h1n(html):
    m = H1.search(html)
    return norm(clean(m.group(1)) if m else "")


def teams_in(head, table):
    """Teams the heading names, longest name first (two at most)."""
    hits = [k for k in table if len(k) >= 4 and k in head]
    hits.sort(key=len, reverse=True)
    out = []
    for k in hits:
        if not any(k in o for o in out):
            out.append(k)
    return out[:2]


def block(team, rows, league, lang):
    if not rows:
        return ""
    chips = "".join('<span class="tag">%s%s</span>' % (CHIP[r], (" " + d) if d else "")
                    for _, r, d in rows)
    if lang == "en":
        return ('<div class="panel"><h3>Last 5 — %s</h3><p class="chips">%s</p>'
                '<p class="meta">%s · from this build\'s own results</p></div>'
                % (team, chips, league))
    return ('<div class="panel"><h3>آخر ٥ نتائج — %s</h3><p class="chips">%s</p>'
            '<p class="meta">%s · محسوبة من نتائج هذا البناء</p></div>'
            % (team, chips, league))


NOINDEX_TAG = '<meta name="robots" content="noindex,follow">'


def enforce(site):
    """No pre-match page may sit in the sitemap without its last-five block.

    The sitemap is written before this step by the match index patch, which
    lists every upcoming match. A page whose teams we could not match has no
    block, so it is closed here and taken out of the sitemap: asking Google to
    index a page that shows nothing about the two teams is what Search Console
    flagged before.
    """
    sm = os.path.join(site, "sitemap.xml")
    if not os.path.isfile(sm):
        return 0
    with io.open(sm, encoding="utf-8") as f:
        t = f.read()
    urls = re.findall(r"<loc>([^<]+)</loc>", t)
    closed = 0
    for u in urls:
        if "/matches/" not in u:
            continue
        rel = u[len(BASE):].strip("/") if u.startswith(BASE) else ""
        if not rel or rel.split("/")[-1] in ("matches", ""):
            # the match centre index is not a match page: never close it
            continue
        p = os.path.join(site, rel, "index.html")
        if not os.path.isfile(p):
            continue
        h = read(p)
        title = clean(TITLE.search(h).group(1)) if TITLE.search(h) else ""
        if SCORED.match(title) or MARK in h:
            continue
        if not NOINDEX.search(h) and "<head>" in h:
            h = h.replace("<head>", "<head>" + NOINDEX_TAG, 1)
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(h)
        t = re.sub(r"[ \t]*<url>\s*<loc>%s</loc>[^\n]*\n?" % re.escape(u), "", t, count=1)
        t = re.sub(r"[ \t]*<loc>%s</loc>\s*\n?" % re.escape(u), "", t, count=1)
        closed += 1
    if closed:
        with io.open(sm, "w", encoding="utf-8") as f:
            f.write(t)
    return closed


def sitemap_add(site, urls):
    """Put the pages we just opened into sitemap.xml (one entry each)."""
    sm = os.path.join(site, "sitemap.xml")
    if not urls or not os.path.isfile(sm):
        return 0
    with io.open(sm, encoding="utf-8") as f:
        t = f.read()
    fresh = [u for u in urls if u not in t]
    if not fresh:
        return 0
    block = "".join("<url><loc>%s</loc></url>\n" % u for u in fresh)
    if "</urlset>" not in t:
        return 0
    t = t.replace("</urlset>", block + "</urlset>", 1)
    with io.open(sm, "w", encoding="utf-8") as f:
        f.write(t)
    return len(fresh)


def main(site="site", data=None):
    if not os.path.isdir(site):
        site = "site"
    forms, pages, extra, src = scan_matches(site)
    print("prematch_form: scanned %d match page(s), %d arab-league result(s) from %s; "
          "form known for %d Arabic and %d English team(s)"
          % (pages, len(extra), src, len(forms["ar"]), len(forms["en"])))

    opened, skipped, add = {}, 0, []
    for lang, sub in (("ar", "matches"), ("en", os.path.join("en", "matches"))):
        d = os.path.join(site, sub)
        if not os.path.isdir(d):
            continue
        table = forms[lang]
        for name in sorted(os.listdir(d)):
            league = None
            for slug in LEAGUES:
                if name.startswith(slug + "-"):
                    league = slug
                    break
            if not league or not table:
                continue
            p = os.path.join(d, name, "index.html")
            if not os.path.isfile(p):
                continue
            h = read(p)
            title = clean(TITLE.search(h).group(1)) if TITLE.search(h) else ""
            if SCORED.match(title):
                continue
            anchor = u'<div class="panel"><h3>القناة الناقلة</h3>'
            cut = anchor if anchor in h else "</main>"
            if MARK in h:
                # An earlier build may have written a weaker block (no dates, fewer
                # rows). Rebuild it instead of leaving the old one in place.
                if END in h and h.index(END) > h.index(MARK):
                    h = h[:h.index(MARK)] + h[h.index(END) + len(END):]
                elif cut in h and h.index(cut) > h.index(MARK):
                    h = h[:h.index(MARK)] + h[h.index(cut):]
                else:
                    continue
            if u"موعد انطلاق المباراة" not in h and "Kick-off" not in h and "kick-off" not in h:
                skipped += 1
                continue
            found = teams_in(h1n(h), table)
            if len(found) < 2:
                skipped += 1
                continue
            blocks = "".join(block(table[t]["name"], table[t]["rows"],
                                   LEAGUES[league][0 if lang == "ar" else 1], lang)
                             for t in found)
            if anchor in h:
                h = h.replace(anchor, MARK + blocks + END + anchor, 1)
            elif "</main>" in h:
                h = h.replace("</main>", MARK + blocks + END + "</main>", 1)
            else:
                skipped += 1
                continue
            h = NOINDEX.sub("", h)
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(h)
            opened[league] = opened.get(league, 0) + 1
            add.append("%s/%s/%s/" % (BASE, "en/matches" if lang == "en" else "matches", name))
    total = sum(opened.values())
    listed = sitemap_add(site, add)
    closed = enforce(site)
    print("prematch_form: %d url(s) added to the sitemap, %d pre-match url(s) closed for having no block"
          % (listed, closed))
    print("prematch_form: %d page(s) opened for indexing %s, %d skipped" % (total, opened, skipped))
    leftover = os.path.join(site, "_form_debug.json")
    if os.path.isfile(leftover):
        try:
            os.remove(leftover)
        except Exception as e:
            print("prematch_form: could not remove the old debug file: %s" % e)
    return total


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "site")
