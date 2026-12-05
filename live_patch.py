# -*- coding: utf-8 -*-
"""Post-build live-score patch for goalzy.kw4s.com.

Writes site/assets/live-rows.js and adds a deferred script tag before </body>
on every built page that contains a match row, so scores and minutes refresh
in the browser (ESPN public JSON) instead of waiting for the next 3-hour build.

Idempotent and safe: never raises, so a build can never fail because of it.
"""
import hashlib
import io
import os
import re
import sys

TAG = '<script src="/assets/live-rows.js?v=__V__" defer></script>'

JS = r"""(function () {
  var G = window.GZ || {}, LG = G.leagues || {};
  var EN = window.GZ_LANG === "en";
  var LIVE = EN ? "Live" : "\u0645\u0628\u0627\u0634\u0631";
  var DONE = EN ? "FT" : "\u0627\u0646\u062a\u0647\u062a";
  var timer = null, started = false;

  function norm(s) { return (s || "").toLowerCase().replace(/[^a-z0-9]/g, ""); }
  function codeFor(name) {
    if (!name) return null;
    name = name.replace(/\s+/g, " ").trim();
    for (var c in LG) {
      var l = LG[c] || {};
      if (l.ar === name || l.en === name || l.slug === name) return c;
    }
    return null;
  }
  function slugOf(a) {
    if (!a) return null;
    var m = (a.getAttribute("href") || "").match(/\/teams\/([^\/?#]+)/);
    return m ? norm(m[1]) : null;
  }
  function teamSlug(t) {
    var lk = ((t && t.links) || []).filter(function (x) {
      return (x.rel || []).indexOf("clubhouse") >= 0;
    })[0];
    if (!lk) return null;
    var m = (lk.href || "").match(/\/id\/\d+\/([^\/?#]+)/);
    return m ? norm(m[1]) : null;
  }
  function cairoDate(off) {
    var d = new Date(Date.now() + (off || 0) * 864e5);
    try {
      return new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit" }).format(d).replace(/-/g, "");
    } catch (e) { return ""; }
  }
  function mins(clock) {
    var m = (clock || "").match(/(\d+)(?:\s*\+\s*(\d+))?/);
    if (!m) return "";
    return (parseInt(m[1], 10) + (m[2] ? parseInt(m[2], 10) : 0)) + "'";
  }
  function fmtTime(iso) {
    try {
      return new Date(iso).toLocaleTimeString(EN ? "en-US" : "ar-EG", { timeZone: "Africa/Cairo", hour: "numeric", minute: "2-digit" });
    } catch (e) { return ""; }
  }
  function leagueOf(row) {
    var sec = row.closest ? row.closest("section.mleague, .panel") : null;
    if (!sec) {
      var p = row.parentNode;
      while (p && p !== document.body && !(p.querySelector && p.querySelector(".lh"))) p = p.parentNode;
      sec = (p && p !== document.body) ? p : null;
    }
    if (!sec) return null;
    var lh = sec.querySelector(".lh"), txt = null;
    if (lh) txt = lh.childNodes[0] ? lh.childNodes[0].nodeValue : lh.textContent;
    if (!txt) { var h = sec.querySelector("h2, h3"); txt = h ? h.textContent : null; }
    return codeFor(txt);
  }
  function collect() {
    var out = [];
    [].forEach.call(document.querySelectorAll(".match"), function (row) {
      var home = row.querySelector("a.team.home"), away = row.querySelector("a.team.away");
      var sc = row.querySelector(".score .n"), st = row.querySelector(".score .st");
      if (!home || !away || !sc || !st) return;
      out.push({ row: row, hs: slugOf(home), as: slugOf(away), sc: sc, st: st, code: leagueOf(row) });
    });
    return out;
  }
  function apply(list, code, data) {
    var map = {};
    ((data && data.events) || []).forEach(function (ev) {
      var c = (ev.competitions || [{}])[0] || {}, cs = c.competitors || [];
      var h = cs.filter(function (x) { return x.homeAway === "home"; })[0];
      var a = cs.filter(function (x) { return x.homeAway === "away"; })[0];
      if (!h || !a) return;
      var st = (ev.status || {}).type || {};
      var rec = {
        hs: h.score, as: a.score, state: st.state || "pre",
        clock: (ev.status || {}).displayClock || "", date: ev.date, completed: !!st.completed
      };
      var hk = teamSlug(h.team), ak = teamSlug(a.team);
      if (hk && ak) map[hk + "|" + ak] = rec;
      if (hk) map["h:" + hk] = rec;
      if (ak) map["a:" + ak] = rec;
    });
    var live = 0;
    list.forEach(function (r) {
      if (r.code !== code) return;
      var e = map[r.hs + "|" + r.as] || map["h:" + r.hs] || map["a:" + r.as];
      if (!e) return;
      var txt = e.hs + " - " + e.as;
      if (r.sc.textContent.trim() !== txt) r.sc.textContent = txt;
      var label = "", isLive = false;
      if (e.state === "in") { label = LIVE + " " + mins(e.clock); isLive = true; live++; }
      else if (e.state === "post" || e.completed) { label = DONE; }
      else { label = fmtTime(e.date); }
      if (label && r.st.textContent.trim() !== label) r.st.textContent = label;
      var has = (" " + r.st.className + " ").indexOf(" live ") >= 0;
      if (isLive && !has) r.st.className = (r.st.className + " live").trim();
      if (!isLive && has) r.st.className = r.st.className.replace(/(^|\s)live(\s|$)/g, " ").trim();
      r.row.setAttribute("data-live", e.state);
    });
    return live;
  }
  function stamp() {
    var s = document.getElementById("live-stamp");
    if (!s) return;
    try {
      s.textContent = (EN ? "Last updated: " : "\u0622\u062e\u0631 \u062a\u062d\u062f\u064a\u062b: ") +
        new Date().toLocaleTimeString(EN ? "en-US" : "ar-EG", { timeZone: "Africa/Cairo", hour: "numeric", minute: "2-digit", second: "2-digit" });
    } catch (e) {}
  }
  function tick() {
    if (document.hidden) return;
    var list = collect();
    if (!list.length) return;
    var codes = {}, anyLive = false, anyOpen = false;
    list.forEach(function (r) {
      if (r.code) codes[r.code] = 1;
      var has = (" " + r.st.className + " ").indexOf(" live ") >= 0;
      if (has || r.row.getAttribute("data-live") === "in") anyLive = true;
      if (!r.row.getAttribute("data-live") || r.row.getAttribute("data-live") === "pre") anyOpen = true;
    });
    if (!anyLive && !anyOpen && timer) { clearInterval(timer); timer = null; }
    var day = cairoDate(0), prev = cairoDate(-1);
    Object.keys(codes).forEach(function (code) {
      var base = "https://site.api.espn.com/apis/site/v2/sports/soccer/" + code + "/scoreboard?dates=";
      var urls = [base + day];
      if (anyLive) urls.push(base + prev);
      urls.forEach(function (u) {
        fetch(u, { cache: "no-store" })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (d) { if (d && apply(list, code, d)) stamp(); })
          .catch(function () {});
      });
    });
  }
  function start() {
    if (started) return;
    started = true;
    tick();
    timer = setInterval(tick, 25000);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
"""


def main():
    site = "site"
    if not os.path.isdir(site):
        print("live_patch: site/ not found, skipped")
        return
    assets = os.path.join(site, "assets")
    if not os.path.isdir(assets):
        print("live_patch: site/assets not found, skipped")
        return
    out = os.path.join(assets, "live-rows.js")
    with io.open(out, "w", encoding="utf-8") as f:
        f.write(JS)
    ver = hashlib.sha1(JS.encode("utf-8")).hexdigest()[:8]
    tag = TAG.replace("__V__", ver)
    pages = 0
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            try:
                with io.open(p, encoding="utf-8") as f:
                    s = f.read()
            except Exception:
                continue
            if "live-rows.js" in s or "</body>" not in s:
                continue
            if 'class="match"' not in s and 'id="lv-match"' not in s and 'id="live-root"' not in s:
                continue
            with io.open(p, "w", encoding="utf-8") as f:
                f.write(s.replace("</body>", tag + "\n</body>", 1))
            pages += 1
    print("live_patch: live-rows.js written, injected into %d pages" % pages)


try:
    main()
except Exception as exc:
    print("live_patch: skipped (%s)" % exc)
    sys.exit(0)
