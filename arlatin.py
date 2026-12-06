# -*- coding: utf-8 -*-
"""تحويل تقريبي لأسماء اللاعبين من اللاتينية إلى العربية، يُستخدم فقط عند غياب
اسم عربي موثّق من Wikidata."""
import re

ACC = {u"á":"a",u"à":"a",u"â":"a",u"ä":"a",u"ã":"a",u"å":"a",u"é":"e",u"è":"e",u"ê":"e",u"ë":"e",
       u"í":"i",u"ì":"i",u"î":"i",u"ï":"i",u"ó":"o",u"ò":"o",u"ô":"o",u"ö":"o",u"õ":"o",u"ø":"o",
       u"ú":"u",u"ù":"u",u"û":"u",u"ü":"u",u"ñ":"n",u"ç":"c",u"š":"s",u"ž":"z",u"ć":"c",u"č":"c",
       u"ş":"s",u"ğ":"g",u"ı":"i",u"ý":"y",u"ß":"ss",u"æ":"ae",u"œ":"oe",u"’":"'",u"‘":"'"}

DIG = [(u"sch",u"ش"),(u"tch",u"تش"),(u"ch",u"تش"),(u"sh",u"ش"),(u"th",u"ث"),(u"ph",u"ف"),
       (u"kh",u"خ"),(u"gh",u"غ"),(u"qu",u"كو"),(u"ck",u"ك"),(u"gn",u"ني"),(u"dj",u"ج"),
       (u"ts",u"تس"),(u"tz",u"تس"),(u"ll",u"ل"),(u"rr",u"ر"),(u"ss",u"س"),(u"tt",u"ت"),
       (u"nn",u"ن"),(u"mm",u"م"),(u"bb",u"ب"),(u"dd",u"د"),(u"ff",u"ف"),(u"pp",u"ب"),
       (u"zz",u"ز"),(u"cc",u"ك"),(u"gg",u"غ"),(u"aa",u"ا"),(u"ee",u"ي"),(u"oo",u"و"),(u"ou",u"و")]

ONE = {u"a":u"ا",u"b":u"ب",u"c":u"ك",u"d":u"د",u"e":u"ي",u"f":u"ف",u"g":u"غ",u"h":u"ه",
       u"i":u"ي",u"j":u"ج",u"k":u"ك",u"l":u"ل",u"m":u"م",u"n":u"ن",u"o":u"و",u"p":u"ب",
       u"q":u"ق",u"r":u"ر",u"s":u"س",u"t":u"ت",u"u":u"و",u"v":u"ف",u"w":u"و",u"x":u"كس",
       u"y":u"ي",u"z":u"ز"}

KEEP = {u"ع":u"ع",u"ح":u"ح",u"ط":u"ط",u"ص":u"ص",u"ض":u"ض",u"ق":u"ق"}


def _word(w):
    w = w.lower()
    for k, v in ACC.items():
        w = w.replace(k, v)
    w = w.replace(u"'", u"").replace(u"-", u" ")
    out, i = [], 0
    while i < len(w):
        for src, dst in DIG:
            if w.startswith(src, i):
                out.append(dst)
                i += len(src)
                break
        else:
            ch = w[i]
            out.append(ONE.get(ch, u""))
            i += 1
    s = u"".join(out)
    if w[:1] in (u"e", u"i") and s[:1] == u"ي":
        s = u"إ" + s[1:]
    s = re.sub(u"^ا+(?=[^ا])", u"ا", s)
    s = re.sub(u"(.)\\1{2,}", u"\\1", s)
    s = s.replace(u"هه", u"ه")
    if not s:
        return u""
    return s[0].upper() + s[1:] if False else s


def ar(name):
    if not name:
        return u""
    parts = [p for p in re.split(u"[\\s]+", name.strip()) if p]
    out = []
    for p in parts:
        if re.search(u"[\\u0600-\\u06FF]", p):
            out.append(p)
            continue
        out.append(_word(p))
    return u" ".join(x for x in out if x)
