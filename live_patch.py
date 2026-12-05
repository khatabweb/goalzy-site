# -*- coding: utf-8 -*-
"""Post-build live-score patch for goalzy.kw4s.com.

Writes site/assets/live-rows.js and adds a deferred script tag before </body>
on every built page that contains a match row, so scores and minutes refresh
in the browser (ESPN public JSON) instead of waiting for the next 3-hour build.

Idempotent and safe: never raises, so a build can never fail because of it.
"""
import hashlib
import io
import os
import re
import sys

TAG = '<script src="/assets/live-rows.js?v=__V__" defer></script>'

JS = r"""(function () {
  var G = window.GZ || {}, LG = G.leagues || {};
  var EN = window.GZ_LANG === "en";
  var LIVE = EN ? "Live" : "\u0645\u0628\u0627\u0634\u0631";
  var DONE = EN ? "FT" : "\u0627\u0646\u062a\u0647\u062a";
  var timer = null, started = false;

  function norm(s) { return (s || "").toLowerCase().replace(/[^a-z0-9]/g, ""); }
  function codeFor(name) {
    if (!name) return null;
    name = name.replace(/\s+/g, " ").trim();
    for (var c in LG) {
      var l = LG[c] || {};
      if (l.ar === name || l.en === name || l.slug === name) return c;
    }
    return null;
  }
  function slugOf(a) {
    if (!a) return null;
    var m = (a.getAttribute("href") || "").match(/\/teams\/([^\/?#]+)/);
    return m ? norm(m[1]) : null;
  }
  function teamSlug(t) {
    var lk = ((t && t.links) || []).filter(function (x) {
      return (x.rel || []).indexOf("clubhouse") >= 0;
    })[0];
    if (!lk) return null;
    var m = (lk.href || "").match(/\/id\/\d+\/([^\/?#]+)/);
    return m ? norm(m[1]) : null;
  }
  function cairoDate(off) {
    var d = new Date(Date.now() + (off || 0) * 864e5);
    try {
      return new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit" }).format(d).replace(/-/g, "");
    } catch (e) { return ""; }
  }
  function mins(clock) {
    var m = (clock || "").match(/(\d+)(?:\s*\+\s*(\d+))?/);
    if (!m) return "";
    return (parseInt(m[1], 10) + (m[2] ? parseInt(m[2], 10) : 0)) + "'";
  }
  function fmtTime(iso) {
    try {
      return new Date(iso).toLocaleTimeString(EN ? "en-US" : "ar-EG", { timeZone: "Africa/Cairo", hour: "numeric", minute: "2-digit" });
    } catch (e) { return ""; }
  }
  function leagueOf(row) {
    var sec = row.closest ? row.closest("section.mleague, .panel") : null;
    if (!sec) {
      var p = row.parentNode;
      while (p && p !== document.body && !(p.querySelector && p.querySelector(".lh"))) p = p.parentNode;
      sec = (p && p !== document.body) ? p : null;
    }
    if (!sec) return null;
    var lh = sec.querySelector(".lh"), txt = null;
    if (lh) txt = lh.childNodes[0] ? lh.childNodes[0].nodeValue : lh.textContent;
    if (!txt) { var h = sec.querySelector("h2, h3"); txt = h ? h.textContent : null; }
    return codeFor(txt);
  }
  function collect() {
    var out = [];
    [].forEach.call(document.querySelectorAll(".match"), function (row) {
      var home = row.querySelector("a.team.home"), away = row.querySelector("a.team.away");
      var sc = row.querySelector(".score .n"), st = row.querySelector(".score .st");
      if (!home || !away || !sc || !st) return;
      out.push({ row: row, hs: slugOf(home), as: slugOf(away), sc: sc, st: st, code: leagueOf(row) });
    });
    return out;
  }
  function apply(list, code, data) {
    var map = {};
    ((data && data.events) || []).forEach(function (ev) {
      var c = (ev.competitions || [{}])[0] || {}, cs = c.competitors || [];
      var h = cs.filter(function (x) { return x.homeAway === "home"; })[0];
      var a = cs.filter(function (x) { return x.homeAway === "away"; })[0];
      if (!h || !a) return;
      var st = (ev.status || {}).type || {};
      var rec = {
        hs: h.score, as: a.score, state: st.state || "pre",
        clock: (ev.status || {}).displayClock || "", date: ev.date, completed: !!st.completed
      };
      var hk = teamSlug(h.team), ak = teamSlug(a.team);
      if (hk && ak) map[hk + "|" + ak] = rec;
      if (hk) map["h:" + hk] = rec;
      if (ak) map["a:" + ak] = rec;
    });
    var live = 0;
    list.forEach(function (r) {
      if (r.code !== code) return;
      var e = map[r.hs + "|" + r.as] || map["h:" + r.hs] || map["a:" + r.as];
      if (!e) return;
      var txt = e.hs + " - " + e.as;
      if (r.sc.textContent.trim() !== txt) r.sc.textContent = txt;
      var label = "", isLive = false;
      if (e.state === "in") { label = LIVE + " " + mins(e.clock); isLive = true; live++; }
      else if (e.state === "post" || e.completed) { label = DONE; }
      else { label = fmtTime(e.date); }
      if (label && r.st.textContent.trim() !== label) r.st.textContent = label;
      var has = (" " + r.st.className + " ").indexOf(" live ") >= 0;
      if (isLive && !has) r.st.className = (r.st.className + " live").trim();
      if (!isLive && has) r.st.className = r.st.className.replace(/(^|\s)live(\s|$)/g, " ").trim();
      r.row.setAttribute("data-live", e.state);
    });
    return live;
  }
  function stamp() {
    var s = document.getElementById("live-stamp");
    if (!s) return;
    try {
      s.textContent = (EN ? "Last updated: " : "\u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b: ") +
        new Date().toLocaleTimeString(EN ? "en-US" : "ar-EG", { timeZone: "Africa/Cairo", hour: "numeric", minute: "2-digit", second: "2-digit" });
    } catch (e) {}
  }
  function tick() {
    if (document.hidden) return;
    var list = collect();
    if (!list.length) return;
    var codes = {}, anyLive = false, anyOpen = false;
    list.forEach(function (r) {
      if (r.code) codes[r.code] = 1;
      var has = (" " + r.st.className + " ").indexOf(" live ") >= 0;
      if (has || r.row.getAttribute("data-live") === "in") anyLive = true;
      if (!r.row.getAttribute("data-live") || r.row.getAttribute("data-live") === "pre") anyOpen = true;
    });
    if (!anyLive && !anyOpen && timer) { clearInterval(timer); timer = null; }
    var day = cairoDate(0), prev = cairoDate(-1);
    Object.keys(codes).forEach(function (code) {
      var base = "https://site.api.espn.com/apis/site/v2/sports/soccer/" + code + "/scoreboard?dates=";
      var urls = [base + day];
      if (anyLive) urls.push(base + prev);
      urls.forEach(function (u) {
        fetch(u, { cache: "no-store" })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (d) { if (d && apply(list, code, d)) stamp(); })
          .catch(function () {});
      });
    });
  }
  function start() {
    if (started) return;
    started = true;
    tick();
    timer = setInterval(tick, 25000);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
"""


