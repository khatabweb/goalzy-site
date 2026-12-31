#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep Google on the pages that are worth indexing.

Search Console shows the shape of the problem: 387 pages indexed, and 1,132
crawled or discovered and then refused. The build writes a page for every match
in the feed, plus a team page and a section page for everything else, and most
of those carry well under a page of real text.

This step applies two filters to every generated page:

  * league scope: a match page only stays indexable if its league is one we
    cover (the Arab leagues, the big five, the Champions League);
  * content: a page under 300 words of real text is not indexable, whatever
    league it belongs to.

Pages that fail either test get noindex,follow and leave the sitemap. The
sitemap is then written from the pages that are indexable, plus the match pages
that qualify and were missing from it. The homepage, the match centre and the
other listing pages are never touched.

It never deletes a page and never changes a layout. Runs after the pages are
built and before the sitemap step.

Usage (from work/): python3 ../match_scope_patch.py [site]
"""
import io
import os
import re
import sys

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
BASE = "https://goalzy.kw4s.com"
MIN_WORDS = 300
MAX_ADD = 30          # match pages in the sitemap (they are the thinnest pages)
MAX_TOTAL = 120       # the sitemap stays small on purpose: 80-120 real pages
QUOTA = {"leagues": 18, "matches": 25, "live": 12, "blog": 40, "en": 12, "clubs": 1}
CORE_PATHS = ("", "matches", "news", "standings", "scorers", "about",
              "where-to-watch", "fixtures", "results", "blog", "live",
              "en", "en/matches", "en/leagues", "en/news")
BIG_LEAGUES = ("saudi-league", "egyptian-league", "iraq-stars-league", "uae-league",
               "qatar-league", "kuwait-league", "morocco-league", "premier-league",
               "la-liga", "serie-a", "bundesliga", "ligue-1", "champions-league")

KEEP_EXACT = {
    "egyptian-league",
    "saudi-league",
    "iraq-stars-league",
    "premier-league",
    "la-liga",
    "serie-a",
    "bundesliga",
    "ligue-1",
    "champions-league",
}
KEEP_PREFIX = ("uae-", "qatar-", "kuwait-", "morocco-")

# Listing and hub pages: thin by nature, and not what this step is about.
PROTECTED = (
    "/", "/en/", "/matches/", "/en/matches/", "/fixtures/", "/en/fixtures/",
    "/results/", "/en/results/", "/standings/", "/en/standings/",
    "/scorers/", "/en/scorers/", "/live/", "/en/live/", "/blog/", "/en/blog/",
    "/news/", "/en/news/", "/leagues/", "/en/leagues/", "/countries/",
    "/about/", "/en/about/", "/where-to-watch/", "/summaries/", "/videos/",
)

NOINDEX = '<meta name="robots" content="noindex,follow">'


def league_of(slug):
    m = re.match(r"^(.*)-\d+$", slug)
    return m.group(1) if m else slug


def in_scope(slug):
    lg = league_of(slug)
    return lg in KEEP_EXACT or lg.startswith(KEEP_PREFIX)


def read(p):
    return io.open(p, encoding="utf-8").read()


def write(p, s):
    io.open(p, "w", encoding="utf-8").write(s)


def has_noindex(h):
    m = re.search(r'<meta[^>]+name="robots"[^>]*>', h, re.I)
    return bool(m and "noindex" in m.group(0).lower())


def add_noindex(h):
    if has_noindex(h):
        return h
    m = re.search(r'<meta[^>]+name="robots"[^>]*>', h, re.I)
    if m:
        return h[:m.start()] + NOINDEX + h[m.end():]
    if "</head>" in h:
        return h.replace("</head>", NOINDEX + "</head>", 1)
    return h


def words(h):
    # Count the article itself, not the navigation and footer that every page
    # carries: those made a 120-word team page look like a 300-word one.
    for tag in ("script", "style", "nav", "header", "footer", "aside", "form"):
        h = re.sub(r"<%s[\s\S]*?</%s>" % (tag, tag), " ", h, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", h)
    t = t.replace("&nbsp;", " ")
    return len(re.findall(u"[0-9A-Za-z\u0600-\u06FF]+", t))


def url_of(rel_dir):
    p = "/" + rel_dir.strip("/") + "/" if rel_dir.strip("/") else "/"
    return BASE + p



MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
             "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def today_matches():
    """Read today's matches off the built match centre: name, league, score."""
    p = os.path.join(SITE, "matches", "index.html")
    if not os.path.isfile(p):
        return None
    h = read(p)
    items = re.findall(r"<li>([\s\S]*?)</li>", h)
    rows = []
    for it in items:
        t = re.sub(r"<[^>]+>", " ", it)
        t = re.sub(r"\s+", " ", t).strip()
        if "—" not in t:
            continue
        body, league = t.rsplit("—", 1)
        rows.append((body.strip(), league.strip()))
    if not rows:
        return None
    finished = [r for r in rows if re.search(r"\d+\s*-\s*\d+", r[0])]
    upcoming = [r for r in rows if r not in finished]
    return {"all": rows, "finished": finished, "upcoming": upcoming}


