"""ملخص فيديو أصلي لكل مباراة منتهية: شرائح مرسومة من بيانات المباراة + تعليق صوتي عربي مولَّد (edge-tts).
بدون أي لقطات بث أو مواد مسجّلة الحقوق. الملفات تُخزَّن في data/vids وتُنسخ إلى site/assets/v/."""
import asyncio, os, re, json, subprocess, shutil, html, tempfile
from datetime import datetime, timezone, timedelta

VOICE = "ar-EG-SalmaNeural"
CHROME = "google-chrome"
W, H = 1280, 720


def _tts(text, path):
    import edge_tts
    async def go():
        await edge_tts.Communicate(text, VOICE, rate="-5%").save(path)
    asyncio.run(go())


def _dur(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).decode().strip()
    return float(out)


def _slide(title, lines, foot, path, big=None):
    e = html.escape
    big_html = f'<div class="big">{e(big)}</div>' if big else ""
    body = "".join(f"<div class='l'>{e(x)}</div>" for x in lines)
    doc = f'''<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:linear-gradient(135deg,#0d1114,#12301f);color:#fff;font-family:"Noto Sans Arabic",sans-serif;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}}
.t{{font-size:40px;color:#2fbf71;margin-bottom:24px;font-weight:700}} .big{{font-size:120px;font-weight:800;letter-spacing:6px;margin:10px 0 24px}}
.l{{font-size:44px;margin:8px 0;max-width:1100px;line-height:1.5}} .f{{position:absolute;bottom:26px;font-size:26px;color:#9fb3a8}}
.logo{{position:absolute;top:26px;right:40px;font-size:34px;font-weight:800}}</style>
<body><div class="logo">Goalzy جولزي</div><div class="t">{e(title)}</div>{big_html}{body}<div class="f">{e(foot)}</div></body></html>'''
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(doc)
    subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                    f"--screenshot={path}", "file://" + f.name], check=True, capture_output=True, timeout=60)
    os.unlink(f.name)


def _goals(summary, m):
    out = []
    for ev in (summary or {}).get("events", []):
        t = (ev.get("type") or "").lower()
        if "goal" in t and "disallow" not in t and "no goal" not in t:
            mm = re.sub(r"[^0-9+]", "", ev.get("minute", ""))
            out.append((mm, ev.get("text", ""), ev.get("team", "")))
    return out


def make(m, summary, out_dir, standings_rows=None):
    """يرجع اسم الملف أو None. m: قاموس المباراة المنتهية."""
    os.makedirs(out_dir, exist_ok=True)
    name = f'{m["slug"]}.mp4'
    dest = os.path.join(out_dir, name)
    if os.path.exists(dest):
        return name
    hs, as_ = int(m["home_score"] or 0), int(m["away_score"] or 0)
    h, a, lg = m["home"], m["away"], m["league"]
    if hs > as_:
        res = f"بفوز {h} على {a}"
    elif as_ > hs:
        res = f"بفوز {a} على {h}"
    else:
        res = "بالتعادل"
    goals = _goals(summary, m)
    nums = {0: "صفر", 1: "واحد", 2: "اثنين", 3: "ثلاثة", 4: "أربعة", 5: "خمسة", 6: "ستة", 7: "سبعة"}
    sc_txt = f"{nums.get(hs, str(hs))} مقابل {nums.get(as_, str(as_))}" if hs != as_ else f"{nums.get(hs, str(hs))} لكل فريق"
    s1 = f"ملخص مباراة {h} و{a} في {lg}. انتهت المباراة {res}، بنتيجة {sc_txt}."
    if goals:
        mins = "، ".join(f"الدقيقة {g[0]}" for g in goals[:6] if g[0])
        s2 = f"جاءت الأهداف في المباراة كالتالي. {mins}." if mins else "تعرّف على أهداف المباراة وتفاصيلها."
        l2 = [f"{g[0]}'  {g[1][:70]}" for g in goals[:6]]
    else:
        s2 = "لم تسجّل أحداث الأهداف التفصيلية بعد، ويمكنك متابعة صفحة المباراة على موقع جولزي."
        l2 = ["تفاصيل الأحداث في صفحة المباراة"]
    rk = {r["team"]: r for r in (standings_rows or [])}
    parts = []
    for t in (h, a):
        r = rk.get(t)
        if r and r.get("rank"):
            parts.append(f"{t} في المركز {r['rank']} برصيد {r['points']} نقطة")
    s3 = ("بعد هذه المباراة، " + " و".join(parts) + ". تابعوا كل المباريات والنتائج على موقع جولزي.") if parts else "تابعوا كل المباريات والنتائج لحظة بلحظة على موقع جولزي."
    l3 = parts or ["مباريات اليوم والنتائج على Goalzy"]
    tmp = tempfile.mkdtemp()
    segs = []
    try:
        specs = [(f"{lg}", [f"{h}  ضد  {a}"], f"{hs} - {as_}", s1),
                 ("أهداف المباراة", l2, None, s2),
                 ("الترتيب بعد المباراة", l3, None, s3)]
        for i, (title, lines, big, text) in enumerate(specs):
            png, mp3, mp4 = (os.path.join(tmp, f"{i}.{x}") for x in ("png", "mp3", "mp4"))
            _slide(title, lines, "goalzy.kw4s.com — ملخص أصلي مُنتَج آليًا من بيانات المباراة", png, big=big)
            _tts(text, mp3)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "5", "-i", png, "-i", mp3, "-c:v", "libx264",
                            "-tune", "stillimage", "-preset", "veryfast", "-crf", "34", "-pix_fmt", "yuv420p", "-vf", "scale=960:540",
                            "-c:a", "aac", "-b:a", "40k", "-ac", "1", "-ar", "24000", "-t", f"{_dur(mp3) + 0.4:.2f}", mp4],
                           check=True, timeout=120)
            segs.append(mp4)
        lst = os.path.join(tmp, "l.txt")
        open(lst, "w").write("".join(f"file '{s}'\n" for s in segs))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", dest],
                       check=True, timeout=120)
        return name
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
