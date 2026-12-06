# -*- coding: utf-8 -*-
"""ملخص مباراة أصلي لـ Goalzy: بطاقة النتيجة + سطور التقرير العربي + الهدافين + تعليق صوتي.

شكل الحزمة يتبع المرجع: عنوان بالنتيجة والمسابقة، صورة مصغّرة بالأسلوب نفسه،
وصف عربي مقسّم لفقرات، ووسوم هاشتاج لكل مباراة. الصورة كلها من رسمنا (لا لقطات بث).

المخرجات في data/vids:
  summary-<league>-<id>.mp4    الفيديو 1280x720
  summary-<league>-<id>.jpg    الصورة المصغّرة
  summary-<league>-<id>.json   sidecar للرفع (عنوان/وصف/وسوم/هاشتاجات)
  summary-<league>-<id>.caption.txt  سطر الهاشتاجات للتحقق
"""
import io
import json
import os
import re
import subprocess
import tempfile

W, H = 1280, 720
FPS = 24
VOICE = "ar-EG-SalmaNeural"
AR_FONTS = ["/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf"]
LAT_FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
BG_TOP, BG_BOT = (10, 32, 23), (5, 16, 12)
WHITE, GOLD, MUTED = (247, 250, 252), (255, 214, 102), (170, 186, 178)
GREEN = (24, 140, 90)
_AR = re.compile(u"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
BASE = "https://goalzy.kw4s.com"

_cache = {}


def _font(size, latin=False):
    key = (size, latin)
    if key in _cache:
        return _cache[key]
    from PIL import ImageFont
    for p in (LAT_FONTS if latin else AR_FONTS):
        try:
            f = ImageFont.truetype(p, size)
            _cache[key] = f
            return f
        except Exception:
            continue
    f = ImageFont.load_default()
    _cache[key] = f
    return f


def _runs(text):
    out = []
    for ch in text:
        is_ar = bool(_AR.match(ch))
        if out and out[-1][1] == is_ar:
            out[-1][0].append(ch)
        else:
            out.append(([ch], is_ar))
    return [(u"".join(c), a) for c, a in out]


def _w(d, text, size):
    return sum(d.textlength(c, font=_font(size, latin=not a)) for c, a in _runs(text))


def _draw_rtl(d, right_x, y, text, size, fill, mid=False):
    """يرسم سطرًا من اليمين لليسار. mid=True يعني أن y منتصف السطر رأسيًا."""
    x = right_x
    anchor = "lm" if mid else "la"
    for chunk, is_ar in _runs(text):
        f = _font(size, latin=not is_ar)
        cw = d.textlength(chunk, font=f)
        x -= cw
        d.text((x, y), chunk, font=f, fill=fill, anchor=anchor)
    return right_x - x


def _draw_c(d, cx, y, text, size, fill, mid=False):
    """سطر موسّط أفقيًا."""
    tw = _w(d, text, size)
    return _draw_rtl(d, cx + tw / 2.0, y, text, size, fill, mid=mid)


def _wrap(d, text, size, max_w, max_lines):
    words, lines, cur = (text or "").split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if _w(d, t, size) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
        if len(lines) >= max_lines:
            return lines
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def _canvas():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / float(H)
        d.line([(0, y), (W, y)], fill=(int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t),
                                       int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t),
                                       int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)))
    d.rectangle([0, 0, W, 6], fill=GREEN)
    return img, d


def _fetch_crest(url):
    """ينزّل الشعار من ESPN إلى مجلد مؤقت إن لم يكن محليًا بعد."""
    if not url:
        return ""
    try:
        import urllib.request
        d = os.path.join(tempfile.gettempdir(), "gz-crests")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, re.sub(r"[^0-9A-Za-z._-]", "_", url.rsplit("/", 1)[-1]))
        if not os.path.isfile(p) or os.path.getsize(p) < 800:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            if len(data) > 800:
                open(p, "wb").write(data)
            else:
                return ""
        return p
    except Exception as exc:
        print("summary: crest fetch failed %s" % str(exc)[:80])
        return ""


