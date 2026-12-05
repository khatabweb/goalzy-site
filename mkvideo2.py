"""ملخص فيديو أصلي ومتحرك لكل مباراة منتهية: إطارات مرسومة (Pillow) + تعليق صوتي عربي (edge-tts).
بدون أي لقطات بث أو مواد محفوظة الحقوق. يُخزَّن في data/vids مع ملف وصفي sidecar للرفع إلى يوتيوب.
نفس توقيع mkvideo.make(m, summary, out_dir, standings_rows) ويعيد اسم الملف أو None.
"""
import os, re, json, asyncio, subprocess, tempfile, shutil

W, H = 720, 1280
FPS = 20
VOICE = "ar-EG-SalmaNeural"

BG1, BG2 = (7, 13, 22), (13, 30, 42)
GREEN, LGREEN = (34, 197, 94), (74, 222, 128)
WHITE, MUTED = (246, 249, 251), (150, 165, 185)
CARD = (17, 32, 47)

_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansArabic-Bold.ttf",
]
_LAT = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
_fc = {}
_rtl_ok = True


def _pick(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return paths[0]


F_AR = _pick(_FONTS)
F_LAT = _pick(_LAT)


def F(size, latin=False):
    k = (latin, size)
    if k not in _fc:
        from PIL import ImageFont
        _fc[k] = ImageFont.truetype(F_LAT if latin else F_AR, size)
    return _fc[k]


def ease(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def ease_back(p):
    p = max(0.0, min(1.0, p))
    c1 = 1.70158
    return 1 + (c1 + 1) * (p - 1) ** 3 + c1 * (p - 1) ** 2


def txt(d, xy, s, f, fill=WHITE, anchor="mm", rtl=True, alpha=255):
    global _rtl_ok
    if alpha <= 0 or not s:
        return
    col = tuple(fill) + (alpha,) if alpha < 255 else tuple(fill)
    kw = dict(font=f, fill=col, anchor=anchor)
    if rtl and _rtl_ok:
        kw.update(direction="rtl", language="ar")
    try:
        d.text(xy, s, **kw)
    except Exception:
        _rtl_ok = False
        kw.pop("direction", None)
        kw.pop("language", None)
        d.text(xy, s, **kw)


def _bg():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H), BG1)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(BG1[i] + (BG2[i] - BG1[i]) * t) for i in range(3)))
    d.rectangle([0, 0, W, 8], fill=GREEN)
    return img


BG = None


def base(caption=None, prog=0.0):
    from PIL import Image, ImageDraw
    global BG
    if BG is None:
        BG = _bg()
    img = BG.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # brand mark
    d.ellipse([W - 118, 44, W - 58, 104], fill=GREEN)
    txt(d, (W - 88, 74), "G", F(40, True), (6, 20, 12), rtl=False)
    txt(d, (W - 136, 74), "جولزي", F(38), LGREEN, anchor="rm")
    # progress bar
    d.rounded_rectangle([40, H - 26, W - 40, H - 18], radius=4, fill=(40, 55, 70))
    wp = int((W - 80) * max(0.0, min(1.0, prog)))
    if wp > 6:
        d.rounded_rectangle([40, H - 26, 40 + wp, H - 18], radius=4, fill=LGREEN)
    if caption:
        d.rounded_rectangle([40, H - 150, W - 40, H - 60], radius=22, fill=(10, 20, 30, 200))
        txt(d, (W - 70, H - 105), caption, F(34), WHITE, anchor="rm")
    return img, d


