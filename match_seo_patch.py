# -*- coding: utf-8 -*-
"""Rewrite <title>, meta description and social tags on match pages so the
search result shows the result/date instead of a generic sentence.

Rules (Arabic pages /matches/<league>-<id>/):
  finished : "{home} {hs}-{as} {away} — نتيجة مباراة {league}"
  live     : "{home} {hs}-{as} {away} مباشر الآن — {league}"
  upcoming : "{home} ضد {away} — موعد المباراة والتشكيل | {league}"
English pages (/en/matches/...) get the same shape in English.

Everything is read from the page itself (score box, status, league tag, the
date line under the header), so no page is touched unless those exist.
Also repairs og:title / og:description on /news/match-* pages, which were
carrying another page's text.

Usage: python3 match_seo_patch.py site
"""
import io
import os
import re
import sys

# Alternative spellings people actually type in Arabic search. Applied to the
# title and the description only: the page body keeps the site's own spelling.
ALIASES = [
    (u"\u064a\u0627\u063a\u064a\u0644\u0648\u0646\u064a\u0627 \u0628\u064a\u0627\u0644\u064a\u0633\u062a\u0648\u0643", u"\u064a\u0627\u063a\u064a\u0644\u0648\u0646\u064a\u0627 \u0628\u064a\u0627\u0648\u0633\u062a\u0648\u0643"),
    (u"\u0628\u064a\u0627\u0644\u064a\u0633\u062a\u0648\u0643", u"\u0628\u064a\u0627\u0648\u0633\u062a\u0648\u0643"),
    (u"\u0645\u0648\u0646\u0634\u0646\u063a\u0644\u0627\u062f\u0628\u0627\u062e", u"\u0645\u0648\u0646\u0634\u0646\u062c\u0644\u0627\u062f\u0628\u0627\u062e"),
    (u"\u0641\u0627\u064a\u0646\u0648\u0631\u062f", u"\u0641\u064a\u0646\u0648\u0631\u062f"),
    (u"\u0646\u064a\u0645\u064a\u063a\u0646", u"\u0646\u0627\u064a\u0645\u064a\u062e\u0646"),
    (u"\u0647\u064a\u0631\u0646\u0641\u064a\u0646", u"\u0647\u064a\u0631\u064a\u0646\u0641\u064a\u0646"),
    (u"\u0645\u0627\u0644\u0642\u0629", u"\u0645\u0644\u0642\u0627"),
    (u"\u0643\u0644\u064a\u0627\u0631\u064a", u"\u0643\u0627\u0644\u064a\u0627\u0631\u064a"),
    (u"\u062c\u0646\u0648\u0629", u"\u062c\u0646\u0648\u0649"),
    (u"\u0628\u0648\u062f\u0648/\u063a\u0644\u064a\u0645\u062a", u"\u0628\u0648\u062f\u0648 \u063a\u0644\u064a\u0645\u062a"),
    (u"\u0641\u0646\u0627\u0631 \u0628\u0627\u063a\u062c\u0647", u"\u0641\u0646\u0631\u0628\u062e\u0634\u0629"),
    (u"\u0628\u0627\u064a\u0631 04 \u0644\u064a\u0641\u0631\u0643\u0648\u0632\u0646", u"\u0628\u0627\u064a\u0631 \u0644\u064a\u0641\u0631\u0643\u0648\u0632\u0646"),
    (u"\u0641\u064a\u062a\u0648\u0631\u064a\u0627 \u063a\u064a\u0645\u0627\u0631\u0627\u064a\u0634", u"\u0641\u064a\u062a\u0648\u0631\u064a\u0627 \u063a\u064a\u0645\u0627\u0631\u064a\u0634"),
]


def alias(text):
    """Search-friendly spelling for the title/description only."""
    for bad, good in ALIASES:
        if bad in text:
            text = text.replace(bad, good)
    return text


TAG = re.compile(r"<[^>]+>")
SCORE = re.compile(r'id="lv-score"[^>]*>(.*?)</div>', re.S)
STATUS = re.compile(r'id="lv-status"[^>]*>(.*?)</span>', re.S)
LEAGUE = re.compile(r'<span class="tag">(.*?)</span>', re.S)
METALINE = re.compile(r'<span class="meta">(.*?)</span>', re.S)
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
LDNAME = re.compile(r'"@type"\s*:\s*"SportsEvent".*?"name"\s*:\s*"([^"]+)"', re.S)
TITLE = re.compile(r"<title>.*?</title>", re.S)
DESC = re.compile(r'(<meta\s+name="description"\s+content=")[^"]*(")', re.S)
OGT = re.compile(r'(<meta\s+property="og:title"\s+content=")[^"]*(")', re.S)
OGD = re.compile(r'(<meta\s+property="og:description"\s+content=")[^"]*(")', re.S)
TWT = re.compile(r'(<meta\s+name="twitter:title"\s+content=")[^"]*(")', re.S)
TWD = re.compile(r'(<meta\s+name="twitter:description"\s+content=")[^"]*(")', re.S)


def clean(s):
    return re.sub(r"\s+", " ", TAG.sub(" ", s or "")).strip()


def esc(s):
    return (s or "").replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def teams_from(text):
    h = H1.search(text)
    head = clean(h.group(1)) if h else ""
    if " ضد " in head:
        home, rest = head.split(" ضد ", 1)
        away = re.split(r"\s+—\s+", rest)[0].strip()
        if home.strip() and away.strip():
            return home.strip(), away.strip()
    if " vs " in head:
        home, rest = head.split(" vs ", 1)
        away = re.split(r"\s+[—-]\s+", rest)[0].strip()
        if home.strip() and away.strip():
            return home.strip(), away.strip()
    m = LDNAME.search(text)
    if m:
        name = m.group(1)
        for sep in (" ضد ", " vs "):
            if sep in name:
                a, b = name.split(sep, 1)
                return a.strip(), b.strip()
    return None, None