LEGAL_HEAD = (
    '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    '<meta name="robots" content="noindex,follow">'
    '<title>__T__</title>'
    '<style>body{font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;'
    'max-width:760px;margin:0 auto;padding:28px 20px;line-height:1.85;color:#111;background:#fff}'
    'h1{font-size:26px;margin:0 0 6px}h2{font-size:19px;margin:26px 0 8px}'
    'p,li{font-size:16px}small{color:#555}a{color:#0a7d43}'
    '.en{direction:ltr;text-align:left;border-top:1px solid #e5e5e5;margin-top:34px;padding-top:22px}</style>'
    '</head><body>'
)

PRIVACY = LEGAL_HEAD.replace('__T__', 'سياسة الخصوصية | Privacy Policy') + """
<h1>سياسة الخصوصية</h1>
<small>آخر تحديث: 5 ديسمبر 2026</small>
<p>هذا التطبيق (Goalzy Upload) أداة داخلية يستخدمها فريق موقع Goalzy (goalzy.kw4s.com) لرفع فيديوهات ملخصات المباريات التي ينتجها الموقع إلى قناة Goalzy على يوتيوب.</p>
<h2>البيانات التي نصل إليها</h2>
<ul>
<li>إذن رفع الفيديوهات فقط (youtube.upload) على القناة التي يوافق عليها صاحب الحساب.</li>
<li>لا نقرأ المشتركين أو التعليقات أو الإحصاءات أو أي بيانات أخرى من الحساب.</li>
<li>لا نجمع بيانات زوار الموقع ولا نستخدمها في هذا التطبيق.</li>
</ul>
<h2>كيف نستخدم البيانات</h2>
<p>يُستخدم الإذن لرفع الفيديو فقط. كل فيديو يُرفع بحالة «خاص» (Private) في البداية، ولا يُنشر علنًا إلا بقرار يدوي من صاحب القناة.</p>
<h2>التخزين والمشاركة</h2>
<p>رمز التفويض (refresh token) يُخزَّن في حساب Cloudflare الخاص بمالك الموقع، ولا يُشارك مع أي طرف ثالث. لا نبيع أي بيانات.</p>
<h2>الإلغاء</h2>
<p>يمكن لصاحب الحساب إلغاء الوصول في أي وقت من صفحة أذونات حساب Google، أو بطلب على البريد أدناه.</p>
<h2>التواصل</h2>
<p><a href="mailto:kw4s.com@gmail.com">kw4s.com@gmail.com</a></p>
<div class="en" lang="en" dir="ltr">
<h1>Privacy Policy</h1>
<small>Last updated: 5 December 2026</small>
<p>Goalzy Upload is an internal tool used by the Goalzy team (goalzy.kw4s.com) to upload match-summary videos produced by the site to the Goalzy YouTube channel.</p>
<h2>What it accesses</h2>
<ul>
<li>Only the upload permission (youtube.upload) on the channel the account owner approves.</li>
<li>It does not read subscribers, comments, analytics or any other account data.</li>
<li>It does not collect visitor data from the website.</li>
</ul>
<h2>How the data is used</h2>
<p>The permission is used to upload a video only. Every upload starts as Private and is published only by a manual decision of the channel owner.</p>
<h2>Storage and sharing</h2>
<p>The OAuth refresh token is stored in the site owner's own Cloudflare account and is not shared with any third party. No data is sold.</p>
<h2>Revoking access</h2>
<p>The account owner can revoke access at any time from their Google Account permissions page, or by emailing the address below.</p>
<h2>Contact</h2>
<p><a href="mailto:kw4s.com@gmail.com">kw4s.com@gmail.com</a></p>
</div>
</body></html>
"""

