# -*- coding: utf-8 -*-
"""يضبط حالة الظهور لفيديوهات محددة عبر YouTube Data API.

الاستخدام: python3 yt_privacy.py private ID1 ID2 ...
يقرأ الملف data/vids/yt_privacy.txt إن لم تُمرَّر معرّفات.
ملاحظة: videos.update يرفض طلبًا بلا snippet، لذلك نقرأ الـ snippet أولًا
ثم نعيد إرساله كما هو مع الحالة الجديدة.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

CID = os.environ.get("GOOGLE_CLIENT_ID", "")
CS = os.environ.get("GOOGLE_CLIENT_SECRET", "")
RT = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
LIST = os.environ.get("YT_PRIVACY_LIST", "data/vids/yt_privacy.txt")
SNIP_KEYS = ("title", "description", "tags", "categoryId",
             "defaultLanguage", "defaultAudioLanguage")


def token():
    body = urllib.parse.urlencode({"client_id": CID, "client_secret": CS,
                                   "refresh_token": RT, "grant_type": "refresh_token"}).encode()
    r = urllib.request.urlopen(urllib.request.Request(
        "https://oauth2.googleapis.com/token", data=body), timeout=30)
    j = json.loads(r.read())
    return j.get("access_token")


def _call(url, at, data=None, method="GET"):
    headers = {"Authorization": "Bearer " + at}
    if data is not None:
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    r = urllib.request.urlopen(req, timeout=60)
    return json.loads(r.read())


def snippet_of(vid, at):
    url = ("https://www.googleapis.com/youtube/v3/videos?part=snippet&id="
           + urllib.parse.quote(vid))
    j = _call(url, at)
    items = j.get("items") or []
    if not items:
        raise RuntimeError("video not found")
    s = items[0].get("snippet") or {}
    out = {k: s[k] for k in SNIP_KEYS if s.get(k) not in (None, "")}
    if "title" not in out or "categoryId" not in out:
        raise RuntimeError("snippet incomplete")
    return out


def set_status(vid, status, at):
    snip = snippet_of(vid, at)
    body = {"id": vid, "snippet": snip, "status": {"privacyStatus": status}}
    j = _call("https://www.googleapis.com/youtube/v3/videos?part=snippet,status",
              at, body, "PUT")
    return (j.get("status") or {}).get("privacyStatus")


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    status = "private"
    if args and args[0] in ("public", "private", "unlisted"):
        status = args.pop(0)
    ids = args
    if not ids and os.path.isfile(LIST):
        ids = [l.strip() for l in open(LIST, encoding="utf-8") if l.strip()]
    if not (CID and CS and RT) or not ids:
        print("yt_privacy: nothing to do (%d ids)" % len(ids))
        return 0
    at = token()
    if not at:
        print("yt_privacy: no access token")
        return 1
    bad = 0
    for vid in ids:
        try:
            print(vid, "->", set_status(vid, status, at))
        except Exception as exc:
            bad += 1
            body = ""
            try:
                body = exc.read().decode()[:300]
            except Exception:
                pass
            print(vid, "failed", str(exc)[:160], body)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