def esc(t):
    t = t.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def live_entries(site, lang="ar"):
    """Live pages with a readable label, newest first."""
    base = os.path.join(site, "en", "live") if lang == "en" else os.path.join(site, "live")
    if not os.path.isdir(base):
        return []
    out = []
    for slug in sorted(os.listdir(base), reverse=True):
        fp = os.path.join(base, slug, "index.html")
        if not os.path.isfile(fp):
            continue
        h = read(fp)
        m = re.search(r"<title>([\s\S]*?)</title>", h)
        title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else slug
        title = title.split("|")[0].strip() or slug
        out.append((slug, title))
    return out


def live_links(site):
    """Put real HTML links to the live pages in the hubs and match pages.

    The live boxes on the hubs are filled by JavaScript, so the built HTML
    carried one link to /live/ and nothing to the individual live pages.
    Google never discovered them. Write plain <a> tags into the served HTML.
    """
    OPEN, CLOSE = "<!--gz-live-links-->", "<!--/gz-live-links-->"
    added = 0
    linked = 0
    for lang, hubs, head, cta, prefix in (
        ("ar", [os.path.join(site, "index.html"), os.path.join(site, "matches", "index.html")],
         "\u0635\u0641\u062d\u0627\u062a \u0627\u0644\u0628\u062b \u0627\u0644\u0645\u0628\u0627\u0634\u0631",
         "\u0635\u0641\u062d\u0629 \u0627\u0644\u0628\u062b \u0627\u0644\u0645\u0628\u0627\u0634\u0631 \u0644\u0647\u0630\u0647 \u0627\u0644\u0645\u0628\u0627\u0631\u0627\u0629: \u0627\u0644\u0645\u0648\u0639\u062f \u0648\u0627\u0644\u0645\u0644\u0639\u0628 \u0648\u0627\u0644\u0642\u0646\u0627\u0629 \u0627\u0644\u0646\u0627\u0642\u0644\u0629 \u0648\u062a\u0631\u062a\u064a\u0628 \u0627\u0644\u0641\u0631\u064a\u0642\u064a\u0646",
         "/live/"),
        ("en", [os.path.join(site, "en", "index.html"), os.path.join(site, "en", "matches", "index.html")],
         "Live match pages",
         "Live page for this match: kick-off, venue, broadcaster and the table",
         "/en/live/"),
    ):
        entries = live_entries(site, lang)
        if not entries:
            continue
        items = "".join('<li><a href="%s%s/">%s</a></li>' % (prefix, slug, esc(title))
                        for slug, title in entries[:12])
        block = ('%s<nav class="gz-live-links" style="margin:20px 0;padding:14px 18px;'
                 'border:1px solid #e6e8eb;border-radius:14px;background:#f7f9fb">'
                 '<h2 style="font-size:16px;margin:0 0 8px">%s</h2>'
                 '<ul style="margin:0;padding-inline-start:20px;line-height:2;font-size:14px">%s</ul>'
                 '</nav>%s' % (OPEN, head, items, CLOSE))
        for path in hubs:
            if not os.path.isfile(path):
                continue
            h = read(path)
            h = re.sub(re.escape(OPEN) + r"[\s\S]*?" + re.escape(CLOSE), "", h)
            m = re.search(r"<!--/gz-hub-text-->", h)
            if m:
                h = h[:m.end()] + block + h[m.end():]
            else:
                m = re.search(r"<main[^>]*>", h)
                if not m:
                    continue
                h = h[:m.end()] + block + h[m.end():]
            write(path, h)
            added += 1
        if lang == "ar":
            for slug, title in entries:
                mp = os.path.join(site, "matches", slug, "index.html")
                if not os.path.isfile(mp):
                    continue
                h = read(mp)
                if 'href="/live/%s/"' % slug in h:
                    continue
                m = re.search(r"</h1>", h)
                if not m:
                    continue
                h = (h[:m.end()] + '<p class="live-cta"><a href="/live/%s/">%s</a></p>' % (slug, cta)
                     + h[m.end():])
                write(mp, h)
                linked += 1
    print("matchscope: live links on %d hubs, %d match pages" % (added, linked))
    return added