def sec_hook(p, cap, ctx):
    from PIL import ImageDraw
    img, d = base(cap, ctx["prog"](p))
    h, a, hs, as_ = ctx["home"], ctx["away"], ctx["hs"], ctx["as_"]
    # league pill drops in
    e = ease(min(1, p * 3))
    py = int(150 - 60 * (1 - e))
    tw = d.textlength(ctx["league"], font=F(30))
    d.rounded_rectangle([W // 2 - tw // 2 - 34, py - 34, W // 2 + tw // 2 + 34, py + 34], radius=34,
                        fill=(34, 197, 94, int(60 * e)))
    txt(d, (W // 2, py), ctx["league"], F(30), LGREEN, alpha=int(255 * e))
    # teams slide in from the sides
    et = ease(min(1, max(0, (p - 0.08) * 2.4)))
    txt(d, (W - 90 - int(320 * (1 - et)), 395), h, F(48), WHITE, anchor="rm", alpha=int(255 * et))
    txt(d, (90 + int(320 * (1 - et)), 395), a, F(48), WHITE, anchor="lm", alpha=int(255 * et))
    # score reveal: pop with overshoot, then a soft glow ring
    es = ease_back(min(1, max(0, (p - 0.22) * 2.6)))
    sc = 0.55 + 0.45 * es
    f = F(int(150 * sc), True)
    glow = int(70 * ease(min(1, max(0, (p - 0.22) * 3))))
    if glow:
        d.ellipse([W // 2 - 190, 625 - 190, W // 2 + 190, 625 + 190], fill=(34, 197, 94, glow // 3))
    txt(d, (W // 2, 625), f"{hs} - {as_}", f, LGREEN, rtl=False, alpha=int(255 * ease(min(1, p * 5))))
    # result line + competition foot
    ea = ease(min(1, max(0, (p - 0.45) * 2.2)))
    txt(d, (W // 2, 810), ctx["verdict"], F(42), WHITE, alpha=int(255 * ea))
    txt(d, (W // 2, 890), "ملخص أصلي من بيانات المباراة", F(28), MUTED, alpha=int(255 * ea))
    return img


def sec_goals(p, cap, ctx):
    img, d = base(cap, ctx["prog"](p))
    txt(d, (W // 2, 150), "أهداف المباراة", F(56), WHITE)
    d.rectangle([W // 2 - 70, 196, W // 2 + 70, 203], fill=GREEN)
    goals = ctx["goals"][:4]
    if not goals:
        txt(d, (W // 2, 520), "لا توجد أهداف مسجلة", F(44), MUTED)
        return img
    y0 = 330
    for i, (mn, who) in enumerate(goals):
        st = max(0.0, min(1.0, (p - i * 0.11) * 3.0))
        if st <= 0:
            continue
        e = ease(st)
        dx = int(420 * (1 - e))
        alpha = int(255 * e)
        y = y0 + i * 200
        d.rounded_rectangle([50 + dx, y - 70, W - 50 + dx, y + 70], radius=28, fill=CARD + (alpha,))
        d.rounded_rectangle([50 + dx, y - 70, 60 + dx, y + 70], radius=6, fill=GREEN + (alpha,))
        txt(d, (W - 90 + dx, y - 16), who[:34], F(38), WHITE, anchor="rm", alpha=alpha)
        txt(d, (W - 90 + dx, y + 36), "هدف", F(26), MUTED, anchor="rm", alpha=alpha)
        br = int(56 * ease_back(min(1, st * 1.6)))
        if br > 4:
            d.ellipse([100 + dx - br, y - br, 100 + dx + br, y + br], fill=(34, 197, 94, alpha))
            txt(d, (100 + dx, y), mn or "؟", F(34, True), (6, 20, 12), rtl=False, alpha=alpha)
    return img


def sec_table(p, cap, ctx):
    img, d = base(cap, ctx["prog"](p))
    txt(d, (W // 2, 150), "الترتيب بعد المباراة", F(52), WHITE)
    d.rectangle([W // 2 - 70, 196, W // 2 + 70, 203], fill=GREEN)
    rows = ctx["rows"][:4]
    if not rows:
        txt(d, (W // 2, 520), "تابع الترتيب على الموقع", F(42), MUTED)
        return img
    for i, (team, rank, pts) in enumerate(rows):
        st = max(0.0, min(1.0, (p - i * 0.12) * 2.8))
        if st <= 0:
            continue
        e = ease(st)
        dy = int(160 * (1 - e))
        alpha = int(255 * e)
        y = 350 + i * 190 + dy
        d.rounded_rectangle([50, y - 66, W - 50, y + 66], radius=26, fill=CARD + (alpha,))
        txt(d, (W - 90, y), team[:26], F(38), WHITE, anchor="rm", alpha=alpha)
        d.ellipse([60, y - 40, 140, y + 40], fill=(34, 197, 94, alpha))
        txt(d, (100, y), str(rank), F(36, True), (6, 20, 12), rtl=False, alpha=alpha)
        txt(d, (190, y), f"{pts} نقطة", F(30), MUTED, anchor="lm", alpha=alpha)
    return img


def sec_outro(p, cap, ctx):
    img, d = base(cap, ctx["prog"](p))
    e = ease_back(min(1, p * 2))
    r = int(110 * (0.6 + 0.4 * e))
    d.ellipse([W // 2 - r, 400 - r, W // 2 + r, 400 + r], fill=GREEN)
    txt(d, (W // 2, 400), "G", F(int(r * 0.9), True), (6, 20, 12), rtl=False)
    ea = ease(min(1, max(0, (p - 0.18) * 2.4)))
    txt(d, (W // 2, 620), "مباريات اليوم", F(70), WHITE, alpha=int(255 * ea))
    txt(d, (W // 2, 710), "لحظة بلحظة", F(60), LGREEN, alpha=int(255 * ea))
    d.rectangle([W // 2 - 90, 790, W // 2 + 90, 798], fill=GREEN)
    txt(d, (W // 2, 880), "goalzy.kw4s.com", F(40, True), LGREEN, rtl=False,
        alpha=int(255 * ease(min(1, max(0, (p - 0.35) * 2.4)))))
    return img


def _tts(text, path):
    import edge_tts

    async def go():
        await edge_tts.Communicate(text, VOICE, rate="-4%").save(path)

    asyncio.run(go())


def _dur(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path]).decode().strip()
    return float(out)


def _goals(summary):
    out = []
    for ev in (summary or {}).get("events", []):
        t = (ev.get("type") or "").lower()
        if "goal" in t and "disallow" not in t and "no goal" not in t:
            mm = re.sub(r"[^0-9+']", "", str(ev.get("minute", "")))
            who = (ev.get("text") or "").strip()
            out.append((mm, who))
    return out


def _nums(n):
    words = {0: "صفر", 1: "واحد", 2: "اثنين", 3: "ثلاثة", 4: "أربعة", 5: "خمسة", 6: "ستة", 7: "سبعة", 8: "ثمانية"}
    return words.get(n, str(n))


def _render(dest, sections, ctx, tmp):
    """sections: [(fn, caption, voice_text)] — يرندر الإطارات ويجمع الصوت."""
    durs = []
    for i, (fn, cap, voice) in enumerate(sections, start=1):
        mp3 = os.path.join(tmp, f"w{i}.mp3")
        d = 3.0
        ok = False
        for _ in range(3):
            try:
                _tts(voice, mp3)
                d = max(2.6, _dur(mp3) + 0.35)
                ok = True
                break
            except Exception as e:
                print("tts retry", i, str(e)[:80])
        if not ok:
            d = 3.2
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            "anullsrc=r=44100:cl=stereo", "-t", f"{d:.2f}", "-c:a", "libmp3lame", mp3],
                           check=False, timeout=60)
        durs.append(d)
    total = sum(durs)
    starts, acc = [], 0.0
    for d in durs:
        starts.append(acc)
        acc += d

    def prog_of(t):
        return t / total if total else 0.0

    segs = []
    for i, (fn, cap, voice) in enumerate(sections, start=1):
        s0, d0 = starts[i - 1], durs[i - 1]
        nfr = max(2, int(d0 * FPS))
        fdir = os.path.join(tmp, f"f{i}")
        os.makedirs(fdir, exist_ok=True)
        for fi in range(nfr):
            t = s0 + fi / FPS
            p = (t - s0) / d0
            img = fn(p, cap, dict(ctx, prog=prog_of))
            img.save(os.path.join(fdir, f"{fi:04d}.png"))
        mp4 = os.path.join(tmp, f"s{i}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                        "-i", os.path.join(fdir, "%04d.png"), "-i", os.path.join(tmp, f"w{i}.mp3"),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "2",
                        "-af", "apad", "-t", f"{d0:.3f}", "-shortest", mp4], check=True, timeout=300)
        segs.append(mp4)
        shutil.rmtree(fdir, ignore_errors=True)
    lst = os.path.join(tmp, "l.txt")
    with open(lst, "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", dest], check=True, timeout=300)
    return total


def _make(m, summary, out_dir, standings_rows=None):
    os.makedirs(out_dir, exist_ok=True)
    slug = str(m.get("slug") or "match")
    dest = os.path.join(out_dir, slug + ".mp4")
    side = os.path.join(out_dir, slug + ".json")
    if os.path.exists(dest) and os.path.getsize(dest) > 20000:
        return slug + ".mp4"
    h, a, lg = m.get("home") or "", m.get("away") or "", m.get("league") or "مباراة"
    hs, as_ = int(m.get("home_score") or 0), int(m.get("away_score") or 0)
    if hs > as_:
        verdict = f"فوز {h}"
    elif as_ > hs:
        verdict = f"فوز {a}"
    else:
        verdict = "تعادل"
    goals = _goals(summary)
    rows = []
    rk = {r.get("team"): r for r in (standings_rows or [])}
    for t in (h, a):
        r = rk.get(t)
        if r and r.get("rank"):
            rows.append((t, r["rank"], r.get("points", 0)))
    sc = f"{_nums(hs)} مقابل {_nums(as_)}" if hs != as_ else f"{_nums(hs)} لكل فريق"
    v1 = f"ملخص مباراة {h} و{a} في {lg}. انتهت {verdict} بنتيجة {sc}."
    if goals:
        mins = "، ".join(f"الدقيقة {g[0]}" for g in goals[:4] if g[0])
        v2 = f"جاءت الأهداف في الدقيقة {mins}." if mins else "شاهد أهداف المباراة."
    else:
        v2 = "لم تُسجّل أهداف تفصيلية لهذه المباراة."
    v3 = ("بعد المباراة، " + " و".join(f"{t} في المركز {r} برصيد {p} نقطة" for t, r, p in rows) + ".") if rows else ""
    v3 = (v3 + " تابع كل المباريات على جولزي.") if v3 else "تابع كل المباريات والنتائج على جولزي."
    ctx = dict(home=h, away=a, hs=hs, as_=as_, league=lg, verdict=verdict, goals=goals, rows=rows)
    sections = [(sec_hook, f"{h} {hs} - {as_} {a}", v1)]
    if goals:
        sections.append((sec_goals, "أهداف المباراة", v2))
    if rows:
        sections.append((sec_table, "الترتيب بعد المباراة", v3))
    sections.append((sec_outro, "جولزي: مباريات اليوم", "كل مباريات اليوم لحظة بلحظة على جولزي."))
    tmp = tempfile.mkdtemp()
    try:
        total = _render(dest, sections, ctx, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    title = f"{h} {hs}-{as_} {a} | ملخص المباراة"
    desc_lines = [f"{h} ضد {a} — {lg}", f"النتيجة: {hs} - {as_}"]
    if goals:
        desc_lines.append("الأهداف: " + " | ".join(f"{g[1][:40]} {g[0]}" for g in goals[:6]))
    desc_lines.append("ملخص أصلي مُنتَج آليًا من بيانات المباراة. goalzy.kw4s.com")
    try:
        json.dump({"title": title[:95], "description": "\n".join(desc_lines)[:4900],
                   "tags": ["Goalzy", "جولزي", "ملخص", lg, h, a][:10],
                   "slug": slug, "duration": round(total, 1)},
                  open(side, "w"), ensure_ascii=False)
    except Exception as e:
        print("sidecar error", str(e)[:80])
    return slug + ".mp4"


def make(m, summary, out_dir, standings_rows=None):
    try:
        return _make(m, summary, out_dir, standings_rows)
    except Exception as e:
        print("mkvideo2 error:", str(e)[:200])
        return None
