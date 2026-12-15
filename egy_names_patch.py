#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teach the Egyptian-league mapping the team names the feed now sends.

OpenFoot renamed its Egyptian teams ("Zamalek" -> "Zamalek SC", "Pyramids" ->
"Pyramids FC", "Smouha" -> "Smouha SC", ...). The build refused the whole pull
because those names were not in EGY_AR, so every build silently fell back to an
old saved copy and the site kept showing pre-match states for matches that had
already been played.

This adds the new spellings and lets the lookup ignore a trailing SC/FC, so a
future cosmetic rename does not stop the site again.

Usage:  python3 ../egy_names_patch.py goalzy.py
"""
import io
import sys

TARGET = sys.argv[1] if len(sys.argv) > 1 else "goalzy.py"

ANCHOR = '''EGY_EN = {"Al Ittihad": "Al Ittihad Alexandria", "Al Ahly": "Al Ahly SC", "Zamalek": "Zamalek SC", "Pyramids": "Pyramids FC"}'''

ADD = '''EGY_EN = {"Al Ittihad": "Al Ittihad Alexandria", "Al Ahly": "Al Ahly SC", "Zamalek": "Zamalek SC", "Pyramids": "Pyramids FC"}

# الأسماء الجديدة اللي OpenFoot بقى يبعتها (2026/27) — نفس الفرق بأسماء أطول
EGY_AR.update({
    "Zamalek SC": "الزمالك", "Al Ahly SC": "الأهلي المصري", "Pyramids FC": "بيراميدز",
    "Al Masry SC": "المصري", "Smouha SC": "سموحة", "ZED FC": "زد",
    "El Gouna FC": "الجونة", "Modern Sport FC": "مودرن سبورت", "Wadi Degla FC": "وادي دجلة",
    "Al Ittihad Alexandria": "الاتحاد السكندري", "Al Mokawloon Al Arab": "المقاولون العرب",
    "Ghazl Al Mahalla": "غزل المحلة", "Tala'ea El Gaish": "طلائع الجيش",
    "Olympic El Qanah FC": "القناة", "Suez Petrojet": "بتروجت", "Abo Qir Semad": "أبو قير للأسمدة",
    "National Bank": "البنك الأهلي", "Al Sharkeyah-ENPPI": "إنبي",
})


def egy_ar(n):
    """الاسم العربي للفريق، مع تجاهل لاحقة SC/FC لو الاسم مش موجود."""
    if not n:
        return None
    if n in EGY_AR:
        return EGY_AR[n]
    short = re.sub(r"\\s+(SC|FC)$", "", str(n)).strip()
    return EGY_AR.get(short)
'''

OLD_CALLS = '''    missing = [n for n in names if n not in EGY_AR]'''
NEW_CALLS = '''    missing = [n for n in names if not egy_ar(n)]'''

OLD_USE1 = '''"home": EGY_AR[m["homeTeam"]["name"]], "away": EGY_AR[m["awayTeam"]["name"]], "home_logo": "", "away_logo": "",'''
NEW_USE1 = '''"home": egy_ar(m["homeTeam"]["name"]), "away": egy_ar(m["awayTeam"]["name"]), "home_logo": "", "away_logo": "",'''

OLD_USE2 = '''"rank": str(r["position"]), "team": EGY_AR[t], "en": EGY_EN.get(t, t), "tid": t, "logo": "",'''
NEW_USE2 = '''"rank": str(r["position"]), "team": egy_ar(t), "en": EGY_EN.get(t, t), "tid": t, "logo": "",'''


def main():
    with io.open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if "def egy_ar(" in src:
        print("egy names: already patched")
        return
    if ANCHOR not in src or OLD_CALLS not in src:
        print("egy names: anchors not found, skipped")
        return
    src = src.replace(ANCHOR, ADD, 1)
    src = src.replace(OLD_CALLS, NEW_CALLS, 1)
    src = src.replace(OLD_USE1, NEW_USE1, 1)
    src = src.replace(OLD_USE2, NEW_USE2, 1)
    with io.open(TARGET, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("egy names: goalzy.py patched (new spellings + SC/FC tolerant lookup)")


if __name__ == "__main__":
    main()