TERMS = LEGAL_HEAD.replace('__T__', 'الشروط والأحكام | Terms of Service') + """
<h1>الشروط والأحكام</h1>
<small>آخر تحديث: 5 ديسمبر 2026</small>
<p>Goalzy Upload أداة داخلية تابعة لموقع Goalzy (goalzy.kw4s.com) تُستخدم لرفع فيديوهات من إنتاج الموقع إلى قناة Goalzy على يوتيوب.</p>
<h2>الاستخدام المسموح</h2>
<ul>
<li>الرفع مقتصر على الحساب والقناة اللذين يفوّضهما صاحب الحساب.</li>
<li>المحتوى المرفوع من إنتاج Goalzy وحده: رسوم ومعلومات من مصادر بيانات عامة، بدون أي مواد بث أو حقوق ملكية لجهات أخرى.</li>
<li>لا يجوز استخدام الأداة لرفع محتوى لا يملك المستخدم حقوقه.</li>
</ul>
<h2>المسؤولية</h2>
<p>الأداة تُقدَّم كما هي للاستخدام الداخلي. صاحب الحساب مسؤول عن المحتوى الذي يرفعه وعن الالتزام بسياسات يوتيوب.</p>
<h2>التعديلات</h2>
<p>قد نحدّث هذه الشروط عند تغيّر طريقة عمل الأداة، وسيظهر تاريخ التحديث أعلى الصفحة.</p>
<h2>التواصل</h2>
<p><a href="mailto:kw4s.com@gmail.com">kw4s.com@gmail.com</a></p>
<div class="en" lang="en" dir="ltr">
<h1>Terms of Service</h1>
<small>Last updated: 5 December 2026</small>
<p>Goalzy Upload is an internal tool of the Goalzy site (goalzy.kw4s.com) used to upload videos produced by the site to the Goalzy YouTube channel.</p>
<h2>Permitted use</h2>
<ul>
<li>Uploads are limited to the account and channel the owner authorises.</li>
<li>Uploaded content is produced by Goalzy itself: original graphics and information from public data sources, with no broadcast footage or third-party rights material.</li>
<li>The tool must not be used to upload content the user does not own.</li>
</ul>
<h2>Liability</h2>
<p>The tool is provided as-is for internal use. The account owner is responsible for the content uploaded and for complying with YouTube policies.</p>
<h2>Changes</h2>
<p>These terms may be updated when the tool changes; the date above shows the latest revision.</p>
<h2>Contact</h2>
<p><a href="mailto:kw4s.com@gmail.com">kw4s.com@gmail.com</a></p>
</div>
</body></html>
"""


