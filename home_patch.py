# -*- coding: utf-8 -*-
"""Homepage layout for / and /en/ on goalzy.kw4s.com.

Rebuilds only the <main> content in the shape of a sports portal front page:
a five-card hero slider, a news list with league tags beside a sidebar that
holds a yesterday/today/tomorrow match box and a numbered highlights box, a
competition chip strip and a videos strip. Everything the build already wrote
outside <main> (head, title, canonical, schema, nav, footer) is left alone, and
the sections that carry the internal links are kept below the new blocks.

Every step is guarded: if a page or a data source is missing the page is left
untouched and the build carries on.
"""

import glob
import io
import os
import re
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import matchcenter_patch as mc  # noqa: E402  (shares leagues, crests, row markup)

HM_CSS = """
.hm-slider{position:relative;margin:0 0 16px}
.hm-track{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;
  scrollbar-width:none;border-radius:16px}
.hm-track::-webkit-scrollbar{display:none}
.hm-slide{position:relative;flex:0 0 100%;scroll-snap-align:start;border-radius:16px;
  overflow:hidden;background:#0b2018;color:#fff;text-decoration:none;min-height:230px;
  display:flex;align-items:flex-end}
.hm-slide img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.85}
.hm-slide .hm-cap{position:relative;z-index:2;padding:16px 18px;width:100%;
  background:linear-gradient(180deg,rgba(6,24,18,0) 0%,rgba(6,24,18,.92) 62%)}
.hm-slide h2{margin:6px 0 0;font-size:22px;line-height:1.35;color:#fff;font-weight:800}
.hm-tag{display:inline-block;background:var(--g,#14804a);color:#fff;border-radius:6px;
  padding:2px 8px;font-size:11.5px;font-weight:700}
.hm-nav{position:absolute;top:50%;transform:translateY(-50%);z-index:3;width:36px;height:36px;
  border-radius:50%;border:0;background:rgba(255,255,255,.92);color:#0b2018;font-size:17px;
  cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.18);display:flex;align-items:center;justify-content:center}
.hm-nav.prev{inset-inline-start:10px}
.hm-nav.next{inset-inline-end:10px}
.hm-grid{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:16px;align-items:start;margin:0 0 16px}
.hm-box{background:#fff;border:1px solid var(--ln,#e3e8e5);border-radius:14px;overflow:hidden;margin:0 0 16px}
.hm-box-h{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;
  border-bottom:1px solid var(--ln,#e3e8e5)}
.hm-box-h h2{margin:0;font-size:15.5px;border-inline-start:3px solid var(--g,#14804a);padding-inline-start:8px}
.hm-box-h a{font-size:12px;color:var(--g,#14804a)}
.hm-pic{position:relative;display:block;overflow:hidden;border-radius:10px;background:#eef3f0;aspect-ratio:16/9}
.hm-pic img{display:block;width:100%;height:100%;object-fit:cover}
.hm-pic .hm-cover{display:none;position:absolute;inset:0;border-radius:inherit}
.hm-pic-fail .hm-cover{display:flex}
.hm-card-pic.hm-pic{border-radius:0}
.hm-hero-pic.hm-pic,.hm-slide-pic.hm-pic{position:absolute;inset:0;border-radius:0}
.hm-side-pic.hm-pic{flex:0 0 118px;width:118px;height:74px;aspect-ratio:auto;border-radius:8px}
.hm-thumb.hm-pic{flex:0 0 104px;width:104px;height:60px;aspect-ratio:auto;border-radius:8px}
.hm-cover{position:relative;overflow:hidden;border-radius:10px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,var(--c1,#0f3d2e),var(--c2,#1f7a5a))}
.hm-cover::after{content:"";position:absolute;inset:0;background:radial-gradient(120% 90% at 78% 12%,rgba(255,255,255,.28),rgba(255,255,255,0) 55%)}
.hm-cover-w{font-size:64px;font-weight:800;color:rgba(255,255,255,.17);line-height:1;user-select:none}
.hm-cover-n{position:absolute;inset-inline-start:10px;bottom:8px;color:#fff;font-size:11.5px;font-weight:700;text-shadow:0 1px 3px rgba(0,0,0,.35)}
.hm-card-pic.hm-cover{width:100%;aspect-ratio:16/9;border-radius:0}
.hm-hero-pic.hm-cover{position:absolute;inset:0;width:100%;height:100%;border-radius:0}
.hm-slide-pic.hm-cover{position:absolute;inset:0;width:100%;height:100%;border-radius:0}
.hm-side-pic.hm-cover{flex:0 0 118px;width:118px;height:74px;border-radius:8px}
.hm-thumb.hm-cover{flex:0 0 104px;width:104px;height:60px;border-radius:8px}
.hm-thumb.hm-cover .hm-cover-w{font-size:26px}
.hm-thumb.hm-cover .hm-cover-n{font-size:9px;inset-inline-start:6px;bottom:4px}
.hm-side-pic.hm-cover .hm-cover-w{font-size:30px}
.hm-side-pic.hm-cover .hm-cover-n{font-size:9.5px;inset-inline-start:6px;bottom:4px}
.hm-news{list-style:none;margin:0;padding:4px 0}
.hm-news li + li{border-top:1px solid #f1f3f2}
.hm-news a{display:flex;gap:11px;align-items:center;padding:9px 12px;color:inherit;text-decoration:none}
.hm-news img{flex:0 0 104px;width:104px;height:60px;object-fit:cover;border-radius:8px;background:var(--gs,#eef3f0)}
.hm-news a > div{flex:1 1 auto;min-width:0}
.hm-news b{display:block;font-size:14px;font-weight:700;line-height:1.45}
.hm-news .hm-meta{display:block;margin-top:4px;font-size:11.5px;color:var(--mut,#6b7a72)}
.hm-news a:hover b{color:var(--gd,#0f6b3d)}
.hm-tabs{display:flex;gap:6px;padding:8px 10px 0}
.hm-tab{flex:1;border:1px solid var(--ln,#e3e8e5);background:#f7faf8;border-radius:8px;padding:6px 0;
  font-size:12.5px;font-family:inherit;cursor:pointer;color:#33463c}
.hm-tab.on{background:var(--g,#14804a);border-color:var(--g,#14804a);color:#fff;font-weight:700}
.hm-day{padding:6px 0 2px}
.hm-lg{font-size:12px;font-weight:700;color:#0b2018;background:#f2f6f3;padding:5px 12px;margin:6px 0 0}
.hm-rank{list-style:none;margin:0;padding:6px 10px}
.hm-rank li + li{border-top:1px solid #f1f3f2}
.hm-rank a{display:flex;gap:9px;align-items:flex-start;padding:8px 2px;font-size:13px;line-height:1.5;color:inherit;text-decoration:none}
.hm-rk{flex:0 0 20px;font-weight:800;color:var(--g,#14804a);font-size:15px}
.hm-chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}
.hm-chip{display:inline-flex;align-items:center;gap:6px;background:#fff;border:1px solid var(--ln,#e3e8e5);
  border-radius:999px;padding:7px 13px;font-size:13px;font-weight:600;color:#173a2a;text-decoration:none}
.hm-chip:hover{border-color:var(--g,#14804a);color:var(--g,#14804a)}
.hm-vids{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.hm-vid{display:block;background:#fff;border:1px solid var(--ln,#e3e8e5);border-radius:12px;overflow:hidden;
  text-decoration:none;color:inherit}
.hm-vid img{width:100%;height:auto;display:block;aspect-ratio:16/9;object-fit:cover;background:#0b2018}
.hm-vid b{display:block;padding:8px 10px 11px;font-size:13px;line-height:1.45;font-weight:700}
#mc.hm-box .mc-m{grid-template-columns:minmax(0,1fr) 74px minmax(0,1fr);gap:6px;padding:7px 10px}
#mc.hm-box .mc-t span{font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mc.hm-box .mc-t{font-size:12px}
#mc.hm-box .mc-t img{width:18px;height:18px;flex:0 0 18px}
#mc.hm-box .mc-mono{flex:0 0 22px;width:22px;height:22px;font-size:11px;font-weight:800;
  background:var(--g,#14804a);color:#fff;display:inline-flex;align-items:center;justify-content:center}
#mc.hm-box .mc-sc{font-size:14px}
#mc.hm-box .mc-pill{font-size:10.5px;padding:0 7px}
#mc.hm-box .mc-time{font-size:11px}
@media (max-width:980px){
  .hm-grid{grid-template-columns:1fr}
  .hm-side{order:-1}
  .hm-slide h2{font-size:17px}
  .hm-vids{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media (max-width:620px){
  .hm-news img{flex-basis:84px;width:84px;height:50px}
  .hm-news b{font-size:13px}
}
@media (max-width:767.98px){
  .hm-slide .hm-cap{display:none}
}
.hm-hero{display:grid;grid-template-columns:1.55fr 1fr;gap:14px;margin:0 0 16px}
.hm-hero-main{position:relative;border-radius:16px;overflow:hidden;background:#0b2018;color:#fff;
  display:flex;align-items:flex-end;min-height:320px;text-decoration:none}
.hm-hero-main img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.9}
.hm-hero-main .cap{position:relative;z-index:2;padding:16px 18px;width:100%;
  background:linear-gradient(180deg,rgba(6,24,18,0) 0%,rgba(6,24,18,.94) 60%)}
.hm-hero-main h2{margin:8px 0 0;font-size:24px;line-height:1.3;color:#fff;font-weight:800}
.hm-hero-side{display:grid;grid-template-columns:1fr;gap:10px}
.hm-hero-item{display:flex;gap:10px;background:#fff;border:1px solid var(--ln,#e3e8e5);
  border-radius:12px;overflow:hidden;text-decoration:none;color:inherit}
.hm-hero-item img{width:118px;height:74px;object-fit:cover;flex:0 0 118px;background:#eef3f0}
.hm-hero-item b{display:block;padding:8px 10px;font-size:13.5px;line-height:1.45;font-weight:700}
.hm-grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:0 0 16px}
.hm-card{display:block;background:#fff;border:1px solid var(--ln,#e3e8e5);border-radius:12px;
  overflow:hidden;text-decoration:none;color:inherit}
.hm-card img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#eef3f0}
.hm-card b{display:block;padding:9px 11px 4px;font-size:13.5px;line-height:1.45;font-weight:700}
.hm-card .hm-meta{display:block;padding:0 11px 10px;font-size:11.5px;color:var(--mut,#6b7a72)}
@media (max-width:980px){.hm-hero{grid-template-columns:1fr}.hm-grid3{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:620px){.hm-grid3{grid-template-columns:1fr}.hm-hero-main{min-height:220px}}
.hm-split{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:12px;align-items:start}
.hm-lgchips{margin:0 0 12px}
.hm-lgchips .hm-chip{font-size:12.5px;padding:6px 11px}
@media (max-width:980px){.hm-split{grid-template-columns:1fr}}
.hm-two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.hm-st table{width:100%;border-collapse:collapse;font-size:12.5px}
.hm-st th{font-weight:700;color:#6b7a72;padding:6px 4px;font-size:11.5px;text-align:center}
.hm-st td{padding:6px 4px;text-align:center;border-top:1px solid #f1f3f2}
.hm-st td:nth-child(2){text-align:start}
.hm-st-t{display:inline-flex;align-items:center;gap:7px}
.hm-st-t img,.hm-st-t .mc-mono{width:24px;height:24px;border-radius:50%;background:#fff;border:1px solid #e3e8e5;object-fit:contain}
.hm-st tr.top3 td:first-child{border-inline-start:3px solid var(--g,#14804a)}
@media (max-width:820px){.hm-two{grid-template-columns:1fr}}
/* --- tighter blocks, denser front page --- */
.hm-box{margin:0 0 12px}
.hm-hero{gap:10px;margin:0 0 12px}
.hm-grid3{gap:10px}
.hm-news a{padding:8px 10px}
.hm-grid3 .hm-card b{font-size:13.5px;line-height:1.4}
.hm-box-hero .hm-hero-main img{aspect-ratio:16/9;height:auto}
.hm-card img{aspect-ratio:16/9;object-fit:cover}
/* --- hero news reads as news, not a slider --- */
.hm-box-hero .hm-hero{margin:0;padding:10px;gap:12px}
.hm-box-hero .hm-hero-main{display:flex;flex-direction:column;background:#fff;color:#0b2018;min-height:0;border-radius:12px;
  border:1px solid var(--ln,#e3e8e5);overflow:hidden}
.hm-box-hero .hm-hero-main img{position:relative;inset:auto;width:100%;height:100%;object-fit:cover;opacity:1}
.hm-box-hero .hm-hero-pic.hm-pic{position:relative;inset:auto;aspect-ratio:auto;height:auto;flex:1 1 auto;min-height:220px;background:transparent}
.hm-box-hero .hm-hero-main .cap{position:static;background:#fff;padding:10px 12px 13px}
.hm-box-hero .hm-hero-main h2{color:#0b2018;font-size:19px;line-height:1.4;margin:6px 0 0}
.hm-box-hero .hm-hero-side{display:flex;flex-direction:column;gap:8px}
.hm-box-hero .hm-hero-item{display:flex;gap:9px;align-items:center;background:#fff;color:#0b2018;
  border:1px solid var(--ln,#e3e8e5);border-radius:10px;padding:7px;text-decoration:none}
.hm-box-hero .hm-hero-item img{flex:0 0 92px;width:92px;height:56px;object-fit:cover;border-radius:8px;background:#eef3f0}
.hm-box-hero .hm-hero-item b{font-size:13px;line-height:1.45;font-weight:700}
#gz-live #live-root{max-height:400px;overflow:auto}
@media (max-width:767.98px){
  .home-head{padding:10px 12px 6px}
  .home-head h1{font-size:16px;line-height:1.4;margin:0 0 2px}
  .home-head p{font-size:12px;line-height:1.5;margin:0;display:-webkit-box;-webkit-line-clamp:2;
    -webkit-box-orient:vertical;overflow:hidden}
  .hm-box-hero .hm-hero{grid-template-columns:1fr;padding:8px}
  .hm-box-hero .hm-hero-main img{height:100%;min-height:150px}
  .hm-box-hero .hm-hero-pic.hm-pic{height:auto;min-height:150px}
  .hm-box-hero .hm-hero-main h2{font-size:16px}
  .hm-box-hero .hm-hero-item img{flex:0 0 74px;width:74px;height:46px}
  .hm-box-hero .hm-hero-item b{font-size:12.5px}
  .hm-box-hero .hm-hero-side{gap:7px}
  #gz-live #live-root{max-height:330px}
}

"""

