"""رفع ملخصات جولزي إلى يوتيوب (خاص افتراضيًا) عبر YouTube Data API v3.
يقرأ sidecar JSON لكل فيديو في data/vids، ويسجل المعرّفات في data/yt_uploads.json حتى لا يتكرر الرفع.
المتغيرات: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN, YT_MAX (افتراضي 4), YT_PRIVACY (افتراضي private).
"""
import os, json, glob, urllib.request, urllib.parse, sys

CID = os.environ.get("GOOGLE_CLIENT_ID", "")
CS = os.environ.get("GOOGLE_CLIENT_SECRET", "")
RT = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
MAX = int(os.environ.get("YT_MAX", "4"))
PRIV = os.environ.get("YT_PRIVACY", "private")
VID_DIR = os.environ.get("YT_VID_DIR", "data/vids")
REG = os.path.join(VID_DIR, "yt_uploads.json")


def access_token():
    body = urllib.parse.urlencode({"client_id": CID, "client_secret": CS,
                                   "refresh_token": RT, "grant_type": "refresh_token"}).encode()
    r = urllib.request.urlopen(urllib.request.Request(
        "https://oauth2.googleapis.com/token", data=body), timeout=30)
    j = json.loads(r.read())
    if "access_token" not in j:
        raise RuntimeError("token error: %s" % str(j)[:200])
    return j["access_token"]


def upload(path, meta, at):
    size = os.path.getsize(path)
    body = json.dumps({
        "snippet": {"title": meta.get("title", "Goalzy summary")[:95],
                    "description": meta.get("description", "")[:4900],
                    "tags": meta.get("tags", [])[:12],
                    "categoryId": "17",
                    "defaultLanguage": "ar",
                    "defaultAudioLanguage": "ar"},
        "status": {"privacyStatus": PRIV, "selfDeclaredMadeForKids": False},
    }).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=body,
        headers={"Authorization": "Bearer " + at, "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"})
    loc = urllib.request.urlopen(req, timeout=60).headers.get("Location")
    if not loc:
        raise RuntimeError("no upload session")
    data = open(path, "rb").read()
    r = urllib.request.urlopen(urllib.request.Request(
        loc, data=data, method="PUT",
        headers={"Content-Type": "video/mp4", "Content-Length": str(size)}), timeout=900)
    return json.loads(r.read())



def set_thumb(vid, path, at, tries=4):
    """يرفع الصورة المصغّرة للفيديو (50 وحدة من حصة الـAPI) مع إعادة محاولة.

    403 يحدث غالبًا لأن الفيديو لم ينتهِ من المعالجة بعد، فيُعاد بعد انتظار متزايد.
    """
    if not (vid and os.path.isfile(path)):
        print("thumb skipped", vid, "missing file", path)
        return False
    data = open(path, "rb").read()
    for i in range(tries):
        try:
            req = urllib.request.Request(
                "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=" + vid,
                data=data, method="POST",
                headers={"Authorization": "Bearer " + at, "Content-Type": "image/jpeg",
                         "Content-Length": str(len(data))})
            urllib.request.urlopen(req, timeout=120).read()
            print("thumb ok", vid, "try %d" % (i + 1))
            return True
        except Exception as exc:
            body = ""
            try:
                body = exc.read().decode()[:400]
            except Exception:
                pass
            print("thumb failed", vid, "try %d/%d" % (i + 1, tries), str(exc)[:120], body)
            if i + 1 < tries:
                import time
                time.sleep(20 * (i + 1))
    return False


def main():
    if not (CID and CS and RT):
        print("yt_upload: missing credentials, skipping (cid=%s cs=%s rt=%s)"
              % (bool(CID), bool(CS), bool(RT)))
        return 0
    reg = {}
    if os.path.exists(REG):
        try:
            reg = json.load(open(REG))
        except Exception:
            reg = {}
    # YT_FORCE: أعد رفع هذه الشرائح ولو كانت في السجل (لتصحيح فيديو منشور)
    force = [x.strip() for x in (os.environ.get("YT_FORCE") or "").replace(" ", ",").split(",")
             if x.strip()]
    sides = sorted(glob.glob(os.path.join(VID_DIR, "*.json")),
                   key=os.path.getmtime, reverse=True)
    todo = []
    for s in sides:
        if os.path.basename(s) == "yt_uploads.json":
            continue
        slug = os.path.basename(s)[:-5]
        mp4 = os.path.join(VID_DIR, slug + ".mp4")
        if (slug in reg and slug not in force) or not os.path.exists(mp4) \
                or os.path.getsize(mp4) < 50000:
            continue
        todo.append((slug, mp4, s))
    prio = [x.strip() for x in (os.environ.get("YT_PRIORITY") or "").split(",") if x.strip()]

    def _rank(item):
        slug, mp4, side = item
        g = 0
        try:
            g = int(json.load(open(side)).get("goals") or 0)
        except Exception:
            g = 0
        try:
            mtime = os.path.getmtime(mp4)
        except Exception:
            mtime = 0
        return (0 if (slug in force or slug in prio) else 1, 0 if g > 0 else 1, -g, -mtime)
    todo.sort(key=_rank)
    todo = todo[:MAX]
    if not todo:
        print("yt_upload: nothing new to upload (sidecars=%d, registry=%d, force=%s)"
              % (len(sides), len(reg), ",".join(force) or "-"))
        return 0
    at = access_token()
    done = 0
    for slug, mp4, side in todo:
        try:
            meta = json.load(open(side))
            j = upload(mp4, meta, at)
            vid = j.get("id")
            reg[slug] = {"id": vid, "url": "https://youtu.be/" + (vid or ""),
                         "privacy": (j.get("status") or {}).get("privacyStatus"),
                         "channel": (j.get("snippet") or {}).get("channelTitle"),
                         "title": (j.get("snippet") or {}).get("title")}
            th = meta.get("thumbnail") or (slug + ".jpg")
            if th and not os.path.isabs(th):
                th = os.path.join(VID_DIR, th)
            reg[slug]["thumbnail"] = set_thumb(vid, th, at)
            print("uploaded", slug, vid, reg[slug]["privacy"], reg[slug]["channel"], "thumb=%s" % reg[slug]["thumbnail"])
            done += 1
        except Exception as e:
            body = ""
            try:
                body = e.read().decode()[:600]
            except Exception:
                pass
            print("upload failed", slug, str(e)[:160], body)
    try:
        json.dump(reg, open(REG, "w"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("registry write failed", str(e)[:120])
    print("yt_upload: uploaded %d of %d" % (done, len(todo)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
