/*
 * Coding on a Qualcite site.
 *
 * A site's pages are read-only on a disk. When the site's own program is showing them (siteserve.py,
 * started by Open-site in the site's folder), site.js says so, and this script then offers plain
 * coding: on an interview's page, select words and click a code, or click a highlight to see, note
 * or remove its codes; on the Codebook page, add, rename, describe, move, merge and delete codes.
 * Every change goes to that program at the page's own address, which writes it into the project
 * file; the .qdpx file follows. Nothing is asked of any other address, and from a disk this script
 * does nothing at all.
 */
(function () {
  'use strict';
  var root = document.documentElement.getAttribute('data-root') || '';
  var panel = document.getElementById('coding');
  var tx = document.getElementById('tx');
  var book = document.getElementById('codebook-edit');
  var S = null;                                   /* what the site's program said: codes, coder */

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function cp(s) { return Array.from(s).length; }
  function ask(what) {
    return fetch(root + '_qualcite/' + what, { credentials: 'same-origin', cache: 'no-store' }).then(function (r) {
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || 'Not done.'); return j; });
    });
  }
  function send(what, body) {
    return fetch(root + '_qualcite/' + what, { method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-From-Site': '1' }, body: JSON.stringify(body || {}) }).then(function (r) {
      return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || 'Not done.'); return j; });
    });
  }
  function twice(button, label, go) {             /* a change that cannot be undone is clicked twice */
    var armed = false, was = button.textContent;
    button.addEventListener('click', function () {
      if (!armed) {
        armed = true; button.textContent = label;
        setTimeout(function () { armed = false; button.textContent = was; }, 4000);
        return;
      }
      armed = false; button.textContent = was; go();
    });
  }
  function codeOptions(select, none, skip) {
    select.textContent = '';
    if (none) { var o = el('option', '', none); o.value = ''; select.appendChild(o); }
    S.codes.forEach(function (c) {
      if (skip && skip(c)) return;
      var op = el('option', '', new Array(c.depth + 1).join('  ') + c.name);
      op.value = c.id; op.title = c.path;
      select.appendChild(op);
    });
  }

  function begin(st) {
    S = st;
    var note = document.getElementById('qc-note');
    if (st.stale && note) {
      note.textContent = 'You are seeing the project as it is now. The pages kept in this site\'s folder, which are what is read when the site is opened straight from index.html, are older.';
      var b = el('button', '', 'Write the pages to the folder');
      b.type = 'button';
      b.onclick = function () {
        b.disabled = true; b.textContent = 'Writing…';
        send('write').then(function () { location.reload(); }, function (e) { b.disabled = false; b.textContent = e.message; });
      };
      note.appendChild(b);
      note.hidden = false;
    }
    if (panel && tx) interview();
    if (book) codebook();
  }
  if (window.QualciteSite) begin(window.QualciteSite);
  else document.addEventListener('qualcite-site', function (e) { begin(e.detail); });

  /* ---------- an interview's page: code a passage ---------- */
  function interview() {
    var sid = panel.getAttribute('data-source');
    var sel = null, codings = [], picked = [], filter = '';
    document.body.classList.add('qc-codes');
    panel.hidden = false;

    function bodyOf(node) {
      var e = node && node.nodeType === 1 ? node : node && node.parentNode;
      return e && e.closest ? e.closest('.body[data-o]') : null;
    }
    /* Where a point in the page is in the interview's text, counted as the project counts it. */
    function place(node, off, isEnd) {
      var body = bodyOf(node);
      if (body) {
        var r = document.createRange();
        r.selectNodeContents(body);
        r.setEnd(node, off);
        return +body.getAttribute('data-o') + cp(r.toString());
      }
      var e = node && node.nodeType === 1 ? node : node && node.parentNode;
      var turn = e && e.closest ? e.closest('.turn') : null;
      if (!turn || !tx.contains(turn)) return null;
      var own = turn.querySelector('.body[data-o]');
      if (isEnd && turn.previousElementSibling) {       /* ended on a speaker's name: stop at the turn before */
        var prev = turn.previousElementSibling.querySelector('.body[data-o]');
        if (prev) return +prev.getAttribute('data-o') + cp(prev.textContent);
      }
      return own ? +own.getAttribute('data-o') : null;
    }
    function textBetween(a, z) {                       /* the words of a passage, read from the page */
      var out = '';
      Array.prototype.forEach.call(tx.querySelectorAll('.body[data-o]'), function (b) {
        var o = +b.getAttribute('data-o'), chars = Array.from(b.textContent);
        if (o + chars.length <= a || o >= z) return;
        out += (out ? ' ' : '') + chars.slice(Math.max(0, a - o), Math.max(0, z - o)).join('');
      });
      return out;
    }
    function taken() {
      var s = window.getSelection();
      if (!s || s.isCollapsed || !s.rangeCount) return;
      var r = s.getRangeAt(0);
      if (!tx.contains(r.startContainer) && !tx.contains(r.endContainer)) return;
      var a = place(r.startContainer, r.startOffset, false), z = place(r.endContainer, r.endOffset, true);
      if (a === null || z === null || z <= a) return;
      var words = textBetween(a, z);
      var lead = words.length - words.replace(/^\s+/, '').length, tail = words.length - words.replace(/\s+$/, '').length;
      a += cp(words.slice(0, lead)); z -= cp(words.slice(words.length - tail));
      if (z <= a) return;
      sel = { start: a, end: z, text: words.trim() };
      picked = [];
      draw();
    }
    tx.addEventListener('mouseup', function () { setTimeout(taken, 0); });
    tx.addEventListener('keyup', function (e) { if (e.shiftKey) taken(); });
    tx.addEventListener('click', function (e) {
      var m = e.target.closest ? e.target.closest('mark[data-ids]') : null;
      var s = window.getSelection();
      if (!m || (s && !s.isCollapsed)) return;
      var ids = m.getAttribute('data-ids').split(' ');
      ask('source/' + encodeURIComponent(sid)).then(function (r) {      /* as the project has them now */
        codings = r.codings;
        picked = codings.filter(function (c) { return ids.indexOf(c.id) >= 0; });
        sel = null;
        draw();
      }).catch(failed);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { sel = null; picked = []; var s = window.getSelection(); if (s) s.removeAllRanges(); draw(); }
    });

    function say(text, ok) { var m = panel.querySelector('.cd-msg'); if (m) { m.textContent = text || ''; m.className = 'cd-msg' + (ok ? ' ok' : ''); } }
    function failed(e) { say(e.message); }
    /* After a change: the same page, made again from the project, gives each turn its highlights. */
    function refresh(message) {
      return fetch(location.pathname, { credentials: 'same-origin', cache: 'no-store' }).then(function (r) { return r.text(); }).then(function (html) {
        var doc = new DOMParser().parseFromString(html, 'text/html');
        Array.prototype.forEach.call(doc.querySelectorAll('#tx .turn'), function (t) {
          var mine = t.id ? document.getElementById(t.id) : null, nb = t.querySelector('.body');
          if (mine && nb && mine.querySelector('.body')) mine.querySelector('.body').innerHTML = nb.innerHTML;
        });
        ['.side .sidebar', '.legend', 'p.lede'].forEach(function (q) {
          var a = document.querySelector(q), b = doc.querySelector(q);
          if (a && b) a.innerHTML = b.innerHTML;
        });
        return Promise.all([ask('state'), ask('source/' + encodeURIComponent(sid))]);
      }).then(function (both) {
        S = both[0]; codings = both[1].codings;
        if (picked.length) {
          var ids = picked.map(function (c) { return c.id; });
          picked = codings.filter(function (c) { return ids.indexOf(c.id) >= 0; });
        }
        draw();
        say(message || '', true);
      });
    }
    function apply(codeId) {
      if (!sel) return;
      var note = (panel.querySelector('#cd-note') || {}).value || '';
      send('coding', { source: sid, start: sel.start, end: sel.end, codes: [codeId], note: note }).then(function (r) {
        return refresh(r.added ? 'Coded.' : 'That passage already has that code.');
      }).catch(failed);
    }

    function draw() {
      Array.prototype.forEach.call(tx.querySelectorAll('mark.picked'), function (m) { m.classList.remove('picked'); });
      picked.forEach(function (c) {
        Array.prototype.forEach.call(tx.querySelectorAll('mark[data-ids]'), function (m) {
          if (m.getAttribute('data-ids').split(' ').indexOf(c.id) >= 0) m.classList.add('picked');
        });
      });
      panel.textContent = '';
      panel.appendChild(el('h3', '', 'Coding'));
      panel.appendChild(el('p', 'hint', sel ? 'Click a code to apply it to the selected words. Esc clears the selection.'
        : 'Select words in the transcript, then click a code. Click a highlight to see its codes. Coding is recorded under your name as coder: ' + S.coder + '.'));
      if (sel) {
        panel.appendChild(el('div', 'quote', sel.text.length > 400 ? sel.text.slice(0, 400) + '…' : sel.text));
        var note = el('input'); note.type = 'text'; note.id = 'cd-note'; note.placeholder = 'A note on this coding (optional)';
        panel.appendChild(note);
      }
      var f = el('input'); f.type = 'text'; f.placeholder = 'Find a code'; f.value = filter; f.id = 'cd-filter';
      f.oninput = function () { filter = f.value; list(); };
      panel.appendChild(f);
      var ul = el('ul', 'cd-codes'); panel.appendChild(ul);
      function list() {
        ul.textContent = '';
        var q = filter.trim().toLowerCase();
        S.codes.forEach(function (c) {
          if (q && c.path.toLowerCase().indexOf(q) < 0) return;
          var li = el('li'), b = el('button'); b.type = 'button'; b.title = c.description || c.path;
          b.setAttribute('data-code', c.id);
          b.style.paddingLeft = (8 + (q ? 0 : c.depth * 14)) + 'px';
          var sw = el('span', 'swatch'); sw.style.background = c.color;
          b.appendChild(sw); b.appendChild(el('span', '', q ? c.path : c.name)); b.appendChild(el('span', 'n', String(c.count)));
          if (sel) b.onclick = function () { apply(c.id); }; else b.disabled = true;
          li.appendChild(b); ul.appendChild(li);
        });
        if (!ul.firstChild) ul.appendChild(el('li', 'empty', S.codes.length ? 'No code matches.' : 'No codes yet. Add one below.'));
      }
      list();
      /* a code that does not exist yet */
      var row = el('div', 'cd-row'), name = el('input'), under = el('select'), add = el('button', '', sel ? 'Add and apply' : 'Add');
      name.type = 'text'; name.placeholder = 'New code'; name.id = 'cd-new';
      codeOptions(under, '(top level)'); under.title = 'What the new code sits under';
      add.type = 'button'; add.id = 'cd-add';
      add.onclick = function () {
        if (!name.value.trim()) { say('Give the new code a name.'); return; }
        send('code', { name: name.value, parent: under.value || null }).then(function (r) {
          if (sel) return send('coding', { source: sid, start: sel.start, end: sel.end, codes: [r.id], note: (panel.querySelector('#cd-note') || {}).value || '' });
        }).then(function () { return refresh('Code added.'); }).catch(failed);
      };
      row.appendChild(name); row.appendChild(add);
      panel.appendChild(row); panel.appendChild(under);
      /* the codes on a highlight that was clicked */
      if (picked.length) {
        var box = el('div', 'cd-picked');
        box.appendChild(el('h3', '', 'On this passage'));
        picked.forEach(function (c) {
          var one = el('div', 'cd-one');
          var head = el('div'), sw = el('span', 'swatch'); sw.style.background = c.color;
          head.appendChild(sw); head.appendChild(document.createTextNode(' ' + c.path));
          one.appendChild(head);
          one.appendChild(el('div', 'who', 'coded by ' + (c.user || 'unknown')));
          var r2 = el('div', 'cd-row'), n = el('input'), save = el('button', '', 'Save note'), rm = el('button', 'danger', 'Remove');
          n.type = 'text'; n.value = c.note || ''; n.placeholder = 'Note';
          save.type = 'button'; rm.type = 'button';
          save.onclick = function () { send('coding/update', { id: c.id, note: n.value }).then(function () { return refresh('Note saved.'); }).catch(failed); };
          rm.onclick = function () { send('coding/delete', { ids: [c.id] }).then(function () { return refresh('Coding removed.'); }).catch(failed); };
          r2.appendChild(n); r2.appendChild(save); r2.appendChild(rm);
          one.appendChild(r2);
          box.appendChild(one);
        });
        panel.appendChild(box);
      }
      panel.appendChild(el('div', 'cd-msg'));
    }
    draw();
    ask('source/' + encodeURIComponent(sid)).then(function (r) { codings = r.codings; }).catch(failed);
  }

  /* ---------- the Codebook page: keep the codebook ---------- */
  function codebook() {
    book.hidden = false;
    var current = '';
    function say(text, ok) { var m = book.querySelector('.cd-msg'); if (m) { m.textContent = text || ''; m.className = 'cd-msg' + (ok ? ' ok' : ''); } }
    function failed(e) { say(e.message); }
    function done() { location.reload(); }          /* the page is made again from the project */
    function field(label, input) { var w = el('div'); w.appendChild(el('label', '', label)); w.appendChild(input); return w; }
    function draw() {
      book.textContent = '';
      book.appendChild(el('h3', '', 'Edit the codebook'));
      book.appendChild(el('p', 'hint', 'Changes are written to the project straight away, and the .qdpx file follows.'));
      /* a new code */
      var nn = el('input'), np = el('select'), nd = el('input'), nb = el('button', 'primary', 'Add code');
      nn.type = 'text'; nn.id = 'cb-new'; nd.type = 'text'; nb.type = 'button'; nb.id = 'cb-add';
      codeOptions(np, '(top level)');
      book.appendChild(field('New code', nn)); book.appendChild(field('Sits under', np)); book.appendChild(field('Description (what belongs in it)', nd));
      nb.onclick = function () {
        if (!nn.value.trim()) { say('Give the new code a name.'); return; }
        send('code', { name: nn.value, parent: np.value || null, description: nd.value }).then(done, failed);
      };
      book.appendChild(nb);
      if (S.codes.length) {
        /* an existing code */
        var pick = el('select'); pick.id = 'cb-pick';
        codeOptions(pick, 'Choose a code to change…'); pick.value = current;
        pick.onchange = function () { current = pick.value; draw(); };
        var wrap = el('div', 'cd-picked'); wrap.appendChild(field('Change a code', pick)); book.appendChild(wrap);
        var c = S.codes.filter(function (x) { return x.id === current; })[0];
        if (c) {
          var name = el('input'), desc = el('textarea'), parent = el('select'), col = el('input'), own = el('input'), save = el('button', 'primary', 'Save');
          name.type = 'text'; name.value = c.name; name.id = 'cb-name'; desc.value = c.description; desc.id = 'cb-desc';
          var below = {};                              /* a code cannot be moved under itself */
          (function mark(id) { below[id] = 1; S.codes.forEach(function (x) { if (x.parent === id && !below[x.id]) mark(x.id); }); })(c.id);
          codeOptions(parent, '(top level)', function (x) { return below[x.id]; }); parent.value = c.parent || '';
          col.type = 'color'; col.value = /^#[0-9a-f]{6}$/i.test(c.own_color) ? c.own_color : (/^#[0-9a-f]{6}$/i.test(c.color) ? c.color : '#e5e7eb');
          own.type = 'checkbox'; own.checked = !!c.own_color;
          var crow = el('div', 'cd-row'), lab = el('label'); lab.style.margin = '0';
          lab.appendChild(own); lab.appendChild(document.createTextNode(' a colour of its own (otherwise it takes the colour of the code above it)'));
          crow.appendChild(col); crow.appendChild(lab);
          save.type = 'button'; save.id = 'cb-save';
          save.onclick = function () {
            send('code/update', { id: c.id, name: name.value, description: desc.value, parent: parent.value || null, color: own.checked ? col.value : null }).then(done, failed);
          };
          wrap.appendChild(field('Name', name)); wrap.appendChild(field('Description', desc)); wrap.appendChild(field('Sits under', parent));
          wrap.appendChild(crow); wrap.appendChild(save);
          var into = el('select'), merge = el('button', '', 'Merge'), del = el('button', 'danger', 'Delete this code');
          codeOptions(into, 'Merge into…', function (x) { return below[x.id]; });
          merge.type = 'button'; del.type = 'button'; del.id = 'cb-del';
          twice(merge, 'Click again to merge: this cannot be undone', function () {
            if (!into.value) { say('Choose the code to merge into.'); return; }
            send('code/merge', { from: c.id, into: into.value }).then(done, failed);
          });
          twice(del, 'Click again to delete it, its sub-codes and their codings', function () {
            send('code/delete', { id: c.id }).then(done, failed);
          });
          var mrow = el('div', 'cd-row'); mrow.style.marginTop = '10px'; mrow.appendChild(into); mrow.appendChild(merge);
          wrap.appendChild(mrow); wrap.appendChild(del);
        }
      }
      book.appendChild(el('div', 'cd-msg'));
    }
    draw();
  }
})();