HM_JS = """
<script>
(function(){
  var t=document.querySelector('.hm-track');
  if(t){
    var step=function(){return t.querySelector('.hm-slide').getBoundingClientRect().width+14;};
    var p=document.querySelector('.hm-nav.prev'), n=document.querySelector('.hm-nav.next');
    if(p) p.addEventListener('click',function(){t.scrollBy({left:-step(),behavior:'smooth'});});
    if(n) n.addEventListener('click',function(){t.scrollBy({left:step(),behavior:'smooth'});});
  }
  var box=document.getElementById('hm-matches');
  if(box){
    var show=function(day){
      box.querySelectorAll('.hm-day').forEach(function(d){ d.hidden = d.getAttribute('data-day')!==day; });
    };
    box.querySelectorAll('.hm-tab').forEach(function(b){
      b.addEventListener('click',function(){
        box.querySelectorAll('.hm-tab').forEach(function(x){x.classList.remove('on');});
        b.classList.add('on'); show(b.getAttribute('data-day'));
      });
    });
    var first=box.querySelector('.hm-tab');
    if(first) show(first.getAttribute('data-day'));
  }
})();
</script>
<script src="/assets/live.js" defer></script>
<script src="/assets/live-rows.js" defer></script>
"""


ARAB_EN = {
    "egypt-premier-league": "Egyptian Premier League",
    "saudi-pro-league": "Saudi Pro League",
    "uae-pro-league": "UAE Pro League",
    "kuwait-premier-league": "Kuwaiti Premier League",
    "qatar-stars-league": "Qatar Stars League",
    "caf-champions-league": "CAF Champions League",
    "caf-confederation-cup": "CAF Confederation Cup",
}

LBL = {}
for _slug, _a, _e, _sl, _o in mc.LEAGUES:
    LBL[_slug] = (_a, _e)
