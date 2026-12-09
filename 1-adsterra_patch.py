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
ZONE_300 = "12542318"   # Adcash Display 300x250
KEY_728 = "1743d76d0dbd288ad030ea14f8c2de25"
ZONE_728 = "12542310"   # Adcash Display 728x90
HOST = "https://czernik.org/22/"
MONETAG_ZONE = "12459888"   # Monetag In-Page Push (zone "Great tag")
MONETAG_SRC = "https://nap5k.com/tag.min.js"

CSS = (
    "<style id=\"gz-ad-css\">"
    ".gz-ad{display:flex;justify-content:center;align-items:center;margin:26px auto;"
    "max-width:100%;overflow:hidden}"
    ".gz-ad[data-slot=\"inarticle\"]{min-height:250px}"
    ".gz-ad[data-slot=\"bottom\"]{min-height:90px}"
    "@media(max-width:759px){.gz-ad[data-slot=\"bottom\"]{min-height:250px}}"
    "</style>"
)

CHAIN_JS = """
<script>(function(){
var c=document.getElementById('%(id)s');
if(!c)return;
var has=function(){return !!(c.querySelector('iframe')||c.querySelector('img'));};
var hide=function(){if(!has()){c.style.display='none';}};
var s1=document.createElement('script');
s1.text="atOptions={'key':'%(akey)s','format':'iframe','height':%(ah)s,'width':%(aw)s,'params':{}};";
c.appendChild(s1);
var s2=document.createElement('script');s2.async=true;s2.src='%(host)s%(akey)s';c.appendChild(s2);
setTimeout(function(){
  if(has())return;
  c.innerHTML='';
  var fire=function(){
    try{
      var wrap=document.createElement('div');
      c.appendChild(wrap);
      var t=document.createElement('script');
      t.text="aclib.runBanner({zoneId:'%(zone)s'});";
      wrap.appendChild(t);
    }catch(e){}
  };
  if(window.aclib){fire();}
  else{
    var lib=document.getElementById('aclib');
    if(!lib){
      lib=document.createElement('script');
      lib.id='aclib';lib.type='text/javascript';
      lib.src='//acscdn.com/script/aclib.js';lib.async=true;
      lib.addEventListener('load',fire);
      document.head.appendChild(lib);
    }else{
      lib.addEventListener('load',fire);
      setTimeout(fire,300);
    }
  }
  setTimeout(function(){
    if(has()){c.style.display='';return;}
    hide();
    if(!window.__gzMonetag){
      window.__gzMonetag=1;
      var m=document.createElement('script');
      m.dataset.zone='%(mzone)s';m.src='%(msrc)s';
      ([document.documentElement,document.body].filter(Boolean).pop()).appendChild(m);
    }
  },5000);
},6000);
setTimeout(hide,16000);
})();</script>
"""

INARTICLE = (
    "<div class=\"gz-ad\" data-gz-ad=\"1\" data-slot=\"inarticle\" id=\"gz-ad-inarticle\"></div>"
    + CHAIN_JS % {"id": "gz-ad-inarticle", "akey": KEY_300, "ah": 250, "aw": 300,
                  "host": HOST, "zone": ZONE_300,
                  "mzone": MONETAG_ZONE, "msrc": MONETAG_SRC}
)

BOTTOM = (
    "<div class=\"gz-ad\" data-gz-ad=\"1\" data-slot=\"bottom\" id=\"gz-ad-bottom\"></div>"
    "<script>(function(){"
    "var c=document.getElementById('gz-ad-bottom');if(!c)return;"
    "var wide=window.innerWidth>=760;"
    "var key=wide?'%s':'%s',zone=wide?'%s':'%s',h=wide?90:250,w=wide?728:300;"
    "var has=function(){return !!(c.querySelector('iframe')||c.querySelector('img'));};"
    "var hide=function(){if(!has()){c.style.display='none';}};"
    "var s1=document.createElement('script');"
    "s1.text=\"atOptions={'key':'\"+key+\"','format':'iframe','height':\"+h+\"','width':\"+w+\"','params':{}};\";"
    "c.appendChild(s1);"
    "var s2=document.createElement('script');s2.async=true;s2.src='%s'+key;c.appendChild(s2);"
    "setTimeout(function(){"
    "  if(has())return;"
    "  c.innerHTML='';"
    "  var fire=function(){try{var wrap=document.createElement('div');c.appendChild(wrap);"
    "    var t=document.createElement('script');t.text=\"aclib.runBanner({zoneId:'\"+zone+\"'});\";wrap.appendChild(t);}catch(e){}};"
    "  if(window.aclib){fire();}"
    "  else{var lib=document.getElementById('aclib');"
    "    if(!lib){lib=document.createElement('script');lib.id='aclib';lib.type='text/javascript';"
    "      lib.src='//acscdn.com/script/aclib.js';lib.async=true;lib.addEventListener('load',fire);document.head.appendChild(lib);}"
    "    else{lib.addEventListener('load',fire);setTimeout(fire,300);}}"
    "  setTimeout(function(){if(has()){c.style.display='';return;}hide();"
    "    if(!window.__gzMonetag){window.__gzMonetag=1;var m=document.createElement('script');"
    "      m.dataset.zone='%s';m.src='%s';"
    "      ([document.documentElement,document.body].filter(Boolean).pop()).appendChild(m);}"
    "  },5000);"
    "},6000);"
    "setTimeout(hide,16000);"
    "})();</script>"
    % (KEY_728, KEY_300, ZONE_728, ZONE_300, HOST, MONETAG_ZONE, MONETAG_SRC)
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
