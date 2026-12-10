#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Goalzy post-build: live scores on the match centre (/matches/ and /en/matches/).

The build is static, so the page shows the score as it was at build time. This
adds a small progressive-enhancement script: every 60 seconds it asks the same
public scoreboard endpoint the build uses (it sends Access-Control-Allow-Origin: *)
for the leagues shown on the page, and rewrites the score, the clock and the
status pill of the cards whose match id matches. Nothing else on the page moves,
and if the request fails the page simply stays as it was built.

Only cards that live inside a league block carrying an ESPN league code
(data-lg="ksa.1", "esp.1", "uefa.champions" ...) are touched; the Arab-league
blocks that come from another provider are left alone.
"""
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "site"

MARKER = "gz-live-scores"

SCRIPT_AR = """<script id="gz-live-scores">
(function () {
  var blocks = document.querySelectorAll('.mc-lg');
  var byCode = {};
  for (var i = 0; i < blocks.length; i++) {
    var code = blocks[i].getAttribute('data-lg') || '';
    if (!/^[a-z]{3}\\.[0-9]+$/.test(code) && code.indexOf('uefa.') !== 0) continue;
    var cards = blocks[i].querySelectorAll('a.mc-m[href]');
    for (var j = 0; j < cards.length; j++) {
      var m = (cards[j].getAttribute('href') || '').match(/-(\\d{5,})\\/?$/);
      if (!m) continue;
      byCode[code] = byCode[code] || {};
      byCode[code][m[1]] = cards[j];
    }
  }
  var codes = Object.keys(byCode);
  if (!codes.length) return;
  var stamp = document.createElement('div');
  stamp.className = 'meta';
  stamp.style.cssText = 'margin-top:10px;font-size:12px';
  stamp.textContent = 'النتائج تُحدَّث تلقائيًا كل دقيقة.';
  var host = document.querySelector('#mc') || document.querySelector('.mc-grid');
  if (host && host.parentNode) host.parentNode.insertBefore(stamp, host.nextSibling);

  function setText(el, txt) { if (el && el.textContent !== txt) el.textContent = txt; }

  function paint(card, ev) {
    var comp = (ev.competitions && ev.competitions[0]) || {};
    var cs = comp.competitors || [];
    var home = null, away = null;
    for (var k = 0; k < cs.length; k++) {
      if (cs[k].homeAway === 'home') home = cs[k];
      if (cs[k].homeAway === 'away') away = cs[k];
    }
    var st = (ev.status && ev.status.type) || {};
    var state = st.state || 'pre';
    var pill = card.querySelector('.mc-pill');
    var sc = card.querySelector('.mc-sc');
    var tm = card.querySelector('.mc-time');
    if (state === 'in') {
      var minute = (ev.status && ev.status.displayClock) ? ev.status.displayClock : '';
      if (pill) { setText(pill, 'مباشر' + (minute ? ' ' + minute : '')); pill.className = 'mc-pill in'; }
      if (sc && home && away) { setText(sc, (home.score || '0') + ' - ' + (away.score || '0')); sc.style.display = ''; }
      if (tm) tm.style.display = 'none';
    } else if (state === 'post') {
      if (pill) { setText(pill, 'انتهت'); pill.className = 'mc-pill post'; }
      if (sc && home && away) { setText(sc, (home.score || '0') + ' - ' + (away.score || '0')); sc.style.display = ''; }
      if (tm) tm.style.display = 'none';
    }
  }

  function tick() {
    codes.forEach(function (code) {
      fetch('https://site.api.espn.com/apis/site/v2/sports/soccer/' + code + '/scoreboard?limit=100', {cache: 'no-store'})
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (!d || !d.events) return;
          d.events.forEach(function (ev) {
            var card = byCode[code] && byCode[code][String(ev.id)];
            if (card) paint(card, ev);
          });
          var now = new Date();
          stamp.textContent = 'النتائج تُحدَّث تلقائيًا كل دقيقة. آخر تحديث ' +
            ('0' + now.getHours()).slice(-2) + ':' + ('0' + now.getMinutes()).slice(-2) + '.';
        })
        .catch(function () {});
    });
  }
  tick();
  setInterval(tick, 60000);
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) tick();
  });
})();
</script>
"""

SCRIPT_EN = SCRIPT_AR.replace("النتائج تُحدَّث تلقائيًا كل دقيقة. آخر تحديث ", "Scores refresh automatically every minute. Last update ") \
    .replace("النتائج تُحدَّث تلقائيًا كل دقيقة.", "Scores refresh automatically every minute.") \
    .replace("'مباشر' + (minute ? ' ' + minute : '')", "'Live' + (minute ? ' ' + minute : '')") \
    .replace("'انتهت'", "'FT'")


def patch(path, script):
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as fh:
        h = fh.read()
    if MARKER in h:
        return False
    if "</body>" not in h:
        return False
    h = h.replace("</body>", script + "</body>", 1)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(h)
    return True


def main():
    done = []
    for rel, script in (("matches/index.html", SCRIPT_AR),
                        (os.path.join("en", "matches", "index.html"), SCRIPT_EN)):
        p = os.path.join(ROOT, rel)
        if patch(p, script):
            done.append(rel)
    print("live_scores: patched %d page(s): %s" % (len(done), ", ".join(done) or "none"))


if __name__ == "__main__":
    main()