for _slug, _a, _o, _c in mc.ARAB:
    LBL[_slug] = (_a, ARAB_EN.get(_slug, _a))


def league_label(slug, is_en):
    pair = LBL.get(slug)
    if not pair:
        return slug
    return pair[1] if is_en else pair[0]


def esc(s):
    return mc.esc(s)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def home_items(old_main):
    """The news cards the build already wrote, as (href, title, meta, img)."""
    out, seen = [], set()
    for m in re.finditer(r'<a class="card" href="([^"]+)"[^>]*>(.*?)</a>', old_main, re.S):
        href, inner = m.group(1), m.group(2)
        t = re.search(r"<h3[^>]*>(.*?)</h3>", inner, re.S)
        meta = re.search(r'<p class="meta"[^>]*>(.*?)</p>', inner, re.S)
        img = re.search(r'<img[^>]+src="([^"]+)"', inner)
        title = strip_tags(t.group(1)) if t else ""
        if not title or href in seen or not href.startswith("/"):
            continue
        seen.add(href)
        out.append((href, title, strip_tags(meta.group(1)) if meta else "",
                    img.group(1) if img else ""))
    # the hero block holds the freshest stories; put them in front
    for m in re.finditer(r'<span class="(?:hero-main|item)">\s*<img src="([^"]+)"[^>]*alt="([^"]*)"', old_main, re.S):
        img, title = m.group(1), m.group(2)
        if title and title not in [o[1] for o in out]:
            out.insert(0, ("", title, "", img))
    return out


# ---------------------------------------------------------------- news images
# A news card shows the publisher's own image by hotlink (never stored on our
# server). If that image fails, the card falls back to a cover we design, so a
# card is never an empty box.

