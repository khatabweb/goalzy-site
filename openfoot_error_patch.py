#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make an OpenFoot failure loud, and stop the completeness check from lying.

Two problems in the original code:
  * `total < 100` fails a season with fewer than 100 matches, which is normal
    early in a season.
  * the check only compares counts, so a broken pagination can pass and a good
    pull can fail, and either way the reason never leaves the build log.
This patch paginates to the end, records the real numbers in
data/openfoot_last_ok.json / data/openfoot_last_error.json, and prints a GitHub
error annotation on failure instead of falling back silently.

Usage:  python3 ../openfoot_error_patch.py goalzy.py
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"

OLD_LOOP = '''        ms, cur = [], ""
        while True:
            j = _of_get(f"matches?competition={league['comp']}&season={season_label_}&limit=100" + (f"&cursor={cur}" if cur else ""))
            ms += j["data"]
            cur = (j["meta"].get("pagination") or {}).get("next_cursor") or ""
            if not cur or len(ms) >= int(j["meta"].get("total_count") or 0):
                break
        total = int(j["meta"].get("total_count") or 0)
        if len(st) < 10 or len(ms) < total or total < 100:
            raise RuntimeError(f"incomplete data st={len(st)} ms={len(ms)}/{total}")
'''

NEW_LOOP = '''        ms, cur, pages, total = [], "", 0, 0
        while True:
            j = _of_get(f"matches?competition={league['comp']}&season={season_label_}&limit=100" + (f"&cursor={cur}" if cur else ""))
            pages += 1
            ms += j.get("data") or []
            total = int((j.get("meta") or {}).get("total_count") or total or 0)
            cur = ((j.get("meta") or {}).get("pagination") or {}).get("next_cursor") or ""
            if not cur or pages >= 40:
                break
        save_json(os.path.join(DATA, "openfoot_last_ok.json"),
                  {"at": iso(datetime.now(timezone.utc)), "competition": league["comp"],
                   "season": season_label_, "standings_rows": len(st), "matches": len(ms),
                   "total_count": total, "pages": pages})
        if len(st) < 10:
            raise RuntimeError(f"standings too small: st={len(st)} ms={len(ms)} total={total} pages={pages}")
        if total and len(ms) < total:
            raise RuntimeError(f"matches incomplete: ms={len(ms)} total={total} pages={pages}")
'''

OLD_ERR = '''    except Exception as e:  # noqa: BLE001
        log(f"OpenFoot فشل أو بيانات ناقصة: {e}")
        c = load_json(cache_p, None)
        if not c:
            return [], []
        log("استخدام آخر نسخة كاملة محفوظة من OpenFoot")
        st, ms = c["st"], c["ms"]
'''

NEW_ERR = '''    except Exception as e:  # noqa: BLE001
        save_json(os.path.join(DATA, "openfoot_last_error.json"),
                  {"at": iso(datetime.now(timezone.utc)), "competition": league["comp"],
                   "season": season_label_, "error": str(e), "type": type(e).__name__})
        log(f"OpenFoot FAILED: {type(e).__name__}: {e}")
        print(f"::error title=OpenFoot FAILED::competition={league['comp']} season={season_label_} {type(e).__name__}: {e}")
        c = load_json(cache_p, None)
        if not c:
            return [], []
        log(f"OpenFoot: falling back to the saved copy from {c.get('at')} — site data is stale until this is fixed")
        st, ms = c["st"], c["ms"]
'''


def main():
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "openfoot_last_error.json" in src:
        print("openfoot errors: already patched")
        return
    if OLD_LOOP not in src or OLD_ERR not in src:
        print("openfoot errors: anchors not found, skipped")
        return
    src = src.replace(OLD_LOOP, NEW_LOOP, 1)
    src = src.replace(OLD_ERR, NEW_ERR, 1)
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("openfoot errors: goalzy.py patched (pagination, diagnostics, loud failure)")


if __name__ == "__main__":
    main()