def write_legal(site):
    pages = 0
    for slug, html in (("privacy", PRIVACY), ("terms", TERMS)):
        d = os.path.join(site, slug)
        os.makedirs(d, exist_ok=True)
        with io.open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)
        pages += 1
    return pages


HL_RE = re.compile(
    r'<section[^>]*>\s*<h2[^>]*>([^<]*ملخص المباراة[^<]*|[^<]*[Hh]ighlights?[^<]*)</h2>(.*?)</section>',
    re.S)
VID_RE = re.compile(r'youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})')
CH_RE = re.compile(r'المصدر:\s*قناة\s*(.+?)\s*الرسمية')
EN_CH_RE = re.compile(r'Source:\s*the official\s+(.+?)\s+YouTube channel')
META_RE = re.compile(r'<p class="meta"[^>]*>.*?</p>', re.S)
CREDIT_AR = ('<p class="meta" style="margin:8px 0 0;font-size:13px;line-height:1.8;color:#8a93a6">'
             'ملخص المباراة من القناة الرسمية: <a href="%s" target="_blank" rel="noopener nofollow">%s</a>، '
             'جميع الحقوق محفوظة لأصحابها.</p>')
CREDIT_EN = ('<p class="meta" style="margin:8px 0 0;font-size:13px;line-height:1.8;color:#8a93a6">'
             'Match highlights from the official channel: <a href="%s" target="_blank" rel="noopener nofollow">%s</a>. '
             'All rights belong to their owners.</p>')
NOTICE_AR = ('<p class="rights-note" style="margin:14px 0 0;font-size:12px;line-height:1.8;color:#8a93a6">'
             'جميع مقاطع ملخصات المباريات على جولزي مضمّنة من القنوات الرسمية لأصحاب الحقوق عبر مشغّل يوتيوب الرسمي، '
             'وجميع الحقوق محفوظة لأصحابها. الموقع لا يستضيف أي مقاطع فيديو.</p>')
NOTICE_EN = ('<p class="rights-note" style="margin:14px 0 0;font-size:12px;line-height:1.8;color:#8a93a6">'
             'Every match-highlights clip on Goalzy is embedded from the official rights-holder channel through the official '
             'YouTube player. All rights belong to their owners. Goalzy does not host any video.</p>')


def watch_link(vid, is_en):
    """رابط مشاهدة ظاهر أسفل المقطع."""
    label = "Watch on YouTube" if is_en else u'▶ شاهد على يوتيوب'
    return ('<p class="meta" style="margin:6px 0 0;font-size:13px">'
            '<a href="https://www.youtube.com/watch?v=%s" target="_blank" rel="noopener nofollow" '
            'style="color:#1a73e8;font-weight:600">%s</a></p>') % (vid, label)


def credit_block(block, is_en):
    """يستبدل سطر المصدر القديم بسطر حقوق واضح يحمل اسم القناة الرسمية ورابط الفيديو."""
    mv = VID_RE.search(block)
    mc = CH_RE.search(block) or EN_CH_RE.search(block)
    if not mv or not mc:
        return block
    line = (CREDIT_EN if is_en else CREDIT_AR) % (
        "https://www.youtube.com/watch?v=" + mv.group(1), mc.group(1).strip())
    if u'شاهد على يوتيوب' not in block and "Watch on YouTube" not in block:
        line = line + watch_link(mv.group(1), is_en)
    if META_RE.search(block):
        return META_RE.sub(lambda _m: line, block, count=1)
    return block.replace("</section>", line + "</section>", 1)


