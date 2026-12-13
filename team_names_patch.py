# -*- coding: utf-8 -*-
"""Give feed spellings an Arabic name inside goalzy.py at build time.

goalzy.py carries TEAM_NAMES_AR and uses it for every page; a team missing
from it is printed with the feed's own spelling. This adds the missing keys
right after the last TEAM_NAMES_AR.update(...) line, and leaves any key that
is already defined alone, so the generator's own names always win.

Usage: python3 team_names_patch.py goalzy.py
"""
import io
import re
import sys

EXTRA = {
    u"América": u"أمريكا",
    u"Club América": u"أمريكا",
    u"America": u"أمريكا",
    u"América Mineiro": u"أمريكا مينيرو",
}

MARKER = "EXTRA_TEAM_NAMES = {"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"
    with io.open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("team names: already patched")
        return
    missing = {}
    for en, ar in EXTRA.items():
        if re.search(r"[\"']%s[\"']\s*:" % re.escape(en), src):
            continue
        missing[en] = ar
    if not missing:
        print("team names: every extra name already in the table")
        return
    idx = src.rfind("TEAM_NAMES_AR.update(")
    if idx < 0:
        print("team names: TEAM_NAMES_AR.update not found, skipped")
        return
    line_end = src.index("\n", idx)
    block = "\nEXTRA_TEAM_NAMES = {\n%s}\nTEAM_NAMES_AR.update(EXTRA_TEAM_NAMES)\n" % "".join(
        "    %r: %r,\n" % (k, v) for k, v in sorted(missing.items()))
    out = src[:line_end + 1] + block + src[line_end + 1:]
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(out)
    print("team names: added %d (skipped %d already in the table)" % (len(missing), len(EXTRA) - len(missing)))
    for k in sorted(missing):
        print("  + " + k + " -> " + missing[k])


if __name__ == "__main__":
    main()
