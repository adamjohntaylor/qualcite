/*
 * Search engine for a Qualcite site: PDFSearch's query language, run in the browser over the
 * anonymised text in search/corpus.js, which app/sitebuild.py writes. Taken from the search
 * engine of the qdpx-to-website site builder (AnonTranscripts kit); see app/pipeline/README.md.
 *
 *   relationship young          implicit AND
 *   joy OR flourish*            OR, prefix wildcard
 *   risk NOT assessment         exclude units containing the second term
 *   "young people"              phrase
 *   middle w/5 leader*          unordered proximity: at most 5 words between them
 *   trust pre/5 staff           ordered proximity: "trust" first, then "staff"
 *   (joy OR hope) w/10 (staff OR "young people")
 *
 * Precedence, highest first: w/N, pre/N > NOT > AND (and implicit AND) > OR.
 *
 * PDFSearch matches within a PDF page; here the unit is a paragraph of the text (in a transcript, a
 * speaker turn) or, optionally, a whole document. Stemming is Porter's, as in FTS5's porter
 * tokenizer. Prefix wildcards match the word as written, in either mode.
 */
(function (root) {
  "use strict";

  // ------------------------------------------------------------------ errors
  function QueryError(msg) { this.message = msg; }
  QueryError.prototype = Object.create(Error.prototype);
  QueryError.prototype.name = "QueryError";

  // ------------------------------------------------------------------ Porter stemmer
  var porter = (function () {
    var step2 = { ational: "ate", tional: "tion", enci: "ence", anci: "ance", izer: "ize", bli: "ble",
      alli: "al", entli: "ent", eli: "e", ousli: "ous", ization: "ize", ation: "ate", ator: "ate",
      alism: "al", iveness: "ive", fulness: "ful", ousness: "ous", aliti: "al", iviti: "ive",
      biliti: "ble", logi: "log" };
    var step3 = { icate: "ic", ative: "", alize: "al", iciti: "ic", ical: "ic", ful: "", ness: "" };
    var c = "[^aeiou]", v = "[aeiouy]", C = c + "[^aeiouy]*", V = v + "[aeiou]*";
    var mgr0 = new RegExp("^(" + C + ")?" + V + C);
    var meq1 = new RegExp("^(" + C + ")?" + V + C + "(" + V + ")?$");
    var mgr1 = new RegExp("^(" + C + ")?" + V + C + V + C);
    var sv = new RegExp("^(" + C + ")?" + v);
    var cvc = new RegExp("^" + C + v + "[^aeiouwxy]$");
    var dbl = /([^aeiouylsz])\1$/;
    var s2 = /^(.+?)(ational|tional|enci|anci|izer|bli|alli|entli|eli|ousli|ization|ation|ator|alism|iveness|fulness|ousness|aliti|iviti|biliti|logi)$/;
    var s3 = /^(.+?)(icate|ative|alize|iciti|ical|ful|ness)$/;
    var s4 = /^(.+?)(al|ance|ence|er|ic|able|ible|ant|ement|ment|ent|ou|ism|ate|iti|ous|ive|ize)$/;
    var s4b = /^(.+?)(s|t)(ion)$/;
    return function (w) {
      if (w.length < 3) return w;
      var fp, stem, first = w.charAt(0);
      if (first === "y") w = "Y" + w.slice(1);
      if (/^(.+?)(ss|i)es$/.test(w)) w = w.replace(/^(.+?)(ss|i)es$/, "$1$2");
      else if (/^(.+?)([^s])s$/.test(w)) w = w.replace(/^(.+?)([^s])s$/, "$1$2");
      if ((fp = /^(.+?)eed$/.exec(w))) {
        if (mgr0.test(fp[1])) w = w.slice(0, -1);
      } else if ((fp = /^(.+?)(ed|ing)$/.exec(w))) {
        stem = fp[1];
        if (sv.test(stem)) {
          w = stem;
          if (/(at|bl|iz)$/.test(w)) w += "e";
          else if (dbl.test(w)) w = w.slice(0, -1);
          else if (cvc.test(w)) w += "e";
        }
      }
      if ((fp = /^(.+?)y$/.exec(w)) && sv.test(fp[1])) w = fp[1] + "i";
      if ((fp = s2.exec(w)) && mgr0.test(fp[1])) w = fp[1] + step2[fp[2]];
      if ((fp = s3.exec(w)) && mgr0.test(fp[1])) w = fp[1] + step3[fp[2]];
      if ((fp = s4.exec(w))) { if (mgr1.test(fp[1])) w = fp[1]; }
      else if ((fp = s4b.exec(w))) { stem = fp[1] + fp[2]; if (mgr1.test(stem)) w = stem; }
      if ((fp = /^(.+?)e$/.exec(w))) {
        stem = fp[1];
        if (mgr1.test(stem) || (meq1.test(stem) && !cvc.test(stem))) w = stem;
      }
      if (/ll$/.test(w) && mgr1.test(w)) w = w.slice(0, -1);
      if (first === "y") w = "y" + w.slice(1);
      return w;
    };
  })();

  // ------------------------------------------------------------------ tokenising
  // Letters and digits, with internal apostrophes kept (don't, school's); hyphens split words,
  // as in FTS5's unicode61, so "pre-service" is the phrase "pre service". Case and accents are
  // folded, and curly apostrophes straightened.
  var WORD_RE = /[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu;
  function norm(w) {
    return w.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/’/g, "'");
  }
  function stemKey(w) { return porter(w.replace(/'s$/, "").replace(/'/g, "")); }
  function words(s) { return (s.match(WORD_RE) || []).map(norm); }

  // ------------------------------------------------------------------ query parser (port of query.py)
  var TOKEN_RE = /(\()|(\))|("[^"]*")|((?:w|pre)\/\d+)(?![^\s()"])|(\b(?:AND|OR|NOT)\b)(?![^\s()"])|([^\s()"]+)/gi;

  function tokenize(q) {
    if ((q.match(/"/g) || []).length % 2)
      throw new QueryError('unbalanced quotation marks: every phrase needs an opening and a closing "');
    var depth = 0, bare = q.replace(/"[^"]*"/g, " ");
    for (var i = 0; i < bare.length; i++) {
      if (bare[i] === "(") depth++;
      else if (bare[i] === ")" && --depth < 0) throw new QueryError("a closing parenthesis has no matching opening one");
    }
    if (depth) throw new QueryError("missing closing parenthesis");
    var out = [], m;
    TOKEN_RE.lastIndex = 0;
    while ((m = TOKEN_RE.exec(q)) !== null) {
      if (m[1]) out.push(["lparen", "("]);
      else if (m[2]) out.push(["rparen", ")"]);
      else if (m[3]) out.push(["phrase", m[3]]);
      else if (m[4]) { var p = m[4].toLowerCase().split("/"); out.push([p[0], parseInt(p[1], 10)]); }
      else if (m[5]) out.push(["op", m[5].toUpperCase()]);
      else out.push(["term", m[6]]);
    }
    return out;
  }

  function parse(query) {
    var toks = tokenize(query), i = 0;
    function peek() { return toks[i] || [null, null]; }
    function take() { return toks[i++] || [null, null]; }
    function is(kind, text) { var t = peek(); return t[0] === kind && (text === undefined || t[1] === text); }

    function parseOr() {
      var left = parseAnd();
      while (is("op", "OR")) { take(); left = { t: "or", l: left, r: parseAnd() }; }
      return left;
    }
    function parseAnd() {
      var left = notCheck();
      for (;;) {
        if (is("op", "AND")) { take(); left = { t: "and", l: left, r: notCheck() }; }
        else if (is("op", "NOT")) { take(); left = { t: "not", l: left, r: notCheck() }; }
        else if (is("lparen") || is("phrase") || is("term")) left = { t: "and", l: left, r: notCheck() };
        else return left;
      }
    }
    function notCheck() {
      if (is("op", "NOT")) throw new QueryError("NOT must follow a term, e.g.  risk NOT assessment");
      return parseProx();
    }
    function followedByProx() {
      var j = i, depth = 0;
      while (j < toks.length) {
        if (toks[j][0] === "lparen") depth++;
        else if (toks[j][0] === "rparen") depth--;
        j++;
        if (depth <= 0) break;
      }
      return j < toks.length && (toks[j][0] === "w" || toks[j][0] === "pre");
    }
    function parseProx() {
      var first = operand(followedByProx());
      if (!(is("w") || is("pre"))) return first;
      var ops = [first], kinds = [], dists = [];
      while (is("w") || is("pre")) {
        var t = take(); kinds.push(t[0]); dists.push(t[1]);
        ops.push(operand(true));
      }
      if (kinds.some(function (k) { return k !== kinds[0]; }))
        throw new QueryError("do not mix w/ and pre/ in one chain; use parentheses");
      return { t: "prox", ops: ops, n: Math.max.apply(null, dists), ordered: kinds[0] === "pre" };
    }
    function operand(inProx) {
      var t = take(), kind = t[0], text = t[1];
      if (kind === "phrase") {
        var ws = text.slice(1, -1).split(/\s+/).filter(Boolean);
        if (!ws.length) throw new QueryError("empty phrase");
        return atom(ws, true);
      }
      if (kind === "term") return atom([text], false);
      if (kind === "lparen") {
        if (inProx) return flatGroup();
        var inner = parseOr();
        if (take()[0] !== "rparen") throw new QueryError("missing closing parenthesis");
        return inner;
      }
      if (kind === null) {
        var prev = toks[i - 2] || [null, null];
        if (prev[0] === "op") throw new QueryError("the query ends with " + prev[1] + "; add a term after it");
        if (prev[0] === "w" || prev[0] === "pre")
          throw new QueryError("the query ends with " + prev[0] + "/" + prev[1] + "; add the term that should follow");
        throw new QueryError("query ends unexpectedly");
      }
      if (kind === "op") throw new QueryError(text + " must come between two terms, e.g.  joy " + text + " hope");
      if (kind === "w" || kind === "pre")
        throw new QueryError(kind + "/" + text + " must come between two terms, e.g.  joy " + kind + "/" + text + " staff");
      if (kind === "rparen") throw new QueryError("empty parentheses, or a ) where a term was expected");
      throw new QueryError("unexpected " + text);
    }
    function flatGroup() {
      var alts = [];
      for (;;) {
        if (!(is("phrase") || is("term")))
          throw new QueryError("a group used with w/ or pre/ may only contain terms or phrases joined by OR");
        alts.push(operand(true));
        var t = take();
        if (t[0] === "rparen") return { t: "group", alts: alts };
        if (!(t[0] === "op" && t[1] === "OR"))
          throw new QueryError("a group used with w/ or pre/ may only contain terms or phrases joined by OR");
      }
    }
    // A term or phrase becomes a sequence of index words; "pre-service" is two of them.
    function atom(raw, phrase) {
      var seq = [];
      raw.forEach(function (r, k) {
        var prefix = /\*$/.test(r), ws = words(r.replace(/\*+$/, ""));
        if (!ws.length) {
          if (prefix && !r.replace(/\*+/g, "")) throw new QueryError("a bare * is not a valid search term");
          return;   // punctuation only, e.g. a stray dash in a phrase
        }
        ws.forEach(function (w, j) { seq.push({ w: w, prefix: prefix && j === ws.length - 1 }); });
      });
      if (!seq.length) throw new QueryError("“" + raw.join(" ") + "” contains no searchable word");
      return { t: "atom", seq: seq, phrase: phrase || seq.length > 1,
        label: (phrase ? '"' : "") + raw.join(" ") + (phrase ? '"' : "") };
    }

    if (!toks.length) throw new QueryError("empty query");
    var ast = parseOr();
    if (peek()[0] !== null) throw new QueryError("unexpected " + peek()[1]);
    return ast;
  }

  // ------------------------------------------------------------------ the index
  function build(blob, manifest) {
    var docs = manifest.docs.map(function (d, k) {
      var m = /(\d{4})(\d{2})(\d{2})/.exec(d.n), y = d.n.match(/(?:^|\D)((?:19|20)\d\d)(?!\d)/g);
      return { i: k, n: d.n, s: d.s, o: d.o, l: d.l, date: m ? m[1] + "-" + m[2] + "-" + m[3] : "",
        year: y ? parseInt(y[y.length - 1].replace(/\D/g, ""), 10) : (m ? parseInt(m[1], 10) : null), turns: [],
        label: d.label || "", researchers: d.r || [],     // optional manifest fields: a display name, researchers named in full
        g: d.g || "" };                                   // and the code of the document's group, when the project has groups
    });
    var turns = [];
    var vocab = [], vocabId = new Map(), rawId = new Map(), stemOf = [], stemWords = new Map();
    var cap = Math.max(1024, blob.length >> 2), nt = 0;
    var tw = new Int32Array(cap), tp = new Int32Array(cap), tl = new Int32Array(cap), tt = new Int32Array(cap);
    function grow() {
      cap *= 2;
      [tw, tp, tl, tt] = [tw, tp, tl, tt].map(function (a) { var b = new Int32Array(cap); b.set(a); return b; });
    }

    var TURN_RE = /^\[(\d\d:\d\d:\d\d(?:\.\d+)?)\]\s*([^\n]{1,160}?):\s/;
    docs.forEach(function (d) {
      var text = blob.slice(d.o, d.o + d.l), re = /\n[ \t]*\n/g, start = 0, m;
      var paras = [];
      while ((m = re.exec(text)) !== null) { paras.push([start, m.index]); start = m.index + m[0].length; }
      paras.push([start, text.length]);
      paras.forEach(function (p) {
        var raw = text.slice(p[0], p[1]);
        if (!raw.trim()) return;
        var lead = raw.length - raw.replace(/^\s+/, "").length, body = p[0] + lead;
        var tm = TURN_RE.exec(raw.slice(lead)), ts = "", label = "";
        if (tm) { ts = tm[1]; label = tm[2].trim(); body += tm[0].length; }
        var who = label.replace(/\s+-\s+\[.*$/, "").replace(/^\[(.*)\]$/, "$1");
        var t = { i: turns.length, d: d.i, ts: ts, label: label, who: who,
          researcher: /^\[?\s*(researcher|interviewer|moderator|facilitator)\b/i.test(label) ||
            d.researchers.indexOf(label.toLowerCase()) >= 0,   // the same rule as app/text.py
          a: d.o + body, b: d.o + p[1], t0: nt, t1: 0, no: d.turns.length + 1 };
        var seg = blob.slice(t.a, t.b), wm;
        WORD_RE.lastIndex = 0;
        while ((wm = WORD_RE.exec(seg)) !== null) {
          var id = rawId.get(wm[0]);       // each spelling is normalised once
          if (id === undefined) id = vocabId.get(norm(wm[0]));
          if (id === undefined) {
            var w = norm(wm[0]);
            id = vocab.length; vocabId.set(w, id); vocab.push(w);
            var sk = stemKey(w); stemOf.push(sk);
            if (!stemWords.has(sk)) stemWords.set(sk, []);
            stemWords.get(sk).push(id);
          }
          rawId.set(wm[0], id);
          if (nt === cap) grow();
          tw[nt] = id; tp[nt] = t.a + wm.index; tl[nt] = wm[0].length; tt[nt] = t.i; nt++;
        }
        t.t1 = nt;
        turns.push(t); d.turns.push(t.i);
      });
      // Pseudonyms: the non-researcher speakers, most frequent first.
      var counts = new Map();
      d.turns.forEach(function (ti) {
        var t = turns[ti];
        if (t.label && !t.researcher) counts.set(t.who, (counts.get(t.who) || 0) + 1);
      });
      d.who = Array.from(counts.entries()).sort(function (x, y) { return y[1] - x[1]; })
        .map(function (e) { return e[0]; });
      d.words = 0;
    });
    tw = tw.slice(0, nt); tp = tp.slice(0, nt); tl = tl.slice(0, nt); tt = tt.slice(0, nt);
    docs.forEach(function (d) {
      d.turns.forEach(function (ti) { d.words += turns[ti].t1 - turns[ti].t0; });
    });

    // ---- word matching
    var flagCache = new Map();
    function flags(w, prefix, mode) {
      var key = (prefix ? "p" : mode) + ":" + w;
      if (flagCache.has(key)) return flagCache.get(key);
      var f = new Uint8Array(vocab.length), i;
      if (prefix) { for (i = 0; i < vocab.length; i++) if (vocab[i].lastIndexOf(w, 0) === 0) f[i] = 1; }
      else if (mode === "stem") (stemWords.get(stemKey(w)) || []).forEach(function (id) { f[id] = 1; });
      else { i = vocabId.get(w); if (i !== undefined) f[i] = 1; }
      flagCache.set(key, f);
      return f;
    }

    // ---- one search
    function run(opts) {
      var ast = parse(opts.q);
      var withinAsts = (opts.within || []).map(parse);
      var mode = opts.mode === "exact" ? "exact" : "stem";
      var byDoc = opts.scope === "doc";
      var name = (opts.name || "").toLowerCase(), yf = opts.yearFrom || 0, yt = opts.yearTo || 0;
      var docOk = docs.map(function (d) {
        return (!opts.doc || d.s === opts.doc) && (!opts.group || d.g === opts.group) &&
          (!name || d.n.toLowerCase().indexOf(name) >= 0) &&
          (!yf || (d.year && d.year >= yf)) && (!yt || (d.year && d.year <= yt));
      });
      var turnOk = new Uint8Array(turns.length);
      turns.forEach(function (t) {
        turnOk[t.i] = docOk[t.d] && (opts.speakers === "r" ? t.researcher :
                                     opts.speakers === "p" ? !t.researcher : true) ? 1 : 0;
      });
      function unitOf(tok) { return byDoc ? turns[tt[tok]].d : tt[tok]; }

      var occCache = new Map();
      // Occurrences of an atom (or of any alternative of a group): Map unit -> [[firstToken, length], …]
      function occ(node) {
        if (node.t === "group") {
          var key = "g:" + node.alts.map(function (a) { return a.label; }).join("|");
          if (occCache.has(key)) return occCache.get(key);
          var merged = new Map();
          node.alts.forEach(function (a) {
            occ(a).forEach(function (list, u) { merged.set(u, (merged.get(u) || []).concat(list)); });
          });
          merged.forEach(function (list) { list.sort(function (x, y) { return x[0] - y[0]; }); });
          occCache.set(key, merged);
          return merged;
        }
        var k = "a:" + node.seq.map(function (s) { return s.w + (s.prefix ? "*" : ""); }).join(" ");
        if (occCache.has(k)) return occCache.get(k);
        var fs = node.seq.map(function (s) { return flags(s.w, s.prefix, mode); });
        var n = fs.length, out = new Map(), f0 = fs[0];
        for (var i = 0; i + n <= tw.length; i++) {
          if (!f0[tw[i]] || !turnOk[tt[i]]) continue;
          var ok = true, u = unitOf(i);
          for (var j = 1; j < n && ok; j++)
            ok = fs[j][tw[i + j]] === 1 && turnOk[tt[i + j]] === 1 && unitOf(i + j) === u;
          if (!ok) continue;
          if (!out.has(u)) out.set(u, []);
          out.get(u).push([i, n]);
        }
        occCache.set(k, out);
        return out;
      }

      var BUDGET = 50000;
      function prox(node, u) {
        var lists = [];
        for (var k = 0; k < node.ops.length; k++) {
          var l = occ(node.ops[k]).get(u);
          if (!l) return null;
          lists.push(l);
        }
        var N = node.n, spans = [], budget = BUDGET;
        if (node.ordered) {        // each operand starts after the previous one ends, within N words
          var chains = lists[0].map(function (o) { return [o]; });
          for (k = 1; k < lists.length; k++) {
            var next = [];
            chains.forEach(function (c) {
              var last = c[c.length - 1], end = last[0] + last[1];
              lists[k].forEach(function (o) {
                if (o[0] >= end && o[0] - end <= N && budget-- > 0) next.push(c.concat([o]));
              });
            });
            chains = next;
            if (!chains.length) return null;
          }
          chains.forEach(function (c) { spans.push.apply(spans, c); });
        } else {                   // any order, no overlap, at most N words between them in all
          var maxLen = lists.map(function (l) { return Math.max.apply(null, l.map(function (o) { return o[1]; })); });
          var rest = []; for (k = lists.length - 1, rest[lists.length] = 0; k >= 0; k--) rest[k] = rest[k + 1] + maxLen[k];
          (function rec(k, chosen, lo, hi, len) {
            if (budget-- <= 0) return;
            if (k === lists.length) {
              var s = chosen.slice().sort(function (x, y) { return x[0] - y[0]; }), gap = 0;
              for (var j = 1; j < s.length; j++) {
                var g = s[j][0] - (s[j - 1][0] + s[j - 1][1]);
                if (g < 0) return;
                gap += g;
              }
              if (gap <= N) spans.push.apply(spans, chosen);
              return;
            }
            lists[k].forEach(function (o) {
              var nlo = Math.min(lo, o[0]), nhi = Math.max(hi, o[0] + o[1]);
              if (nhi - nlo - (len + o[1]) - rest[k + 1] > N) return;
              rec(k + 1, chosen.concat([o]), nlo, nhi, len + o[1]);
            });
          })(0, [], Infinity, -Infinity, 0);
          if (!spans.length) return null;
        }
        return spans;
      }

      // Exact evaluation of the AST on one unit: the spans that make it match, or null.
      function evaluate(node, u) {
        var l, r;
        switch (node.t) {
          case "atom": case "group": return occ(node).get(u) || null;
          case "prox": return prox(node, u);
          case "and": l = evaluate(node.l, u); if (!l) return null; r = evaluate(node.r, u); return r ? l.concat(r) : null;
          case "or": l = evaluate(node.l, u); r = evaluate(node.r, u); return l || r ? (l || []).concat(r || []) : null;
          case "not": l = evaluate(node.l, u); if (!l) return null; return evaluate(node.r, u) ? null : l;
        }
        return null;
      }

      function units() {
        if (byDoc) return docs.filter(function (d) { return docOk[d.i]; }).map(function (d) { return d.i; });
        return turns.filter(function (t) { return turnOk[t.i]; }).map(function (t) { return t.i; });
      }
      function docOfUnit(u) { return byDoc ? u : turns[u].d; }

      // "Search within": a document qualifies if every earlier query matched somewhere in it.
      var allowed = docs.map(function () { return true; });
      withinAsts.forEach(function (wa) {
        var hit = docs.map(function () { return false; });
        units().forEach(function (u) { if (evaluate(wa, u)) hit[docOfUnit(u)] = true; });
        allowed = allowed.map(function (a, k) { return a && hit[k]; });
      });

      var perDoc = new Map(), hitTurns = 0;
      units().forEach(function (u) {
        if (!allowed[docOfUnit(u)]) return;
        var spans = evaluate(ast, u);
        if (!spans) return;
        var byTurn = new Map();
        spans.forEach(function (s) {
          var ti = tt[s[0]];
          if (!byTurn.has(ti)) byTurn.set(ti, new Map());
          byTurn.get(ti).set(s[0] + ":" + s[1], s);
        });
        byTurn.forEach(function (set, ti) {
          var d = turns[ti].d;
          if (!perDoc.has(d)) perDoc.set(d, []);
          perDoc.get(d).push({ turn: ti, spans: Array.from(set.values()).sort(function (x, y) { return x[0] - y[0]; }) });
          hitTurns++;
        });
      });
      var result = [];
      perDoc.forEach(function (hits, d) {
        hits.sort(function (x, y) { return x.turn - y.turn; });
        var n = 0; hits.forEach(function (h) { n += h.spans.length; });
        result.push({ doc: docs[d], hits: hits, matches: n });
      });
      var sort = opts.sort || "rel";
      result.sort(function (x, y) {
        if (sort === "year") return (y.doc.year || 0) - (x.doc.year || 0) || y.hits.length - x.hits.length;
        if (sort === "year_asc") return (x.doc.year || 9999) - (y.doc.year || 9999) || y.hits.length - x.hits.length;
        if (sort === "date") return (y.doc.date).localeCompare(x.doc.date) || y.hits.length - x.hits.length;
        if (sort === "date_asc") return (x.doc.date).localeCompare(y.doc.date) || y.hits.length - x.hits.length;
        if (sort === "name") return x.doc.n.toLowerCase().localeCompare(y.doc.n.toLowerCase(), undefined, { numeric: true });
        return y.hits.length - x.hits.length || y.matches - x.matches || x.doc.i - y.doc.i;
      });
      return { docs: result, hitTurns: hitTurns, ast: ast };
    }

    return { docs: docs, turns: turns, blob: blob, tokPos: tp, tokLen: tl, tokTurn: tt,
      tokens: tw.length, vocab: vocab.length, run: run };
  }

  // A readable rendering of the parsed query (the counterpart of PDFSearch's "query as sent").
  function show(node) {
    switch (node.t) {
      case "atom": return node.seq.length > 1 ? '"' + node.seq.map(function (s) { return s.w + (s.prefix ? "*" : ""); }).join(" ") + '"'
                                              : node.seq[0].w + (node.seq[0].prefix ? "*" : "");
      case "group": return "(" + node.alts.map(show).join(" OR ") + ")";
      case "prox": return "(" + node.ops.map(show).join(" " + (node.ordered ? "pre/" : "w/") + node.n + " ") + ")";
      case "and": return "(" + show(node.l) + " AND " + show(node.r) + ")";
      case "or": return "(" + show(node.l) + " OR " + show(node.r) + ")";
      case "not": return "(" + show(node.l) + " NOT " + show(node.r) + ")";
    }
    return "";
  }

  var api = { build: build, parse: parse, show: show, porter: porter, QueryError: QueryError };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CorpusSearch = api;
})(this);