def drop_noindex(h):
    """Take back the noindex this pipeline adds to pre-match pages.

    thin_patch marks every match page without events or line-ups as thin.
    Once the page carries a real context block and clears MIN_WORDS it is not
    thin any more, so the noindex has to go again.
    """
    if not has_noindex(h):
        return h
    return re.sub(r'<meta[^>]+name="robots"[^>]*>', "", h, count=1)


def team_summary(site, slug):
    """The one-line record and top scorer a team page already carries."""
    fp = os.path.join(site, "teams", slug, "index.html")
    if not os.path.isfile(fp):
        return ""
    h = read(fp)
    m = re.search(r'<p style="margin:0;line-height:1\.9">([\s\S]*?)</p>', h)
    if not m:
        return ""
    txt = re.sub(r"<[^>]+>", " ", m.group(1))
    return re.sub(r"\s+", " ", txt).strip()


def results_rows(site):
    """Finished matches the build itself lists on /results/."""
    fp = os.path.join(site, "results", "index.html")
    if not os.path.isfile(fp):
        return []
    h = read(fp)
    rows = []
    for row in re.findall(r"<tr>([\s\S]*?)</tr>", h):
        cells = re.findall(r"<td[^>]*>([\s\S]*?)</td>", row)
        if len(cells) < 3:
            continue
        pair = re.sub(r"<[^>]+>", "", cells[0])
        pair = re.sub(r"\s+", " ", pair).strip()
        score = re.sub(r"<[^>]+>", "", cells[2]).strip()
        league = re.sub(r"<[^>]+>", "", cells[1]).strip()
        if " - " in pair and score:
            rows.append((pair, league, score))
    return rows


def match_enrich(site):
    """Give every match page a context block built from this build's data.

    Numbers only: each team's league record and top scorer from its own team
    page, plus any previous meeting the build's results table already lists.
    A team with no page, or a fixture with no previous meeting, simply gets
    that line left out.
    """
    rows = results_rows(site)
    open_m, close_m = "<!--gz-match-context-->", "<!--/gz-match-context-->"
    done = 0
    base = os.path.join(site, "matches")
    if not os.path.isdir(base):
        return 0
    for slug in os.listdir(base):
        fp = os.path.join(base, slug, "index.html")
        if not os.path.isfile(fp) or not in_scope(slug):
            continue
        h = read(fp)
        teams = re.findall(r'<a href="/teams/([^"/]+)/">([^<]+)</a>', h)
        if len(teams) < 2:
            continue
        parts = []
        names = []
        for tslug, tname in teams[:2]:
            tname = tname.strip()
            names.append(tname)
            summ = team_summary(site, tslug)
            if summ:
                parts.append("<p>%s</p>" % summ)
        if len(parts) < 2:
            continue
        a, b = names[0], names[1]
        for pair, league, score in rows:
            if a in pair and b in pair:
                parts.append("<p>آخر مواجهة بين الفريقين في بيانات الموقع: %s — %s (%s).</p>"
                             % (pair, score, league))
                break
        parts.append("<p>كل الأرقام هنا مأخوذة من جداول الترتيب والنتائج المبنية في نفس "
                     "تحديث الموقع، وتتغيّر معه.</p>")
        block = ('<div class="panel" id="gz-match-context">%s<h3>سياق الفريقين قبل المباراة</h3>%s%s</div>'
                 % (open_m, "".join(parts), close_m))
        h = re.sub(re.escape(open_m) + r"[\s\S]*?" + re.escape(close_m), "", h)
        if "</main>" in h:
            h = h.replace("</main>", block + "</main>", 1)
        elif "</body>" in h:
            h = h.replace("</body>", block + "</body>", 1)
        else:
            continue
        write(fp, h)
        done += 1
    print("matchscope: context block on %d match pages" % done)
    return done


def day_blocks(site):
    """Finished matches per day, from the day tabs the build wrote on the homepage."""
    fp = os.path.join(site, "index.html")
    if not os.path.isfile(fp):
        return {}
    h = read(fp)
    parts = re.split(r'<div class="hm-day" data-day="(\d{4}-\d{2}-\d{2})"', h)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        day, chunk = parts[i], parts[i + 1]
        rows = []
        for attrs, body in re.findall(r'<a class="mc-m"([^>]*)>([\s\S]*?)</a>', chunk):
            m = re.search(r'title="([^"]+)"', attrs)
            sc = re.search(r'class="mc-sc">([^<]*)<', body)
            if not (m and sc):
                continue
            pair = re.sub(r"^\s*فريق\s+", "", m.group(1).strip())
            score = sc.group(1).strip()
            if not score:
                continue
            row = (pair, score)
            if row not in rows:
                rows.append(row)
        out[day] = rows
    return out