COVER_LEAGUES = [
    ("saudi-league", u"\u062f\u0648\u0631\u064a \u0631\u0648\u0634\u0646 \u0627\u0644\u0633\u0639\u0648\u062f\u064a", "Saudi Pro League", "#0b6b3a", "#159457",
     [u"\u0627\u0644\u0633\u0639\u0648\u062f\u064a", u"\u0631\u0648\u0634\u0646", u"\u0627\u0644\u0645\u0645\u0644\u0643\u0629"],
     [u"\u0627\u0644\u0647\u0644\u0627\u0644", u"\u0627\u0644\u0646\u0635\u0631", u"\u0627\u0644\u0627\u062a\u062d\u0627\u062f", u"\u0627\u0644\u0642\u0627\u062f\u0633\u064a\u0629", u"\u0627\u0644\u0634\u0628\u0627\u0628", u"\u0627\u0644\u062a\u0639\u0627\u0648\u0646", u"\u0627\u0644\u0641\u064a\u062d\u0627\u0621", u"\u0627\u0644\u062e\u0644\u064a\u062c", u"\u0627\u0644\u0631\u064a\u0627\u0636", u"\u0636\u0645\u0643", u"\u0627\u0644\u0648\u062d\u062f\u0629", u"\u0627\u0644\u0639\u0631\u0648\u0628\u0629", u"\u0627\u0644\u0646\u062c\u0645\u0629"]),
    ("egyptian-league", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0645\u0635\u0631\u064a", "Egyptian Premier League", "#8a1c1c", "#c92a2a",
     [u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0645\u0635\u0631\u064a", u"\u0627\u0644\u0645\u0635\u0631\u064a"],
     [u"\u0627\u0644\u0632\u0645\u0627\u0644\u0643", u"\u0628\u064a\u0631\u0627\u0645\u064a\u062f\u0632", u"\u0627\u0644\u0625\u0633\u0645\u0627\u0639\u064a\u0644\u064a", u"\u0633\u064a\u0631\u0627\u0645\u064a\u0643\u0627", u"\u0637\u0644\u0627\u0626\u0639 \u0627\u0644\u062c\u064a\u0634", u"\u0627\u0644\u0628\u0646\u0643 \u0627\u0644\u0623\u0647\u0644\u064a", u"\u0632\u062f", u"\u0633\u0645\u0648\u062d\u0629", u"\u0627\u0644\u062c\u0648\u0646\u0629", u"\u0627\u0644\u062f\u0627\u062e\u0644\u064a\u0629", u"\u0625\u0646\u0628\u064a", u"\u0641\u0627\u0631\u0643\u0648", u"\u063a\u0632\u0644 \u0627\u0644\u0645\u062d\u0644\u0629", u"\u0627\u0644\u0645\u062d\u0644\u0629", u"\u0627\u0644\u0623\u0647\u0644\u064a", u"\u062d\u0631\u0633 \u0627\u0644\u062d\u062f\u0648\u062f", u"\u0628\u062a\u0631\u0648\u062c\u062a", u"\u0627\u0644\u0627\u062a\u062d\u0627\u062f \u0627\u0644\u0633\u0643\u0646\u062f\u0631\u064a", u"\u0645\u0648\u062f\u0631\u0646 \u0633\u0628\u0648\u0631\u062a", u"\u0627\u0644\u0648\u0637\u0646\u064a\u0629", u"\u0623\u0633\u0648\u0627\u0646", u"\u0627\u0644\u0645\u0635\u0631\u064a \u0627\u0644\u0628\u0648\u0631\u0633\u0639\u064a\u062f\u064a"]),
    ("premier-league", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a", "Premier League", "#2b1a4d", "#5b2d8e",
     [u"\u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a", u"\u0627\u0644\u0628\u0631\u064a\u0645\u064a\u0631\u0644\u064a\u062c"],
     [u"\u0644\u064a\u0641\u0631\u0628\u0648\u0644", u"\u0623\u0631\u0633\u0646\u0627\u0644", u"\u0645\u0627\u0646\u0634\u0633\u062a\u0631", u"\u062a\u0634\u064a\u0644\u0633\u064a", u"\u062a\u0648\u062a\u0646\u0647\u0627\u0645", u"\u0646\u064a\u0648\u0643\u0627\u0633\u0644", u"\u0623\u0633\u062a\u0648\u0646 \u0641\u064a\u0644\u0627", u"\u0625\u064a\u0641\u0631\u062a\u0648\u0646", u"\u0628\u0631\u0627\u064a\u062a\u0648\u0646", u"\u0648\u0633\u062a \u0647\u0627\u0645", u"\u0643\u0631\u064a\u0633\u062a\u0627\u0644 \u0628\u0627\u0644\u0627\u0633", u"\u0641\u0648\u0644\u0647\u0627\u0645", u"\u0628\u0648\u0631\u0646\u0645\u0648\u062b", u"\u0628\u0631\u0646\u0644\u064a", u"\u0648\u0648\u0644\u0641\u0631\u0647\u0627\u0645\u0628\u062a\u0648\u0646", u"\u0644\u064a\u062f\u0632"]),
    ("la-liga", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0625\u0633\u0628\u0627\u0646\u064a", "LaLiga", "#8c1d2b", "#d4a017",
     [u"\u0627\u0644\u0625\u0633\u0628\u0627\u0646\u064a", u"\u0627\u0644\u0644\u064a\u062c\u0627"],
     [u"\u0631\u064a\u0627\u0644 \u0645\u062f\u0631\u064a\u062f", u"\u0628\u0631\u0634\u0644\u0648\u0646\u0629", u"\u0623\u062a\u0644\u062a\u064a\u0643\u0648", u"\u0625\u0634\u0628\u064a\u0644\u064a\u0629", u"\u0628\u064a\u062a\u064a\u0633", u"\u0641\u064a\u0627\u0631\u064a\u0627\u0644", u"\u0641\u0627\u0644\u0646\u0633\u064a\u0627", u"\u0623\u062a\u0644\u062a\u064a\u0643 \u0645\u062f\u0631\u064a\u062f", u"\u062e\u064a\u062a\u0627\u0641\u064a", u"\u0633\u0644\u062a\u0627 \u0641\u064a\u062c\u0648", u"\u0623\u0648\u0633\u0627\u0633\u0648\u0646\u0627", u"\u062c\u064a\u0631\u0648\u0646\u0627"]),
    ("serie-a", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0625\u064a\u0637\u0627\u0644\u064a", "Serie A", "#12325c", "#2a6fb0",
     [u"\u0627\u0644\u0625\u064a\u0637\u0627\u0644\u064a", u"\u0627\u0644\u0643\u0627\u0644\u062a\u0634\u064a\u0648"],
     [u"\u064a\u0648\u0641\u0646\u062a\u0648\u0633", u"\u0625\u0646\u062a\u0631", u"\u0645\u064a\u0644\u0627\u0646", u"\u0646\u0627\u0628\u0648\u0644\u064a", u"\u0644\u0627\u062a\u0633\u064a\u0648", u"\u0623\u062a\u0627\u0644\u0627\u0646\u062a\u0627", u"\u0631\u0648\u0645\u0627", u"\u0641\u064a\u0648\u0631\u0646\u062a\u064a\u0646\u0627", u"\u0628\u0648\u0644\u0648\u0646\u064a\u0627", u"\u062a\u0648\u0631\u064a\u0646\u0648"]),
    ("bundesliga", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0623\u0644\u0645\u0627\u0646\u064a", "Bundesliga", "#8a1010", "#1a1a1a",
     [u"\u0627\u0644\u0623\u0644\u0645\u0627\u0646\u064a", u"\u0627\u0644\u0628\u0648\u0646\u062f\u0633\u0644\u064a\u062c\u0627"],
     [u"\u0628\u0627\u064a\u0631\u0646", u"\u062f\u0648\u0631\u062a\u0645\u0648\u0646\u062f", u"\u0644\u064a\u0641\u0631\u0643\u0648\u0632\u0646", u"\u0644\u0627\u064a\u0628\u0632\u064a\u062c", u"\u0634\u062a\u0648\u062a\u062c\u0627\u0631\u062a", u"\u0641\u0631\u0627\u0646\u0643\u0641\u0648\u0631\u062a"]),
    ("ligue-1", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0641\u0631\u0646\u0633\u064a", "Ligue 1", "#0b2b57", "#1f6fb2",
     [u"\u0627\u0644\u0641\u0631\u0646\u0633\u064a", u"\u0644\u064a\u062c 1"],
     [u"\u0628\u0627\u0631\u064a\u0633 \u0633\u0627\u0646 \u062c\u064a\u0631\u0645\u0627\u0646", u"\u0645\u0627\u0631\u0633\u064a\u0644\u064a\u0627", u"\u0645\u0648\u0646\u0627\u0643\u0648", u"\u0644\u064a\u0648\u0646", u"\u0644\u064a\u0644", u"\u0646\u0627\u0646\u062a", u"\u0631\u064a\u0646", u"\u0644\u0627\u0646\u0633"]),
    ("champions-league", u"\u062f\u0648\u0631\u064a \u0623\u0628\u0637\u0627\u0644 \u0623\u0648\u0631\u0648\u0628\u0627", "Champions League", "#101b3b", "#2b4b9b",
     [u"\u0623\u0628\u0637\u0627\u0644 \u0623\u0648\u0631\u0648\u0628\u0627", u"\u062f\u0648\u0631\u064a \u0627\u0644\u0623\u0628\u0637\u0627\u0644", u"\u0627\u0644\u062a\u0634\u0627\u0645\u0628\u064a\u0648\u0646\u0632"],
     []),
    ("europa-league", u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0623\u0648\u0631\u0648\u0628\u064a", "Europa League", "#7a3b0a", "#e08a1e",
     [u"\u0627\u0644\u062f\u0648\u0631\u064a \u0627\u0644\u0623\u0648\u0631\u0648\u0628\u064a", u"\u0627\u0644\u064a\u0648\u0631\u0648\u0628\u0627 \u0644\u064a\u062c", u"\u0643\u0648\u0646\u0641\u0631\u0646\u0633"],
     []),
    ("caf", u"\u0627\u0644\u0628\u0637\u0648\u0644\u0627\u062a \u0627\u0644\u0623\u0641\u0631\u064a\u0642\u064a\u0629", "African competitions", "#123c2a", "#1f7a4d",
     [u"\u0623\u0628\u0637\u0627\u0644 \u0623\u0641\u0631\u064a\u0642\u064a\u0627", u"\u0627\u0644\u0643\u0648\u0646\u0641\u064a\u062f\u0631\u0627\u0644\u064a\u0629", u"\u0627\u0644\u0623\u0641\u0631\u064a\u0642\u064a\u0629"],
     []),
]

COVER_DEFAULT = (u"\u0623\u062e\u0628\u0627\u0631 \u0631\u064a\u0627\u0636\u064a\u0629", "Sports news", "#0f3d2e", "#1f7a5a")


def cover_league(title):
    """Name the competition a headline belongs to: competition words first, then clubs."""
    t = title or ""
    for slug, ar, en, c1, c2, comp_keys, club_keys in COVER_LEAGUES:
        for k in comp_keys:
            if k and k in t:
                return ar, en, c1, c2
    for slug, ar, en, c1, c2, comp_keys, club_keys in COVER_LEAGUES:
        for k in club_keys:
            if k and k in t:
                return ar, en, c1, c2
    return COVER_DEFAULT[0], COVER_DEFAULT[1], COVER_DEFAULT[2], COVER_DEFAULT[3]


def cover_html(title, is_en=False, cls=""):
    """Fallback cover: the competition gradient and its name. Never an empty box."""
    ar, en, c1, c2 = cover_league(title)
    name = en if is_en else ar
    return ('<div class="hm-cover %s" style="--c1:%s;--c2:%s">'
            '<span class="hm-cover-n">%s</span></div>' % (cls, c1, c2, esc(name)))


def news_pic(img, title, is_en=False, cls="", w=800, h=450):
    """Publisher image by hotlink; our own cover if it is missing or fails to load."""
    if img and img.startswith("http"):
        return ('<span class="hm-pic %s"><img src="%s" alt="" loading="lazy" decoding="async"'
                ' width="%s" height="%s" referrerpolicy="no-referrer"'
                ' onerror="var p=this.parentNode;p.classList.add(\'hm-pic-fail\');this.remove()">%s</span>'
                % (cls, esc(img), w, h, cover_html(title, is_en)))
    if img and img.startswith("/assets/") and "/assets/news/" not in img:
        return ('<img class="%s" src="%s" alt="" loading="lazy" decoding="async" width="%s" height="%s">'
                % (cls, esc(img), w, h))
    return cover_html(title, is_en, cls)


def img_ok(site, src):
    """True only for a real raster image we actually ship (no generated SVG cover)."""
    if src and src.startswith("http"):
        return True
    if not src or not src.startswith("/"):
        return False
    if not re.search(r"\.(png|jpe?g|webp)$", src, re.I):
        return False
    return os.path.isfile(os.path.join(site, src.lstrip("/")))


def slide_pool(site, items, is_en, limit=5):
    """Items that carry a real image; topped up from our own news/report cards."""
    seen, pool = set(), []
    for it in items:
        if it[0] and img_ok(site, it[3]) and it[0] not in seen:
            seen.add(it[0])
            pool.append(it)
    if len(pool) < limit:
        rels = (["en/news/index.html", "en/blog/index.html"] if is_en
                else ["news/index.html", "reports/index.html", "blog/index.html"])
        for rel in rels:
            for it in mc.card_items(os.path.join(site, rel), 12, r'<a class="card" href="([^"]+)"[^>]*>(.*?)</a>') \
                    + mc.blog_items(os.path.join(site, rel), 12):
                if it[0] in seen or not img_ok(site, it[3]):
                    continue
                seen.add(it[0])
                pool.append(it)
                if len(pool) >= limit:
                    break
            if len(pool) >= limit:
                break
    return pool


def en_slides(site, by_day, days, limit=5):
    """English slides from the English match cards the build now draws (en-<league>-<id>.png)."""
    out = []
    for d in sorted(by_day.keys(), reverse=True):
        for m in by_day.get(d) or []:
            if m.get("state") not in ("post", "in"):
                continue
            rel = "/assets/cards/en-%s-%s.png" % (m["league"], m["id"])
            if not os.path.isfile(os.path.join(site, rel.lstrip("/"))):
                continue
            home = m.get("home_en") or m["home"]
            away = m.get("away_en") or m["away"]
            if m.get("state") == "post":
                title = "%s %s-%s %s" % (home, m.get("home_score"), m.get("away_score"), away)
            else:
                title = "%s vs %s" % (home, away)
            out.append(("/en/matches/", title, league_label(m["league"], True), rel))
            if len(out) >= limit:
                break
        if len(out) >= limit:
            break
    return out


def slider(items, is_en, n=5):
    slides = [i for i in items if i[1] and i[3]][:n]
    if len(slides) < 3:
        return ""
    out = ['<div class="hm-slider"><div class="hm-track">']
    for href, title, meta, img in slides:
        tag = meta.split(u"·")[0].strip() if meta else ""
        pic = news_pic(img, title, is_en, "hm-slide-pic", 800, 450)
        cap = '<div class="hm-cap">%s<h2>%s</h2></div>' % (
            ('<span class="hm-tag">%s</span>' % esc(tag)) if tag else "", esc(title))
        if href:
            out.append('<a class="hm-slide" href="%s">%s%s</a>' % (esc(href), pic, cap))
        else:
            out.append('<div class="hm-slide">%s%s</div>' % (pic, cap))
    out.append("</div>")
    out.append('<button class="hm-nav prev" type="button" aria-label="%s">&#8250;</button>'
               % ("Previous" if is_en else u"السابق"))
    out.append('<button class="hm-nav next" type="button" aria-label="%s">&#8249;</button>'
               % ("Next" if is_en else u"التالي"))
    out.append("</div>")
    return "".join(out)


def news_box(items, is_en, skip=5):
    avail = [i for i in items if i[0] and i[1]]
    rows = avail[skip:skip + 10]
    if len(rows) < 4 and avail:
        # the pool can be shorter than the window start (a short publisher feed);
        # show the tail of the pool instead of dropping the whole block
        rows = avail[max(0, len(avail) - 4):]
    if not rows:
        return ""
    li = []
    for href, title, meta, img in rows:
        pic = news_pic(img, title, is_en, "hm-thumb", 208, 120)
        tag = esc(meta) if meta else ""
        li.append('<li><a href="%s">%s<div><b>%s</b>%s</div></a></li>'
                  % (esc(href), pic, esc(title),
                     ('<small class="hm-meta">%s</small>' % tag) if tag else ""))
    return ('<div class="hm-box"><div class="hm-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
            '<ul class="hm-news">%s</ul></div>'
            % ("Latest news" if is_en else u"أحدث الأخبار",
               "/en/news/" if is_en else "/news/",
               "All news" if is_en else u"كل الأخبار", "".join(li)))


AR_CLUBS = {
    "AEK Athens": "أيك أثينا",
    "Ajax": "أياكس",
    "Anderlecht": "أندرلخت",
    "Ararat-Armenia": "أرارات أرمينيا",
    "Arsenal": "أرسنال",
    "Astana": "أستانا",
    "Aston Villa": "أستون فيلا",
    "Atalanta": "أتالانتا",
    "Athletic Bilbao": "أتلتيك بلباو",
    "Basel": "بازل",
    "Benfica": "بنفيكا",
    "Besiktas": "بشكتاش",
    "Bodo/Glimt": "بودو غليمت",
    "Borussia Dortmund": "بوروسيا دورتموند",
    "Braga": "براغا",
    "Brentford": "برينتفورد",
    "Brighton": "برايتون",
    "Celtic": "سيلتيك",
    "Chelsea": "تشيلسي",
    "Como": "كومو",
    "Copenhagen": "كوبنهاغن",
    "Crystal Palace": "كريستال بالاس",
    "Dinamo Zagreb": "دينامو زغرب",
    "Dynamo Kyiv": "دينامو كييف",
    "Everton": "إيفرتون",
    "Fenerbahce": "فناربخشة",
    "Ferencvaros": "فرينتسفاروش",
    "Feyenoord": "فينورد",
    "Freiburg": "فرايبورغ",
    "Fulham": "فولهام",
    "Galatasaray": "غلطة سراي",
    "Girona": "جيرونا",
    "Hajduk Split": "هايدوك سبليت",
    "Hapoel Be'er": "هابويل بئر السبع",
    "Hoffenheim": "هوفنهايم",
    "Inter": "إنتر",
    "Jagiellonia Bialystok": "ياغيلونيا بياليستوك",
    "Juventus": "يوفنتوس",
    "Kairat": "كايرات",
    "LASK Linz": "لاسك لينتس",
    "Lazio": "لاتسيو",
    "Lech": "ليخ",
    "Lech Poznan": "ليخ بوزنان",
    "Leeds": "ليدز",
    "Legia Warsaw": "ليجيا وارسو",
    "Lens": "لانس",
    "Levski Sofia": "ليفسكي صوفيا",
    "Lillestrom": "ليلستروم",
    "Liverpool": "ليفربول",
    "Lyon": "ليون",
    "Maccabi Tel Aviv": "مكابي تل أبيب",
    "Marseille": "مارسيليا",
    "Midtjylland": "ميتييلاند",
    "Milan": "ميلان",
    "Molde": "مولده",
    "Monaco": "موناكو",
    "NK Celje": "تسيليه",
    "Napoli": "نابولي",
    "Newcastle": "نيوكاسل",
    "Nice": "نيس",
    "OFI Crete": "أو إف آي كريت",
    "Olympiacos": "أولمبياكوس",
    "Omonia Nicosia": "أومونيا نيقوسيا",
    "PAOK": "باوك",
    "PSV": "بي إس في",
    "Panathinaikos": "باناثينايكوس",
    "Porto": "بورتو",
    "RB Salzburg": "ريد بُل سالزبورغ",
    "Rangers": "رينجرز",
    "Rapid Wien": "رابيد فيينا",
    "Rayo Vallecano": "رايو فايكانو",
    "Real Betis": "ريال بيتيس",
    "Real Madrid": "ريال مدريد",
    "Roma": "روما",
    "Rosenborg": "روزنبورغ",
    "SK Sturm Graz": "شتورم غراتس",
    "Salzburg": "سالزبورغ",
    "Sevilla": "إشبيلية",
    "Shakhtar Donetsk": "شاختار دونيتسك",
    "Sheriff": "شريف",
    "Slavia Prague": "سلافيا براغ",
    "Slovan": "سلوفان",
    "Slovan Bratislava": "سلوفان براتيسلافا",
    "Sparta Prague": "سبارتا براغ",
    "Sporting CP": "سبورتينغ لشبونة",
    "Stuttgart": "شتوتغارت",
    "Torreense": "توريينسي",
    "Tottenham": "توتنهام",
    "Trabzonspor": "طرابزون سبور",
    "Union St.-Gilloise": "يونيون سان جيلواز",
    "Valencia": "فالنسيا",
    "Viktoria Plzen": "فيكتوريا بلزن",
    "Villarreal": "فياريال",
    "West Ham": "وست هام",
    "Wolves": "وولفرهامبتون",
    "Young Boys": "يونغ بويز",
    "Zrinjski": "زرينيسكي",
}


def club_ar(name):
    n = (name or "").strip()
    if not n:
        return n
    got = AR_CLUBS.get(n) or mc.ar(n)
    if got and got == n and re.search(r"[A-Za-z]", n):
        return ""
    return got


def matches_box(
by_day, days, today, site, is_en, idx):
    tabs, secs = [], []
    labels = ([(u"أمس", u"أمس"), (u"اليوم", u"اليوم"), (u"غدًا", u"غدًا")] if not is_en
              else [("Yesterday", "Yesterday"), ("Today", "Today"), ("Tomorrow", "Tomorrow")])
    for n, d in enumerate(days):
        rows = by_day.get(d) or []
        if not rows:
            continue
        body, last = [], None
        for m in rows[:40]:
            if not is_en:
                # the Arabic data file carries the provider's Latin club names
                m = dict(m)
                m["home"] = club_ar(m.get("home")) or m.get("home")
                m["away"] = club_ar(m.get("away")) or m.get("away")
            if m["league"] != last:
                last = m["league"]
                lbl = league_label(m["league"], is_en)
                body.append('<div class="hm-lg">%s</div>' % esc(lbl))
            body.append(mc.match_row(m, site, is_en, idx))
        tab_label = labels[n][0] if n < len(labels) else d.isoformat()
        tabs.append('<button class="hm-tab%s" type="button" data-day="%s">%s</button>'
                    % (" on" if d == today else "", d.isoformat(), esc(tab_label)))
        secs.append('<div class="hm-day" data-day="%s"%s>%s</div>'
                    % (d.isoformat(), "" if d == today else " hidden", "".join(body)))
    if not secs:
        return ""
    return ('<div class="hm-box" id="mc"><div class="hm-box-h"><h2>%s</h2>'
            '<a href="%s">%s</a></div><div class="hm-tabs">%s</div>%s</div>'
            % ("Key matches" if is_en else u"أهم المباريات",
               "/en/matches/" if is_en else "/matches/",
               "All matches" if is_en else u"كل المباريات",
               "".join(tabs), "".join(secs)))


def rank_box(items, is_en):
    rows = [i for i in items if i[0]][:6]
    if not rows:
        return ""
    li = "".join('<li><a href="%s"><span class="hm-rk">%d</span><b>%s</b></a></li>'
                 % (esc(h), n + 1, esc(t)) for n, (h, t, _m, _i) in enumerate(rows))
    return ('<div class="hm-box"><div class="hm-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
            '<ol class="hm-rank">%s</ol></div>'
            % ("Top stories" if is_en else u"الأبرز",
               "/en/blog/" if is_en else "/reports/",
               "All articles" if is_en else u"كل التقارير", li))


def chips(site, is_en):
    seen, out = set(), []
    for slug, ar_lbl, en_lbl, slugs, _order in mc.LEAGUES:
        cands = slugs or []
        if is_en:
            cands = [c.replace("/leagues/", "/en/leagues/").replace("/countries/", "/en/countries/")
                     for c in cands]
        href = mc.first_page(site, cands)
        lbl = en_lbl if is_en else ar_lbl
        if not href or href in seen or not lbl:
            continue
        seen.add(href)
        out.append('<a class="hm-chip" href="%s">%s</a>' % (esc(href), esc(lbl)))
        if len(out) >= 12:
            break
    if not out:
        return ""
    more = "/en/leagues/" if is_en else "/leagues/"
    out.append('<a class="hm-chip" href="%s">%s</a>' % (more, "All competitions" if is_en else u"كل البطولات"))
    return '<div class="hm-chips">%s</div>' % "".join(out)


def videos(site, is_en):
    path = os.path.join(site, "videos", "index.html")
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return ""
    cards, seen = [], set()
    for m in re.finditer(r'<h3 class="vz-title">(.*?)</h3>\s*<div[^>]*>\s*<iframe[^>]+src="[^"]*embed/([A-Za-z0-9_-]{6,})"',
                         src, re.S):
        title, vid = strip_tags(m.group(1)), m.group(2)
        if not title or vid in seen:
            continue
        seen.add(vid)
        cards.append('<a class="hm-vid" href="/videos/"><img src="https://i.ytimg.com/vi/%s/hqdefault.jpg" '
                     'alt="" loading="lazy" width="480" height="270"><b>%s</b></a>' % (esc(vid), esc(title)))
        if len(cards) >= 4:
            break
    if not cards:
        return ""
    return ('<div class="hm-box"><div class="hm-box-h"><h2>%s</h2><a href="/videos/">%s</a></div>'
            '<div style="padding:12px"><div class="hm-vids">%s</div></div></div>'
            % ("Videos" if is_en else u"فيديوهات", "All videos" if is_en else u"كل الفيديوهات",
               "".join(cards)))



import json
import urllib.parse
import urllib.request

import hashlib
import time as _time

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
RSS_FEEDS = [
    ("https://www.youm7.com/rss/SectionRss?SectionID=298",
     u"\u0627\u0644\u064a\u0648\u0645 \u0627\u0644\u0633\u0627\u0628\u0639"),
]
RSS_CACHE = os.path.join(os.getcwd(), "data", "home_news.json")
OG_CACHE = os.path.join(os.getcwd(), "data", "og_cache.json")
NEWS_DIR = os.path.join(os.getcwd(), "site", "assets", "news")
AR_OK = re.compile(u"[\u0600-\u06FF]")
_last_req = [0.0]


def _polite(url, timeout=10, raw=False):
    gap = _time.time() - _last_req[0]
    if gap < 1.0:
        _time.sleep(1.0 - gap)
    _last_req[0] = _time.time()
    p = urllib.parse.urlsplit(url)
    safe = urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path), p.query, ""))
    req = urllib.request.Request(safe, headers={
        "User-Agent": BROWSER_UA,
        "Accept-Language": "ar,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,image/*,*/*;q=0.8",
    })
    data = urllib.request.urlopen(req, timeout=timeout).read()
    return data if raw else data.decode("utf-8", "replace")


