# -*- coding: utf-8 -*-
"""SEO patch applied at build time on goalzy.kw4s.com.

Changes on the Arabic homepage only:
  * adds a real <h1> with the target phrase (the news headline becomes <h2>)
  * rewrites the homepage <title> and meta description
  * adds the CSS the new blocks need

Safe by design: every edit needs its anchor exactly once, otherwise that edit is
skipped and reported. Never raises, so a build can never fail because of this file.
"""
import io
import sys

H1_BLOCK = (
    '<div class="home-head"><h1>\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0627\u0644\u064a\u0648\u0645 \u0648\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0627\u0644\u0645\u0628\u0627\u0634\u0631\u0629 \u0648\u062a\u0631\u062a\u064a\u0628 \u0627\u0644\u062f\u0648\u0631\u064a\u0627\u062a</h1>'
    '<p>\u0645\u0648\u0627\u0639\u064a\u062f \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0628\u062a\u0648\u0642\u064a\u062a \u0627\u0644\u0642\u0627\u0647\u0631\u0629\u060c \u0627\u0644\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0634\u0631\u0629\u060c \u062a\u0631\u062a\u064a\u0628 \u0627\u0644\u062f\u0648\u0631\u064a\u0627\u062a \u0648\u0627\u0644\u0647\u062f\u0627\u0641\u064a\u0646\u060c '
    '\u0648\u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u0643\u0631\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0648\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629 \u2014 \u062a\u064f\u062d\u062f\u064e\u0651\u062b \u062a\u0644\u0642\u0627\u0626\u064a\u064b\u0627 \u0643\u0644 \u062b\u0644\u0627\u062b \u0633\u0627\u0639\u0627\u062a.</p></div>\n'
)

REPS = [
    ("goalzy.py",
     '<h1>{esc(a["headline"])}</h1><p>{esc(a["dek"][:150])}</p></div></a>',
     '<h2>{esc(a["headline"])}</h2><p>{esc(a["dek"][:150])}</p></div></a>'),
    ("goalzy.py",
     "body = f'''{hero_html}",
     "body = f'''" + H1_BLOCK + "{hero_html}"),
    ("goalzy.py",
     'return page_html(f"Goalzy \u2014 \u062c\u0648\u0644\u0632\u064a | {SITE_TAGLINE}",',
     'return page_html("\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0627\u0644\u064a\u0648\u0645 \u0648\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0627\u0644\u0645\u0628\u0627\u0634\u0631\u0629 \u0648\u062a\u0631\u062a\u064a\u0628 \u0627\u0644\u062f\u0648\u0631\u064a\u0627\u062a | Goalzy \u062c\u0648\u0644\u0632\u064a",'),
    ("goalzy.py",
     '"\u062c\u0648\u0644\u0632\u064a: \u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u0631\u064a\u0627\u0636\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0648\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629\u060c \u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0648\u062c\u062f\u0627\u0648\u0644 \u0627\u0644\u062f\u0648\u0631\u064a\u0627\u062a\u060c \u062a\u064f\u062d\u062f\u064e\u0651\u062b \u0645\u0639 \u0643\u0644 \u0628\u0646\u0627\u0621 \u062c\u062f\u064a\u062f \u0644\u0644\u0645\u0648\u0642\u0639.",',
     '"\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0627\u0644\u064a\u0648\u0645 \u0628\u062a\u0648\u0642\u064a\u062a \u0627\u0644\u0642\u0627\u0647\u0631\u0629 \u0648\u0627\u0644\u0631\u064a\u0627\u0636: \u0645\u0648\u0627\u0639\u064a\u062f \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a \u0648\u0646\u062a\u0627\u0626\u062c\u0647\u0627 \u0627\u0644\u0645\u0628\u0627\u0634\u0631\u0629\u060c \u062a\u0631\u062a\u064a\u0628 \u0627\u0644\u062f\u0648\u0631\u064a\u0627\u062a '
     '\u0648\u0627\u0644\u0647\u062f\u0627\u0641\u064a\u0646\u060c \u0648\u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u0643\u0631\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0648\u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629. \u0645\u062c\u0627\u0646\u064a \u0648\u0628\u0644\u0627 \u0625\u0639\u0644\u0627\u0646\u0627\u062a\u060c \u0648\u064a\u064f\u062d\u062f\u064e\u0651\u062b \u062a\u0644\u0642\u0627\u0626\u064a\u064b\u0627 \u0643\u0644 3 \u0633\u0627\u0639\u0627\u062a.",'),
    ("assets/style.css",
     '.hero-main h1{font-size:25px;margin:6px 0 6px;line-height:1.5}',
     '.hero-main h1,.hero-main h2{font-size:25px;margin:6px 0 6px;line-height:1.5}\n'
     '.home-head{padding:16px 0 2px}'
     '.home-head h1{font-size:23px;line-height:1.55;margin:0 0 6px;font-weight:800}'
     '.home-head p{margin:0;color:var(--muted);font-size:13.5px;line-height:1.7}'
     '@media(max-width:640px){.home-head h1{font-size:19px}}'),
    ("assets/style.css",
     '  .hero-main h1{font-size:20px}',
     '  .hero-main h1,.hero-main h2{font-size:20px}'),
]


def main():
    done = 0
    for path, old, new in REPS:
        try:
            src = io.open(path, encoding="utf-8").read()
        except OSError as exc:
            print("seo_patch: cannot read %s (%s)" % (path, exc))
            continue
        if new in src:
            print("seo_patch: %s already patched" % path)
            continue
        count = src.count(old)
        if count != 1:
            print("seo_patch: SKIP %s (anchor found %d times)" % (path, count))
            continue
        io.open(path, "w", encoding="utf-8").write(src.replace(old, new))
        done += 1
        print("seo_patch: patched %s" % path)
    print("seo_patch: %d edit(s) applied" % done)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # never fail the build
        print("seo_patch: unexpected error: %r" % (exc,))
        sys.exit(0)