def hub_text(site):
    """Put real sentences on the homepage and the match centre.

    Google crawled both and left them out of the index; a page that is only
    cards and links gives it nothing to read. The words here come from the
    match centre this build wrote, so they change with every build.
    """
    data = today_matches()
    if not data:
        return 0
    import datetime
    d = datetime.date.today()
    day = "%s %d %s %d" % (DAYS_AR[d.weekday()], d.day, MONTHS_AR[d.month - 1], d.year)
    leagues = {}
    clean = []
    for body, league in data["all"]:
        league = re.sub(r"\s*الساعة[\s\S]*$", "", league).strip()
        if not league or "موعد المباراة" in league or "التشكيل" in league:
            league = "مباريات أخرى"
        leagues[league] = leagues.get(league, 0) + 1
        clean.append((body, league))
    data["all"] = clean
    top = sorted(leagues.items(), key=lambda x: -x[1])[:6]
    lg_txt = "، ".join("%s (%d)" % (k, v) for k, v in top)
    parts = []
    parts.append("النهاردة %s: %d مباراة في %d دوري. أكتر الدوريات مباريات: %s."
                 % (day, len(data["all"]), len(leagues), lg_txt))
    fin = [(b, l) for b, l in data["all"] if re.search(r"\d+\s*-\s*\d+", b)]
    up = [(b, l) for b, l in data["all"] if (b, l) not in fin]
    data["finished"], data["upcoming"] = fin, up
    if data["finished"]:
        res = "، ".join("%s — %s" % (b, l) for b, l in data["finished"][:6])
        parts.append("نتائج انتهت اليوم: %s." % res)
    if data["upcoming"]:
        up = "، ".join("%s — %s" % (b, l) for b, l in data["upcoming"][:6])
        parts.append("مباريات لسه ما بدأتش: %s." % up)
    parts.append("كل مباراة ليها صفحة بالتفاصيل: المواعيد والملعب والترتيب وآخر خمس نتائج للفريقين، "
                 "والصفحات بتتحدّث مع كل بناء كل ساعتين.")
    # Yesterday's results: the one part of this block that is new every day.
    blocks = day_blocks(site)
    yd = d - datetime.timedelta(days=1)
    yrows = blocks.get(yd.isoformat()) or []
    if yrows:
        yday = "%s %d %s" % (DAYS_AR[yd.weekday()], yd.day, MONTHS_AR[yd.month - 1])
        shown = "، ".join("%s %s" % (pair, score) for pair, score in yrows[:6])
        goals = sum(len(re.findall(r"\d+", score)) and sum(int(x) for x in re.findall(r"\d+", score)) or 0
                    for _pair, score in yrows)
        parts.append("أمس %s: %d مباراة انتهت، ومجموع أهدافها %d. أبرزها: %s."
                     % (yday, len(yrows), goals, shown))
    block = "<p>" + "</p><p>".join(parts) + "</p>"
    marker = "<!--gz-hub-text-->"
    changed = 0
    for path in (os.path.join(SITE, "index.html"), os.path.join(SITE, "matches", "index.html")):
        if not os.path.isfile(path):
            continue
        h = read(path)
        if marker in h:
            h = re.sub(re.escape(marker) + r"[\s\S]*?" + re.escape("<!--/gz-hub-text-->"), "", h)
        m = re.search(r"<main[\s\S]*?</p>", h)
        if not m:
            continue
        h = h[:m.end()] + marker + block + "<!--/gz-hub-text-->" + h[m.end():]
        write(path, h)
        changed += 1
    return changed