def date_line(text):
    """Return (date, time) from the header line 'الخميس 10 ديسمبر 2026 — 7:45 م — venue'."""
    m = METALINE.search(text)
    if not m:
        return "", ""
    parts = [p.strip() for p in clean(m.group(1)).split(" — ")]
    date = parts[0] if parts else ""
    time = parts[1] if len(parts) > 1 else ""
    if re.search(r"\d", time) is None:
        time = ""
    return date, time


def compose(home, away, league, hs, as_, status, date, en, time=""):
    if hs is not None and as_ is not None:
        if en:
            live = "live" in status.lower()
            title = "%s %s-%s %s — %s" % (home, hs, as_, away, "live score" if live else "match result")
            if league:
                title += " | " + league
            desc = ("%s %s-%s %s in %s%s. Full score, match events and line-ups on Goalzy."
                    % (home, hs, as_, away, league or "this match", (", " + date) if date else ""))
            if live:
                desc = ("Live score: %s %s-%s %s in %s. Events and line-ups update automatically on Goalzy."
                        % (home, hs, as_, away, league or "this match"))
            return title, desc
        live = "مباشر" in status
        if live:
            title = "%s %s-%s %s مباشر" % (home, hs, as_, away)
            if league:
                title += " — " + league
        else:
            title = "%s %s-%s %s — نتيجة مباراة" % (home, hs, as_, away)
            if league:
                title += " " + league
        if live:
            desc = ("النتيجة المباشرة لمباراة %s و%s في %s: %s-%s. الأحداث والتشكيل تُحدَّث تلقائيًا على جولزي."
                    % (home, away, league or "هذه المباراة", hs, as_))
        else:
            desc = ("انتهت مباراة %s و%s بنتيجة %s-%s في %s%s. النتيجة كاملة وأحداث المباراة والتشكيل على جولزي."
                    % (home, away, hs, as_, league or "هذه المباراة", (" يوم " + date) if date else ""))
        return title, desc
    if en:
        title = "%s vs %s — kick-off time and line-ups" % (home, away)
        if league:
            title += " | " + league
        desc = ("%s vs %s in %s%s. Kick-off time in Cairo and Riyadh, line-ups and live score on Goalzy."
                % (home, away, league or "this match", (": " + date) if date else ""))
        return title, desc
    title = "%s ضد %s — موعد المباراة والتشكيل" % (home, away)
    if league:
        title += " | " + league
    when = ""
    if date:
        when = ": " + date + ((" الساعة " + time) if time else "")
    desc = ("موعد مباراة %s و%s في %s%s بتوقيت القاهرة. التشكيل والنتيجة المباشرة على جولزي."
            % (home, away, league or "هذه المباراة", when))
    return title, desc


def patch_page(path, en):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    if "الصفحة غير موجودة" in src[:4000] or "Page not found" in src[:4000]:
        return False
    if 'id="lv-score"' not in src and "lv-status" not in src:
        return False
    home, away = teams_from(src)
    if not home or not away:
        return False
    lm = LEAGUE.search(src)
    league = clean(lm.group(1)) if lm else ""
    sm = SCORE.search(src)
    hs = as_ = None
    if sm:
        mm = re.search(r"(\d+)\s*[-–]\s*(\d+)", clean(sm.group(1)))
        if mm:
            hs, as_ = mm.group(1), mm.group(2)
    stm = STATUS.search(src)
    status = clean(stm.group(1)) if stm else ""
    date, time = date_line(src)
    title, desc = compose(home, away, league, hs, as_, status, date, en, time)
    title = esc(alias(title))
    desc = esc(alias(desc))
    out = TITLE.sub("<title>%s</title>" % title, src, count=1)
    out = DESC.sub(lambda m: m.group(1) + desc + m.group(2), out, count=1)
    out = OGT.sub(lambda m: m.group(1) + title + m.group(2), out, count=1)
    out = OGD.sub(lambda m: m.group(1) + desc + m.group(2), out, count=1)
    out = TWT.sub(lambda m: m.group(1) + title + m.group(2), out, count=1)
    out = TWD.sub(lambda m: m.group(1) + desc + m.group(2), out, count=1)
    if out == src:
        return False
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(out)
    return True


def fix_news_match_og(path):
    """News match pages were shipping another page's og:title/og:description."""
    with io.open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    tm = re.search(r"<title>(.*?)</title>", src, re.S)
    dm = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', src, re.S)
    if not tm or not dm:
        return False
    title = tm.group(1).strip()
    desc = dm.group(1).strip()
    out = OGT.sub(lambda m: m.group(1) + title + m.group(2), src, count=1)
    out = OGD.sub(lambda m: m.group(1) + desc + m.group(2), out, count=1)
    if out == src:
        return False
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(out)
    return True


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "site"
    done = news = 0
    for base, en in ((os.path.join(root, "matches"), False),
                     (os.path.join(root, "en", "matches"), True)):
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            p = os.path.join(base, name, "index.html")
            if os.path.isfile(p) and patch_page(p, en):
                done += 1
    ndir = os.path.join(root, "news")
    if os.path.isdir(ndir):
        for name in sorted(os.listdir(ndir)):
            if not name.startswith("match-"):
                continue
            p = os.path.join(ndir, name, "index.html")
            if os.path.isfile(p) and fix_news_match_og(p):
                news += 1
    print("match seo: %d match pages retitled, %d news match pages og-fixed" % (done, news))


if __name__ == "__main__":
    main()