def _crest(path, box, url="", label=u""):
    """شعار داخل مربّع أبيض. إن غاب الشعار نرسم حرف الفريق — لا مربّع فارغ أبدًا."""
    from PIL import Image, ImageDraw
    if (not path or not os.path.isfile(path)) and url:
        path = _fetch_crest(url)
    tile = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.rounded_rectangle([0, 0, box - 1, box - 1], radius=int(box * 0.18), fill=(255, 255, 255, 255))
    got = False
    if path and os.path.isfile(path):
        try:
            lg = Image.open(path).convert("RGBA")
            inner = int(box * 0.74)
            lg.thumbnail((inner, inner), Image.LANCZOS)
            tile.paste(lg, ((box - lg.width) // 2, (box - lg.height) // 2), lg)
            got = True
        except Exception:
            got = False
    if not got:
        letter = (label or u"").strip()[:1]
        if not letter:
            return None
        f = _font(int(box * 0.52))
        td.text((box / 2, box / 2), letter, font=f, fill=(24, 140, 90), anchor="mm")
    return tile


def _chip(d, cx, cy, text, size=24, fg=GOLD, bg=(17, 46, 35)):
    """شريحة المسابقة: خلفية داكنة وحدود ذهبية، والنص في المنتصف تمامًا."""
    tw = _w(d, text, size)
    pad = 20
    h = int(size * 1.9)
    d.rounded_rectangle([cx - tw / 2 - pad, cy - h / 2, cx + tw / 2 + pad, cy + h / 2],
                        radius=h // 2, fill=bg, outline=GOLD, width=2)
    _draw_c(d, cx, cy, text, size, fg, mid=True)


_MONTHS = [u"يناير", u"فبراير", u"مارس", u"أبريل", u"مايو", u"يونيو",
           u"يوليو", u"أغسطس", u"سبتمبر", u"أكتوبر", u"نوفمبر", u"ديسمبر"]
_DAYS = [u"الاثنين", u"الثلاثاء", u"الأربعاء", u"الخميس", u"الجمعة", u"السبت", u"الأحد"]


def _date_ar(iso):
    """تاريخ المباراة بالعربي من نص ISO، أو نص فارغ."""
    try:
        import datetime
        dt = datetime.datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
        dt = dt + datetime.timedelta(hours=2)
        return u"%s %d %s %d" % (_DAYS[dt.weekday()], dt.day, _MONTHS[dt.month - 1], dt.year)
    except Exception:
        return u""


def _scoreboard(m, crest_dir):
    """الشاشة الرئيسية: شعاران + نتيجة كبيرة + اسمان + شريحة المسابقة."""
    from PIL import Image
    img, d = _canvas()
    comp = m.get("league_ar") or ""
    _chip(d, W / 2, 52, comp, 26)

    _draw_c(d, W / 2, 104, u"ملخص المباراة", 46, WHITE)

    box = 172
    y_tile = 196
    left = _crest(os.path.join(crest_dir, "%s.png" % m.get("home_id", "")), box,
                  m.get("home_logo"), m.get("home") or u"")
    right = _crest(os.path.join(crest_dir, "%s.png" % m.get("away_id", "")), box,
                   m.get("away_logo"), m.get("away") or u"")
    if left is not None:
        img.paste(left, (150, y_tile), left)
    if right is not None:
        img.paste(right, (W - 150 - box, y_tile), right)

    hs = str(m.get("home_score") or "")
    as_ = str(m.get("away_score") or "")
    sc = u"%s - %s" % (hs, as_)
    _draw_c(d, W / 2, y_tile + box / 2, sc, 128, WHITE, mid=True)

    name_y = y_tile + box + 52
    for nm, cx in ((m.get("home") or "", 150 + box / 2), (m.get("away") or "", W - 150 - box / 2)):
        size = 38
        while _w(d, nm, size) > 330 and size > 22:
            size -= 2
        _draw_c(d, cx, name_y, nm, size, WHITE, mid=True)

    when = _date_ar(m.get("date"))
    if when:
        _draw_c(d, W / 2, name_y + 62, when, 27, MUTED, mid=True)
    _draw_c(d, W / 2, H - 52, u"Goalzy", 30, GOLD, mid=True)
    return img


def _text_scene(head, lines, card_path=None, size_head=44, size_body=34):
    from PIL import Image
    img, d = _canvas()
    x_right = W - 96
    card_w = 0
    if card_path and os.path.isfile(card_path):
        card = Image.open(card_path).convert("RGB")
        cw = 440
        card = card.resize((cw, int(card.height * cw / card.width)), Image.LANCZOS)
        img.paste(card, (72, (H - card.height) // 2))
        card_w = cw + 64
    max_w = x_right - (78 + card_w + 34)
    head_lines = _wrap(d, head, size_head, max_w, 2)
    body = []
    for ln in lines:
        body.extend(_wrap(d, ln, size_body, max_w, 3))
    total = len(head_lines) * (size_head + 14) + 30 + len(body) * (size_body + 18)
    y = max(60, int((H - total) / 2))
    for line in head_lines:
        _draw_rtl(d, x_right, y, line, size_head, GOLD)
        y += size_head + 14
    d.rectangle([x_right - 96, y + 6, x_right, y + 10], fill=GREEN)
    y += 30
    for line in body:
        if y > H - 70:
            break
        _draw_rtl(d, x_right, y, line, size_body, WHITE)
        y += size_body + 18
    _draw_rtl(d, W - 40, H - 44, u"Goalzy", 22, MUTED, mid=True)
    return img


def _scorers_scene(rows, card_path=None):
    """قائمة الهدافين: شريحة دقيقة + اسم اللاعب، من اليمين لليسار."""
    from PIL import Image, ImageDraw
    img, d = _canvas()
    _draw_rtl(d, W - 96, 54, u"الهدافون", 44, GOLD)
    n = max(1, len(rows))
    top = 156
    step = min(96, int((H - top - 60) / n))
    for i, (clk, who) in enumerate(rows[:6]):
        y = top + i * step
        mid = y + step / 2 - 10
        d.rounded_rectangle([90, y, W - 90, y + step - 16], radius=14, fill=(16, 42, 32))
        _draw_rtl(d, W - 120, mid, who, 32, WHITE, mid=True)
        if clk:
            cw = _w(d, clk, 26)
            d.rounded_rectangle([122, mid - 24, 122 + cw + 30, mid + 24], radius=24, fill=GREEN)
            _draw_rtl(d, 122 + cw + 22, mid, clk, 26, WHITE, mid=True)
    _draw_rtl(d, W - 40, H - 44, u"Goalzy", 22, MUTED, mid=True)
    return img



def _photo_circle(path, box):
    """صورة اللاعب في دائرة بإطار ذهبي. None إن لم توجد صورة صالحة."""
    from PIL import Image, ImageDraw, ImageOps
    if not path or not os.path.isfile(path):
        return None
    try:
        im = Image.open(path).convert("RGB")
        im = ImageOps.fit(im, (box, box), Image.LANCZOS, centering=(0.5, 0.32))
        mask = Image.new("L", (box * 2, box * 2), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, box * 2 - 1, box * 2 - 1], fill=255)
        mask = mask.resize((box, box), Image.LANCZOS)
        tile = Image.new("RGBA", (box, box), (0, 0, 0, 0))
        tile.paste(im, (0, 0), mask)
        d = ImageDraw.Draw(tile)
        d.ellipse([2, 2, box - 3, box - 3], outline=GOLD, width=6)
        return tile
    except Exception as exc:
        print("summary: photo draw failed %s" % str(exc)[:80])
        return None


def _goal_scene(m, clk, who, team, running, crest_dir, idx=0, total=0, photo=None, credit=u"",
                own=False):
    """هدف واحد: صورة اللاعب (إن وُجدت) والدقيقة والاسم والفريق والنتيجة الجارية."""
    from PIL import Image
    img, d = _canvas()
    comp = m.get("league_ar") or ""
    _chip(d, W / 2, 52, comp, 24)
    _draw_c(d, W / 2, 118, u"هدف", 34, GOLD, mid=True)

    pic_box = 262
    pic = _photo_circle(photo, pic_box) if photo else None
    if pic is not None:
        img.paste(pic, (78, 152), pic)
        cx = (78 + pic_box + W) / 2.0
        maxw = W - (78 + pic_box) - 66
    else:
        cx = W / 2.0
        maxw = W - 220

    minute = (clk or u"").strip(u"'")
    if minute:
        word, gap = u"الدقيقة", 28
        ww, nw = _w(d, word, 56), _w(d, minute, 56)
        x0 = cx + (ww + gap + nw) / 2.0
        _draw_rtl(d, x0, 190, word, 56, WHITE, mid=True)
        d.text((x0 - ww - gap - nw, 190), minute, font=_font(56, latin=True), fill=WHITE, anchor="lm")
    else:
        _draw_c(d, cx, 190, u"هدف", 56, WHITE, mid=True)

    size = 62
    while _w(d, who, size) > maxw and size > 30:
        size -= 2
    _draw_c(d, cx, 292, who, size, WHITE, mid=True)
    if team:
        _draw_c(d, cx, 366, team, 34, GOLD, mid=True)
    if own:
        cw = _w(d, u"هدف عكسي", 26)
        d.rounded_rectangle([cx - cw / 2 - 18, 396, cx + cw / 2 + 18, 440], radius=22,
                            fill=(120, 32, 28), outline=GOLD, width=2)
        _draw_c(d, cx, 418, u"هدف عكسي", 26, WHITE, mid=True)

    if running:
        box = 86
        hl = _crest(os.path.join(crest_dir, "%s.png" % m.get("home_id", "")), box,
                    m.get("home_logo"), m.get("home") or u"")
        hr = _crest(os.path.join(crest_dir, "%s.png" % m.get("away_id", "")), box,
                    m.get("away_logo"), m.get("away") or u"")
        if hl is not None:
            img.paste(hl, (int(W / 2 - 300), 500), hl)
        if hr is not None:
            img.paste(hr, (int(W / 2 + 300 - box), 500), hr)
        _draw_c(d, W / 2, 543, running, 84, WHITE, mid=True)

    if credit:
        _draw_rtl(d, 42 + _w(d, credit, 19), H - 44, credit, 19, MUTED, mid=True)
    if total:
        _draw_rtl(d, W - 40, H - 44, u"%d/%d" % (idx, total), 22, MUTED, mid=True)
    else:
        _draw_rtl(d, W - 40, H - 44, u"Goalzy", 22, MUTED, mid=True)
    return img


_pcache = {}


def _rep(text, fix):
    """يستبدل الأسماء اللاتينية بالعربية داخل نص."""
    if not text:
        return text
    for k, v in fix.items():
        if not k or not v or k == v:
            continue
        for kk in (k, k.replace(u" ", u"_"), k.replace(u" ", u"-")):
            if kk in text:
                text = text.replace(kk, v.replace(u" ", u"_") if kk != k else v)
    return text


def _photo_for(name):
    """صورة حرة للاعب من كومنز، أو None (فتبقى الشاشة بالشعار فقط)."""
    if not name:
        return None
    if name in _pcache:
        return _pcache[name]
    info = None
    try:
        import gphotos
        info = gphotos.lookup(name)
    except Exception as exc:
        print("summary: photo lookup skipped (%s)" % str(exc)[:80])
    _pcache[name] = info
    return info


def _clips_for(m):
    """مقاطع محلية يسلمها المستخدم: <id>-g1.mp4، <id>-g2.mp4 ... في مجلد واحد."""
    d = os.environ.get("GOALZY_CLIPS_DIR") or ""
    out = {}
    if not d or not os.path.isdir(d):
        return out
    keys = [str(m.get("id") or ""), str(m.get("slug") or "")]
    for i in range(1, 12):
        for k in keys:
            if not k:
                continue
            p = os.path.join(d, "%s-g%d.mp4" % (k, i))
            if os.path.isfile(p) and os.path.getsize(p) > 2000:
                out[i] = p
                break
    return out


def _clip_overlay(m, clk, who, team, running, idx=0, total=0):
    """طبقة العناوين فوق المقطع: نفس عناوين شاشة الهدف والمقطع خلفها."""
    from PIL import Image, ImageDraw
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    comp = m.get("league_ar") or ""
    _chip(d, W / 2, 52, comp, 24)
    _draw_c(d, W / 2, 120, u"هدف", 34, GOLD, mid=True)
    d.rounded_rectangle([W / 2 - 74, 92, W / 2 + 74, 148], radius=28, fill=(6, 18, 13, 150))
    _draw_c(d, W / 2, 120, u"هدف", 34, GOLD, mid=True)
    d.rounded_rectangle([56, 462, W - 56, 664], radius=26, fill=(6, 18, 13, 172),
                        outline=(255, 214, 102, 80), width=2)
    minute = (clk or u"").strip(u"'")
    if minute:
        cw = _w(d, minute, 30)
        d.rounded_rectangle([W - 120 - cw - 30, 488, W - 120 + 15, 540], radius=26, fill=GREEN)
        _draw_rtl(d, W - 120 - 8, 514, minute, 30, WHITE, mid=True)
    if running:
        cw = _w(d, running, 34)
        d.rounded_rectangle([120, 490, 120 + cw + 34, 546], radius=28, fill=(17, 46, 35),
                            outline=GOLD, width=2)
        _draw_rtl(d, 120 + cw + 26, 518, running, 34, WHITE, mid=True)
    size = 52
    while _w(d, who, size) > W - 420 and size > 26:
        size -= 2
    _draw_c(d, W / 2, 516, who, size, WHITE, mid=True)
    if team:
        _draw_c(d, W / 2, 590, team, 30, GOLD, mid=True)
    if total:
        _draw_rtl(d, W - 76, 636, u"%d/%d" % (idx, total), 22, MUTED, mid=True)
    else:
        _draw_rtl(d, W - 76, 636, u"Goalzy", 22, MUTED, mid=True)
    return ov


def _seg_png(png, dur, out):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", png,
                        "-t", "%.3f" % dur, "-r", str(FPS), "-vf", "scale=%d:%d" % (W, H),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", out], capture_output=True, text=True)
    return r.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 3000


def _seg_clip(clip, overlay_png, dur, out):
    fc = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d,setsar=1[bg];"
          "[bg][1:v]overlay=0:0:format=auto[v]" % (W, H, W, H, FPS))
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", clip,
                        "-i", overlay_png, "-filter_complex", fc, "-map", "[v]",
                        "-t", "%.3f" % dur, "-r", str(FPS), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-an", out], capture_output=True, text=True)
    if r.returncode != 0:
        print("summary: clip segment failed %s" % (r.stderr or "")[-200:])
    return r.returncode == 0 and os.path.isfile(out) and os.path.getsize(out) > 3000


def _outro(m):
    from PIL import Image
    img, d = _canvas()
    _draw_c(d, W / 2, 210, u"Goalzy", 96, WHITE)
    _draw_c(d, W / 2, 330, u"جولزي — كرة القدم بالعربي", 34, GOLD)
    _draw_c(d, W / 2, 404, u"التقرير الكامل والجدول على", 28, MUTED)
    _draw_c(d, W / 2, 448, u"goalzy.kw4s.com", 34, WHITE)
    _draw_c(d, W / 2, 548, u"اشترك في القناة ليصلك ملخص كل مباراة", 26, MUTED)
    return img


def thumb(m, crest_dir, out_jpg):
    """الصورة المصغّرة بنفس قواعد المرجع: شعاران، نتيجة ضخمة، اسم المسابقة."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / float(H)
        d.line([(0, y), (W, y)], fill=(int(8 + 14 * t), int(40 + 26 * t), int(26 + 14 * t)))
    d.rectangle([0, 0, W, 8], fill=GOLD)
    _chip(d, W - 260, 52, m.get("league_ar") or "", 26)
    _draw_c(d, W / 2, 118, u"ملخص المباراة", 64, WHITE, mid=True)
    box = 200
    left = _crest(os.path.join(crest_dir, "%s.png" % m.get("home_id", "")), box,
                  m.get("home_logo"), m.get("home") or u"")
    right = _crest(os.path.join(crest_dir, "%s.png" % m.get("away_id", "")), box,
                   m.get("away_logo"), m.get("away") or u"")
    if left is not None:
        img.paste(left, (140, 210), left)
    if right is not None:
        img.paste(right, (W - 140 - box, 210), right)
    _draw_c(d, W / 2, 300, u"%s - %s" % (m.get("home_score"), m.get("away_score")), 160, WHITE, mid=True)
    for nm, cx in ((m.get("home") or "", 140 + box / 2), (m.get("away") or "", W - 140 - box / 2)):
        size = 40
        while _w(d, nm, size) > 340 and size > 22:
            size -= 2
        _draw_c(d, cx, 500, nm, size, WHITE, mid=True)
    _draw_c(d, W / 2, 610, u"Goalzy", 44, GOLD, mid=True)
    img.save(out_jpg, "JPEG", quality=92)
    return out_jpg


def _tag(s):
    s = re.sub(u"[\\s\\-–—:،,.!?|/\\\\]+", u"_", (s or "").strip())
    s = re.sub(u"[#\"'<>]", u"", s)
    return u"#" + s.strip(u"_")


def hashtags(m, scorers, trend):
    tags = []
    for s in (m.get("home"), m.get("away"), m.get("league_ar")):
        if s:
            tags.append(_tag(s))
    for s in scorers[:2]:
        tags.append(_tag(s))
    tags.extend(trend)
    tags.extend([u"#ملخص_المباريات", u"#كرة_القدم"])
    out = []
    for t in tags:
        if t not in out and len(t) > 2:
            out.append(t)
    return out[:12]


def _tts(text, out_mp3):
    try:
        import asyncio
        import edge_tts

        async def run():
            com = edge_tts.Communicate(text, VOICE, rate="-3%")
            await com.save(out_mp3)

        asyncio.run(run())
        return os.path.getsize(out_mp3) > 1500
    except Exception as exc:
        print("summary: tts failed (%s)" % str(exc)[:120])
        return False


def _duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
        return float(out.stdout.strip())
    except Exception:
        return 0.0


def _card_for(m):
    for base in ("site/assets/cards", "../site/assets/cards", "assets/cards"):
        p = os.path.join(base, "%s-%s.png" % (m["league"], m["id"]))
        if os.path.isfile(p):
            return p
    return None


def _crest_dir():
    for base in ("site/assets/crests", "../site/assets/crests", "assets/crests"):
        if os.path.isdir(base):
            return base
    return "site/assets/crests"




def _tid(url):
    m = re.search(r"/(\d+)\.png", url or "")
    return m.group(1) if m else ""


def _norm(m):
    """يوحّد قاموس المباراة القادم من goalzy.py مع ما يحتاجه الرسم."""
    d = dict(m)
    d["league_ar"] = d.get("league_ar") or d.get("league") or u""
    d["league"] = d.get("league_code") or d.get("league") or u""
    d["date"] = d.get("date") or d.get("kickoff") or ""
    if not d.get("home_id"):
        d["home_id"] = _tid(d.get("home_logo"))
    if not d.get("away_id"):
        d["away_id"] = _tid(d.get("away_logo"))
    return d


def _date_short(iso):
    """تاريخ قصير على طريقة المرجع: 6-12-2026 (بتوقيت القاهرة)."""
    try:
        import datetime
        dt = datetime.datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
        dt = dt + datetime.timedelta(hours=2)
        return u"%d-%d-%d" % (dt.day, dt.month, dt.year)
    except Exception:
        return u""


def _hook(m, beats):
    """عبارة تشويق صادقة مشتقة من البيانات، لا من الخيال."""
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except Exception:
        return u"ملخص المباراة"
    if not beats:
        return u"ملخص المباراة"
    diff = abs(hs - as_)
    if diff >= 3:
        return u"فوز عريض"
    if hs == as_:
        return u"تعادل مثير" if len(beats) >= 4 else u"تعادل"
    home_win = hs > as_
    trailed = False
    for b in beats:
        r = (b.get("running") or "").replace(u" ", u"")
        if "-" not in r:
            continue
        try:
            h, a = [int(x) for x in r.split("-")]
        except Exception:
            continue
        if (home_win and h < a) or ((not home_win) and a < h):
            trailed = True
    last = 0
    win_team = m.get("home") if home_win else m.get("away")
    for b in beats:
        if b.get("team") == win_team:
            last = max(last, _minute(b.get("clk")))
    if trailed:
        return u"ريمونتادا"
    if last >= 80:
        return u"فوز مثير في الدقائق الأخيرة"
    return u"ملخص وأهداف"


def _raw_summary(m):
    """ملخص ESPN الخام: يحتوي participants (اسم اللاعب) التي يسقطها goalzy.py عند التسطيح."""
    code = (m.get("league_code") or m.get("league") or "").strip()
    eid = str(m.get("id") or "").strip()
    if not (code and eid):
        return None
    try:
        import urllib.request
        url = ("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s"
               % (code, eid))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        return json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace"))
    except Exception as exc:
        print("summary: raw summary fetch failed %s (%s)" % (eid, str(exc)[:80]))
        return None


def _events_from_summary(summary):
    """الأهداف من ملخص ESPN (keyEvents/events) بالدقيقة واللاعب والفريق."""
    out = []
    for ev in (summary or {}).get("keyEvents") or (summary or {}).get("events") or []:
        typ = ev.get("type")
        typ = (typ.get("text") if isinstance(typ, dict) else (typ or "")) or ""
        txt = ev.get("text") or ""
        low = typ.lower()
        if "goal" not in low and "penalty - scored" not in low:
            continue
        own = "own goal" in low or "own goal" in txt.lower()
        if "disallow" in txt.lower():
            continue
        minute = (ev.get("clock") or {}).get("displayValue") or ""
        who = ""
        ps = ev.get("participants") or []
        if ps and isinstance(ps[0], dict):
            who = (ps[0].get("athlete") or {}).get("displayName") or ""
        team = ev.get("team")
        team = team.get("displayName") if isinstance(team, dict) else (team or "")
        if who:
            out.append({"player": who, "clock": minute, "team": team, "own": own})
    return out


def _report_from(m, beats):
    """تقرير عربي من وقائع المباراة فقط (لا استنتاج)."""
    home, away = m.get("home") or u"", m.get("away") or u""
    try:
        hs, as_ = int(m.get("home_score")), int(m.get("away_score"))
    except Exception:
        return u""
    comp = m.get("league_ar") or u""
    if hs == as_:
        head = u"انتهت مباراة %s و%s بالتعادل %d-%d في %s." % (home, away, hs, as_, comp)
    else:
        win, lose, ws, ls = (home, away, hs, as_) if hs > as_ else (away, home, as_, hs)
        head = u"فاز %s على %s بنتيجة %d-%d في %s." % (win, lose, ws, ls, comp)
    parts = [head]
    if beats:
        seq = []
        for b in beats[:8]:
            who = b.get("who") or u""
            clk = b.get("minute") or u""
            if who:
                seq.append(u"%s (الدقيقة %s)" % (who, clk) if clk else who)
        if seq:
            parts.append(u"وجاءت الأهداف عن طريق: %s." % u"، ".join(seq))
    elif hs == 0 and as_ == 0:
        parts.append(u"ولم يسجل أي فريق في المباراة حتى نهاية الوقت الأصلي.")
    if hs != as_:
        parts.append(u"بهذه النتيجة يحصد %s ثلاث نقاط، فيما يبقى %s بلا إضافة في هذه الجولة."
                     % (home if hs > as_ else away, away if hs > as_ else home))
    else:
        parts.append(u"ويضيف كل فريق نقطة واحدة إلى رصيده.")
    return u" ".join(parts)


def _beats(m, names=None):
    """أهداف المباراة بالترتيب مع النتيجة الجارية بعد كل هدف."""
    goals = [g for g in (m.get("goals") or []) if g.get("player")]
    if not goals:
        return []
    home_en = (m.get("home_en") or "").strip().lower()
    away_en = (m.get("away_en") or "").strip().lower()
    try:
        hs = int(m.get("home_score"))
        as_ = int(m.get("away_score"))
    except Exception:
        hs = as_ = 0
    goals = sorted(goals, key=lambda g: _minute(g.get("clock")))
    # نتائج جارية: نحسبها من الترتيب ومن نسبة الهدف لفريقه
    total = sum(1 for g in goals if _is_goal(g))
    h = a = 0
    out = []
    for g in goals:
        team_en = (g.get("team") or "").strip().lower()
        is_home = bool(home_en) and team_en and team_en == home_en
        is_away = bool(away_en) and team_en and team_en == away_en
        if g.get("own"):
            # هدف عكسي: الحدث مسجّل باسم فريق اللاعب، والهدف يُحتسب للخصم
            is_home, is_away = is_away, is_home
        if is_home:
            h += 1
        elif is_away:
            a += 1
        who = (g.get("player") or "").strip()
        if names and names.get(who):
            who = names[who]
        out.append({
            "en": (g.get("player") or "").strip(),
            "clk": (g.get("clock") or "").strip(),
            "minute": (g.get("clock") or "").strip().strip(u"'"),
            "who": who,
            "team": m.get("home") if is_home else (m.get("away") if is_away else u""),
            "running": u"%d - %d" % (h, a) if (is_home or is_away) else u"",
            "own": bool(g.get("own")),
        })
    if (h, a) != (hs, as_) and hs is not None:
        for b in out:
            b["running"] = u""
    return out


def _lookup_minute(m, clock):
    """Arabic scorer name from 365scores by minute (supplied by cafvideo)."""
    c = (clock or u"").strip().strip(u"'")
    if not c:
        return u""
    nm = (m.get("minute_names") or {}).get(c)
    if not nm:
        base = re.sub(u"[^0-9].*$", u"", c)
        if base:
            nm = (m.get("minute_names_base") or {}).get(base)
    return nm or u""


def _minute(clk):
    try:
        return int(re.sub(r"[^0-9]", "", (clk or "0").split(u"+")[0]) or 0)
    except Exception:
        return 0


def _is_goal(g):
    return bool((g.get("player") or "").strip())


def _scorers(m, summary, names=None):
    """[(الدقيقة, الاسم)] من التقرير إن أمكن، وإلا من بيانات المباراة."""
    rows = []
    txt = summary or ""
    mt = re.search(u"عن طريق[: ](.*?)(?:\\.\\s|$)", txt)
    if mt:
        for part in re.split(u"[،,]", mt.group(1)):
            clk = re.search(u"(\\d{1,3})", part)
            who = re.sub(u"\\(.*?\\)", u"", part)
            who = re.sub(u"في الدقيقة.*$", u"", who).strip(u" .؛،")
            who = re.sub(u"^و", u"", who).strip()
            if who and len(who) < 44:
                rows.append((u"%s'" % clk.group(1) if clk else u"", who))
    if rows:
        return rows
    for g in (m.get("goals") or [])[:6]:
        who = (g.get("player") or "").strip()
        if not who:
            continue
        if names and names.get(who):
            who = names[who]
        rows.append(((g.get("clock") or "").strip(), who))
    return rows


def make(m, summary, out_dir, standings_rows=None, card_path=None, trend=None, names=None,
         clips=None, photos=True):
    """يبني الفيديو والصورة المصغّرة والـsidecar. يعيد (اسم الملف، المدة)."""
    m = _norm(m)
    beats_in = []
    if isinstance(summary, dict):
        beats_in = _events_from_summary(summary)
        if not beats_in:
            raw = _raw_summary(m)
            if raw:
                beats_in = _events_from_summary(raw)
        if beats_in:
            m["goals"] = beats_in
            _mn = {}
            for _b in beats_in:
                _nm = _lookup_minute(m, _b.get("clock"))
                if _nm and _AR.search(_nm) and _b.get("player"):
                    _mn[_b["player"]] = _nm
            if _mn:
                names = dict(names or {})
                names.update(_mn)
        text = _report_from(m, [{"who": (names or {}).get(b["player"], b["player"]),
                                 "minute": (b.get("clock") or "").strip(u"'")} for b in beats_in])
    else:
        text = summary or ""
    if not text:
        print("summary: no report text for %s, falling back to match facts" % m.get("id"))
        text = _report_from(m, [])
    if not text:
        print("summary: skip %s (no score)" % m.get("id"))
        return None, 0
    summary = text
    os.makedirs(out_dir, exist_ok=True)
    slug = m.get("slug") or "%s-%s" % (m["league"], m["id"])
    mp4 = os.path.join(out_dir, "%s.mp4" % slug)
    card = card_path or _card_for(m)
    crest_dir = _crest_dir()
    rows = _scorers(m, summary, names)

    parts = [p.strip() for p in re.split(u"(?<=[.!\\u061f])\\s+", summary) if p.strip()]
    head = parts[0] if parts else summary
    body = parts[1:3]
    comp = m.get("league_ar") or u""
    hs, as_ = m.get("home_score"), m.get("away_score")

    trend = trend or []
    tags = hashtags(m, [r[1] for r in rows], trend)
    title = u"ملخص مباراة %s %s-%s %s | %s" % (m.get("home"), hs, as_, m.get("away"), comp)
    if tags:
        title = u"%s | %s %s" % (title, tags[0], tags[1] if len(tags) > 1 else u"")

    if names is None:
        try:
            import players_ar
            names = players_ar.resolve([(g.get("player") or "").strip() for g in (m.get("goals") or []) if g.get("player")])
        except Exception as exc:
            print("summary: player names skipped (%s)" % str(exc)[:80])
            names = {}
        if not names:
            try:
                import arlatin
                names = {}
            except Exception:
                names = {}
    beats = _beats(m, names)
    for b in beats:
        _nm = _lookup_minute(m, b.get("clk"))
        if _nm and _AR.search(_nm):
            b["who"] = _nm
    try:
        _hs, _as = int(m.get("home_score")), int(m.get("away_score"))
    except Exception:
        _hs, _as = 0, 0
    if not beats and (_hs or _as):
        print("summary: skip %s (goals exist but no scoring events in the feed)" % m.get("id"))
        return None, 0
    _hk = _hook(m, beats)
    _ds = _date_short(m.get("date") or m.get("kickoff") or "")
    _t = u"ملخص مباراة %s %s-%s %s | %s" % (m.get("home"), hs, as_, m.get("away"), _hk)
    if _ds:
        _t = u"%s | اليوم %s" % (_t, _ds)
    title = _t
    if photos and os.environ.get("GOALZY_PHOTOS", "1") == "0":
        photos = False
    clip_paths = dict(_clips_for(m))
    if clips:
        clip_paths.update({int(k): v for k, v in clips.items() if v})
    clip_src, clip_ovl, photo_credits = {}, {}, []
    photo_info, label_fix = {}, {}
    if beats and photos:
        for b in beats:
            info = _photo_for(b.get("en") or b["who"])
            if not info:
                continue
            photo_info[id(b)] = info
            if info.get("label_ar") and not _AR.search(b["who"] or u""):
                b["who"] = info["label_ar"]
                if b.get("en"):
                    label_fix[b["en"]] = info["label_ar"]
    # شرط صارم من المالك: لا اسم لاتيني على الشاشة ولا في التعليق. عربي أو لا فيديو.
    for b in beats:
        if _AR.search(b["who"] or u""):
            continue
        ar = u""
        try:
            import arlatin
            ar = (arlatin.ar(b.get("en") or b["who"] or u"") or u"").strip()
        except Exception as exc:
            print("summary: transliteration skipped (%s)" % str(exc)[:80])
        if ar and _AR.search(ar):
            if b.get("en"):
                label_fix[b["en"]] = ar
            b["who"] = ar
        else:
            print("summary: no Arabic for %r (%r)" % (b.get("en") or b["who"], ar))
    for b in beats:
        if b.get("en") and _AR.search(b["who"] or u""):
            label_fix[b["en"]] = b["who"]
    missing = [b for b in beats if not _AR.search(b["who"] or u"")]
    if missing:
        # لا اسم لاتيني على الشاشة، لكن لا نسقط المباراة: مشهد الهدف يبقى بالدقيقة
        # والفريق والنتيجة الجارية فقط (بدون اسم).
        print("summary: %d beat(s) without Arabic name in %s, crest only (%s)"
              % (len(missing), m.get("id"), u", ".join((b.get("en") or u"?") for b in missing[:3])))
        for b in missing:
            b["who"] = u""
    if label_fix:
        parts = [_rep(x, label_fix) for x in parts]
        head = parts[0] if parts else head
        body = parts[1:3]
        tags = [_rep(t, label_fix) for t in tags]
        rows = [(c, label_fix.get(w, w)) for c, w in rows]
    scenes = [(_scoreboard(m, crest_dir), u"%s ضد %s، النتيجة النهائية %s مقابل %s في %s." %
               (m.get("home") or "", m.get("away") or "", hs, as_, comp))]
    if beats:
        for i, b in enumerate(beats, start=1):
            ar_name = b["who"] if _AR.search(b["who"] or u"") else u""
            if b["minute"] and ar_name:
                line = u"الدقيقة %s، %s" % (b["minute"], ar_name)
            elif b["minute"]:
                line = u"الدقيقة %s" % b["minute"]
            else:
                line = ar_name
            if b["team"]:
                line += u"، هدف عكسي لـ%s" % b["team"] if b.get("own") else u"، هدف لـ%s" % b["team"]
            if b["running"]:
                line += u"، النتيجة %s" % b["running"].replace(u" - ", u" مقابل ")
            photo, credit = "", u""
            info = photo_info.get(id(b))
            if info and info.get("path"):
                photo = info["path"]
                credit = u"صورة: ويكيميديا كومنز"
                photo_credits.append(u"%s — %s — %s" % (
                    info.get("author") or u"Wikimedia Commons",
                    info.get("licence") or u"", info.get("page") or u""))
            _beat_img = _goal_scene(m, b["clk"], b["who"], b["team"], b["running"],
                                    crest_dir, i, len(beats), photo=photo, credit=credit,
                                    own=bool(b.get("own")))
            scenes.append((_beat_img, line + u"."))
            _dump = os.environ.get("GOALZY_BEAT_DUMP") or ""
            if _dump:
                try:
                    os.makedirs(_dump, exist_ok=True)
                    _beat_img.save(os.path.join(_dump, "%s-g%d.png" % (slug, i)), "PNG")
                    print("summary: beat dumped %s-g%d.png (photo=%s)" % (slug, i, bool(photo)))
                except Exception as exc:
                    print("summary: beat dump failed %s" % str(exc)[:80])
            if i in clip_paths:
                clip_src[i] = clip_paths[i]
                clip_ovl[i] = _clip_overlay(m, b["clk"], b["who"], b["team"], b["running"],
                                            i, len(beats))
        if rows:
            scenes.append((_scorers_scene(rows, card),
                           u"ملخص أهداف المباراة: %s." % u"، ".join(
                               [u"%s في الدقيقة %s" % (w, c.strip(u"'")) if c else w for c, w in rows[:6]])))
    else:
        scenes.append((_text_scene(u"تقرير المباراة", [head], card), head))
    if body and not beats:
        scenes.append((_text_scene(u"تقرير المباراة", body[:2], card), u" ".join(body[:2])))
    scenes.append((_outro(m), u"التقرير الكامل على جولزي."))

    with tempfile.TemporaryDirectory() as td:
        durs, audios = [], []
        segs = bool(clip_src)
        for i, (img, text) in enumerate(scenes):
            png = os.path.join(td, "f%02d.png" % i)
            img.save(png, "PNG")
            mp3 = os.path.join(td, "a%02d.mp3" % i)
            ok = _tts(text, mp3)
            if not ok:
                print("summary: no voice for scene %d, aborting" % i)
                return None, 0
            v = _duration(mp3)
            if v <= 0.3:
                print("summary: empty voice for scene %d, aborting" % i)
                return None, 0
            total_i = max(2.2, v + 0.4)
            sil = os.path.join(td, "s%02d.mp3" % i)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            "anullsrc=r=24000:cl=mono", "-t", "%.2f" % (total_i - v),
                            "-c:a", "libmp3lame", "-ar", "24000", sil], check=False)
            audios.extend([mp3, sil])
            durs.append(total_i)
            if segs:
                seg = os.path.join(td, "f%02d.mp4" % i)
                ok = False
                if i in clip_src:
                    opng = os.path.join(td, "o%02d.png" % i)
                    clip_ovl[i].save(opng, "PNG")
                    ok = _seg_clip(clip_src[i], opng, total_i, seg)
                    if not ok:
                        print("summary: clip scene %d failed, falling back to still" % i)
                if not ok:
                    ok = _seg_png(png, total_i, seg)
                if not ok:
                    print("summary: segment %d failed, aborting" % i)
                    return None, 0

        vlist = os.path.join(td, "v.txt")
        with io.open(vlist, "w", encoding="utf-8") as fh:
            if segs:
                for i in range(len(durs)):
                    fh.write(u"file '%s'\n" % os.path.join(td, "f%02d.mp4" % i))
            else:
                for i, dur in enumerate(durs):
                    fh.write(u"file '%s'\nduration %.3f\n" % (os.path.join(td, "f%02d.png" % i), dur))
                fh.write(u"file '%s'\n" % os.path.join(td, "f%02d.png" % (len(durs) - 1)))
        alist = os.path.join(td, "a.txt")
        with io.open(alist, "w", encoding="utf-8") as fh:
            for p in audios:
                fh.write(u"file '%s'\n" % p)
        voice = os.path.join(td, "voice.m4a")
        r1 = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                             "-i", alist, "-c:a", "aac", "-b:a", "128k", voice],
                            capture_output=True, text=True)
        if r1.returncode != 0:
            print("summary: audio concat failed %s" % (r1.stderr or "")[-200:])
            return None, 0
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", vlist,
               "-i", voice, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
               "-c:a", "aac", "-b:a", "128k", "-shortest", mp4]
        r2 = subprocess.run(cmd, capture_output=True, text=True)
        if r2.returncode != 0 or not os.path.isfile(mp4) or os.path.getsize(mp4) < 20000:
            print("summary: ffmpeg failed %s" % (r2.stderr or "")[-300:])
            return None, 0

        jpg = os.path.join(out_dir, "%s.jpg" % slug)
        try:
            thumb(m, crest_dir, jpg)
        except Exception as exc:
            print("summary: thumb failed %s" % str(exc)[:120])

        desc = [u"%s %s-%s %s — %s" % (m.get("home"), hs, as_, m.get("away"), comp)]
        desc.extend(parts[:6])
        if photo_credits:
            desc.append(u"")
            desc.append(u"صور اللاعبين من ويكيميديا كومنز برخصة حرة:")
            desc.extend(photo_credits[:10])
        desc.append(u"")
        desc.append(u" ".join(tags))
        desc.append(u"")
        desc.append(u"التقرير الكامل: %s/matches/%s/" % (BASE, slug))
        description = u"\n".join(desc)

        side = os.path.join(out_dir, "%s.json" % slug)
        io.open(side, "w", encoding="utf-8").write(json.dumps({
            "file": os.path.basename(mp4),
            "title": title[:95],
            "description": description[:4800],
            "tags": [t.strip(u"#").replace(u"_", u" ") for t in tags][:12],
            "hashtags": tags,
            "goals": len(beats),
            "thumbnail": os.path.basename(jpg),
            "match_url": "%s/matches/%s/" % (BASE, slug),
        }, ensure_ascii=False, indent=1))
        io.open(os.path.join(out_dir, "%s.caption.txt" % slug), "w", encoding="utf-8").write(
            u"\n".join([title, u"", u" ".join(tags)]) + u"\n")
    return os.path.basename(mp4), _duration(mp4)