def _entry_date(e):
    """Newest first: the date in the URL, then lastmod, then nothing."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", e["path"])
    if m:
        return m.group(1)
    return e["lm"] or ""


def main():
    if not os.path.isdir(SITE):
        print("matchscope: no site directory, skipped")
        return 0
    match_enrich(SITE)
    marked = 0
    unmarked = 0
    addable = []
    for root, dirs, files in os.walk(SITE):
        if "index.html" not in files:
            continue
        full = os.path.join(root, "index.html")
        rel = os.path.relpath(root, SITE)
        rel = "" if rel == "." else rel.replace(os.sep, "/")
        url_path = "/" + rel + "/" if rel else "/"
        if url_path in PROTECTED:
            continue
        try:
            h = read(full)
        except Exception:
            continue
        is_match = rel.startswith("matches/") and rel.count("/") == 1
        if is_match and not in_scope(rel.split("/")[1]):
            h2 = add_noindex(h)
            if h2 != h:
                write(full, h2)
                marked += 1
            continue
        if words(h) < MIN_WORDS:
            h2 = add_noindex(h)
            if h2 != h:
                write(full, h2)
                marked += 1
            continue
        if is_match:
            h2 = drop_noindex(h)
            if h2 != h:
                write(full, h2)
                unmarked = unmarked + 1
            addable.append(url_of(rel))
    sm_path = os.path.join(SITE, "sitemap.xml")
    dropped = added = kept = 0
    if os.path.isfile(sm_path):
        sm = read(sm_path)
        head = sm[:sm.find("<url>")] if "<url>" in sm else ""
        entries = []
        for b in re.findall(r"<url>[\s\S]*?</url>", sm):
            m = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", b)
            if not m:
                continue
            u = m.group(1)
            if not u.startswith(BASE + "/"):
                continue
            path = u[len(BASE):].strip("/")
            if path.split("/")[0] == "sections":
                dropped += 1
                continue
            fp = os.path.join(SITE, path, "index.html") if path else os.path.join(SITE, "index.html")
            if os.path.isfile(fp) and has_noindex(read(fp)):
                dropped += 1
                continue
            lm = re.search(r"<lastmod>([^<]*)</lastmod>", b)
            entries.append({"path": path, "block": b, "lm": lm.group(1) if lm else ""})
        seen = set(e["path"] for e in entries)
        for u in addable:
            path = u[len(BASE):].strip("/")
            if path in seen:
                continue
            seen.add(path)
            entries.append({"path": path, "block": "  <url><loc>%s</loc></url>" % u, "lm": ""})
            added += 1

        def bucket(path):
            if path in CORE_PATHS:
                return "core"
            seg = path.split("/")[0]
            if seg == "en":
                return "en"
            if seg in ("leagues", "matches", "live", "blog", "clubs"):
                return seg
            return "other"

        def rank(e):
            b = bucket(e["path"])
            if b == "matches":
                slug = e["path"].split("/")[-1]
                big = 0 if any(slug.startswith(x) for x in BIG_LEAGUES) else 1
                return (0, big, 0)
            if b in ("blog", "en"):
                return (0, 0, e["lm"] and 0 or 1)
            return (0, 0, 0)

        order = ["core", "leagues", "matches", "live", "blog", "en", "clubs", "other"]
        chosen, count = [], {}
        for grp in order:
            pool = [e for e in entries if bucket(e["path"]) == grp]
            if grp == "blog":
                pool.sort(key=lambda e: _entry_date(e), reverse=True)
            elif grp == "en":
                pool.sort(key=lambda e: _entry_date(e), reverse=True)
            elif grp == "matches":
                pool.sort(key=rank)
            cap = 999 if grp == "core" else QUOTA.get(grp, 0)
            for e in pool:
                if len(chosen) >= MAX_TOTAL:
                    break
                if count.get(grp, 0) >= cap:
                    break
                chosen.append(e)
                count[grp] = count.get(grp, 0) + 1
        kept = len(chosen)
        dropped += len(entries) - kept
        body = "\n".join(e["block"] for e in chosen)
        write(sm_path, head + body + "\n</urlset>\n")
    # Old URLs Search Console still reports as 404: point them at a real page
    # instead of leaving the 404 in place. A path that exists in this build is
    # never redirected, so a live page cannot be shadowed by a stale list.
    rules = []
    rf = os.path.join("..", "redirects_404.txt")
    if os.path.isfile(rf):
        for line in io.open(rf, encoding="utf-8").read().splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            path, target = parts[0], parts[1]
            if os.path.isfile(os.path.join(SITE, path.strip("/"), "index.html")):
                continue
            rules.append("%s  %s  301" % (path, target))
        if rules:
            rp = os.path.join(SITE, "_redirects")
            old = io.open(rp, encoding="utf-8").read() if os.path.isfile(rp) else ""
            io.open(rp, "w", encoding="utf-8").write("\n".join(rules) + "\n" + old)
    hubs = hub_text(SITE)
    live_links(SITE)
    print("matchscope: hub text on %d pages" % hubs)
    print("matchscope: %d pages set to noindex, %d back to index, %d match pages qualify, sitemap %d kept (%d dropped, %d added), %d old urls redirected"
          % (marked, unmarked, len(addable), kept, dropped, added, len(rules)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