def _clean(s):
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s or "")
    return re.sub(r"<[^>]+>", "", s).strip()


def _rss_parse(xml, fallback_src):
    out = []
    for b in re.findall(r"<item[ >].*?</item>", xml, re.S):
        def grab(tag):
            m = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), b, re.S)
            return _clean(m.group(1)) if m else ""
        img = ""
        m = re.search(r'<media:content[^>]+url="([^"]+)"', b) or re.search(r'<enclosure[^>]+url="([^"]+)"', b)
        if m:
            img = m.group(1)
        out.append({"title": grab("title"), "url": grab("link"), "src": grab("source") or fallback_src,
                    "img": img, "ts": grab("pubDate"), "cat": grab("category")})
    return out


def _og_image(url):
    cache = {}
    try:
        cache = json.loads(io.open(OG_CACHE, encoding="utf-8").read())
    except Exception:
        cache = {}
    if url in cache:
        return cache[url]
    try:
        html = _polite(url, timeout=8)
    except Exception as exc:
        print("og: fail %s (%s)" % (url[:40], str(exc)[:40]))
        return ""
    m = (re.search(r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']+)', html)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image', html))
    img = m.group(1) if m else ""
    if img:
        cache[url] = img
        try:
            os.makedirs(os.path.dirname(OG_CACHE), exist_ok=True)
            io.open(OG_CACHE, "w", encoding="utf-8").write(json.dumps(cache, ensure_ascii=False))
        except Exception:
            pass
    return img


def _store_image(url):
    if not url or not url.startswith("http"):
        return ""
    ext = os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    name = hashlib.md5(url.encode("utf-8")).hexdigest()[:16] + ext
    path = os.path.join(NEWS_DIR, name)
    try:
        if os.path.isfile(path) and os.path.getsize(path) > 3000:
            return "/assets/news/" + name
        os.makedirs(NEWS_DIR, exist_ok=True)
        blob = _polite(url, timeout=10, raw=True)
        if len(blob) < 3000:
            return ""
        io.open(path, "wb").write(blob)
        return "/assets/news/" + name
    except Exception as exc:
        print("img: fail %s (%s)" % (url[:40], str(exc)[:40]))
        return ""


def _when(ts):
    m = re.search(r"(\d{2}):(\d{2})", ts or "")
    return m.group(0) if m else ""


def _rss_fetch(url):
    last = None
    for attempt in range(3):
        try:
            return _polite(url)
        except Exception as exc:
            last = exc
            print("rss: %s attempt %d/3 failed (%s)" % (url[:40], attempt + 1, str(exc)[:60]))
            if attempt < 2:
                _time.sleep(30)
    raise last


def rss_items(limit=12):
    """Return (items, stale). stale is True when the saved feed had to be used."""
    cached = None
    try:
        cached = json.loads(io.open(RSS_CACHE, encoding="utf-8").read())
    except Exception:
        cached = None
    pool = []
    for url, name in RSS_FEEDS:
        try:
            pool.extend(_rss_parse(_rss_fetch(url), name))
        except Exception as exc:
            print("rss: %s failed after retries (%s)" % (url[:40], str(exc)[:50]))
    clean, seen = [], set()
    for it in pool:
        t = it["title"]
        if not t or not it["url"] or it["url"] in seen:
            continue
        if not AR_OK.search(t):
            continue
        lat = sum(1 for c in t if c.isascii() and c.isalpha())
        if lat > max(3, len(t) * 0.2):
            continue
        seen.add(it["url"])
        clean.append(it)
    if not clean:
        if cached:
            print("rss: feed empty, using saved feed (%d items, marked stale)" % len(cached))
            return cached, True
        print("rss: feed empty and no saved feed: news block keeps our own cards")
        return [], False
    keep = []
    for it in clean:
        if len(keep) >= limit:
            break
        remote = it.get("img") or _og_image(it["url"])
        # hotlink the publisher's own image: nothing is copied onto our server
        it["img"] = remote if remote.startswith("http") else ""
        it["time"] = _when(it.get("ts"))
        keep.append(it)
    if not keep:
        if cached:
            print("rss: no usable rows, using saved feed (%d items, marked stale)" % len(cached))
            return cached, True
        return [], False
    try:
        os.makedirs(os.path.dirname(RSS_CACHE), exist_ok=True)
        io.open(RSS_CACHE, "w", encoding="utf-8").write(json.dumps(keep, ensure_ascii=False, indent=1))
    except Exception:
        pass
    return keep, False


def rss_rows(clean, stale=False):
    rows = []
    for it in clean:
        meta = u"\u0627\u0644\u0645\u0635\u062f\u0631: %s" % it["src"]
        if it.get("time"):
            meta += u" \u00b7 %s" % it["time"]
        if stale:
            meta += u" \u00b7 \u0646\u0633\u062e\u0629 \u0645\u062d\u0641\u0648\u0638\u0629"
        rows.append((it["url"], it["title"], meta, it.get("img") or ""))
    return rows


def league_chips(is_en):
    seen, out = [], []
    for row in mc.LEAGUES:
        slug = row[3]
        if slug in seen:
            continue
        seen.append(slug)
        name = row[2] if is_en else row[1]
        href = ("/en/leagues/" if is_en else "/leagues/") + slug + "/"
        out.append('<a class="hm-chip" href="%s">%s</a>' % (esc(href), esc(name)))
        if len(out) >= 10:
            break
    if not out:
        return ""
    return '<div class="hm-chips hm-lgchips">%s</div>' % "".join(out)


def news_split(news_src, items, is_en, skip):
    grid = news_grid(news_src, is_en, skip)
    rank = rank_box(items, is_en)
    if not grid and not rank:
        return ""
    return '<div class="hm-split">%s%s</div>' % (grid, rank)


ST_LEAGUES = [["saudi-pro-league", "saudi-league"], ["egypt-premier-league", "egyptian-league"]]


def _g(row, *names):
    for n in names:
        v = row.get(n)
        if v is not None and v != "":
            return v
    return ""


def _st_card(comp, site, is_en):
    rows = (comp.get("table") or [])[:5]
    if not rows:
        return ""
    name = comp.get("name") or comp.get("slug")
    slug = comp.get("slug") or ""
    href = ("/en/leagues/" if is_en else "/leagues/") + slug + "/"
    head = ('<tr><th>#</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
            % (("Team" if is_en else u"الفريق"), ("P" if is_en else u"لعب"),
               ("Pts" if is_en else u"نقاط"), ("W-D-L" if is_en else u"ف-ت-خ")))
    body = []
    for r in rows:
        team = r.get("team") or ""
        if not is_en:
            team = club_ar(team) or team
        crest = mc.crest(site, r.get("team_id"))
        badge = ('<img src="%s" alt="" loading="lazy" width="24" height="24">' % crest) if crest else mc.monogram(team)
        try:
            _rk = int(_g(r, "rank", "pos", "position", "r") or 9)
        except Exception:
            _rk = 9
        cls = ' class="top3"' if _rk <= 3 else ""
        played = _g(r, "played", "p", "games", "matches")
        points = _g(r, "points", "pts", "pt", "Pts")
        wdl = "%s-%s-%s" % (_g(r, "won", "w", "wins"), _g(r, "drawn", "d", "draws"),
                            _g(r, "lost", "l", "losses"))
        rank = _g(r, "rank", "pos", "position", "r")
        body.append('<tr%s><td>%s</td><td><span class="hm-st-t">%s<span>%s</span></span></td>'
                    '<td>%s</td><td>%s</td><td><b>%s</b></td></tr>'
                    % (cls, esc(rank), badge, esc(team),
                       esc(played), esc(points), esc(wdl)))
    return ('<div class="hm-box hm-st"><div class="hm-box-h"><h2>%s</h2>'
            '<a href="%s">%s</a></div><table><thead>%s</thead><tbody>%s</tbody></table></div>'
            % (esc(name), esc(href), ("Full table" if is_en else u"الجدول كامل"), head, "".join(body)))


def _st_from_page(site, slug, is_en, name, href):
    """Standings card read from the league page this build already generated."""
    path = os.path.join(site, "leagues", slug, "index.html")
    if not os.path.isfile(path):
        return ""
    try:
        html = open(path, encoding="utf-8").read()
    except Exception:
        return ""
    m = re.search(r"<table[^>]*>(.*?)</table>", html, re.S)
    if not m:
        return ""
    trs = re.findall(r"<tr([^>]*)>(.*?)</tr>", m.group(1), re.S)
    body = []
    for attrs, tr in trs[1:6]:
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        if len(cells) < 6:
            continue
        txt = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
        rank = txt[0]
        team = txt[1]
        img = re.search(r'<img[^>]*src="([^"]+)"', cells[1])
        tid = re.search(r'data-tid="([0-9]+)"', attrs or "")
        crest = ""
        if tid:
            try:
                crest = mc.crest(site, tid.group(1))
            except Exception:
                crest = ""
        if not crest and img:
            crest = img.group(1)
        if crest:
            badge = '<img src="%s" alt="" loading="lazy" width="24" height="24">' % esc(crest)
        else:
            init = re.sub(r"^ال", "", team).strip()
            badge = mc.monogram(init or team)
        try:
            rk = int(re.sub(r"[^0-9]", "", rank) or 9)
        except Exception:
            rk = 9
        cls = ' class="top3"' if rk <= 3 else ""
        body.append('<tr%s><td>%s</td><td><span class="hm-st-t">%s<span>%s</span></span></td>'
                    '<td>%s</td><td>%s</td><td><b>%s</b></td></tr>'
                    % (cls, esc(rank), badge, esc(team), esc(txt[2]),
                       esc(txt[-1]), esc("%s-%s-%s" % (txt[3], txt[4], txt[5]))))
    if not body:
        return ""
    head = ('<tr><th>#</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th>'
            % (("Team" if is_en else u"الفريق"), ("P" if is_en else u"لعب"),
               ("Pts" if is_en else u"نقاط"), ("W-D-L" if is_en else u"ف-ت-خ")))
    return ('<div class="hm-box hm-st"><div class="hm-box-h"><h2>%s</h2>'
            '<a href="%s">%s</a></div><table><thead>%s</thead><tbody>%s</tbody></table></div>'
            % (esc(name), esc(href), ("Full table" if is_en else u"الجدول كامل"), head, "".join(body)))


PAIR_PAGES = [("saudi-league", "دوري روشن السعودي", "Saudi Pro League"),
              ("egyptian-league", "الدوري المصري", "Egyptian Premier League")]


def standings_pair(arab_doc, site, is_en):
    comps = {c.get("slug"): c for c in (arab_doc or {}).get("competitions") or []}
    cards = []
    for group in ST_LEAGUES:
        comp = None
        for slug in group:
            if comps.get(slug):
                comp = comps.get(slug)
                break
        if comp:
            card = _st_card(comp, site, is_en)
            if card:
                cards.append(card)
    from_doc = len(cards)
    if len(cards) < 2:
        cards = []
        for slug, name_ar, name_en in PAIR_PAGES:
            card = _st_from_page(site, slug, is_en, name_en if is_en else name_ar,
                                 ("/en/leagues/" if is_en else "/leagues/") + slug + "/")
            if card:
                cards.append(card)
    print("st: cards doc=%d page=%d" % (from_doc, len(cards)))
    if len(cards) < 2:
        return ""
    return '<div class="hm-two">%s</div>' % "".join(cards[:2])


def hero_news(items, is_en):
    rows = [i for i in items if i[0] and i[1]]
    if len(rows) < 3:
        return ""
    big, side = rows[0], rows[1:6]
    tag = big[2].split(u"\u00b7")[0].strip() if big[2] else ""
    hdr = ('<div class="hm-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
           % ("Top stories" if is_en else u"\u0623\u0647\u0645 \u0627\u0644\u0623\u062e\u0628\u0627\u0631",
              "/en/news/" if is_en else "/news/",
              "All news" if is_en else u"\u0643\u0644 \u0627\u0644\u0623\u062e\u0628\u0627\u0631"))
    out = ['<div class="hm-box hm-box-hero">', hdr, '<div class="hm-hero">']
    out.append('<a class="hm-hero-main" href="%s">%s'
               '<span class="cap">%s<h2>%s</h2></span></a>'
               % (esc(big[0]),
                  news_pic(big[3], big[1], is_en, "hm-hero-pic", 800, 450),
                  ('<span class="hm-tag">%s</span>' % esc(tag)) if tag else "", esc(big[1])))
    out.append('<div class="hm-hero-side">')
    for href, title, meta, img in side:
        t = meta.split(u"\u00b7")[0].strip() if meta else ""
        out.append('<a class="hm-hero-item" href="%s">%s<b>%s%s</b></a>'
                   % (esc(href),
                      news_pic(img, title, is_en, "hm-side-pic", 118, 74),
                      ('<span class="hm-tag">%s</span> ' % esc(t)) if t else "", esc(title)))
    out.append("</div></div></div>")
    return "".join(out)


def news_grid(items, is_en, skip):
    rows = [i for i in items if i[0] and i[1]][skip:skip + 9]
    if not rows:
        return ""
    cards = "".join(
        '<a class="hm-card" href="%s">%s<b>%s</b><small class="hm-meta">%s</small></a>'
        % (esc(h),
           news_pic(img, t, is_en, "hm-card-pic", 480, 270),
           esc(t), esc(m)) for h, t, m, img in rows)
    return '<div class="hm-grid3">%s</div>' % cards


def live_box(is_en):
    return ('<div class="hm-box" id="gz-live"><div class="hm-box-h"><h2>%s</h2><a href="%s">%s</a></div>'
            '<div id="live-root" data-mode="all" style="padding:8px 12px"><p class="meta">%s</p></div>'
            '<p class="meta" id="live-stamp" style="padding:0 12px 10px"></p></div>'
            % ("Live now" if is_en else u"\u0645\u0628\u0627\u0634\u0631 \u0627\u0644\u0622\u0646",
               "/en/live/" if is_en else "/live/",
               "All live scores" if is_en else u"\u0643\u0644 \u0627\u0644\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0634\u0631\u0629",
               "Loading scores\u2026" if is_en else u"\u062c\u0627\u0631\u064d \u062a\u062d\u0645\u064a\u0644 \u0627\u0644\u0646\u062a\u0627\u0626\u062c\u2026"))


def build_main(old_main, site, by_day, days, today, is_en, idx, arab_doc=None):
    head = re.search(r'<div class="home-head">.*?</div>', old_main, re.S)
    if head:
        head_html = head.group(0)
    else:
        # the English page keeps the h1 straight inside the wrap: keep it (and
        # its intro line) at the top of the rebuilt page
        h1 = re.search(r'<h1[^>]*>.*?</h1>(?:\s*<p[^>]*>.*?</p>)?', old_main, re.S)
        head_html = h1.group(0) if h1 else ""
    items = home_items(old_main)
    if len(items) < 8:
        # the English front page carries only a handful of cards; fill the list
        # from our own articles so the column is not nearly empty
        seen = set(i[0] for i in items)
        for it in mc.blog_items(os.path.join(site, "en/blog/index.html" if is_en else "blog/index.html"), 12):
            if it[0] not in seen:
                items.append(it)
                seen.add(it[0])
    # a short news pool (the English edition has few cards) keeps a slider of
    # three and still fills the list below it
    n_slide = 5 if len(items) >= 10 else 3
    slides = en_slides(site, by_day, days, n_slide) if is_en else []
    if not slides:
        slides = slide_pool(site, items, is_en, n_slide)
    if len(slides) < 3:
        slides = [i for i in items if i[1] and i[3]][:n_slide]
    news_src = items
    if not is_en:
        rss_clean, rss_stale = rss_items(18)
        rows_rss = rss_rows(rss_clean, rss_stale)
        if len(rows_rss) >= 4:
            news_src = rows_rss
    skip = min(n_slide, max(1, len(news_src) - 4))
    blocks = [
        league_chips(is_en),
        hero_news(news_src, is_en),
        live_box(is_en),
        matches_box(by_day, days, today, site, is_en, idx),
        videos(site, is_en),
        chips(site, is_en),
        news_split(news_src, items, is_en, skip),
        standings_pair(arab_doc, site, is_en),
        news_box(news_src, is_en, min(skip + 9, max(0, len([i for i in news_src if i[0] and i[1]]) - 4))),
        slider(slides, is_en, n_slide),
    ]
    blocks = [b for b in blocks if b]

    tail = ""
    m = re.search(r'<section class="(?:mleague|panel)"', old_main)
    if m:
        tail = old_main[m.start():]
        tail = re.sub(r"</main>\s*$", "", tail)
    prefix = ""
    t = re.search(r'<section id="gz-today">.*?(?=<section id="gz-news">|<section class="gz-lgsec")', old_main, re.S)
    if t:
        prefix = t.group(0)
    return ('<div class="wrap">%s%s%s%s</div>' % (head_html, "".join(blocks), prefix, tail),
            mc.STYLE + "<style>" + HM_CSS + "</style>" + HM_JS)


def patch_file(path, site, by_day, days, today, is_en, idx, arab_doc=None):
    try:
        src = io.open(path, encoding="utf-8").read()
    except Exception:
        return False
    m = re.search(r"<main[^>]*>", src)
    e = src.find("</main>")
    if not m or e < 0:
        return False
    old = src[m.end():e]
    if "hm-grid" in old:
        return False
    built = build_main(old, site, by_day, days, today, is_en, idx)
    if not built:
        return False
    body, style = built
    if style and "hm-slider" not in src:
        body = body + style
    io.open(path, "w", encoding="utf-8").write(src[:m.end()] + body + src[e:])
    return True


def perf_pass(site):
    """Cheap page-level speed fixes: one copy of each script, async image decoding."""
    files = glob.glob(os.path.join(site, "**", "*.html"), recursive=True)
    dedup = 0
    decoded = 0
    for p in files:
        try:
            t = open(p, encoding="utf-8").read()
        except Exception:
            continue
        before = t
        seen = set()

        def _keep(m):
            key = m.group(2).split("?")[0]
            if key in seen:
                return ""
            seen.add(key)
            return m.group(0)

        t = re.sub(r'<script([^>]*?)src=["\']([^"\']+)["\']([^>]*)>\s*</script>\s*', _keep, t)

        def _img(m):
            tag = m.group(0)
            if "decoding=" in tag or not tag.endswith(">"):
                return tag
            return tag[:-1] + ' decoding="async">'

        t = re.sub(r"<img[^>]*>", _img, t)
        if t != before:
            if len(t) < len(before):
                dedup += 1
            if 'decoding="async"' in t:
                decoded += 1
            io.open(p, "w", encoding="utf-8").write(t)
    print("home: perf pass files %d, scripts deduped on %d, images async-decoded on %d"
          % (len(files), dedup, decoded))


def main():
    site = "site"
    if not os.path.isdir(site):
        print("home: site/ not found, skipped")
        return
    today = mc.cairo_dt(datetime.datetime.now(datetime.timezone.utc).isoformat()).date()
    days = [today + datetime.timedelta(days=n) for n in (-1, 0, 1)]
    arab_doc = mc.load_arab(["arab-leagues.json", os.path.join("..", "arab-leagues.json"),
                             os.path.join(site, "..", "arab-leagues.json")])
    idx = {"matches": mc.page_index(site, "matches"), "reports": mc.page_index(site, "reports")}
    by_day = mc.collect(days, arab_doc, True)
    total = sum(len(v) for v in by_day.values())
    done = 0
    for rel, is_en in (("index.html", False), ("en/index.html", True)):
        if patch_file(os.path.join(site, rel), site, by_day, days, today, is_en, idx, arab_doc):
            done += 1
    print("home: %d matches over %d days, pages rebuilt %d" % (total, len(days), done))
    try:
        perf_pass(site)
    except Exception as exc:
        print("home: perf pass skipped (%s)" % exc)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("home: skipped (%s)" % exc)