def add_rights_notice(site):
    """يضيف إشعار حقوق قصير في تذييل كل صفحة (أو قبل نهاية الصفحة لو لا يوجد تذييل)."""
    pages = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            try:
                with io.open(p, encoding="utf-8") as f:
                    s = f.read()
            except Exception:
                continue
            if "rights-note" in s:
                continue
            is_en = "/en/" in p.replace(os.sep, "/")
            note = NOTICE_EN if is_en else NOTICE_AR
            anchor = "</footer>" if "</footer>" in s else "</body>"
            if anchor not in s:
                continue
            try:
                with io.open(p, "w", encoding="utf-8") as f:
                    f.write(s.replace(anchor, note + "\n" + anchor, 1))
                pages += 1
            except Exception:
                continue
    return pages


BEIN_CHANNEL = "UCJUCcJUeh0Cz2xyKwkw5Q1w"
BEIN_NAME = "beIN SPORTS"
BEIN_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=" + BEIN_CHANNEL
_TASHKEEL = re.compile(u'[\u0617-\u061A\u064B-\u0652\u0670\u06D6-\u06ED]')


def _norm_ar(s):
    """تطبيع بسيط للنص العربي للمقارنة (همزات، تاء مربوطة، تشكيل)."""
    s = _TASHKEEL.sub("", s or "")
    s = re.sub(u'[أإآٱ]', u'ا', s)
    s = s.replace(u'ى', u'ي').replace(u'ة', u'ه').replace(u'ؤ', u'و').replace(u'ئ', u'ي')
    s = re.sub(u'[^\\w\\u0600-\\u06FF ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def fetch_feed(url):
    """يقرأ خلاصة يوتيوب (RSS) لقناة رسمية ويعيد [{id,title,pub}]."""
    import urllib.request
    import xml.etree.ElementTree as ET
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Goalzy build)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    root = ET.fromstring(raw)
    out = []
    for e in root.findall("a:entry", ns):
        out.append({"id": e.findtext("yt:videoId", default="", namespaces=ns),
                    "title": e.findtext("a:title", default="", namespaces=ns),
                    "pub": e.findtext("a:published", default="", namespaces=ns)})
    return out


def page_teams(html):
    """أسماء الفريقين من عنوان الصفحة: «فريق أ ضد فريق ب — الدوري | Goalzy»."""
    m = re.search(r"<title>([^<]*)</title>", html)
    if not m:
        return None
    t = re.split(u'\\s+[—–]\\s+', m.group(1))[0]
    for sep in (u' ضد ', u' vs ', u' VS ', u' Vs '):
        if sep in t:
            a, b = t.split(sep, 1)
            return a.strip(), b.strip()
    return None


def _team_hit(name, title_norm):
    n = _norm_ar(name)
    if not n:
        return False
    cands = set([n])
    words = [w for w in n.split(" ") if len(w) >= 3]
    if words:
        cands.add(words[0])
        cands.add(max(words, key=len))
    return any(len(c) >= 4 and c in title_norm for c in cands)


def bein_pick(entries, a, b):
    for e in entries:
        if u'ملخص' not in e["title"]:
            continue
        t = _norm_ar(e["title"])
        if _team_hit(a, t) and _team_hit(b, t):
            return e
    return None


def highlight_section(vid, is_en, ch_name):
    head = "Match highlights" if is_en else u'ملخص المباراة'
    credit = (CREDIT_EN if is_en else CREDIT_AR) % ("https://www.youtube.com/watch?v=" + vid, ch_name)
    return ('<section class="panel" style="margin:16px 0">'
            '<h2 style="margin:0 0 10px;font-size:18px">%s</h2>'
            '<div style="position:relative;padding-top:56.25%%">'
            '<iframe src="https://www.youtube-nocookie.com/embed/%s" title="%s" loading="lazy" '
            'style="position:absolute;inset:0;width:100%%;height:100%%;border:0" '
            'allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>%s%s</section>') % (head, vid, head, credit, watch_link(vid, is_en))


