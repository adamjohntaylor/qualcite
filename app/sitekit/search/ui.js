/*
 * Search page of a Qualcite site, modelled on PDFSearch. Taken from the qdpx-to-website site builder
 * (AnonTranscripts kit); see app/pipeline/README.md. search.html sets window.SEARCH_SITE before loading this file:
 *
 *   kind        "transcript" (units are speaker turns with timestamps) or "paper" (units are paragraphs)
 *   title       page-title suffix, e.g. "Search — Servant Leadership Corpus"
 *   doc, docs   what a document is called: "interview"/"interviews", "study"/"studies"
 *   recentKey   localStorage key for the recent searches
 *
 *   groups      optional: [{k, label, n}], the project's participant groups
 *
 * Optional form controls (present or not in the page): #sp speakers, #doc one document,
 * #fn file name contains, #yf / #yt year from / to, #gr one group.
 */
(function () {
  "use strict";
  var SITE = window.SEARCH_SITE, PAPER = SITE.kind === "paper";
  var UNIT = PAPER ? ["paragraph", "paragraphs"] : ["turn", "turns"];
  var $ = function (id) { return document.getElementById(id); };
  var ix = null, last = null, paneTurn = null, paneCtx = 2;
  var GROUPS = SITE.groups || [], groupName = {};
  GROUPS.forEach(function (g) { groupName[g.k] = g.k; });
  var hitMap = new Map();   // unit index -> spans of the current result

  function fmt(n) { return n.toLocaleString(); }
  function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function plural(n, one, many) { return fmt(n) + " " + (n === 1 ? one : (many || one + "s")); }
  function val(id) { var e = $(id); return e ? e.value.trim() : ""; }
  function setVal(id, v) { var e = $(id); if (e) e.value = v; }

  // ---------------------------------------------------------------- naming documents and units
  // A "label" in the manifest (site.json search.labels, or source_labels for papers) wins. Otherwise a
  // transcript is named by its non-researcher speakers, most frequent first, and anything else by its name.
  function docLabel(d) {
    if (d.label) return d.label;
    if (!PAPER && d.who.length) return d.who.join(", ");
    return d.n;
  }
  function docWhen(d) { return PAPER ? (d.year || "") : d.date; }
  function citeKey(d) { return PAPER ? d.n.replace(/^\d+\s+/, "") : d.n; }
  function stamp(t) { return PAPER ? "¶ " + t.no : (t.ts ? t.ts.replace(/\.\d+$/, "") : "—"); }
  // A hit links to its turn on the source page by the id app/sitebuild.py gives the turn, made from its
  // time. (Other texts fall back on a text fragment link: the first and last words of the paragraph.)
  function fragEnc(s) { return encodeURIComponent(s).replace(/-/g, "%2D").replace(/,/g, "%2C").replace(/&/g, "%26"); }
  function sourceLink(t) {
    var d = ix.docs[t.d], frag;
    if (!PAPER && t.ts) return "sources/" + encodeURIComponent(d.s) + ".html#ts-" + t.ts.replace(/[:.]/g, "-");
    {
      var w = ix.blob.slice(t.a, t.b).split(/\s+/).filter(Boolean);
      frag = w.length <= 12 ? fragEnc(w.join(" ")) : fragEnc(w.slice(0, 6).join(" ")) + "," + fragEnc(w.slice(-4).join(" "));
    }
    return "sources/" + encodeURIComponent(d.s) + ".html#:~:text=" + frag;
  }

  // ---------------------------------------------------------------- state <-> URL
  function readState() {
    var p = new URLSearchParams(location.search), yr = function (v) { v = parseInt(v, 10); return v >= 1000 && v <= 2999 ? v : 0; };
    return { q: (p.get("q") || "").trim(), mode: p.get("m") === "exact" ? "exact" : "stem",
      scope: p.get("sc") === "doc" ? "doc" : "turn", speakers: ["p", "r"].indexOf(p.get("sp")) >= 0 ? p.get("sp") : "all",
      doc: p.get("doc") || "", name: (p.get("fn") || "").trim(), yearFrom: yr(p.get("yf")), yearTo: yr(p.get("yt")),
      group: groupName.hasOwnProperty(p.get("g") || "") ? p.get("g") : "",
      sort: ["date", "date_asc", "year", "year_asc", "name"].indexOf(p.get("sort")) >= 0 ? p.get("sort") : "rel",
      within: p.getAll("w").filter(Boolean) };
  }
  function urlFor(s) {
    var p = new URLSearchParams();
    if (s.q) p.set("q", s.q);
    s.within.forEach(function (w) { p.append("w", w); });
    if (s.mode === "exact") p.set("m", "exact");
    if (s.scope === "doc") p.set("sc", "doc");
    if (s.speakers !== "all") p.set("sp", s.speakers);
    if (s.doc) p.set("doc", s.doc);
    if (s.group) p.set("g", s.group);
    if (s.name) p.set("fn", s.name);
    if (s.yearFrom) p.set("yf", s.yearFrom);
    if (s.yearTo) p.set("yt", s.yearTo);
    if (s.sort !== "rel") p.set("sort", s.sort);
    var qs = p.toString();
    return location.pathname + (qs ? "?" + qs : "");
  }
  function formState() {
    var s = readState(), yr = function (v) { v = parseInt(v, 10); return v >= 1000 && v <= 2999 ? v : 0; };
    return { q: val("q"), mode: val("m") || "stem", scope: val("sc") || "turn", speakers: val("sp") || "all",
      doc: val("doc"), name: val("fn"), yearFrom: yr(val("yf")), yearTo: yr(val("yt")), sort: val("sort") || "rel",
      group: val("gr"), within: s.within };
  }
  function fillForm(s) {
    setVal("q", s.q); setVal("m", s.mode); setVal("sc", s.scope); setVal("sp", s.speakers); setVal("doc", s.doc);
    setVal("fn", s.name); setVal("yf", s.yearFrom || ""); setVal("yt", s.yearTo || ""); setVal("sort", s.sort);
    setVal("gr", s.group || "");
  }
  function go(s) { history.pushState(null, "", urlFor(s)); render(); }

  // ---------------------------------------------------------------- recent searches (this browser only)
  function recentList() { try { return JSON.parse(localStorage.getItem(SITE.recentKey) || "[]"); } catch (e) { return []; } }
  function remember(s) {
    var url = urlFor(s), list = recentList().filter(function (r) { return r.url !== url; });
    list.unshift({ q: (s.within.length ? s.within.join(" › ") + " › " : "") + s.q, url: url });
    try { localStorage.setItem(SITE.recentKey, JSON.stringify(list.slice(0, 10))); } catch (e) {}
  }
  function showRecent() {
    var list = recentList(), sel = $("recent"), ul = $("recent-list");
    sel.length = 1; ul.innerHTML = "";
    list.forEach(function (r) {
      var o = document.createElement("option"); o.value = r.url; o.textContent = r.q; sel.appendChild(o);
      var li = document.createElement("li"), a = document.createElement("a");
      a.href = r.url; a.textContent = r.q; li.appendChild(a); ul.appendChild(li);
    });
    $("recent-none").hidden = list.length > 0;
  }

  // ---------------------------------------------------------------- text with highlights
  // Char range [a, b) of the corpus, HTML-escaped, with the given token spans marked.
  function marked(a, b, spans) {
    var ranges = (spans || []).map(function (s) {
      var e = s[0] + s[1] - 1;
      return [ix.tokPos[s[0]], ix.tokPos[e] + ix.tokLen[e]];
    }).filter(function (r) { return r[1] > a && r[0] < b; }).sort(function (x, y) { return x[0] - y[0]; });
    var out = "", cur = a, merged = [];
    ranges.forEach(function (r) {
      var m = merged[merged.length - 1];
      if (m && r[0] <= m[1]) m[1] = Math.max(m[1], r[1]); else merged.push([r[0], r[1]]);
    });
    merged.forEach(function (r) {
      var s = Math.max(r[0], a), e = Math.min(r[1], b);
      out += esc(ix.blob.slice(cur, s)) + "<mark>" + esc(ix.blob.slice(s, e)) + "</mark>";
      cur = e;
    });
    return out + esc(ix.blob.slice(cur, b));
  }
  // About 40 words around the first hit of a unit, like PDFSearch's snippets.
  function snippet(t, spans) {
    var n = t.t1 - t.t0, from = t.t0, to = t.t1;
    if (n > 60) {
      from = Math.max(t.t0, spans[0][0] - 15);
      to = Math.min(t.t1, from + 45);
      from = Math.max(t.t0, Math.min(from, to - 45));
    }
    var a = from === t.t0 ? t.a : ix.tokPos[from], b = to === t.t1 ? t.b : ix.tokPos[to - 1] + ix.tokLen[to - 1];
    var shown = spans.filter(function (s) { return s[0] >= from && s[0] < to; }).length;
    var html = (from > t.t0 ? "… " : "") + marked(a, b, spans).replace(/\s+/g, " ").trim() + (to < t.t1 ? " …" : "");
    if (spans.length > shown) html += '<span class="more">+' + (spans.length - shown) + " more in this " + UNIT[0] + "</span>";
    return html;
  }

  // ---------------------------------------------------------------- the recording, in the pane (Qualcite 3.2.0)
  // Shown by the site's own program, a turn's time in the pane is a button: the recording plays from
  // there, in the pane, without opening the interview. site.js asks the program and passes on its answer;
  // opened from the folder, or shown by anything else, there is no answer and the times stay plain text.
  var REC = null, playing = { slug: null, media: null, box: null };
  function recOf(d) { return REC && REC.by[d.s] && REC.by[d.s].state === "ok" ? REC.by[d.s] : null; }
  function secs(ts) { var p = String(ts).split(":"); return p.length === 3 ? (+p[0]) * 3600 + (+p[1]) * 60 + parseFloat(p[2]) : NaN; }
  function gotSite(st) {
    if (PAPER || !st || st.app !== "Qualcite" || !st.media) return;
    var by = {};
    Object.keys(st.sources || {}).forEach(function (id) {
      var v = st.sources[id];
      if (v.slug) by[v.slug] = { id: id, state: v.state, kind: v.kind };
    });
    REC = { media: st.media, by: by, files: st.files || null };    /* files: a read-only copy's own (3.4.0) */
    if (ix && paneTurn !== null) openPane(paneTurn, true);     // the pane was drawn before the answer came
  }
  if (window.QualciteBundle) gotSite(window.QualciteBundle);
  else if (window.QualciteSite) gotSite(window.QualciteSite);
  else document.addEventListener("qualcite-site", function (e) { gotSite(e.detail); });
  function stopPlaying() {
    if (playing.media) playing.media.pause();
    if (playing.box) playing.box.hidden = true;
    document.querySelectorAll("#pane-body .pt.now").forEach(function (p) { p.classList.remove("now"); });
  }
  function markNow() {
    var m = playing.media, at = null;
    if (!m || paneTurn === null || ix.docs[ix.turns[paneTurn].d].s !== playing.slug) return;
    document.querySelectorAll("#pane-body .pt-play").forEach(function (b) {
      if (parseFloat(b.getAttribute("data-t")) <= m.currentTime + 0.05) at = b.closest(".pt");
    });
    document.querySelectorAll("#pane-body .pt.now").forEach(function (p) { if (p !== at) p.classList.remove("now"); });
    if (at) at.classList.add("now");
  }
  function playFrom(ti) {
    var t = ix.turns[ti], d = ix.docs[t.d], rec = recOf(d), at = secs(t.ts);
    if (!rec || isNaN(at)) return;
    var tag = rec.kind === "audio" ? "audio" : "video", m = playing.media;
    if (!playing.box) {
      playing.box = document.createElement("div");
      playing.box.id = "pane-player";
      var heard = document.createElement("div");
      heard.className = "heard";
      heard.textContent = "Real names, in the text and in the recording. Check a passage against the recording before quoting it.";
      playing.box.appendChild(heard);
      $("pane").insertBefore(playing.box, $("pane-body"));
    }
    if (!m || m.tagName.toLowerCase() !== tag) {
      if (m) m.remove();
      m = playing.media = document.createElement(tag);
      m.controls = true; m.preload = "metadata";
      m.addEventListener("timeupdate", markNow);
      m.addEventListener("error", function () {
        var e = playing.box.querySelector(".err") || playing.box.appendChild(document.createElement("div"));
        e.className = "err";
        e.textContent = REC.files ? "The recording could not be opened. The copy may be incomplete: check that its media " +
          "folder was unzipped with the rest." : "The recording could not be opened. It may not be downloaded from OneDrive to this computer, or the " +
          "site may have been stopped and started again: close this tab and double-click Open-site in the site's folder.";
      });
      playing.box.insertBefore(m, playing.box.firstChild);
      playing.slug = null;
    }
    var old = playing.box.querySelector(".err"); if (old) old.remove();
    function go() { m.currentTime = at; var p = m.play(); if (p && p.catch) p.catch(function () {}); }
    if (playing.slug !== d.s) {
      playing.slug = d.s;
      m.src = (document.documentElement.getAttribute("data-root") || "") +
        (REC.files ? REC.files[rec.id] : REC.media + encodeURIComponent(rec.id));
      m.addEventListener("loadedmetadata", go, { once: true });
    } else if (m.readyState >= 1) go();
    else m.addEventListener("loadedmetadata", go, { once: true });
    playing.box.hidden = false;
  }
  document.addEventListener("keydown", function (e) {      // Ctrl+Space, as on an interview's page
    var m = playing.media;
    if (e.key === " " && e.ctrlKey && m && playing.box && !playing.box.hidden) { e.preventDefault(); if (m.paused) m.play(); else m.pause(); }
  });

  // ---------------------------------------------------------------- the pane
  function wide() { return window.matchMedia("(min-width:1100px)").matches; }
  function openPane(ti, keepCtx) {
    if (!keepCtx && ti !== paneTurn) paneCtx = 2;
    paneTurn = ti;
    var t = ix.turns[ti], d = ix.docs[t.d], list = d.turns, k = t.no - 1;
    var html = "", rec = recOf(d);
    if (playing.slug && playing.slug !== d.s) stopPlaying();   // another interview: its recording is not this one
    for (var j = Math.max(0, k - paneCtx); j <= Math.min(list.length - 1, k + paneCtx); j++) {
      var u = ix.turns[list[j]], at = rec && u.ts ? secs(u.ts) : NaN;
      html += '<div class="pt' + (u.i === ti ? " focus" : "") + '"><div class="pt-h">' +
        (isNaN(at) ? esc(stamp(u)) : '<button type="button" class="pt-play" data-ti="' + u.i + '" data-t="' + at +
          '" title="Play the recording from here">' + esc(stamp(u)) + "</button>") +
        (u.label ? ' · <span class="' + (u.researcher ? "res" : "") + '">' + esc(u.who) + "</span>" : "") + "</div>" +
        "<div>" + marked(u.a, u.b, hitMap.get(u.i)).replace(/\n/g, "<br>") + "</div></div>";
    }
    $("pane-body").innerHTML = html;
    $("pane-name").textContent = docLabel(d) + " · " + stamp(t);
    $("pane-name").title = d.n;
    $("pane-open").href = sourceLink(t);
    $("pane-open").hidden = $("pane-wider").hidden = false;
    $("pane").hidden = false;
    $("out").classList.add("with-pane");
    document.body.classList.toggle("pane-open", !wide());
    var f = $("pane-body").querySelector(".pt.focus"), body = $("pane-body");
    body.scrollTop = f.offsetTop - body.offsetTop - Math.max(0, (body.clientHeight - f.offsetHeight) / 2);
    document.querySelectorAll("li.hit.current").forEach(function (li) { li.classList.remove("current"); });
    var a = document.querySelector('li.hit .snip a[data-u="' + ti + '"]');
    if (a) a.closest("li.hit").classList.add("current");
    markNow();
  }
  // In the wide layout the pane stays put while there are results (PDFSearch 1.8.0); elsewhere it closes.
  function closePane(force) {
    paneTurn = null;
    stopPlaying();
    document.querySelectorAll("li.hit.current").forEach(function (li) { li.classList.remove("current"); });
    if (wide() && last && last.docs.length && !force) {
      $("pane-body").innerHTML = '<p class="pane-empty">Click a hit to read it in context.</p>';
      $("pane-name").textContent = ""; $("pane-open").hidden = $("pane-wider").hidden = true;
      return;
    }
    $("pane").hidden = true;
    $("out").classList.remove("with-pane");
    document.body.classList.remove("pane-open");
  }
  $("pane-close").addEventListener("click", function () { closePane(true); });
  $("pane-wider").addEventListener("click", function () { if (paneTurn !== null) { paneCtx += 4; openPane(paneTurn, true); } });

  // ---------------------------------------------------------------- results
  // A document's hit list is built the first time it is expanded, so a query hitting thousands of
  // paragraphs costs only the rows that are actually opened.
  function hitsHtml(dr) {
    return dr.hits.map(function (hh) {
      var t = ix.turns[hh.turn];
      return '<li class="hit"><span class="pg">' + esc(stamp(t)) + "</span>" +
        (PAPER ? "" : '<span class="who' + (t.researcher ? " res" : "") + '" title="' + esc(t.label) + '">' + esc(t.who || "—") + "</span>") +
        '<span class="snip"><a href="' + esc(sourceLink(t)) + '" data-u="' + t.i + '">' + snippet(t, hh.spans) + "</a></span></li>";
    }).join("");
  }
  function fill(details) {
    var ul = details.querySelector("ul.hits");
    if (ul && !ul.hasChildNodes()) ul.innerHTML = hitsHtml(last.docs[parseInt(details.getAttribute("data-k"), 10)]);
  }

  function render() {
    var s = readState();
    fillForm(s);
    $("err").hidden = true;
    $("results").innerHTML = "";
    hitMap = new Map(); last = null;
    showRecent();
    if (!s.q) {
      $("start").hidden = false;
      closePane(true);
      document.title = SITE.title;
      return;
    }
    $("start").hidden = true;
    document.title = s.q + " – " + SITE.title;
    var t0 = performance.now(), r;
    try { r = ix.run(s); }
    catch (e) {
      if (e.name !== "QueryError") throw e;
      $("err").textContent = "The query could not be read: " + e.message + ".";
      $("err").hidden = false;
      closePane(true);
      return;
    }
    var ms = Math.round(performance.now() - t0);
    last = r; last.state = s;
    remember(s); showRecent();
    r.docs.forEach(function (dr) { dr.hits.forEach(function (h) { hitMap.set(h.turn, h.spans); }); });

    var h = [];
    if (s.within.length) {
      var back = Object.assign({}, s, { q: s.within[s.within.length - 1], within: s.within.slice(0, -1) });
      h.push('<div class="within-trail">within results for ' + s.within.map(function (w) { return "<code>" + esc(w) + "</code>"; }).join(" › ") +
        '<a class="drop" href="' + esc(urlFor(back)) + '" title="Step back out to the previous results">× back out</a></div>');
    }
    h.push('<div class="summary"><strong>' + plural(r.hitTurns, "hit " + UNIT[0]) + " in " + plural(r.docs.length, SITE.doc, SITE.docs) + "</strong>");
    if (r.hitTurns) {
      h.push('<a href="#" id="csv" title="Download every hit ' + UNIT[0] + ' as a spreadsheet">Export CSV</a>' +
        '<a href="#" id="copy-names" title="Copy the names of these ' + SITE.docs + (PAPER ? " (your citation keys)" : "") +
        ' to the clipboard, comma-separated">copy source names</a>' +
        '<span class="toggle-all"><a href="#" data-all="1">expand all</a> · <a href="#" data-all="0">collapse all</a></span>');
    }
    h.push('<details class="fts"><summary title="How the query was read: operators, grouping and the words searched for">query as read</summary><code>' +
      esc(CorpusSearch.show(r.ast)) + '</code></details><span class="ms">' + ms + " ms</span>");
    if (r.docs.length > 1) {
      h.push('<form class="within" id="within" title="Run a new query over only these ' + r.docs.length + " " + SITE.docs + '">' +
        '<label>search within these results <input type="text" id="wq" spellcheck="false" autocomplete="off"></label>' +
        '<button type="submit">Go</button><button type="button" class="info small" data-dlg="withininfo" title="About searching within results" aria-label="About searching within results">i</button></form>');
    }
    h.push("</div>");
    var openAll = r.docs.length <= 12;   // a short list opens fully; a long one starts collapsed, as in PDFSearch
    r.docs.forEach(function (dr, k) {
      var d = dr.doc;
      h.push('<article class="doc"><details class="hits-wrap" data-k="' + k + '"' + (openAll ? " open" : "") + '><summary class="row" tabindex="0">' +
        '<span class="title" title="' + esc(d.n) + '"><a href="#" data-u="' + dr.hits[0].turn + '">' + esc(docLabel(d)) + "</a>" +
        (PAPER ? "" : '<span class="fname">' + esc(d.n) + "</span>") + "</span>" +
        '<span class="pp">' + (d.g && groupName[d.g] ? '<span class="group-tag">' + esc(groupName[d.g]) + "</span>" : "") +
        plural(d.turns.length, UNIT[0]) + " · " + plural(dr.hits.length, "hit " + UNIT[0]) + "</span>" +
        '<span class="date">' + esc(docWhen(d)) + '</span><span class="caret" title="Show or hide the hits"></span></summary>' +
        '<ul class="hits">' + (openAll ? hitsHtml(dr) : "") + "</ul></details></article>");
    });
    if (!r.docs.length) h.push('<p class="sx-status">Nothing matches. Try Stemming, a wildcard (<code>lead*</code>), a wider proximity, or fewer filters.</p>');
    $("results").innerHTML = h.join("");

    if (r.docs.length && wide()) openPane(r.docs[0].hits[0].turn);   // the persistent pane opens on the first hit
    else closePane(true);
  }

  // ---------------------------------------------------------------- CSV and file names
  function csvCell(v) { v = String(v); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
  function exportCsv() {
    var s = last.state, base = location.href.replace(/[?#].*$/, "").replace(/[^/]*$/, "");
    var rows = [PAPER ? ["study", "year", "paragraph", "text", "query", "link"]
                      : ["interview", "participant", "date", "timestamp", "speaker", "turn text", "query", "link"]];
    var q = (s.within.length ? s.within.join(" › ") + " › " : "") + s.q;
    last.docs.forEach(function (dr) {
      dr.hits.forEach(function (h) {
        var t = ix.turns[h.turn], text = ix.blob.slice(t.a, t.b).replace(/\s+/g, " ").trim(), link = base + sourceLink(t);
        rows.push(PAPER ? [dr.doc.n, dr.doc.year || "", t.no, text, q, link]
                        : [dr.doc.n, docLabel(dr.doc), dr.doc.date, t.ts, t.label, text, q, link]);
      });
    });
    var csv = "﻿" + rows.map(function (r) { return r.map(csvCell).join(","); }).join("\r\n");
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    a.download = "search-" + s.q.replace(/[^\w]+/g, "_").slice(0, 40) + ".csv";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }
  function copyNames(a) {
    var names = last.docs.map(function (dr) { return citeKey(dr.doc); }).join(", ");
    navigator.clipboard.writeText(names).then(function () {
      var t = a.textContent; a.textContent = "copied " + last.docs.length + " names";
      setTimeout(function () { a.textContent = t; }, 1800);
    }, function () { prompt("Copy the source names:", names); });
  }

  // ---------------------------------------------------------------- events
  $("sf").addEventListener("submit", function (e) { e.preventDefault(); if (ix) go(formState()); });
  ["m", "sc", "sp", "doc", "sort", "fn", "yf", "yt", "gr"].forEach(function (id) {
    if ($(id)) $(id).addEventListener("change", function () { if (ix && val("q")) go(formState()); });
  });
  $("recent").addEventListener("change", function () { if (this.value && ix) { history.pushState(null, "", this.value); render(); } });
  window.addEventListener("popstate", function () { if (ix) render(); });

  document.addEventListener("click", function (e) {
    var t = e.target;
    var dlg = t.closest("[data-dlg]");
    if (dlg) { $(dlg.getAttribute("data-dlg")).showModal(); return; }
    if (t.closest("dialog .close")) { t.closest("dialog").close(); return; }
    if (t.matches("dialog.syntax")) { t.close(); return; }   // a click on the backdrop
    var pb = t.closest(".pt-play");
    if (pb) { playFrom(parseInt(pb.getAttribute("data-ti"), 10)); return; }
    var a = t.closest("a");
    if (!a) return;
    if (a.hasAttribute("data-u")) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;      // a modified click opens the source page itself
      e.preventDefault(); e.stopPropagation(); openPane(parseInt(a.getAttribute("data-u"), 10)); return;
    }
    if (a.id === "csv") { e.preventDefault(); exportCsv(); return; }
    if (a.id === "copy-names") { e.preventDefault(); copyNames(a); return; }
    if (a.hasAttribute("data-all")) {
      e.preventDefault();
      var open = a.getAttribute("data-all") === "1";
      document.querySelectorAll("details.hits-wrap").forEach(function (d) { if (open) fill(d); d.open = open; });
      if (!open) closePane();
      return;
    }
    // Same-page links (examples, recent searches, back out, clear) run without a reload.
    if (ix && (a.closest(".chips, ul.recent, .within-trail") || a.id === "clear")) {
      e.preventDefault(); history.pushState(null, "", a.getAttribute("href")); render(); window.scrollTo(0, 0);
    }
  });
  document.addEventListener("submit", function (e) {
    if (e.target.id !== "within") return;
    e.preventDefault();
    var q = $("wq").value.trim(); if (!q) return;
    var s = last.state;
    go(Object.assign({}, s, { q: q, within: s.within.concat([s.q]) }));
  });
  document.addEventListener("toggle", function (e) {
    if (!e.target.matches("details.hits-wrap")) return;
    if (e.target.open) fill(e.target);
    else if (paneTurn !== null && e.target.querySelector('[data-u="' + paneTurn + '"]')) closePane();
  }, true);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !document.querySelector("dialog[open]") && paneTurn !== null) closePane(!wide());
  });

  // Keyboard navigation of the results (PDFSearch 1.7.0). With the focus on a hit or a document row:
  //   Down / Up   next / previous hit; past the last hit of a document, on to the next one: its first
  //               hit if it is expanded, otherwise its row (an expanded document's row is not a stop).
  //   Right       expands the current document (on an expanded row: moves to its first hit).
  //   Left        collapses it and puts the focus on its row.
  // Landing on a hit shows it in the pane after 120 ms, so the arrows work as a preview cursor; landing
  // on a collapsed row previews its first hit without unfolding it.
  (function () {
    var timer = null;
    function sequence() {
      var seq = [];
      document.querySelectorAll("article.doc details.hits-wrap").forEach(function (d) {
        seq.push({ el: d.querySelector("summary.row"), stop: !d.open });
        if (d.open) d.querySelectorAll("li.hit .snip a").forEach(function (a) { seq.push({ el: a, stop: true }); });
      });
      return seq;
    }
    function current(t) {
      if (!t || !t.closest) return null;
      var hit = t.closest("li.hit");
      return hit ? hit.querySelector(".snip a") : t.closest("details.hits-wrap > summary.row");
    }
    function reveal(el) {
      var r = el.getBoundingClientRect(), bottom = window.innerHeight, pad = 40, pane = $("pane");
      if (!pane.hidden && !wide()) bottom = Math.min(bottom, pane.getBoundingClientRect().top);
      if (r.bottom > bottom - pad) window.scrollBy(0, r.bottom - (bottom - pad));
      else if (r.top < pad) window.scrollBy(0, r.top - pad);
    }
    function land(el) {
      el.focus({ preventScroll: true }); reveal(el);
      clearTimeout(timer);
      var d = el.closest("details.hits-wrap");
      var a = el.matches("a") ? el : (!d.open ? d.querySelector("summary .title a") : null);
      if (a) timer = setTimeout(function () { openPane(parseInt(a.getAttribute("data-u"), 10)); reveal(el); }, 120);
    }
    document.addEventListener("keydown", function (e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      var step = { ArrowDown: 1, ArrowUp: -1, ArrowRight: 0, ArrowLeft: 0 };
      if (!(e.key in step)) return;
      var cur = current(e.target); if (!cur) return;
      var d = cur.closest("details.hits-wrap");
      e.preventDefault();
      if (e.key === "ArrowRight") {
        if (!d.open) { fill(d); d.open = true; }
        else if (cur.matches("summary")) land(d.querySelector("li.hit .snip a"));
        return;
      }
      if (e.key === "ArrowLeft") { d.open = false; d.querySelector("summary.row").focus(); return; }
      var seq = sequence(), i = seq.findIndex(function (x) { return x.el === cur; });
      for (var j = i + step[e.key]; j >= 0 && j < seq.length; j += step[e.key]) {
        if (seq[j].stop) { land(seq[j].el); return; }
      }
    });
  })();
  window.addEventListener("resize", function () {
    if (!$("pane").hidden) document.body.classList.toggle("pane-open", !wide());
  });

  // ---------------------------------------------------------------- load
  fillForm(readState());
  showRecent();
  // The text arrives as search/corpus.js, which sets window.SEARCH_DATA: a page opened as a file may
  // not ask for other files, and this way the search works from disk as well as through Qualcite.
  (window.SEARCH_DATA ? Promise.resolve([window.SEARCH_DATA.manifest, window.SEARCH_DATA.text])
    : Promise.reject(new Error("search/corpus.js is missing"))).then(function (out) {
    $("status").textContent = "Indexing " + plural(out[0].docs.length, SITE.doc, SITE.docs) + "…";
    setTimeout(function () {   // let the message paint before the build (about a second for a large corpus)
      var t0 = performance.now();
      ix = CorpusSearch.build(out[1], out[0]);
      if ($("doc")) ix.docs.forEach(function (d) {
        var o = document.createElement("option"); o.value = d.s; o.textContent = docLabel(d) + (docWhen(d) ? " (" + docWhen(d) + ")" : "");
        $("doc").appendChild(o);
      });
      $("status").textContent = plural(ix.docs.length, SITE.doc, SITE.docs) + " · " + plural(ix.turns.length, PAPER ? "paragraph" : "speaker turn") + " · " +
        fmt(ix.tokens) + " words indexed in " + Math.round(performance.now() - t0) + " ms";
      $("go").disabled = false;
      render();
    }, 30);
  }).catch(function (e) {
    $("status").textContent = "Could not load the corpus (" + e.message + "). Reload the page to try again.";
  });
})();
