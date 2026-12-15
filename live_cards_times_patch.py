#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two jobs, both after every page is generated and before Deploy.

1. The live hub pages (/live/ and /en/live/) only render a JavaScript widget,
   so the individual live pages had no crawlable link pointing at them. This
   adds a static block of cards, one per live page, above the widget.

2. Iraqi and Bahraini matches should show the kick-off in Baghdad and Manama
   next to Cairo and Riyadh. Applied to any live or match page whose league is
   Iraq or Bahrain; when no such page exists the step simply does nothing.

Usage (from work/):  python3 ../live_cards_times_patch.py site
"""
import io
import os
import re
import sys
from datetime import datetime

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
OPEN = "<!--gz-live-cards-->"
CLOSE = "<!--/gz-live-cards-->"

CARD_CSS = (
    "display:block;padding:12px 14px;border:1px solid #e3e3e3;border-radius:10px;"
    "text-decoration:none;color:#111;background:#fff;min-width:220px;flex:1 1 220px"
)
GRID_CSS = "display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 18px"
TEAM_CSS = "font-weight:700;font-size:15px"
META_CSS = "display:block;margin-top:6px;font-size:13px;color:#555"


def read(path):
    try:
        with io.open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def write(path, text):
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def page_title(html):
    m = re.search(r"(?is)<title>(.*?)</title>", html)
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).replace("| Goalzy", "").strip()


MONTHS = {
    u"يناير": 1, u"فبراير": 2, u"مارس": 3, u"أبريل": 4, u"مايو": 5, u"يونيو": 6,
    u"يوليو": 7, u"أغسطس": 8, u"سبتمبر": 9, u"أكتوبر": 10, u"نوفمبر": 11, u"ديسمبر": 12,
}

CLOCK_RE = re.compile(u"([0-9]{1,2}):([0-9]{2})\\s*([\u0635\u0645])\\s*\u0628\u062a\u0648\u0642\u064a\u062a\\s*(\u0627\u0644\u0642\u0627\u0647\u0631\u0629|\u0627\u0644\u0631\u064a\u0627\u0636)")


def _clock(text):
    """Return (hour24, minute, label) for the first Cairo/Riyadh clock in text."""
    m = CLOCK_RE.search(text)
    if not m:
        return None
    hour = int(m.group(1)) % 12
    if m.group(3) == u"\u0645":
        hour += 12
    return hour, int(m.group(2)), m.group(4)


def cairo_clock(html):
    found = _clock(html)
    if not found:
        return ""
    hour, minute, _ = found
    return "%d:%02d %s" % (hour % 12 or 12, minute, u"\u0645" if hour >= 12 else u"\u0635")


def kickoff_dt(html):
    """Cairo-local kickoff from the visible line; None when it cannot be read."""
    if ZoneInfo is None:
        return None
    found = _clock(html)
    if not found:
        return None
    hour, minute, label = found
    if label == u"\u0627\u0644\u0631\u064a\u0627\u0636":
        # Riyadh is a fixed UTC+3, so the clock itself gives the UTC time.
        return datetime(2000, 1, 1, hour, minute, tzinfo=ZoneInfo("Asia/Riyadh"))
    m = re.search(u"([0-9]{1,2})\\s*(%s)\\s*(20\\d\\d)" % "|".join(MONTHS), html)
    if not m:
        return None
    try:
        return datetime(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)), hour, minute,
                        tzinfo=ZoneInfo("Africa/Cairo"))
    except ValueError:
        return None


def split_title(title, lang):
    """'موعد مباراة الهلال وأبها — دوري روشن السعودي' -> (matchup, league)."""
    for dash in (u"—", u"–", "-"):
        if dash in title:
            left, right = title.split(dash, 1)
            return left.strip(), right.strip()
    return title.strip(), ""


def status_word(title, lang):
    if lang == "en":
        low = title.lower()
        if "now" in low:
            return "Live now"
        if "result" in low:
            return "Result"
        if "kick-off" in low:
            return "Not started"
        return ""
    if u"الآن" in title:
        return u"مباشر الآن"
    if u"نتيجة" in title:
        return u"النتيجة"
    if u"موعد" in title:
        return u"لم تبدأ"
    return ""


def cards_block(slugs, lang):
    items = []
    for slug in slugs:
        folder = os.path.join(SITE, "en" if lang == "en" else "", "live", slug)
        html = read(os.path.join(folder, "index.html"))
        if not html:
            continue
        title = page_title(html)
        if not title or u"\u0627\u0644\u0635\u0641\u062d\u0629 \u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f\u0629" in title or "not found" in title.lower():
            continue
        matchup, league = split_title(title, lang)
        when = cairo_clock(html) if lang != "en" else ""
        state = status_word(title, lang)
        href = ("/en/live/%s/" if lang == "en" else "/live/%s/") % slug
        if lang == "en":
            meta = " · ".join([p for p in (league, when and (when + " Cairo"), state) if p])
            team_html = matchup or slug
            head = "Kick-off and match details"
        else:
            meta = " · ".join([p for p in (league, when and (when + u" بتوقيت القاهرة"), state) if p])
            team_html = matchup or slug
            head = u"موعد المباراة وبياناتها"
        items.append(
            '<a style="%s" href="%s"><span style="%s">%s</span>'
            '<span style="%s">%s</span></a>'
            % (CARD_CSS, href, TEAM_CSS, team_html, META_CSS, meta or head)
        )
    if not items:
        return ""
    heading = "Live match pages" if lang == "en" else u"صفحات المباريات المباشرة"
    intro = (
        "Every match below has its own page with the kick-off time, the venue, "
        "the table position of both teams and their last results."
        if lang == "en"
        else u"كل مباراة هنا لها صفحة مستقلة فيها موعد المباراة والملعب وترتيب الفريقين وآخر نتائجهما."
    )
    return (
        OPEN
        + '<section class="panel" style="margin:16px 0"><h2 style="font-size:18px;margin:0 0 6px">%s</h2>'
        % heading
        + '<p class="meta" style="margin:0">%s</p>' % intro
        + '<div style="%s">' % GRID_CSS
        + "".join(items)
        + "</div></section>"
        + CLOSE
    )


def insert_block(page, block):
    src = read(page)
    if not src or not block:
        return 0
    if OPEN in src and CLOSE in src:
        start = src.index(OPEN)
        end = src.index(CLOSE) + len(CLOSE)
        if src[start:end] == block:
            return 0
        write(page, src[:start] + block + src[end:])
        return 1
    for anchor in ('<div id="live-root"', '<div class="panel"', "</main>"):
        i = src.find(anchor)
        if i != -1:
            write(page, src[:i] + block + src[i:])
            return 1
    return 0


def hub_cards():
    done = 0
    for lang, rel in (("ar", "live"), ("en", os.path.join("en", "live"))):
        hub = os.path.join(SITE, rel, "index.html")
        folder = os.path.join(SITE, rel)
        if not os.path.isfile(hub) or not os.path.isdir(folder):
            continue
        slugs = sorted(
            n for n in os.listdir(folder)
            if n != "index.html" and os.path.isfile(os.path.join(folder, n, "index.html"))
        )
        done += insert_block(hub, cards_block(slugs, lang))
    return done


IRAQ = (u"العراق", u"الدوري العراقي", "iraqi")
BAHRAIN = (u"البحرين", u"الدوري البحريني", "bahraini")


def zone_times(html):
    dt = kickoff_dt(html)
    if dt is None:
        return ""
    try:
        bag = dt.astimezone(ZoneInfo("Asia/Baghdad"))
        man = dt.astimezone(ZoneInfo("Asia/Bahrain"))
    except Exception:
        return ""
    fmt = lambda d: "%d:%02d %s" % (d.hour % 12 or 12, d.minute, u"\u0635" if d.hour < 12 else u"\u0645")
    return fmt(bag), fmt(man)


def add_gulf_times(page, lang):
    src = read(page)
    if not src or u"\u0628\u062a\u0648\u0642\u064a\u062a \u0628\u063a\u062f\u0627\u062f" in src or "Baghdad time" in src:
        return 0
    if not (any(k in src for k in IRAQ) or any(k in src for k in BAHRAIN)):
        return 0
    times = zone_times(src)
    if not times:
        return 0
    bag, man = times
    if lang == "en":
        extra = " \u00b7 %s Baghdad time \u00b7 %s Manama time" % (bag, man)
        label = u"\u0627\u0644\u0631\u064a\u0627\u0636" if False else "Riyadh"
        hits = [m.end() for m in re.finditer(r"Riyadh", src)]
    else:
        extra = u" \u00b7 %s \u0628\u062a\u0648\u0642\u064a\u062a \u0628\u063a\u062f\u0627\u062f \u00b7 %s \u0628\u062a\u0648\u0642\u064a\u062a \u0627\u0644\u0645\u0646\u0627\u0645\u0629" % (bag, man)
        hits = [m.end() for m in CLOCK_RE.finditer(src) if m.group(4) == u"\u0627\u0644\u0631\u064a\u0627\u0636"]
    if not hits:
        return 0
    out = src
    for pos in sorted(hits, reverse=True):
        out = out[:pos] + extra + out[pos:]
    write(page, out)
    return 1


def gulf_times():
    touched = 0
    for rel in ("live", "matches", os.path.join("en", "live"), os.path.join("en", "matches")):
        lang = "en" if rel.startswith("en") else "ar"
        folder = os.path.join(SITE, rel)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            page = os.path.join(folder, name, "index.html")
            if os.path.isfile(page):
                touched += add_gulf_times(page, lang)
    return touched


def main():
    if not os.path.isdir(SITE):
        print("live cards: no site folder, skipped")
        return
    cards = hub_cards()
    times = gulf_times()
    print("live cards: %d hub page(s) updated with match cards" % cards)
    print("gulf times: %d page(s) now show Baghdad and Manama" % times)


if __name__ == "__main__":
    main()