def apply_bein(site):
    """يفضّل ملخص beIN SPORTS العربي الرسمي على صفحة المباراة، ويبقي قناة الدوري/النادي بديلاً.

    يبحث في خلاصة القناة الرسمية عن «ملخص مباراة أ و ب»؛ لا يغيّر شيئًا إن لم يجد مطابقة واضحة.
    """
    try:
        entries = fetch_feed(BEIN_FEED)
    except Exception as exc:
        print("live_patch: beIN feed skipped (%s)" % exc)
        return (0, 0, 0)
    if not entries:
        return (0, 0, 0)
    pages = []
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            rel = p.replace(os.sep, "/")
            if "/matches/" not in rel:
                continue
            try:
                with io.open(p, encoding="utf-8") as f:
                    pages.append((p, rel, f.read()))
            except Exception:
                continue
    found = {}
    for _p, rel, s in pages:
        if "/en/" in rel:
            continue
        t = page_teams(s)
        if not t:
            continue
        e = bein_pick(entries, t[0], t[1])
        if e and e["id"]:
            found[rel.split("/matches/", 1)[1]] = e["id"]
    swapped = 0
    for p, rel, s in pages:
        vid = found.get(rel.split("/matches/", 1)[1])
        if not vid:
            continue
        is_en = "/en/" in rel
        sec = highlight_section(vid, is_en, BEIN_NAME)
        m = HL_RE.search(s)
        if m and "youtube" in m.group(0):
            s = s[:m.start()] + sec + s[m.end():]
        else:
            anchor = '<div class="grid"' if '<div class="grid"' in s else '<div class="section-head"'
            if anchor not in s:
                continue
            s = s.replace(anchor, sec + anchor, 1)
        try:
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(s)
            swapped += 1
        except Exception:
            continue
    return (len(entries), len(found), swapped)


def move_highlights(site):
    """يرفع ملخص المباراة الرسمي (يوتيوب) إلى أعلى صفحة المباراة، فوق قائمة الأحداث.

    لا يلمس الصفحات التي لا تحتوي على مقطع رسمي. لا يرفع استثناء أبدًا.
    """
    if not os.path.isdir(site):
        return 0
    moved = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            if "/matches/" not in p.replace(os.sep, "/"):
                continue
            try:
                with io.open(p, encoding="utf-8") as f:
                    s = f.read()
            except Exception:
                continue
            m = HL_RE.search(s)
            if not m:
                continue
            block = m.group(0)
            if "youtube" not in block:
                continue
            head = m.group(1)
            new_head = "ملخص المباراة" if "ملخص" in head else "Match highlights"
            clean = block.replace(head, new_head, 1)
            clean = credit_block(clean, "/en/" in p.replace(os.sep, "/"))
            anchor = '<div class="grid"'
            if anchor not in s:
                continue
            s = s.replace(block, "", 1)
            s = s.replace(anchor, clean + anchor, 1)
            try:
                with io.open(p, "w", encoding="utf-8") as f:
                    f.write(s)
                moved += 1
            except Exception:
                continue
    return moved


def main():
    site = "site"
    if not os.path.isdir(site):
        print("live_patch: site/ not found, skipped")
        return
    assets = os.path.join(site, "assets")
    if not os.path.isdir(assets):
        print("live_patch: site/assets not found, skipped")
        return
    out = os.path.join(assets, "live-rows.js")
    with io.open(out, "w", encoding="utf-8") as f:
        f.write(JS)
    ver = hashlib.sha1(JS.encode("utf-8")).hexdigest()[:8]
    tag = TAG.replace("__V__", ver)
    pages = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            try:
                with io.open(p, encoding="utf-8") as f:
                    s = f.read()
            except Exception:
                continue
            if "live-rows.js" in s or "</body>" not in s:
                continue
            if 'class="match"' not in s and 'id="lv-match"' not in s and 'id="live-root"' not in s:
                continue
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(s.replace("</body>", tag + "\n</body>", 1))
            pages += 1
    legal = write_legal(site)
    nfeed, nmatch, nswap = apply_bein(site)
    hl = move_highlights(site)
    note = add_rights_notice(site)
    print("live_patch: live-rows.js written, injected into %d pages, %d legal pages, %d highlights moved to top, %d rights notices"
          % (pages, legal, hl, note))
    print("live_patch: beIN feed entries %d, matches found %d, pages embedded %d" % (nfeed, nmatch, nswap))


try:
    main()
except Exception as exc:
    print("live_patch: skipped (%s)" % exc)
    sys.exit(0)
