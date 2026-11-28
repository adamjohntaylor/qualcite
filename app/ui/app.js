/* Qualcite interface. Plain JavaScript, no build step. */
(function () {
  'use strict';
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  var main = $('#main');
  var S = { pid: null, sum: null, track: 'anon' };
  try { S.track = localStorage.getItem('qc-track') || 'anon'; } catch (e) {}

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(msg, bad) {
    var t = $('#toast');
    t.textContent = msg; t.className = bad ? 'err' : ''; t.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(function () { t.hidden = true; }, bad ? 6000 : 2200);
  }
  function api(path, body) {
    var opt = body === undefined ? {} : {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Qualcite': '1' }, body: JSON.stringify(body)
    };
    return fetch(path, opt).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) throw new Error(j.error || r.statusText);
        return j;
      });
    }).catch(function (e) { toast(e.message, true); throw e; });
  }
  function P(path) { return '/api/p/' + S.pid + '/' + path; }
  function link(path) { return '#/p/' + S.pid + (path ? '/' + path : ''); }
  function clock(t) {
    t = Math.max(0, Math.floor(t));
    function z(n) { return (n < 10 ? '0' : '') + n; }
    return z(Math.floor(t / 3600)) + ':' + z(Math.floor(t / 60) % 60) + ':' + z(t % 60);
  }
  function loadSummary() {
    return api(P('summary')).then(function (s) {
      S.sum = s;
      S.codes = {};
      s.codes.forEach(function (c) { S.codes[c.id] = c; });
      return s;
    });
  }
  function codePath(id) {
    var parts = [], c = S.codes[id], guard = 0;
    while (c && guard++ < 20) { parts.unshift(c.name); c = S.codes[c.parent]; }
    return parts.join(' > ');
  }
  function children(parent) {
    return S.sum.codes.filter(function (c) { return (c.parent || null) === parent; })
      .sort(function (a, b) { return a.name.localeCompare(b.name); });
  }
  function codeOptions(selected, skip) {
    var out = '<option value="">(top level)</option>';
    (function walk(parent, depth) {
      children(parent).forEach(function (c) {
        if (c.id === skip) return;
        out += '<option value="' + c.id + '"' + (c.id === selected ? ' selected' : '') + '>' +
          new Array(depth + 1).join('&nbsp;&nbsp;') + esc(c.name) + '</option>';
        walk(c.id, depth + 1);
      });
    })(null, 0);
    return out;
  }

  /* ---------- folder and file picker ---------- */
  var TEXT_EXT = '.docx,.txt,.vtt';
  function browse(id, kind, ext) {
    return '<button type="button" class="browse" data-browse="' + id + '" data-kind="' + kind + '" data-ext="' + (ext || '') + '">Browse</button>';
  }
  function pick(opt, done) {
    var wantFile = opt.kind === 'file' || opt.kind === 'any', wantDir = opt.kind === 'dir' || opt.kind === 'any';
    var ov = document.createElement('div');
    ov.className = 'overlay';
    ov.innerHTML = '<div class="picker" role="dialog" aria-label="Choose"><h2>' +
      (opt.kind === 'file' ? 'Choose a file' : opt.kind === 'any' ? 'Choose a folder or a file' : 'Choose a folder') + '</h2>' +
      '<div class="row"><input type="text" class="pk-path" spellcheck="false"><button class="pk-up">Up</button></div>' +
      '<div class="pk-places"></div><div class="pk-list"></div><div class="pk-foot"><span class="muted small pk-note"></span>' +
      '<button class="pk-cancel">Cancel</button>' + (wantDir ? '<button class="primary pk-ok">Choose this folder</button>' : '') + '</div></div>';
    document.body.appendChild(ov);
    var cur = { path: '' };
    function close(value) {
      document.removeEventListener('keydown', onKey, true);
      ov.remove();
      if (value) { try { localStorage.setItem('qc-lastdir', cur.path); } catch (e) {} done(value); }
    }
    function onKey(e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } }
    document.addEventListener('keydown', onKey, true);
    function go(path) {
      api('/api/fs?path=' + encodeURIComponent(path || '') + '&ext=' + encodeURIComponent(wantFile ? (opt.ext || '') : ''))
        .then(function (r) {
          cur = r;
          $('.pk-path', ov).value = r.path;
          $('.pk-up', ov).disabled = r.parent === null;
          $('.pk-places', ov).innerHTML = r.places.map(function (p) {
            return '<button class="link" data-go="' + esc(p.path) + '">' + esc(p.name) + '</button>';
          }).join('');
          $('.pk-list', ov).innerHTML = (r.error ? '<p class="muted">' + esc(r.error) + '</p>' : '') +
            r.dirs.map(function (d) {
              return '<div class="pk-item dir" data-go="' + esc(d.path) + '"><span class="ico">&#9656;</span>' + esc(d.name) + '</div>';
            }).join('') + r.files.map(function (f) {
              return '<div class="pk-item file" data-file="' + esc(f.path) + '"><span class="ico">&#9643;</span>' + esc(f.name) + '</div>';
            }).join('') + (!r.error && !r.dirs.length && !r.files.length ? '<p class="muted">Nothing to show here.</p>' : '');
          $('.pk-list', ov).scrollTop = 0;
          var ok = $('.pk-ok', ov);
          if (ok) ok.disabled = !r.path;
          $('.pk-note', ov).textContent = wantFile && opt.ext ? 'Showing folders and ' + opt.ext.split(',').join(' ') + ' files' : '';
        });
    }
    ov.addEventListener('click', function (e) {
      if (e.target === ov || e.target.closest('.pk-cancel')) return close();
      if (e.target.closest('.pk-up')) return go(cur.parent || '');
      if (e.target.closest('.pk-ok')) return close(cur.path);
      var f = e.target.closest('[data-file]');
      if (f) return close(f.dataset.file);
      var g = e.target.closest('[data-go]');
      if (g) go(g.dataset.go);
    });
    $('.pk-path', ov).addEventListener('keydown', function (e) { if (e.key === 'Enter') go(this.value); });
    var start = opt.start;
    if (!start) { try { start = localStorage.getItem('qc-lastdir') || ''; } catch (e) { start = ''; } }
    if (!start && S.sum) start = S.sum.folder;
    go(start);
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-browse]');
    if (!b) return;
    var input = document.getElementById(b.dataset.browse);
    pick({ kind: b.dataset.kind, ext: b.dataset.ext, start: input.value.trim() }, function (path) {
      input.value = path;
      input.dispatchEvent(new Event('change'));
      input.focus();
    });
  });

  /* ---------- chrome ---------- */
  function chrome(active) {
    var nav = $('#nav'), tr = $('#track');
    if ($('#helplink')) $('#helplink').className = active === 'help' ? 'on' : '';
    if (!S.pid || !S.sum) { nav.innerHTML = ''; tr.hidden = true; $('#banner').hidden = true; document.body.classList.remove('ident'); return; }
    var hl = $('#helplink'); if (hl) hl.className = active === 'help' ? 'on' : '';
    var items = [['prepare', 'Prepare'], ['', 'Sources'], ['codes', 'Codebook'], ['search', 'Search'], ['ai', 'AI coding'],
      ['import', 'Import / export'], ['settings', 'Settings']];
    nav.innerHTML = '<span class="pname" title="' + esc(S.sum.folder) + '">' + esc(S.sum.name) + '</span>' +
      items.map(function (i) {
        return '<a href="' + link(i[0]) + '"' + (i[0] === active ? ' class="on"' : '') + '>' + i[1] + '</a>';
      }).join('');
    var hasIdent = S.sum.sources.some(function (s) { return s.ident; });
    var hasAnon = S.sum.sources.some(function (s) { return s.anon; });
    if (!hasIdent) S.track = 'anon';
    if (!hasAnon && hasIdent) S.track = 'ident';
    tr.hidden = false;
    $$('button', tr).forEach(function (b) {
      b.className = b.dataset.track === S.track ? 'on' : '';
      b.disabled = b.dataset.track === 'ident' ? !hasIdent : !hasAnon;
    });
    $('#banner').hidden = S.track !== 'ident';
    document.body.classList.toggle('ident', S.track === 'ident');
  }
  $('#track').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b || b.disabled) return;
    S.track = b.dataset.track;
    try { localStorage.setItem('qc-track', S.track); } catch (x) {}
    route();
  });

  /* ---------- home ---------- */
  function home() {
    S.pid = null; S.sum = null; chrome();
    api('/api/projects').then(function (r) {
      main.innerHTML = '<h1>Projects</h1><p class="lede">Qualcite ' + esc(r.version) +
        '. Everything stays on this computer.</p>' +
        (r.projects.length ? '<table><tr><th>Project</th><th>Folder</th><th></th></tr>' + r.projects.map(function (p) {
          return '<tr><td>' + (p.found ? '<a href="#/p/' + p.id + '"><b>' + esc(p.name) + '</b></a>' : esc(p.name) +
            ' <span class="pill">folder not found</span>') + '</td><td class="small muted">' + esc(p.folder) +
            '</td><td><button class="link" data-rm="' + p.id + '">remove from list</button></td></tr>';
        }).join('') + '</table>' : '<p class="muted">No projects yet.</p>') +
        '<div class="card"><h2 style="margin-top:0">Open or create a project</h2>' +
        '<p class="small muted">A project is a folder. Paste the path of an existing Qualcite project folder to open it, ' +
        'or of a new folder to create one (browse to where it should go, then add its name to the end of the path). ' +
        'Keep it with your research data, not inside the Qualcite program folder.</p>' +
        '<div class="row"><div><label>Folder path</label><input type="text" id="np-folder" placeholder="O:\\Research\\MyStudy\\Qualcite"></div>' + browse('np-folder', 'dir') +
        '<div><label>Name (for a new project)</label><input type="text" id="np-name"></div>' +
        '<button class="primary" id="np-go">Open</button></div></div>';
      $('#np-go').onclick = function () {
        var folder = $('#np-folder').value.trim();
        if (!folder) return toast('Paste a folder path first.', true);
        api('/api/projects', { folder: folder, name: $('#np-name').value.trim() || undefined })
          .then(function (j) { location.hash = '#/p/' + j.id; });
      };
      $$('[data-rm]').forEach(function (b) {
        b.onclick = function () {
          api('/api/projects/remove', { id: b.dataset.rm }).then(home);
        };
      });
    });
  }

  /* ---------- sources list ---------- */
  function sources() {
    chrome('');
    var s = S.sum, nCod = s.codes.reduce(function (a, c) { return a + c.count; }, 0);
    main.innerHTML = '<h1>' + esc(s.name) + '</h1><p class="lede">' + esc(s.folder) + '</p>' +
      '<div class="grid"><div class="stat"><b>' + s.sources.length + '</b>sources</div>' +
      '<div class="stat"><b>' + s.codes.length + '</b>codes</div><div class="stat"><b>' + nCod + '</b>codings</div>' +
      '<div class="stat"><b>' + (s.users.length || 0) + '</b>coders</div></div>' +
      (s.sources.length ? '<table><tr><th>Source</th><th>Text</th><th>Recording</th><th class="num">Codings</th></tr>' +
        s.sources.map(function (x) {
          var nm = S.track === 'ident' && x.ident_name ? x.ident_name : x.name;
          return '<tr><td><a href="' + link('s/' + x.id) + '"><b>' + esc(nm) + '</b></a></td><td>' +
            (x.anon ? '<span class="pill">anonymised</span>' : '') + (x.ident ? '<span class="pill">identifiable</span>' : '') +
            '</td><td>' + (x.media ? '<span class="pill">' + x.media + '</span>' : '<span class="muted small">none</span>') +
            '</td><td class="num">' + x.codings + '</td></tr>';
        }).join('') + '</table>'
        : '<p class="muted">No sources yet. Start from Zoom transcripts on the <a href="' + link('prepare') + '">Prepare</a> page, or bring in finished transcripts on the <a href="' + link('import') + '">Import / export</a> page.</p>');
  }

  /* ---------- source page ---------- */
  var V = null;   // state of the open source page
  function sourcePage(sid, q) {
    chrome('');
    V = { sid: sid, sel: null, picked: null, data: null, turnEls: [], media: null, filter: '', cur: -1 };
    main.innerHTML = '<div class="src"><div><h1 id="s-name"></h1><p class="lede" id="s-lede"></p>' +
      '<div class="transcript" id="tx"></div></div><aside class="side">' +
      '<div class="player" id="player" hidden></div><div class="box sel" id="selbox" hidden></div>' +
      '<div class="box"><h3>Codebook</h3><input type="search" id="cb-filter" placeholder="Filter codes">' +
      '<ul class="tree" id="cb-tree" style="margin-top:8px"></ul>' +
      '<div class="row" style="margin-top:10px"><input type="text" id="cb-new" placeholder="New code">' +
      '<select id="cb-parent"></select><button id="cb-add">Add</button></div></div></aside></div>';
    $('#cb-filter').oninput = function () { V.filter = this.value.toLowerCase(); drawTree(); };
    $('#cb-add').onclick = function () {
      var name = $('#cb-new').value.trim();
      if (!name) return;
      api(P('code'), { name: name, parent: $('#cb-parent').value || null }).then(function (j) {
        $('#cb-new').value = '';
        return loadSummary().then(function () { if (V.sel) return applyCodes([j.id]); drawTree(); });
      });
    };
    $('#tx').addEventListener('mouseup', function (e) { setTimeout(function () { onSelect(e); }, 0); });
    $('#tx').addEventListener('click', function (e) {
      var ts = e.target.closest('.ts');
      if (ts && V.media) { seek(parseFloat(ts.dataset.t), true); }
    });
    refreshSource().then(function () {
      setupPlayer();
      if (q.at) jumpTo(parseInt(q.at, 10), q.play === '1');
      if (q.t) { seek(parseFloat(q.t), false); }
    });
  }
  function refreshSource() {
    var keep = window.scrollY;
    return api(P('source/' + V.sid + '?track=' + S.track)).then(function (d) {
      V.data = d;
      $('#s-name').textContent = d.name;
      $('#s-lede').textContent = (d.track === 'ident' ? 'Identifiable text' : 'Anonymised text') + ' · ' +
        d.blocks.length + (d.transcript ? ' turns' : ' paragraphs') + ' · ' + d.codings.length + ' codings' +
        (S.track !== d.track ? ' · this source has no ' + (S.track === 'ident' ? 'identifiable' : 'anonymised') + ' text' : '');
      drawTranscript();
      drawTree();
      drawSel();
      window.scrollTo(0, keep);
    });
  }
  function drawTranscript() {
    var d = V.data, html = [];
    var cods = d.codings.slice().sort(function (a, b) { return a.start - b.start; });
    d.blocks.forEach(function (b, i) {
      var a = b.o, z = b.o + b.text.length;
      var here = cods.filter(function (c) { return c.start < z && c.end > a; });
      var cuts = [a, z];
      here.forEach(function (c) { if (c.start > a) cuts.push(c.start); if (c.end < z) cuts.push(c.end); });
      cuts = cuts.filter(function (v, k, arr) { return arr.indexOf(v) === k; }).sort(function (x, y) { return x - y; });
      var body = '';
      for (var k = 0; k < cuts.length - 1; k++) {
        var s = cuts[k], e = cuts[k + 1];
        var act = here.filter(function (c) { return c.start <= s && c.end >= e; });
        var txt = esc(b.text.slice(s - a, e - a));
        if (!act.length) { body += '<span data-o="' + s + '">' + txt + '</span>'; continue; }
        var codes = act.map(function (c) { return c.code; }).filter(function (v, n, arr) { return arr.indexOf(v) === n; });
        body += '<span class="c' + (codes.length > 1 ? ' multi' : '') + '" data-o="' + s + '" data-ids="' +
          act.map(function (c) { return c.id; }).join(' ') + '" data-codes="' + codes.join(' ') +
          '" style="background:' + ((S.codes[act[0].code] || {}).color || '#e5e7eb') + '" title="' +
          esc(codes.map(codePath).join('\n')) + '">' + txt + '</span>';
      }
      var cont = d.transcript && i > 0 && d.blocks[i - 1].speaker === b.speaker;
      html.push('<div class="turn' + (b.researcher ? ' r' : '') + (d.transcript ? '' : ' para') + (cont ? ' cont' : '') + '" data-i="' + i + '">' +
        (d.transcript ? '<div class="head"><span class="ts" data-t="' + b.t + '" title="Play from here">' + esc(b.ts) +
          '</span><span class="spk">' + esc(b.speaker) + '</span></div>' : '') +
        '<div class="body">' + body + '</div></div>');
    });
    $('#tx').innerHTML = html.join('');
    V.turnEls = $$('.turn', $('#tx'));
    V.cur = -1;
  }
  function drawTree() {
    var here = {};
    V.data.codings.forEach(function (c) { here[c.code] = (here[c.code] || 0) + 1; });
    function visible(c) {
      if (!V.filter) return true;
      if (c.name.toLowerCase().indexOf(V.filter) >= 0) return true;
      return children(c.id).some(visible);
    }
    function ul(parent) {
      var kids = children(parent).filter(visible);
      if (!kids.length) return '';
      return kids.map(function (c) {
        return '<li><div data-code="' + c.id + '" title="' + esc(c.description || '') + '"><span class="swatch" style="background:' +
          c.color + '"></span><span class="nm">' + esc(c.name) + '</span><span class="ct">' + (here[c.id] || '') +
          '</span><a class="go" href="' + link('c/' + c.id) + '" title="All passages for this code">open</a></div><ul>' +
          ul(c.id) + '</ul></li>';
      }).join('');
    }
    var tree = $('#cb-tree');
    tree.innerHTML = ul(null) || '<li class="muted small">No codes yet. Add one below.</li>';
    $('#cb-parent').innerHTML = codeOptions($('#cb-parent').value);
    $$('[data-code]', tree).forEach(function (row) {
      var id = row.dataset.code;
      $('.nm', row).onclick = function () {
        if (V.sel) return applyCodes([id]);
        V.only = V.only === id ? null : id;
        dimOthers();
      };
      row.onmouseenter = function () { hot(id, true); };
      row.onmouseleave = function () { hot(id, false); };
    });
    dimOthers();
  }
  function hot(id, on) {
    $$('#tx span.c').forEach(function (s) {
      if (s.dataset.codes.split(' ').indexOf(id) >= 0) s.classList.toggle('hot', on);
    });
  }
  function dimOthers() {
    $$('#tx span.c').forEach(function (s) {
      s.classList.toggle('dim', !!V.only && s.dataset.codes.split(' ').indexOf(V.only) < 0);
    });
    $$('#cb-tree [data-code]').forEach(function (r) { r.classList.toggle('on', r.dataset.code === V.only); });
  }
  function absPos(node, offset, range, last) {
    var el = node.nodeType === 3 ? node.parentNode : node;
    if (node.nodeType === 3 && el.dataset && el.dataset.o !== undefined && $('#tx').contains(el)) {
      return parseInt(el.dataset.o, 10) + offset;
    }
    var spans = $$('#tx span[data-o]').filter(function (s) { return range.intersectsNode(s); });
    if (!spans.length) return null;
    var s = last ? spans[spans.length - 1] : spans[0];
    return parseInt(s.dataset.o, 10) + (last ? s.textContent.length : 0);
  }
  function onSelect(e) {
    if (!V) return;
    var sel = window.getSelection();
    if (sel && !sel.isCollapsed && sel.rangeCount && $('#tx').contains(sel.anchorNode)) {
      var r = sel.getRangeAt(0);
      var a = absPos(r.startContainer, r.startOffset, r, false), b = absPos(r.endContainer, r.endOffset, r, true);
      var text = sel.toString();
      if (a !== null && b !== null && b > a && text.trim()) {
        a += text.length - text.replace(/^\s+/, '').length;
        b -= text.length - text.replace(/\s+$/, '').length;
        V.sel = { start: a, end: b, text: text.trim() };
        V.picked = null;
        return drawSel();
      }
    }
    var span = e.target.closest ? e.target.closest('span.c') : null;
    V.sel = null;
    V.picked = span ? span.dataset.ids.split(' ') : null;
    drawSel();
  }
  function drawSel() {
    var box = $('#selbox');
    if (V.sel) {
      box.hidden = false;
      box.innerHTML = '<h3>Selected passage</h3><q>' + esc(V.sel.text) + '</q>' +
        '<input type="text" id="sel-note" placeholder="Note (optional)">' +
        '<p class="small muted" style="margin:8px 0 0">Click a code below to code this passage, or add a new code.</p>';
      return;
    }
    if (V.picked) {
      var cs = V.data.codings.filter(function (c) { return V.picked.indexOf(c.id) >= 0; });
      if (cs.length) {
        box.hidden = false;
        box.innerHTML = '<h3>Coded here</h3>' + cs.map(function (c) {
          return '<div class="passage"><span class="swatch" style="background:' + ((S.codes[c.code] || {}).color) +
            '"></span> <a href="' + link('c/' + c.code) + '"><b>' + esc(codePath(c.code)) + '</b></a><br>' +
            '<span class="pill' + (/auto|\bAI\b/i.test(c.user) ? ' ai' : '') + '">' + esc(c.user) + '</span>' +
            '<button class="link" data-del="' + c.id + '">remove</button>' +
            '<input type="text" data-note="' + c.id + '" value="' + esc(c.note) + '" placeholder="Note" style="margin-top:5px"></div>';
        }).join('');
        $$('[data-del]', box).forEach(function (b) {
          b.onclick = function () {
            api(P('coding/delete'), { ids: [b.dataset.del] }).then(function () {
              V.picked = V.picked.filter(function (x) { return x !== b.dataset.del; });
              return loadSummary().then(refreshSource);
            });
          };
        });
        $$('[data-note]', box).forEach(function (i) {
          i.onchange = function () {
            api(P('coding/update'), { id: i.dataset.note, note: i.value }).then(function () {
              V.data.codings.forEach(function (c) { if (c.id === i.dataset.note) c.note = i.value; });
              toast('Note saved');
            });
          };
        });
        return;
      }
    }
    box.hidden = true;
  }
  function applyCodes(ids) {
    var note = $('#sel-note') ? $('#sel-note').value : '';
    return api(P('coding'), { source: V.sid, track: V.data.track, start: V.sel.start, end: V.sel.end, codes: ids, note: note })
      .then(function (j) {
        toast(j.added ? 'Coded: ' + ids.map(codePath).join(', ') : 'Already coded there');
        V.sel = null;
        window.getSelection().removeAllRanges();
        return loadSummary().then(refreshSource);
      });
  }
  function jumpTo(offset, play) {
    var blocks = V.data.blocks, i = 0;
    for (var k = 0; k < blocks.length; k++) { if (blocks[k].o <= offset) i = k; }
    var el = V.turnEls[i];
    if (!el) return;
    el.scrollIntoView({ block: 'center' });
    el.classList.add('flash');
    if (V.media && blocks[i].t != null) seek(blocks[i].t, !!play);
  }
  function setupPlayer() {
    var d = V.data, box = $('#player');
    if (!d.media || !d.transcript) { box.hidden = true; return; }
    box.hidden = false;
    var audio = d.media === 'audio';
    box.innerHTML = '<div class="bar"><span class="clock">00:00:00</span><label><input type="checkbox" id="pl-follow"> follow</label>' +
      '<select id="pl-rate"><option>0.75</option><option selected>1</option><option>1.25</option><option>1.5</option><option>2</option></select></div>';
    var m = document.createElement(audio ? 'audio' : 'video');
    m.controls = true; m.preload = 'metadata'; m.src = '/media/' + S.pid + '/' + V.sid;
    box.appendChild(m);
    V.media = m;
    var follow = $('#pl-follow'), rate = $('#pl-rate');
    try { follow.checked = localStorage.getItem('qc-follow') !== '0'; rate.value = localStorage.getItem('qc-rate') || '1'; } catch (e) {}
    m.playbackRate = parseFloat(rate.value) || 1;
    m.addEventListener('loadedmetadata', function () { m.playbackRate = parseFloat(rate.value) || 1; });
    follow.onchange = function () { try { localStorage.setItem('qc-follow', follow.checked ? '1' : '0'); } catch (e) {} };
    rate.onchange = function () { m.playbackRate = parseFloat(rate.value); try { localStorage.setItem('qc-rate', rate.value); } catch (e) {} };
    m.addEventListener('error', function () {
      if ($('.err', box)) return;
      var e = document.createElement('div');
      e.className = 'err';
      e.textContent = 'The recording could not be opened. Check its location on the Import page (a OneDrive file must be downloaded first).';
      box.appendChild(e);
    });
    m.addEventListener('timeupdate', function () {
      if (!V || V.media !== m) return;
      $('.clock', box).textContent = clock(m.currentTime);
      showTurn(turnAt(m.currentTime), !m.paused && follow.checked);
    });
  }
  function turnAt(t) {
    var b = V.data.blocks, lo = 0, hi = b.length - 1, at = -1;
    while (lo <= hi) { var mid = (lo + hi) >> 1; if (b[mid].t <= t + 0.05) { at = mid; lo = mid + 1; } else { hi = mid - 1; } }
    return at;
  }
  function showTurn(i, scroll) {
    if (i === V.cur) return;
    if (V.turnEls[V.cur]) V.turnEls[V.cur].classList.remove('now');
    V.cur = i;
    var el = V.turnEls[i];
    if (!el) return;
    el.classList.add('now');
    if (scroll && !V.sel) {
      var r = el.getBoundingClientRect();
      if (r.top < 90 || r.bottom > window.innerHeight * 0.7) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }
  function seek(t, play) {
    var m = V.media;
    if (!m) return;
    function go() {
      m.currentTime = t; showTurn(turnAt(t), false);
      if (play) { var p = m.play(); if (p && p.catch) p.catch(function () {}); }
    }
    if (m.readyState >= 1) go(); else m.addEventListener('loadedmetadata', go, { once: true });
  }

  /* ---------- codebook ---------- */
  function codebook() {
    chrome('codes');
    var picked = null;
    main.innerHTML = '<h1>Codebook</h1><p class="lede">' + S.sum.codes.length + ' codes. Select a code to edit it.</p>' +
      '<div class="two"><div><ul class="tree" id="ct"></ul><h2>Codes by source</h2><div id="mx" style="overflow:auto"></div></div>' +
      '<div><div class="box" id="ce"></div><div class="box" style="margin-top:12px"><h3>New code</h3>' +
      '<label>Name</label><input type="text" id="nc-name"><label>Under</label><select id="nc-parent"></select>' +
      '<label>Description</label><textarea id="nc-desc"></textarea>' +
      '<p><button class="primary" id="nc-go">Add code</button></p></div></div></div>';
    function total(id) {
      return S.codes[id].count + children(id).reduce(function (a, c) { return a + total(c.id); }, 0);
    }
    function ul(parent) {
      return children(parent).map(function (c) {
        var t = total(c.id);
        return '<li><div data-code="' + c.id + '"' + (c.id === picked ? ' class="on"' : '') + '><span class="swatch" style="background:' +
          c.color + '"></span><span class="nm">' + esc(c.name) + '</span><span class="ct">' + c.count +
          (t !== c.count ? ' (' + t + ')' : '') + '</span><a class="go" href="' + link('c/' + c.id) + '">passages</a></div><ul>' +
          ul(c.id) + '</ul></li>';
      }).join('');
    }
    function draw() {
      $('#ct').innerHTML = ul(null) || '<li class="muted">No codes yet.</li>';
      $('#nc-parent').innerHTML = codeOptions(picked);
      $$('#ct .nm').forEach(function (n) {
        n.onclick = function () { picked = n.parentNode.dataset.code; draw(); };
      });
      var c = S.codes[picked], ce = $('#ce');
      if (!c) { ce.innerHTML = '<p class="muted small" style="margin:0">No code selected.</p>'; return; }
      ce.innerHTML = '<h3>Edit code</h3><label>Name</label><input type="text" id="ec-name" value="' + esc(c.name) + '">' +
        '<label>Description: what belongs in this code</label><textarea id="ec-desc">' + esc(c.description) + '</textarea>' +
        '<label>Under</label><select id="ec-parent">' + codeOptions(c.parent, c.id) + '</select>' +
        '<label>Colour (sub-codes inherit it)</label><input type="color" id="ec-color" value="' + esc(c.color) + '" style="width:60px;padding:2px">' +
        '<p><button class="primary" id="ec-save">Save</button> <a href="' + link('c/' + c.id) + '">Passages (' + c.count + ')</a></p>' +
        '<h3>Merge into another code</h3><div class="row"><select id="ec-into">' + codeOptions(null, c.id) +
        '</select><button id="ec-merge">Merge</button></div>' +
        '<p style="margin-bottom:0"><button class="danger" id="ec-del">Delete code</button></p>';
      $('#ec-save').onclick = function () {
        var body = { id: c.id, name: $('#ec-name').value, description: $('#ec-desc').value, parent: $('#ec-parent').value || null };
        if ($('#ec-color').value !== c.color) body.color = $('#ec-color').value;
        api(P('code/update'), body).then(loadSummary).then(function () { toast('Saved'); draw(); });
      };
      $('#ec-merge').onclick = function () {
        var into = $('#ec-into').value;
        if (!into) return toast('Choose the code to merge into.', true);
        if (!confirm('Move every passage coded "' + c.name + '" to "' + codePath(into) + '" and delete "' + c.name + '"?')) return;
        api(P('code/merge'), { from: c.id, into: into }).then(loadSummary).then(function () { picked = into; draw(); matrix(); });
      };
      $('#ec-del').onclick = function () {
        var n = total(c.id);
        if (!confirm('Delete "' + c.name + '"' + (n ? ', its sub-codes and ' + n + ' codings' : '') + '? This cannot be undone.')) return;
        api(P('code/delete'), { id: c.id }).then(loadSummary).then(function () { picked = null; draw(); matrix(); });
      };
    }
    function matrix() {
      api(P('matrix')).then(function (m) {
        var srcs = S.sum.sources, rows = '';
        (function walk(parent, depth) {
          children(parent).forEach(function (c) {
            rows += '<tr><td style="padding-left:' + (8 + depth * 16) + 'px"><a href="' + link('c/' + c.id) + '">' + esc(c.name) + '</a></td>' +
              srcs.map(function (s) {
                var n = (m[c.id] || {})[s.id] || 0;
                return '<td class="num' + (n ? '' : ' z') + '">' + n + '</td>';
              }).join('') + '<td class="num"><b>' + c.count + '</b></td></tr>';
            walk(c.id, depth + 1);
          });
        })(null, 0);
        $('#mx').innerHTML = '<table class="matrix"><tr><th>Code</th>' + srcs.map(function (s) {
          return '<th class="num">' + esc(S.track === 'ident' && s.ident_name ? s.ident_name : s.name) + '</th>';
        }).join('') + '<th class="num">All</th></tr>' + rows + '</table>';
      });
    }
    $('#nc-go').onclick = function () {
      api(P('code'), { name: $('#nc-name').value, parent: $('#nc-parent').value || null, description: $('#nc-desc').value })
        .then(function (j) { picked = j.id; return loadSummary(); })
        .then(function () { $('#nc-name').value = ''; $('#nc-desc').value = ''; draw(); matrix(); });
    };
    draw(); matrix();
  }

  /* ---------- one code's passages ---------- */
  function codePage(cid) {
    chrome('codes');
    var c = S.codes[cid];
    if (!c) { main.innerHTML = '<p>No such code.</p>'; return; }
    var kids = children(cid).length > 0, incl = true;
    main.innerHTML = '<p class="small"><a href="' + link('codes') + '">Codebook</a></p><h1><span class="swatch" style="background:' +
      c.color + ';width:16px;height:16px"></span> ' + esc(codePath(cid)) + '</h1><p class="lede">' + esc(c.description || 'No description.') + '</p>' +
      (kids ? '<label style="display:inline-flex;gap:6px;align-items:center"><input type="checkbox" id="cp-kids" checked> include sub-codes</label>' : '') +
      '<div id="cp"></div>';
    function load() {
      api(P('code/' + cid + '/extracts?track=' + S.track + '&children=' + (incl ? 1 : 0))).then(function (r) {
        var nSrc = {};
        r.extracts.forEach(function (e) { nSrc[e.source] = 1; });
        $('#cp').innerHTML = '<p class="muted">' + r.extracts.length + ' passages in ' + Object.keys(nSrc).length + ' of ' +
          S.sum.sources.length + ' sources</p>' + r.extracts.map(function (e) {
            return '<div class="extract" style="border-left-color:' + ((S.codes[e.code] || {}).color || '#ccc') + '"><div class="meta">' +
              '<a href="' + link('s/' + e.source + '?at=' + e.start) + '"><b>' + esc(e.source_name) + '</b></a>' +
              (e.ts ? '<span>' + esc(e.ts) + ' ' + esc(e.speaker) + '</span>' : '') +
              (e.code !== cid ? '<span class="pill">' + esc(S.codes[e.code].name) + '</span>' : '') +
              '<span class="pill' + (/auto|\bAI\b/i.test(e.user) ? ' ai' : '') + '">' + esc(e.user) + '</span>' +
              '<button class="link" data-del="' + e.id + '">remove</button></div><div class="txt">' + esc(e.text) + '</div>' +
              (e.note ? '<div class="note">' + esc(e.note) + '</div>' : '') + '</div>';
          }).join('');
        $$('#cp [data-del]').forEach(function (b) {
          b.onclick = function () { api(P('coding/delete'), { ids: [b.dataset.del] }).then(loadSummary).then(load); };
        });
      });
    }
    if (kids) $('#cp-kids').onchange = function () { incl = this.checked; load(); };
    load();
  }

  /* ---------- search (the PDFSearch form) ---------- */
  var EXAMPLES = [
    ['classroom w/5 management', 'within 5 words, either order'],
    ['behaviour pre/5 management', 'in that order'],
    ['"classroom management"', 'exact phrase'],
    ['(mentor OR teacher) w/10 feedback', 'groups as operands'],
    ['prepar*', 'prefix wildcard'],
    ['placement NOT theory', 'exclude a term']
  ];
  function sLink(o) {
    var parts = [];
    Object.keys(o).forEach(function (k) {
      var v = o[k];
      if (Array.isArray(v)) v.forEach(function (x) { parts.push(k + '=' + encodeURIComponent(x)); });
      else if (v !== '' && v != null && !(k === 'stem' && v === '1') && !(k === 'sort' && v === 'relevance') && !(k === 'scope' && v === 'all')) {
        parts.push(k + '=' + encodeURIComponent(v));
      }
    });
    return link('search' + (parts.length ? '?' + parts.join('&') : ''));
  }
  function infoDialog(id, title, body) {
    return '<dialog id="' + id + '" class="syntax"><div class="syntax-head"><strong>' + title +
      '</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' + body + '</dialog>';
  }
  function info(id, label) {
    return '<button type="button" class="info small" data-dialog="' + id + '" title="' + label + '" aria-label="' + label + '">i</button>';
  }
  document.addEventListener('click', function (e) {
    var d = e.target.closest('[data-dialog]');
    if (d) { e.preventDefault(); document.getElementById(d.dataset.dialog).showModal(); return; }
    var c = e.target.closest('[data-close]');
    if (c) { c.closest('dialog').close(); return; }
    if (e.target.tagName === 'DIALOG') e.target.close();          /* a click on the backdrop */
  });
  function closePane() {
    var p = $('#spane');
    if (p) p.remove();
    document.body.classList.remove('split');
  }
  function search(q) {
    chrome('search');
    closePane();
    var f = { q: q.q || '', stem: q.stem === '0' ? '0' : '1', scope: q.scope || 'all', name: q.name || '', code: q.code || '',
      sort: q.sort || 'relevance', within: q.within || [] };
    var unit = 'turn';
    var rkey = 'qc-recent-' + S.pid, recent = [];
    try { recent = JSON.parse(localStorage.getItem(rkey) || '[]'); } catch (e) {}
    if (f.q) {
      recent = recent.filter(function (r) { return r.q !== f.q; });
      recent.unshift({ q: f.q, url: sLink(f) });
      recent = recent.slice(0, 10);
      try { localStorage.setItem(rkey, JSON.stringify(recent)); } catch (e) {}
    }
    main.innerHTML =
      '<form class="search" id="sf"><div class="qrow"><input class="q" type="text" id="sq" value="' + esc(f.q) + '" spellcheck="false" autocomplete="off" ' +
      'title="Words, &quot;phrases&quot;, AND / OR / NOT, prefix*, and proximity: classroom w/5 management (either order) or classroom pre/5 management (in that order). Press Enter to search; the i button has the full syntax.">' +
      '<button type="button" class="info" data-dialog="d-syntax" title="Query syntax" aria-label="Query syntax">i</button>' +
      '<button type="submit" class="go primary">Search</button></div>' +
      '<div class="filters">' +
      '<label title="Stemming matches word forms (manage, manages, managing, management); Exact matches only the words as typed">matching <select id="s-stem"><option value="1">Stemming</option><option value="0">Exact</option></select>' + info('d-stem', 'About stemming') + '</label>' +
      '<label title="Whose turns are searched">speakers <select id="s-scope"><option value="all">all</option><option value="participants">participants</option><option value="researchers">researchers</option></select></label>' +
      '<label title="Only sources whose name contains this text (case does not matter)">source name contains <input type="text" id="s-name" size="14" value="' + esc(f.name) + '">' + info('d-name', 'About the source name filter') + '</label>' +
      '<label title="Only turns that overlap a passage coded with this code or one of its sub-codes">coded as <select id="s-code"><option value="">(any text)</option>' + codeOptions(f.code).replace('<option value="">(top level)</option>', '') + '</select>' + info('d-code', 'About the coded-as filter') + '</label>' +
      '<label title="Order of the sources in the results">sort by <select id="s-sort"></select></label>' +
      '<span class="tools"><select id="s-recent" title="Your last 10 searches in this project (kept in this browser)" aria-label="Recent searches"><option value="">recent searches&hellip;</option>' +
      recent.map(function (r) { return '<option value="' + esc(r.url) + '">' + esc(r.q) + '</option>'; }).join('') + '</select>' +
      '<a class="clear" href="' + link('search') + '" title="Clear the query, filters and results">Clear</a></span></div></form>' +
      infoDialog('d-syntax', 'Query syntax at a glance', '<table>' +
        '<tr><td><code>classroom management</code></td><td>both words in the same turn (implicit AND)</td></tr>' +
        '<tr><td><code>classroom w/5 management</code></td><td>within 5 words of each other, either order</td></tr>' +
        '<tr><td><code>classroom pre/5 management</code></td><td>"classroom" followed by "management" within 5 words</td></tr>' +
        '<tr><td><code>"classroom management"</code></td><td>exact phrase</td></tr>' +
        '<tr><td><code>(mentor OR teacher) w/10 "first placement"</code></td><td>groups and phrases as proximity operands</td></tr>' +
        '<tr><td><code>prepar*</code></td><td>prefix wildcard: prepare, prepared, preparation</td></tr>' +
        '<tr><td><code>placement NOT theory</code></td><td>exclude turns containing the second term</td></tr>' +
        '<tr><td><code>a OR b AND c</code></td><td>precedence: proximity, then NOT, then AND, then OR; use parentheses</td></tr></table>' +
        '<p>With stemming on, <code>mentor</code> also finds mentors, mentored, mentoring. Searches are per turn (per paragraph in other texts): all terms must fall in the same turn. ' +
        'Case and accents are ignored. Punctuation separates words, so <code>pre-service</code> is searched as the phrase <code>"pre service"</code>. ' +
        'Click a snippet to see the turn in context; from there, open it in the source or play the recording from that point. <a href="#/help/search" data-close>Full guide</a>.</p>') +
      infoDialog('d-stem', 'Stemming or Exact', '<p class="lead"><strong>Stemming</strong> (the default) reduces every word to its stem before matching, so a search for one form finds the others:</p><table>' +
        '<tr><td><code>mentor</code></td><td>mentors, mentored, mentoring</td></tr><tr><td><code>manage</code></td><td>manages, managing, management</td></tr>' +
        '<tr><td><code>"classroom management"</code></td><td>also <em>classrooms managed</em>: stemming applies inside phrases and proximity operands too</td></tr></table>' +
        '<p class="lead"><strong>Exact</strong> matches only the form you type. Use it when the inflection matters, when stemming casts too wide a net, or when searching for a name.</p>' +
        '<p>Both modes ignore case and accents. Wildcards (<code>prepar*</code>) work in either.</p>') +
      infoDialog('d-name', 'Source name contains', '<p class="lead">Restricts the search to sources whose name contains the text, case-insensitively. It tests the name shown on screen, so in the identifiable view it tests the identifiable file name.</p>' +
        '<table><tr><td><code>PST</code></td><td>every source with PST in its name</td></tr><tr><td><code>20261111</code></td><td>interviews recorded on that date, when names carry dates</td></tr><tr><td><em>(empty)</em></td><td>every source</td></tr></table>') +
      infoDialog('d-code', 'Coded as', '<p class="lead">Restricts the search to turns that overlap a passage coded with the chosen code, or with any of its sub-codes. It answers questions such as: where, within what I coded as <em>Parent communication</em>, does anyone mention email?</p>' +
        '<p>The whole turn is searched, not just the coded words in it.</p>') +
      infoDialog('d-within', 'Search within these results', '<p class="lead">Runs a new query over <em>only the sources in the current results</em>. A source qualifies if it matched the earlier query anywhere, so the two queries need not land in the same turn. ' +
        'That is the difference from adding <code>AND</code> to the query, which demands both in one turn.</p>' +
        '<p>Refinements chain; the trail above the summary shows the steps and <strong>&times; back out</strong> returns to the previous set. Editing the main query and searching again keeps the restriction; <strong>Clear</strong> drops it. Export CSV respects it.</p>') +
      '<div id="sr"></div>';
    $('#s-stem').value = f.stem; $('#s-scope').value = f.scope;
    function fillSorts(sorts, dated) {
      $('#s-sort').innerHTML = Object.keys(sorts).filter(function (k) { return dated || k.indexOf('date') < 0; })
        .map(function (k) { return '<option value="' + k + '"' + (k === f.sort ? ' selected' : '') + '>' + sorts[k] + '</option>'; }).join('');
    }
    fillSorts({ relevance: 'relevance', name: 'source name', hits: 'most hits' }, false);
    function read() {
      return { q: $('#sq').value.trim(), stem: $('#s-stem').value, scope: $('#s-scope').value, name: $('#s-name').value.trim(),
        code: $('#s-code').value, sort: $('#s-sort').value || f.sort, within: f.within };
    }
    function go() {
      var nf = read();
      if (!nf.q) return;
      var url = sLink(nf);
      if (location.hash === url) search(nf); else location.hash = url;
    }
    $('#sf').onsubmit = function (e) { e.preventDefault(); go(); };
    ['s-stem', 's-scope', 's-code', 's-sort'].forEach(function (id) { $('#' + id).onchange = function () { if ($('#sq').value.trim()) go(); }; });
    $('#s-recent').onchange = function () { if (this.value) location.hash = this.value; };
    if (!f.q) {
      $('#sr').innerHTML = '<section class="start"><h2>Query examples</h2><div class="chips">' + EXAMPLES.map(function (x) {
        return '<a href="' + sLink({ q: x[0] }) + '"><code>' + esc(x[0]) + '</code> ' + x[1] + '</a>';
      }).join('') + '</div><h2>Recent searches</h2>' + (recent.length ? '<ul class="recent">' + recent.map(function (r) {
        return '<li><a href="' + esc(r.url) + '">' + esc(r.q) + '</a></li>';
      }).join('') + '</ul>' : '<p class="none">None yet in this browser.</p>') + '</section>';
      $('#sq').focus();
      return;
    }
    var qs = 'track=' + S.track + '&q=' + encodeURIComponent(f.q) + '&stem=' + f.stem + '&scope=' + f.scope + '&name=' + encodeURIComponent(f.name) +
      '&code=' + encodeURIComponent(f.code) + '&sort=' + f.sort + f.within.map(function (w) { return '&within=' + encodeURIComponent(w); }).join('');
    fetch(P('search?' + qs)).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }).then(function (res) {
      if (!res.ok) { $('#sr').innerHTML = '<div class="error">' + esc(res.j.error || 'Search failed') + '</div>'; return; }
      var r = res.j;
      fillSorts(r.sorts, r.dated);
      unit = 'turn';
      var trail = f.within.length ? '<div class="within-trail">within results for ' + f.within.map(function (w) {
        return '<span class="step"><code>' + esc(w) + '</code></span>';
      }).join(' &rsaquo; ') + ' <a class="drop" href="' + sLink({ q: f.within[f.within.length - 1], stem: f.stem, scope: f.scope, name: f.name, code: f.code, sort: f.sort,
        within: f.within.slice(0, -1) }) + '" title="Step back out to the previous results">&times; back out</a></div>' : '';
      var names = r.docs.map(function (d) { return d.name; });
      var html = trail + '<div class="summary"><strong>' + r.unit_hits + ' ' + unit + ' hit' + (r.unit_hits === 1 ? '' : 's') + ' in ' + r.docs.length +
        ' source' + (r.docs.length === 1 ? '' : 's') + '</strong>' + (r.truncated ? '<span>(showing the first 2000 by relevance)</span>' : '') +
        (r.unit_hits ? '<a href="' + P('search.csv?' + qs) + '">Export CSV</a><a href="#" id="copy-names" title="Copy the names of these sources to the clipboard, comma-separated">copy source names</a>' +
          '<span class="toggle-all"><a href="#" data-all="1">expand all</a> &middot; <a href="#" data-all="0">collapse all</a></span>' : '') +
        '<details class="fts"><summary title="How the query was read, with every grouping shown">query as read</summary><code>' + esc(r.read) + '</code></details>' +
        (r.docs.length > 1 ? '<form class="within" id="swf" title="Run a new query over only these ' + r.docs.length + ' sources"><label>search within these results <input type="text" id="swq" spellcheck="false" autocomplete="off"></label>' +
          '<button type="submit">Go</button>' + info('d-within', 'About searching within results') + '</form>' : '') + '</div>';
      html += r.docs.map(function (d, di) {
        return '<article class="doc"><details class="hits-wrap"><summary class="row"><span class="title" title="' + esc(d.name) + '"><a href="#" data-hit="' + di + ':0">' + esc(d.name) +
          '</a></span><span class="pp">' + d.units + ' ' + unit + 's &middot; ' + d.hits.length + ' hit' + (d.hits.length === 1 ? '' : 's') +
          ' <span class="caret" title="Show the hits"></span></span><span class="acts"><a href="' + link('s/' + d.source) + '">open source</a></span></summary><ul class="hits">' +
          d.hits.map(function (h, hi) {
            return '<li class="hit"><span class="pg"><a href="#" data-hit="' + di + ':' + hi + '">' + esc(h.ts || ('¶ ' + (h.i + 1))) + '</a></span>' +
              '<span class="who' + (h.researcher ? ' r' : '') + '">' + esc(h.speaker) + '</span>' +
              '<span class="snip"><a href="#" data-hit="' + di + ':' + hi + '">' + snippet(h) + '</a></span></li>';
          }).join('') + '</ul></details></article>';
      }).join('');
      $('#sr').innerHTML = html;
      var sr = $('#sr');
      sr.onclick = function (e) {
        var a = e.target.closest('[data-hit]');
        if (a) { e.preventDefault(); var ix = a.dataset.hit.split(':'); openHit(r.docs[+ix[0]], r.docs[+ix[0]].hits[+ix[1]]); return; }
        var all = e.target.closest('[data-all]');
        if (all) { e.preventDefault(); $$('details.hits-wrap', sr).forEach(function (d) { d.open = all.dataset.all === '1'; }); if (all.dataset.all === '0') closePane(); return; }
        if (e.target.id === 'copy-names') {
          e.preventDefault();
          var a2 = e.target, t = a2.textContent;
          navigator.clipboard.writeText(names.join(', ')).then(function () {
            a2.textContent = 'copied ' + names.length + ' names'; setTimeout(function () { a2.textContent = t; }, 1800);
          }, function () { window.prompt('Copy the source names:', names.join(', ')); });
        }
      };
      var wf = $('#swf');
      if (wf) wf.onsubmit = function (e) {
        e.preventDefault();
        var nq = $('#swq').value.trim();
        if (nq) location.hash = sLink({ q: nq, stem: f.stem, scope: f.scope, name: f.name, code: f.code, sort: f.sort, within: f.within.concat([f.q]) });
      };
      sr.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('details.hits-wrap') && !e.target.open) closePane(); }, true);
    });
    function snippet(h) {
      var t = h.text, sp = h.spans, first = sp.length ? sp[0][0] : 0;
      var a = Math.max(0, first - 110), b = Math.min(t.length, first + 190);
      if (a > 0) { var s1 = t.indexOf(' ', a); if (s1 >= 0 && s1 < first) a = s1 + 1; }
      if (b < t.length) { var s2 = t.lastIndexOf(' ', b); if (s2 > first) b = s2; }
      return (a > 0 ? '&hellip; ' : '') + marked(t, sp, a, b) + (b < t.length ? ' &hellip;' : '');
    }
    function marked(t, spans, a, b) {
      var out = '', at = a;
      spans.forEach(function (s) {
        if (s[1] <= at || s[0] >= b) return;
        out += esc(t.slice(at, Math.max(at, s[0]))) + '<mark>' + esc(t.slice(Math.max(at, s[0]), Math.min(b, s[1]))) + '</mark>';
        at = Math.min(b, s[1]);
      });
      return out + esc(t.slice(at, b));
    }
    function openHit(d, h) {
      api(P('context?track=' + S.track + '&source=' + d.source + '&i=' + h.i)).then(function (c) {
        closePane();
        var pane = document.createElement('div');
        pane.id = 'spane';
        pane.innerHTML = '<div class="bar"><span class="name">' + esc(c.name) + (h.ts ? ' &middot; ' + esc(h.ts) : '') + '</span><span class="links">' +
          '<a href="' + link('s/' + d.source + '?at=' + h.o) + '">open in source</a>' +
          (c.media && h.t != null ? '<a href="' + link('s/' + d.source + '?at=' + h.o + '&play=1') + '">play from here</a>' : '') +
          '<button type="button" id="spane-x" title="Close (Esc)">close</button></span></div><div class="ctx">' +
          c.blocks.map(function (b) {
            var here = b.i === h.i;
            return '<div class="cturn' + (here ? ' here' : '') + (b.researcher ? ' r' : '') + '">' +
              (c.transcript ? '<div class="head"><span class="ts">' + esc(b.ts) + '</span><span class="spk">' + esc(b.speaker) + '</span></div>' : '') +
              '<div class="body">' + (here ? marked(b.text, h.spans, 0, b.text.length) : esc(b.text)) + '</div></div>';
          }).join('') + '</div>';
        document.body.appendChild(pane);
        document.body.classList.add('split');
        $('#spane-x').onclick = closePane;
        var el = $('.cturn.here', pane);
        if (el) el.scrollIntoView({ block: 'center' });
      });
    }
    /* Keyboard: Down / Up move between hits (previewing each), Right expands a source, Left collapses it. */
    var timer = null;
    main.onkeydown = function (e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      var step = { ArrowDown: 1, ArrowUp: -1, ArrowRight: 0, ArrowLeft: 0 };
      if (!(e.key in step) || !e.target.closest) return;
      var hit = e.target.closest('li.hit'), cur = hit ? $('.snip a', hit) : e.target.closest('details.hits-wrap > summary.row');
      if (!cur) return;
      var d = cur.closest('details.hits-wrap');
      e.preventDefault();
      function land(el) {
        el.focus({ preventScroll: true });
        el.scrollIntoView({ block: 'nearest' });
        clearTimeout(timer);
        var a = el.matches('a') ? el : (!el.parentNode.open ? $('.title a', el) : null);
        if (a) timer = setTimeout(function () { a.click(); }, 120);
      }
      if (e.key === 'ArrowRight') {
        if (!d.open) d.open = true; else if (cur.matches('summary')) land($('li.hit .snip a', d));
        return;
      }
      if (e.key === 'ArrowLeft') { d.open = false; $('summary.row', d).focus(); return; }
      var seq = [];
      $$('article.doc details.hits-wrap').forEach(function (x) {
        seq.push({ el: $('summary.row', x), stop: !x.open });
        if (x.open) $$('li.hit .snip a', x).forEach(function (a) { seq.push({ el: a, stop: true }); });
      });
      var i = seq.findIndex(function (x) { return x.el === cur; });
      for (var j = i + step[e.key]; j >= 0 && j < seq.length; j += step[e.key]) { if (seq[j].stop) { land(seq[j].el); return; } }
    };
  }

  /* ---------- AI coding ---------- */
  function aiPage() {
    chrome('ai');
    main.innerHTML = '<h1>AI coding</h1><p class="lede">The AI reads the anonymised text only. Qualcite writes that text to a folder, ' +
      'the AI returns a file of codings, and you import it here. Nothing identifiable is ever written to the export.</p>' +
      '<div class="card"><h2 style="margin-top:0">1. Write the export</h2><p class="small muted">Creates the folder <code>ai_export</code> ' +
      'in the project: every anonymised transcript as numbered turns, and the current codebook.</p>' +
      '<button class="primary" id="ai-ex">Write AI export</button><pre class="out" id="ai-exo" hidden></pre></div>' +
      '<div class="card"><h2 style="margin-top:0">2. Have Claude code it</h2><p class="small muted">In Claude, with this project folder connected, ask: ' +
      '<i>use the Qualcite skill to code the AI export</i>. Claude reads <code>ai_export</code> and writes <code>ai_export/codings.json</code>.</p></div>' +
      '<div class="card"><h2 style="margin-top:0">3. Import the codings</h2><label>Codings file (leave blank for ai_export/codings.json)</label>' +
      '<div class="row"><input type="text" id="ai-path">' + browse('ai-path', 'file', '.json') + '</div><label>Record these codings under the name</label><input type="text" id="ai-user" value="Claude (auto)">' +
      '<p><button class="primary" id="ai-im">Import codings</button></p><div id="ai-imo"></div></div>';
    $('#ai-ex').onclick = function () {
      api(P('ai/export'), {}).then(function (r) {
        var o = $('#ai-exo'); o.hidden = false;
        o.textContent = 'Written to ' + r.folder + '\n' + r.sources + ' anonymised sources, ' + r.codes + ' codes in the codebook' +
          (r.skipped_no_anonymised_text ? '\n' + r.skipped_no_anonymised_text + ' sources left out: they have no anonymised text' : '');
      });
    };
    $('#ai-im').onclick = function () {
      api(P('ai/import'), { path: $('#ai-path').value.trim() || undefined, user: $('#ai-user').value.trim() }).then(function (r) {
        $('#ai-imo').innerHTML = '<p><b>' + r.added + '</b> codings added, ' + r.duplicates + ' already present, <b>' +
          r.failures.length + '</b> not placed.</p>' +
          (r.failures.length ? '<pre class="out">' + esc(r.failures.join('\n')) + '</pre>' : '') +
          '<table><tr><th>Code</th><th class="num">Codings</th><th class="num">Sources</th></tr>' + r.codes.map(function (c) {
            return '<tr><td>' + esc(c.code) + '</td><td class="num">' + c.codings + '</td><td class="num">' + c.sources + ' of ' + r.n_sources + '</td></tr>';
          }).join('') + '</table>';
        loadSummary();
      });
    };
  }

  /* ---------- prepare: Zoom transcripts to a Qualcite project ---------- */
  function prepPage() {
    chrome('prepare');
    var st = null;
    main.innerHTML = '<h1>Prepare transcripts</h1><p class="lede">From Zoom\'s transcript files to a project you can read, play and code, in six steps. ' +
      'Real names are replaced before any AI sees the text. Work down the page; each step says when it is done. ' +
      'Click a step\'s heading to fold it away. Tick <b>Skip</b> on a step you do not need.</p>' +
      '<p class="small"><button class="link" data-foldall="1">Fold all</button> &middot; <button class="link" data-foldall="0">Unfold all</button></p><div id="pp"></div>';
    var skippable = { 2: 1, 3: 1, 4: 1, 5: 1 }, fkey = 'qc-prepfold-' + S.pid, folds = {};
    try { folds = JSON.parse(localStorage.getItem(fkey) || '{}') || {}; } catch (e) { folds = {}; }
    function saveFolds() { try { localStorage.setItem(fkey, JSON.stringify(folds)); } catch (e) {} }
    function skipped(n) { return st.skip.indexOf(n) >= 0; }
    function skipNote(n) {
      if (n === 2) return 'Skipped. No anonymisation table is built here.' + (skipped(3) ? '' : ' Step 3 uses the table already in this project, if there is one.');
      if (n === 3) return 'Skipped. The ' + st.supplied + ' <code>.vtt</code> transcript' + (st.supplied === 1 ? '' : 's') + ' in the step 1 folder ' + (st.supplied === 1 ? 'is' : 'are') +
        ' taken as already anonymised and ' + (st.supplied === 1 ? 'goes' : 'go') + ' straight on to the steps below. There will be no identifiable version of them. ' +
        'Already-anonymised Word or text transcripts come in through Import / export instead.';
      if (n === 4) return 'Skipped. Claude does not review the anonymised text.';
      return 'Skipped. Step 6 uses Zoom\'s own turns, with repeated words removed.';
    }
    function card(n, title, id, body) {
      var sk = skippable[n] && skipped(n), folded = !!folds[n], locked = n === 2 && skipped(3);
      return '<div class="card step' + (folded ? ' folded' : '') + (sk ? ' skipped' : '') + '" id="st-' + n + '">' +
        '<h2 style="margin-top:0" data-fold="' + n + '" title="Click to fold or unfold this step">' +
        '<button type="button" class="fold" aria-expanded="' + (folded ? 'false' : 'true') + '" aria-label="Fold or unfold step ' + n + '"></button>' +
        '<span class="num">' + n + '</span>' + title + info(id, 'About this step') +
        '<span class="state" id="ss-' + n + '"></span>' +
        (skippable[n] ? '<label class="skip" title="' + (locked ? 'Skipped because step 3 is skipped' : 'Leave this step out') + '"><input type="checkbox" data-skip="' + n + '"' +
          (sk ? ' checked' : '') + (locked ? ' disabled' : '') + '> Skip</label>' : '') +
        '</h2><div class="body">' + (sk ? '<p class="small muted" style="margin:0">' + skipNote(n) + '</p>' : body) +
        '<pre class="out" id="so-' + n + '" hidden></pre></div></div>';
    }
    function draw() {
      var need = !st.openpyxl && !(skipped(2) && skipped(3) && skipped(4)) ? '<div class="error" style="margin-bottom:12px">Steps 2 to 4 need a small add-on for Python. Close Qualcite, double-click ' +
        '<b>Install-pipeline-requirements.cmd</b> in the <b>tools</b> folder inside the Qualcite folder, and start Qualcite again.</div>' : '';
      $('#pp').innerHTML = need +
        card(1, 'Where the Zoom transcripts are', 'p-1',
          '<p class="small muted">The folder of <code>.vtt</code> files as downloaded from Zoom. Name each file starting with a participant code, not a name.</p>' +
          '<div class="row"><div><label>Zoom transcripts folder</label><input type="text" id="pr-raw" value="' + esc(st.raw) + '"></div>' + browse('pr-raw', 'dir') + '</div>' +
          '<div class="row"><div><label>Recordings folder (leave empty if they are in the same folder)</label><input type="text" id="pr-media" value="' + esc(st.media) + '"></div>' + browse('pr-media', 'dir') +
          '<button class="primary" data-act="set">Save</button></div>') +
        card(2, 'Decide what to replace', 'p-2',
          '<p class="small muted">Qualcite lists every speaker and every likely name. You decide in Excel what each becomes. No AI is involved.</p>' +
          '<p><button data-act="scan">Find the names</button> <button data-open="review">Open the review workbook</button> ' +
          '<button class="primary" data-act="build">Build the table from my decisions</button> <button data-open="check">Open the table check</button></p>') +
        card(3, 'Anonymise', 'p-3',
          '<p class="small muted">Applies your table to every transcript. The result is the same every time, so fixing a gap means adding a row and running this again.</p>' +
          '<p><button class="primary" data-act="apply">Anonymise the transcripts</button> <button data-open="audit">Open the audit folder</button></p>') +
        card(4, 'A second look by Claude (optional)', 'p-4',
          '<p class="small muted">Claude reads only the anonymised text and suggests anything still identifying. In Claude, with this project folder connected, say: ' +
          '<i>use the Qualcite skill to review the anonymised transcripts</i>. Add each suggestion you approve here, then run step 3 again.</p>' +
          (skipped(3) ? '<p class="small"><b>Step 3 is skipped,</b> so there is no table to add to. Anything Claude finds has to be corrected in your own files; then run step 6 again.</p>' : '') +
          '<div class="row"><div><label>Sheet</label><input type="text" id="pa-sheet" list="pa-sheets" value="Organisations"><datalist id="pa-sheets">' +
          ['Organisations', 'Places', 'Other people', 'Roles and descriptions', 'Dates', 'Contacts', 'Retained verbatim'].map(function (x) { return '<option value="' + x + '">'; }).join('') + '</datalist></div>' +
          '<div><label>Term, exactly as it appears</label><input type="text" id="pa-term"></div>' +
          '<div><label>Replace with</label><input type="text" id="pa-sub" placeholder="[community network A]"></div>' +
          '<div><label>Note (optional)</label><input type="text" id="pa-form"></div><button data-act="add">Add to the table</button></div>') +
        card(5, 'Tidy the wording (optional)', 'p-5',
          '<p class="small muted">Zoom breaks speech into fragments. Claude can join them into readable turns, working on the anonymised text only. ' +
          'Skip this step to use Zoom\'s own turns with repeated words removed.</p>' +
          '<p><button data-act="prepare">Get the transcripts ready for Claude</button> <button data-act="rowcheck">Check Claude\'s work</button></p>' +
          '<p class="small muted">Then, in Claude: <i>use the Qualcite skill to tidy the transcripts</i>.</p><div id="pf"></div>') +
        card(6, 'Bring them into this project', 'p-6',
          '<p class="small muted">Builds the turns and adds both versions of each interview, with its recording. Run it again after any change above: your coding is carried across.</p>' +
          '<label><input type="radio" name="pmode" value="ai"> Use the wording Claude tidied (step 5)</label>' +
          '<label><input type="radio" name="pmode" value="mechanical"> No AI: use Zoom\'s turns, with repeated words removed</label>' +
          '<label style="margin-top:12px"><input type="checkbox" id="pf-docx"' + (st.docx ? ' checked' : ' disabled') + '> Also write Word transcripts for NVivo to the folder <code>NVivo-formatted-transcripts</code>' +
          (st.docx ? '' : ' (needs the add-on: run tools\\Install-pipeline-requirements.cmd)') + info('p-docx', 'About the NVivo transcripts') + '</label>' +
          '<label><input type="checkbox" id="pf-idocx"> and identifiable copies of them (real names)</label>' +
          '<p><button class="primary" data-act="finish">Build and bring in</button> <button data-open="nvivo">Open the NVivo folder</button> <a href="' + link('') + '">Go to Sources</a></p>') +
        infoDialog('p-1', 'Where the Zoom transcripts are', '<p class="lead">Point Qualcite at the folder of transcript files you downloaded from Zoom. They end in <code>.vtt</code>.</p>' +
          '<table><tr><td>File names</td><td>start each with a participant code, e.g. <code>AR20260331_Recording.transcript.vtt</code>. The code is how Qualcite knows whose interview it is.</td></tr>' +
          '<tr><td>Recordings</td><td>the <code>.mp4</code> or <code>.m4a</code> files. Zoom usually saves them beside the transcript, in which case leave the second box empty.</td></tr></table>' +
          '<p>Nothing in these folders is changed. Qualcite keeps its working files in a <code>prep</code> folder inside the project.</p>') +
        infoDialog('p-2', 'Decide what to replace', '<p class="lead">This step builds your anonymisation table: the list of every name and what replaces it. You make every decision.</p>' +
          '<table><tr><td>Find the names</td><td>reads the transcripts and writes a review workbook listing each speaker and each likely identifier: names, places, organisations, emails, phone numbers, dates.</td></tr>' +
          '<tr><td>Open the review workbook</td><td>opens it in Excel. On <b>Speakers</b>, give each speaker a role and a pseudonym. On <b>Candidates</b>, mark each row replace, keep or ignore. Save and close.</td></tr>' +
          '<tr><td>Build the table</td><td>copies your decisions into the table and checks it for clashes, such as one name with two replacements.</td></tr>' +
          '<tr><td>Open the table check</td><td>the list of anything the check found.</td></tr></table>' +
          '<p>Best order: do the Speakers sheet, build, then Find the names again. The speakers\' own names drop out and the list is shorter. Running Find the names again never loses a decision.</p>' +
          '<p>The workbook and the table hold real names. They stay in the project\'s <code>prep/_anonymisation</code> folder and are never shown to an AI.</p>') +
        infoDialog('p-3', 'Anonymise', '<p class="lead">Replaces every term in your table, in every transcript, and saves anonymised copies. The originals are untouched.</p>' +
          '<table><tr><td>NOT WRITTEN</td><td>a transcript has a speaker who is not in your table. Go back to step 2, find the names again, fill in the new speaker, and build.</td></tr>' +
          '<tr><td>ambiguous</td><td>a first name shared by a researcher and the interviewee. Qualcite decided by who said it; check the audit file.</td></tr>' +
          '<tr><td>possible leftovers</td><td>a term from your table still appears in another form, often an ordinary word such as "mark". Check the audit file.</td></tr></table>' +
          '<p>The audit folder holds real names. Open it yourself; it is never shown to an AI.</p>' +
          '<p><b>Skip</b> this step only if the transcripts in step 1 were anonymised before they reached Qualcite. They are then used as they are, there is no identifiable version, and nothing checks them for names. Step 2 is skipped with it.</p>') +
        infoDialog('p-4', 'A second look by Claude', '<p class="lead">A scan for capital letters cannot catch everything: a role like "the only female principal in the diocese" has no name in it. Claude reads the anonymised text and points out what could still identify someone.</p>' +
          '<p>Claude suggests rows; you decide. For each one you accept, fill in the four boxes and click <b>Add to the table</b>, then run step 3 again. Repeat until nothing new turns up.</p>' +
          '<p>Claude sees whatever step 2 missed. That is the cost of this check, and the reason step 2 comes first. Skip this step if your ethics approval does not allow anonymised text to go to an AI.</p>') +
        infoDialog('p-5', 'Tidy the wording', '<p class="lead">Zoom\'s transcript is a stream of short fragments with stutters and odd punctuation. Tidying joins them into readable turns without changing what was said.</p>' +
          '<table><tr><td>Get the transcripts ready</td><td>splits each anonymised transcript into numbered pieces for Claude.</td></tr>' +
          '<tr><td>In Claude</td><td>ask it to use the Qualcite skill to tidy the transcripts. It works through every piece.</td></tr>' +
          '<tr><td>Check Claude\'s work</td><td>confirms nothing was dropped, added or reordered, and that every replacement marker is still there.</td></tr></table>' +
          '<p>The table below the buttons shows how far each interview has got. This step is optional: step 6 can use Zoom\'s own turns.</p>') +
        infoDialog('p-6', 'Bring them into this project', '<p class="lead">Builds the final turns and adds each interview to the project in two versions: anonymised, and identifiable with the same turns and times. Recordings are linked by file name.</p>' +
          '<table><tr><td>Claude\'s wording</td><td>uses the tidied turns from step 5. Interviews Claude has not finished are left out and listed.</td></tr>' +
          '<tr><td>No AI</td><td>uses Zoom\'s turns, split at about 150 words, with repeated words removed.</td></tr></table>' +
          '<p><b>Running it again is safe.</b> If a transcript has changed, its text is replaced and your coding is moved onto the new wording. The old text is kept in the project\'s <code>backups</code> folder.</p>') +
        infoDialog('p-docx', 'Word transcripts for NVivo', '<p class="lead">Qualcite does not need these. It reads the turns directly.</p>' +
          '<p>Tick the box if you also want each anonymised transcript as a Word table (Timestamp, Speaker, Content) to import into NVivo, plus plain text for AntConc or LancsBox in a <code>txt</code> folder. ' +
          'They are written to <code>NVivo-formatted-transcripts</code> in the project folder and nothing in Qualcite uses them.</p>' +
          '<p>The second box adds copies with real names, in an <code>identifiable</code> folder inside it. Leave it off unless you need them.</p>');
      // state of each step
      function state(n, done, text) { var e = $('#ss-' + n); e.textContent = text; e.className = 'state' + (done ? ' done' : ''); }
      var nAnon = st.files.length, nRows = st.files.filter(function (f) { return f.chunks && f.rows >= f.chunks; }).length;
      var nIn = st.files.filter(function (f) { return f.in_project; }).length;
      state(1, st.raw_found && st.n_raw, st.raw_found ? st.n_raw + ' Zoom transcript' + (st.n_raw === 1 ? '' : 's') + ' found' : 'not set');
      state(2, st.table, st.table ? 'table built' : st.review ? 'workbook ready to fill in' : 'not started');
      state(3, nAnon, nAnon ? nAnon + ' anonymised' : 'not done');
      state(4, false, 'optional');
      state(5, nAnon && nRows === nAnon, nAnon ? nRows + ' of ' + nAnon + ' tidied' : 'optional');
      [2, 3, 4, 5].forEach(function (n) { if (skipped(n)) { var e = $('#ss-' + n); e.textContent = 'skipped'; e.className = 'state skip'; } });
      state(6, nAnon && nIn === nAnon, nIn + ' of ' + nAnon + ' in this project' + (st.nvivo_docs ? '; ' + st.nvivo_docs + ' Word transcripts' : ''));
      if ($('#pf')) $('#pf').innerHTML = nAnon ? '<table><tr><th>Anonymised transcript</th><th class="num">Pieces</th><th class="num">Tidied</th><th>Built</th><th>In project</th></tr>' +
        st.files.map(function (f) {
          return '<tr><td>' + esc(f.name) + '</td><td class="num">' + f.chunks + '</td><td class="num">' + f.rows + '</td><td>' +
            (f.built ? (f.mechanical ? 'yes, no AI' : 'yes, tidied') : 'no') + '</td><td>' + (f.in_project ? 'yes' : 'no') + '</td></tr>';
        }).join('') + '</table>' : '';
      var allTidied = nAnon && nRows === nAnon && !skipped(5);
      $$('input[name=pmode]').forEach(function (r) {
        r.checked = r.value === (allTidied ? 'ai' : 'mechanical');
        if (r.value === 'ai' && skipped(5)) { r.disabled = true; r.parentNode.classList.add('muted'); r.parentNode.title = 'Step 5 is skipped'; }
      });
    }
    function load(keep) {
      return api(P('prep/status')).then(function (s) {
        var outs = {};
        if (keep) $$('pre.out', main).forEach(function (p) { if (!p.hidden) outs[p.id] = p.textContent; });
        st = s; draw();
        Object.keys(outs).forEach(function (id) { var p = document.getElementById(id); if (p) { p.hidden = false; p.textContent = outs[id]; } });
      });
    }
    var stepOf = { set: 1, scan: 2, build: 2, apply: 3, add: 4, prepare: 5, rowcheck: 5, finish: 6 };
    function fold(n, on) {
      folds[n] = on; var c = $('#st-' + n);
      if (c) { c.classList.toggle('folded', on); $('button.fold', c).setAttribute('aria-expanded', on ? 'false' : 'true'); }
    }
    main.onchange = function (e) {
      var c = e.target.closest('[data-skip]');
      if (!c || !st) return;
      var n = +c.dataset.skip, on = c.checked, skip = st.skip.filter(function (x) { return x !== n; });
      if (on && n === 3 && !confirm('Skip anonymising?\n\nQualcite will take every .vtt transcript in the step 1 folder as ALREADY ANONYMISED. ' +
          'They will be shown as the anonymised text, they can be sent to Claude, and there will be no identifiable version.\n\n' +
          'Only continue if every real name in those files has already been replaced.')) { c.checked = false; return; }
      if (on) { skip.push(n); if (n === 3 && skip.indexOf(2) < 0) skip.push(2); }
      api(P('prep/set'), { skip: skip }).then(function () {
        (on && n === 3 ? [2, 3] : [n]).forEach(function (x) { folds[x] = on; });
        saveFolds();
        return load(true);
      }).catch(function () { c.checked = !on; });
    };
    main.onclick = function (e) {
      var fa = e.target.closest('[data-foldall]');
      if (fa) { [1, 2, 3, 4, 5, 6].forEach(function (n) { fold(n, fa.dataset.foldall === '1'); }); saveFolds(); return; }
      var fh = e.target.closest('[data-fold]');
      if (fh && !e.target.closest('label.skip, button.info')) { var fn = +fh.dataset.fold; fold(fn, !folds[fn]); saveFolds(); return; }
      var o = e.target.closest('[data-open]');
      if (o) {
        api(P('prep/open'), { what: o.dataset.open }).then(function (r) { toast(r.opened ? 'Opened on this computer' : r.path); });
        return;
      }
      var b = e.target.closest('[data-act]');
      if (!b) return;
      var act = b.dataset.act, body = {};
      if (act === 'set') body = { raw: $('#pr-raw').value, media: $('#pr-media').value };
      if (act === 'add') body = { sheet: $('#pa-sheet').value, term: $('#pa-term').value, substitution: $('#pa-sub').value, form: $('#pa-form').value };
      if (act === 'finish') body = { mode: ($('input[name=pmode]:checked') || {}).value, docx: $('#pf-docx').checked, ident_docx: $('#pf-idocx').checked };
      var label = b.textContent;
      b.disabled = true; b.textContent = 'Working…';
      api(P('prep/' + act), body).then(function (r) {
        var n = stepOf[act], text = r.out || '';
        if (act === 'set') text = '';
        if (act === 'finish' && r.done) {
          text += '\n\n' + Object.keys(r.done).map(function (k) {
            var v = r.done[k];
            return k + ': ' + (typeof v === 'object' ? Object.keys(v).map(function (x) { return v[x] + ' ' + ({ 'new': 'new', pair: 'attached', update: 'replaced', skip: 'unchanged' }[x] || x); }).join(', ') : v);
          }).join('\n') + (r.nvivo_docs ? '\nWord transcripts for NVivo: ' + r.nvivo_docs + ', in ' + r.nvivo_folder : '');
        }
        return (act === 'finish' ? loadSummary() : Promise.resolve()).then(function () { return load(true); }).then(function () {
          var pre = $('#so-' + n);
          if (pre && text.trim()) { pre.hidden = false; pre.textContent = text.trim(); }
          if (act === 'set') toast('Saved');
          if (act === 'add' && r.ok) { $('#pa-term').value = ''; $('#pa-sub').value = ''; $('#pa-form').value = ''; }
        });
      }).catch(function () { b.disabled = false; b.textContent = label; });
    };
    load(false);
  }

  /* ---------- import / export ---------- */
  function importPage() {
    chrome('import');
    main.innerHTML = '<h1>Import and export</h1><p class="lede">Browse to a file or folder, or paste its path. Files are read where they are; recordings are never copied.</p>' +
      '<div class="card"><h2 style="margin-top:0">Add a study folder' + info('i-study', 'About adding a study folder') + '</h2><p class="small muted">The folder that holds the ' +
      '<code>nvivo</code> and <code>identifiable</code> folders written by the anonymise-transcripts and nvivo-transcript skills. ' +
      'Anonymised transcripts, their identifiable twins and any recordings found are brought in together. Run it again after ' +
      're-anonymising: changed transcripts are replaced and their coding is carried across.</p>' +
      '<div class="row"><input type="text" id="is-path">' + browse('is-path', 'dir') + '<button id="is-scan">Check</button>' +
      '<button class="primary" id="is-go" hidden>Import</button></div><div id="is-out"></div></div>' +
      '<div class="card"><h2 style="margin-top:0">Add transcripts' + info('i-tr', 'About adding transcripts') + '</h2><p class="small muted">A folder or a single file: Word tables ' +
      '(Timestamp | Speaker | Content), .vtt, or .txt with one turn per paragraph. A transcript whose turn times match a source already here is ' +
      'attached to that source as its other version.</p><div class="row"><div><label>File or folder' + info('i-path', 'About the file or folder box') + '</label><input type="text" id="it-path"></div>' + browse('it-path', 'any', TEXT_EXT) +
      '<div style="flex:0 0 330px"><label>Only files whose name contains (optional)' + info('i-has', 'About the name filter') + '</label><input type="text" id="it-has" placeholder="_NVivo.docx"></div></div>' +
      '<label>These are' + info('i-track', 'About the two kinds of transcript') + '</label><select id="it-track"><option value="anon">Anonymised transcripts (AI coding will read these)</option>' +
      '<option value="ident">Identifiable transcripts (real names; never exported)</option></select>' +
      '<p><button id="it-scan">Check</button> <button class="primary" id="it-go" hidden>Import</button></p><div id="it-out"></div></div>' +
      '<div class="card"><h2 style="margin-top:0">Attach recordings' + info('i-media', 'About attaching recordings') + '</h2><p class="small muted">A folder of audio or video files. Each is matched to a source by file name.</p>' +
      '<div class="row"><input type="text" id="im-path">' + browse('im-path', 'dir') + '<button id="im-go">Attach</button></div></div>' +
      '<div class="card"><h2 style="margin-top:0">Import a REFI-QDA project (.qdpx)' + info('i-qin', 'About importing a .qdpx file') + '</h2><p class="small muted">Sources, codebook and codings are added as anonymised text. ' +
      'Only import a project whose text is anonymised.</p><div class="row"><input type="text" id="iq-path">' + browse('iq-path', 'file', '.qdpx') + '<button id="iq-go">Import</button></div></div>' +
      '<div class="card"><h2 style="margin-top:0">Export a REFI-QDA project (.qdpx)' + info('i-qout', 'About exporting a .qdpx file') + '</h2><p class="small muted">Anonymised text, codebook and codings, ' +
      'for NVivo, ATLAS.ti or MAXQDA. Identifiable text and recordings are not included.</p><a href="' + P('export.qdpx') + '"><button>Download .qdpx</button></a></div>';

    main.insertAdjacentHTML('beforeend',
      infoDialog('i-study', 'Add a study folder', '<p class="lead">The quickest way to bring in a whole study. Use it when your transcripts were prepared by the anonymise-transcripts and nvivo-transcript skills.</p>' +
        '<table><tr><td>What to choose</td><td>the folder that contains the two folders <code>nvivo</code> and <code>identifiable</code></td></tr>' +
        '<tr><td>Check</td><td>lists each transcript and what will happen to it; nothing is changed yet</td></tr>' +
        '<tr><td>Import</td><td>adds the anonymised transcripts, attaches each identifiable twin to its partner, and links any recordings it finds</td></tr></table>' +
        '<p><strong>What the list means.</strong> "New source": not in the project yet. "New version of": the transcript has changed since you last imported it, so the text will be replaced and your coding moved onto the new wording. "Already imported, unchanged": nothing to do.</p>' +
        '<p><strong>After anonymising again,</strong> add the same folder again. The old text is kept in the project\'s <code>backups</code> folder, and any coding that could not be placed is listed there too.</p>' +
        '<p>Recordings are looked for in the study folder itself and in folders inside it called recordings, media, video or raw. Nothing in the study folder is changed or copied. <a href="#/help/import" data-close>More in Help</a>.</p>') +
      infoDialog('i-tr', 'Add transcripts', '<p class="lead">For transcripts that are not laid out as a study folder: a single file, or a folder of files of one kind.</p>' +
        '<table><tr><td>Word (.docx)</td><td>a table with three columns: Timestamp, Speaker, Content</td></tr>' +
        '<tr><td>Zoom (.vtt)</td><td>a transcript file as Zoom saves it</td></tr>' +
        '<tr><td>Text (.txt)</td><td>one paragraph per turn, each starting with the time and the speaker, e.g. <code>00:01:15 Arjun: ...</code></td></tr></table>' +
        '<p>Click <strong>Check</strong> to see what will happen, then <strong>Import</strong>. A transcript whose times match an interview already in the project is attached to it as its other version. One you have imported before is replaced if it has changed, and your coding is moved across.</p>') +
      infoDialog('i-path', 'File or folder', '<p class="lead">Where the transcripts are. Click <strong>Browse</strong> to find them, or paste a path copied from File Explorer.</p>' +
        '<table><tr><td>A folder</td><td>every transcript directly inside it is read; folders inside it are not</td></tr><tr><td>A single file</td><td>just that transcript</td></tr></table>' +
        '<p>The files are only read. They are not moved or changed.</p>') +
      infoDialog('i-has', 'Only files whose name contains', '<p class="lead">Leave this empty to take every transcript in the folder. Fill it in when the folder holds a mixture and you want only some of the files.</p>' +
        '<table><tr><td><code>_NVivo.docx</code></td><td>only the Word transcripts made for NVivo</td></tr><tr><td><code>_anon</code></td><td>only files with "_anon" in their name</td></tr></table>' +
        '<p>Capital letters make no difference.</p>') +
      infoDialog('i-track', 'Anonymised or identifiable', '<p class="lead">Tell Qualcite which kind of transcript these files are. It matters, because the two kinds are treated very differently.</p>' +
        '<table><tr><td><strong>Anonymised</strong></td><td>names already replaced. AI coding reads these, and they can be exported. If a file name does not contain "anon", Qualcite asks you to check it.</td></tr>' +
        '<tr><td><strong>Identifiable</strong></td><td>real names. Shown only on this computer, never given to the AI and never exported. Files with "anon" in their name are left out.</td></tr></table>' +
        '<p><strong>Never import a transcript with real names as anonymised.</strong> Qualcite cannot tell the difference by reading it, and the AI export would then contain those names.</p>') +
      infoDialog('i-media', 'Attach recordings', '<p class="lead">Links audio or video files to their interviews so you can play them beside the transcript.</p>' +
        '<table><tr><td>What to choose</td><td>the folder holding the recordings</td></tr>' +
        '<tr><td>How they are matched</td><td>by file name: the recording\'s name must begin the same way as the transcript\'s. Zoom\'s size label (such as _640x360) is ignored.</td></tr>' +
        '<tr><td>Video and audio</td><td>if an interview has both, the video is used</td></tr></table>' +
        '<p>Recordings are not copied; Qualcite only remembers where they are. If you move them, attach them again. A OneDrive file must be downloaded to this computer before it will play.</p>') +
      infoDialog('i-qin', 'Import a .qdpx file', '<p class="lead">Brings in a project saved from NVivo, ATLAS.ti or MAXQDA in the REFI-QDA exchange format: its text sources, codebook and codings.</p>' +
        '<table><tr><td>Sources</td><td>added as <strong>anonymised</strong> text. Only import a project whose text is anonymised.</td></tr>' +
        '<tr><td>Codes</td><td>a code with the same name in the same place is reused, not duplicated</td></tr>' +
        '<tr><td>Codings</td><td>added with the coder\'s name; ones already present are skipped</td></tr>' +
        '<tr><td>Not imported</td><td>PDFs, pictures, audio, video, memos and case attributes</td></tr></table>') +
      infoDialog('i-qout', 'Export a .qdpx file', '<p class="lead">Saves the project in the REFI-QDA exchange format, to open in NVivo, ATLAS.ti or MAXQDA or to hand to a colleague.</p>' +
        '<table><tr><td>Included</td><td>anonymised text, the codebook with descriptions and colours, every coding with its coder and note</td></tr>' +
        '<tr><td>Never included</td><td>identifiable text and recordings</td></tr>' +
        '<tr><td>Where it goes</td><td>your browser downloads it; a copy is also kept in the project\'s <code>exports</code> folder</td></tr></table>' +
        '<p>Other programs count characters slightly differently, so check a few passages after opening the file elsewhere.</p>'));
    function planTable(plan) {
      var words = { 'new': 'new source', pair: 'attach to', update: 'new version of', skip: 'already imported, unchanged', error: 'cannot read' };
      return '<table><tr><th>File</th><th class="num">Turns</th><th>Will be</th></tr>' + plan.map(function (i) {
        return '<tr><td>' + esc(i.name) + '</td><td class="num">' + (i.turns == null ? '' : i.turns) + '</td><td>' + words[i.action] +
          (i.target && i.action !== 'skip' ? ' <b>' + esc(i.target) + '</b>' : '') + (i.why ? ' <span class="muted">' + esc(i.why) + '</span>' : '') + '</td></tr>';
      }).join('') + '</table>';
    }
    function actionable(plan) {
      return plan.some(function (i) { return i.action === 'new' || i.action === 'pair' || i.action === 'update'; });
    }
    function doneText(done) {
      var names = { 'new': 'new sources', pair: 'attached as the other version', update: 'replaced by a new version', skip: 'unchanged', error: 'unreadable' };
      return 'Done: ' + (Object.keys(done).map(function (k) { return done[k] + ' ' + (names[k] || k); }).join(', ') || 'nothing to do') + '.';
    }
    function study(apply) {
      var path = $('#is-path').value.trim();
      if (!path) return toast('Choose the study folder first.', true);
      api(P('import/study'), { path: path, apply: apply }).then(function (r) {
        if (apply) {
          var d = r.done;
          $('#is-go').hidden = true;
          $('#is-out').innerHTML = '<p>Anonymised transcripts. ' + esc(doneText(d.anonymised)) + '<br>' +
            (d.identifiable ? 'Identifiable twins. ' + esc(doneText(d.identifiable)) + '<br>' : 'No identifiable folder found.<br>') +
            'Recordings attached to ' + d['recordings attached'] + ' sources.</p>';
          return loadSummary().then(function () { chrome('import'); });
        }
        $('#is-out').innerHTML = '<p class="small muted">Anonymised transcripts in <code>nvivo</code>' +
          (r.identifiable ? '; identifiable twins will then be matched to them by their turn times.' : '. No <code>identifiable</code> folder found.') +
          '</p>' + planTable(r.plan);
        $('#is-go').hidden = !(actionable(r.plan) || r.identifiable);
      });
    }
    $('#is-scan').onclick = function () { study(false); };
    $('#is-go').onclick = function () { study(true); };
    function scan(apply) {
      var body = { path: $('#it-path').value.trim(), track: $('#it-track').value, contains: $('#it-has').value.trim() };
      if (!body.path) return toast('Paste a path first.', true);
      api(P(apply ? 'import/apply' : 'import/scan'), body).then(function (r) {
        if (apply) {
          $('#it-go').hidden = true; $('#it-out').innerHTML = '<p>' + esc(doneText(r.done)) + '</p>';
          return loadSummary().then(function () { chrome('import'); });
        }
        $('#it-out').innerHTML = planTable(r.plan);
        $('#it-go').hidden = !actionable(r.plan);
      });
    }
    $('#it-scan').onclick = function () { scan(false); };
    $('#it-go').onclick = function () { scan(true); };
    $('#im-go').onclick = function () {
      api(P('import/media'), { path: $('#im-path').value.trim() }).then(function (r) {
        toast('Recordings attached to ' + r.attached + ' sources'); loadSummary();
      });
    };
    $('#iq-go').onclick = function () {
      api(P('import/qdpx'), { path: $('#iq-path').value.trim() }).then(function (r) {
        toast(r.sources + ' sources, ' + r.codes + ' codes, ' + r.codings + ' codings imported'); loadSummary();
      });
    };
  }

  /* ---------- settings ---------- */
  function settings() {
    chrome('settings');
    var s = S.sum;
    main.innerHTML = '<h1>Settings</h1><div class="card" style="max-width:640px"><label>Project name</label><input type="text" id="st-name" value="' + esc(s.name) + '">' +
      '<label>Your name as coder (recorded on each passage you code)</label><input type="text" id="st-coder" value="' + esc(s.coder) + '">' +
      '<label>Researcher speaker labels, separated by commas (besides [Researcher 1], Interviewer, Moderator)</label>' +
      '<input type="text" id="st-res" value="' + esc(s.researchers.join(', ')) + '"><p><button class="primary" id="st-go">Save</button></p>' +
      '<p class="small muted">Project folder: ' + esc(s.folder) + '<br>A copy of the project file is kept in its <code>backups</code> folder each time Qualcite opens it.</p></div>';
    $('#st-go').onclick = function () {
      api(P('settings'), { name: $('#st-name').value, coder: $('#st-coder').value, researchers: $('#st-res').value.split(',') })
        .then(loadSummary).then(function () { toast('Saved'); chrome('settings'); });
    };
  }

  /* ---------- help ---------- */
  function helpPage(section) {
    chrome('help');
    fetch('/ui/help.html').then(function (r) { return r.text(); }).then(function (html) {
      main.innerHTML = html;
      $('#help-toc').innerHTML = $$('.help h2[id]').map(function (h) {
        return '<a href="#/help/' + h.id + '">' + esc(h.textContent) + '</a>';
      }).join('');
      var el = section && document.getElementById(section);
      if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
    });
  }

  /* ---------- router ---------- */
  function route() {
    var h = location.hash.replace(/^#\/?/, ''), qi = h.indexOf('?'), q = {};
    if (qi >= 0) {
      h.slice(qi + 1).split('&').forEach(function (kv) {
        var p = kv.split('='), v = decodeURIComponent(p.slice(1).join('=') || '');
        if (p[0] === 'within') (q.within = q.within || []).push(v); else q[p[0]] = v;
      });
      h = h.slice(0, qi);
    }
    var parts = h.split('/').filter(Boolean);
    if (V && V.media) { try { V.media.pause(); V.media.removeAttribute('src'); V.media.load(); } catch (e) {} }
    V = null;
    closePane();
    main.onclick = null; main.onkeydown = null; main.onchange = null;
    if (parts[0] !== 'help') window.scrollTo(0, 0);
    if (parts[0] === 'help') {
      if ($('.help') && parts[1] && document.getElementById(parts[1])) { document.getElementById(parts[1]).scrollIntoView(); return; }
      return helpPage(parts[1]);
    }
    if (parts[0] !== 'p' || !parts[1]) return home();
    S.pid = parts[1];
    loadSummary().then(function () {
      var page = parts[2] || '';
      if (page === 's' && parts[3]) return sourcePage(parts[3], q);
      if (page === 'c' && parts[3]) return codePage(parts[3]);
      if (page === 'codes') return codebook();
      if (page === 'search') return search(q);
      if (page === 'ai') return aiPage();
      if (page === 'prepare') return prepPage();
      if (page === 'import') return importPage();
      if (page === 'settings') return settings();
      return sources();
    }).catch(function (e) { console.error(e); if (!S.sum) location.hash = '#/'; });
  }
  window.addEventListener('hashchange', route);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && $('#spane')) { closePane(); return; }
    if (e.key === 'Escape' && V) { V.sel = null; V.picked = null; V.only = null; window.getSelection().removeAllRanges(); drawSel(); dimOthers(); }
    if (V && V.media && e.key === ' ' && e.ctrlKey) { e.preventDefault(); if (V.media.paused) V.media.play(); else V.media.pause(); }
  });
  route();
})();
