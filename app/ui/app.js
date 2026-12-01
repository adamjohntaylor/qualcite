/* Qualcite interface. Plain JavaScript, no build step. */
(function () {
  'use strict';
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  var main = $('#main');
  var S = { pid: null, sum: null };
  var KEY = (document.querySelector('meta[name="qualcite-key"]') || {}).content || '';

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
  /* Every request carries the key this run of Qualcite gave the page. */
  function api(path, body, quiet) {
    var opt = body === undefined || body === null ? { headers: { 'X-Qualcite-Key': KEY } } : {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Qualcite': '1', 'X-Qualcite-Key': KEY }, body: JSON.stringify(body)
    };
    return fetch(path, opt).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) throw new Error(j.error || r.statusText);
        return j;
      });
    }).catch(function (e) { if (!quiet) toast(e.message, true); throw e; });
  }
  /* A recording or a download cannot be given a header, so its address carries the key. */
  function keyed(url) { return url + (url.indexOf('?') >= 0 ? '&' : '?') + 'k=' + encodeURIComponent(KEY); }
  function counts(c) {
    return Object.keys(c || {}).map(function (k) { return k + ': ' + c[k]; }).join('  ·  ');
  }
  /* Positions in a text are counted in Unicode code points, as the server and the .qdpx standard count
     them. JavaScript counts some characters (emoji, some rarer letters) as two, so where a text has
     any of those the counting is done on its code points. */
  function astral(t) { return /[\uD800-\uDBFF]/.test(t); }
  function cpLen(t) { return astral(t) ? Array.from(t).length : t.length; }
  function cpCut(t, a, b) { return astral(t) ? Array.from(t).slice(a, b).join('') : t.slice(a, b); }
  function cpOf(t, u) { return astral(t) ? Array.from(t.slice(0, u)).length : u; }          /* code points before JavaScript position u */
  function jsOf(t, cp) { return astral(t) ? Array.from(t).slice(0, cp).join('').length : cp; }  /* and back */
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
    /* a dialog that is open sits above the page, so the picker has to go inside it to be seen */
    var openDialogs = $$('dialog[open]');
    (openDialogs.length ? openDialogs[openDialogs.length - 1] : document.body).appendChild(ov);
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
    var nav = $('#nav');
    if ($('#helplink')) $('#helplink').className = active === 'help' ? 'on' : '';
    if (!S.pid || !S.sum) { nav.innerHTML = ''; return; }
    var items = [['prepare', 'Prepare'], ['handover', 'Hand-over'], ['', 'Sources'], ['codes', 'Codebook'], ['search', 'Search'], ['ai', 'AI coding'],
      ['export', 'Export'], ['site', 'Site'], ['settings', 'Settings']];
    nav.innerHTML = '<span class="pname" title="' + esc(S.sum.folder) + '">' + esc(S.sum.name) + '</span>' +
      items.map(function (i) {
        return '<a href="' + link(i[0]) + '"' + (i[0] === active ? ' class="on"' : '') + '>' + i[1] + '</a>';
      }).join('');
  }

  /* ---------- home: the projects on this computer ---------- */
  function sep(path) { return path.indexOf('\\') >= 0 ? '\\' : '/'; }
  function home() {
    S.pid = null; S.sum = null; chrome();
    api('/api/projects').then(function (r) {
      main.innerHTML = '<h1>Projects</h1><p class="lede">Qualcite ' + esc(r.version) +
        '. Everything stays on this computer, and Qualcite shows anonymised text only.</p>' +
        (r.projects.length ? '<table><tr><th>Project</th><th>Project folder</th><th>Locked store</th><th></th></tr>' + r.projects.map(function (p) {
          return '<tr><td>' + (p.found ? '<a href="#/p/' + p.id + '"><b>' + esc(p.name) + '</b></a>' : esc(p.name) +
            ' <span class="pill">folder not found</span>') + '</td><td class="small muted">' + esc(p.root) + '</td><td>' +
            (p.locked_known ? '<span class="pill ok">known on this computer</span>' : '<span class="pill warn">not known here</span>') +
            '</td><td><button class="link" data-rm="' + p.id + '">remove from list</button></td></tr>';
        }).join('') + '</table>' : '<p class="muted">No projects yet.</p>') +
        '<div class="card"><h2 style="margin-top:0">Start a new project' + info('h-new', 'About a new project') + '</h2>' +
        '<p class="small muted">A project is one study. It has two places: a project folder for anonymised material, and a locked store in OneDrive for everything identifiable.</p>' +
        '<button class="primary" id="np-open">New project</button></div>' +
        '<div class="card"><h2 style="margin-top:0">Open an existing project' + info('h-open', 'About opening a project') + '</h2>' +
        '<p class="small muted">Choose the folder of a Qualcite project that is not in the list above, for example one made on another computer.</p>' +
        '<div class="row"><div><label>Project folder</label><input type="text" id="op-folder"></div>' + browse('op-folder', 'dir') +
        '<button id="op-go">Open</button></div></div>' +
        '<dialog id="np" class="syntax wide"><div class="syntax-head"><strong>New project</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' +
        '<label>Name of the project' + info('np-i-name', 'About the name') + '</label><input type="text" id="np-name" placeholder="Governance">' +
        '<label>Project folder (anonymised material only)' + info('np-i-folder', 'About the project folder') + '</label>' +
        '<div class="row"><input type="text" id="np-folder" placeholder="O:\\Research\\MyStudy\\Qualcite">' + browse('np-folder', 'dir') + '</div>' +
        '<label>Participant groups (optional)' + info('np-i-groups', 'About participant groups') + '</label>' +
        '<table class="groups" id="np-groups"></table><p style="margin:6px 0 0"><button type="button" id="np-addg">Add a group</button></p>' +
        '<label>Where identifiable material will be kept' + info('np-i-od', 'About the locked store') + '</label>' +
        '<div class="locked-line" id="np-locked"></div>' +
        '<div class="row" style="margin-top:6px"><div><label>OneDrive folder on this computer</label><input type="text" id="np-od" value="' + esc(r.onedrive) + '"></div>' + browse('np-od', 'dir') + '</div>' +
        '<div class="error" id="np-err" hidden style="margin-top:12px"></div>' +
        '<p style="margin-bottom:0"><button class="primary" id="np-go">Create the project</button> <button type="button" data-close>Cancel</button></p></dialog>' +
        infoDialog('h-new', 'A new project', '<p class="lead">Every project has two places, and neither is inside the other.</p>' +
          '<table><tr><td>Project folder</td><td>holds anonymised material only: the anonymised transcripts, your codebook and coding, and the exports. This is the only folder you ever connect to an AI.</td></tr>' +
          '<tr><td>Locked store</td><td>holds everything identifiable: the raw Zoom transcripts, the recordings and the Anonymisation Table. Qualcite makes it for you in OneDrive, in a folder called <code>Qualcite-locked</code>.</td></tr></table>' +
          '<p>Qualcite refuses any arrangement in which identifiable files could end up inside the project folder. <a href="#/help/places" data-close>More in Help</a>.</p>') +
        infoDialog('h-open', 'Open an existing project', '<p class="lead">Use this for a project folder that Qualcite on this computer has not seen before.</p>' +
          '<p>The project opens for reading, coding, searching and AI coding straight away. Preparing transcripts and playing recordings also need the project\'s locked store; if this computer does not know where it is, Qualcite says so and offers <strong>Confirm the locked store</strong> on the Settings page.</p>' +
          '<p>A project made by Qualcite 0.6.2 or earlier is not opened, and nothing in it is changed. Start a new project from its raw Zoom transcripts instead.</p>') +
        infoDialog('np-i-name', 'Name of the project', '<p class="lead">A short name for the study, such as <code>Governance</code>.</p><p>It is shown at the top of every page, and the locked store takes the same name. Use letters, numbers, spaces and hyphens.</p>') +
        infoDialog('np-i-folder', 'Project folder', '<p class="lead">Where the anonymised material will live. Keep it with the study, for example <code>O:\\Research\\MyStudy\\Qualcite</code>. A folder that does not exist yet is created.</p>' +
          '<table><tr><td>Not allowed</td><td>the OneDrive folder itself; <code>Qualcite-locked</code> or anything inside it; a folder that contains <code>Qualcite-locked</code>; the Qualcite program folder; a folder that already holds raw transcripts, recordings or an anonymisation workbook</td></tr></table>' +
          '<p>If the folder is refused, the message says why.</p>') +
        infoDialog('np-i-groups', 'Participant groups', '<p class="lead">Groups are yours to define, and a project may have none. Examples: principals and board chairs; coordinators and volunteers.</p>' +
          '<table><tr><td>Code</td><td>a short word of letters and numbers, such as <code>PRIN</code>. It starts the name of each of that group\'s transcripts.</td></tr>' +
          '<tr><td>Label</td><td>the group in words, such as <em>Principals</em></td></tr>' +
          '<tr><td>Set name</td><td>the name of the group\'s Set in NVivo and other programs. Leave it empty to use the label.</td></tr></table>' +
          '<p>Each interview belongs to at most one group. You enter it in Excel while preparing transcripts. Qualcite never assumes a group and never guesses one. Groups can be added or changed later on the Settings page.</p>') +
        infoDialog('np-i-od', 'The locked store', '<p class="lead">Raw Zoom transcripts, recordings and the Anonymisation Table are identifiable. Qualcite keeps them in OneDrive, in <code>Qualcite-locked</code>, in a folder named after the project. A local disk is not accepted.</p>' +
          '<p>Check that the OneDrive folder shown is the right one (your University OneDrive). Change it only if Qualcite has found the wrong one or none.</p>' +
          '<p><strong>Never connect the OneDrive folder, a drive that stands for it, or <code>Qualcite-locked</code> to an AI.</strong></p>');
      var groups = [];
      function drawGroups() {
        $('#np-groups').innerHTML = groups.length ? '<tr><th>Code</th><th>Label</th><th>Set name</th><th></th></tr>' + groups.map(function (g, i) {
          return '<tr><td><input type="text" data-g="' + i + '" data-k="code" value="' + esc(g.code) + '" size="8"></td>' +
            '<td><input type="text" data-g="' + i + '" data-k="label" value="' + esc(g.label) + '"></td>' +
            '<td><input type="text" data-g="' + i + '" data-k="set" value="' + esc(g.set) + '"></td>' +
            '<td><button type="button" class="link" data-gx="' + i + '">remove</button></td></tr>';
        }).join('') : '<tr><td class="muted small">No groups. That is fine: add them only if the study has them.</td></tr>';
      }
      function drawLocked() {
        var od = $('#np-od').value.trim(), name = $('#np-name').value.trim();
        $('#np-locked').innerHTML = od ? '<code>' + esc(od + sep(od) + r.locked_parent + sep(od) + (name || '(name of the project)')) + '</code>' :
          '<span class="warn-text">No OneDrive folder was found on this computer. Sign in to OneDrive, or choose the OneDrive folder below.</span>';
      }
      drawGroups(); drawLocked();
      $('#np-open').onclick = function () { $('#np-err').hidden = true; $('#np').showModal(); };
      $('#np-name').oninput = drawLocked; $('#np-od').oninput = drawLocked; $('#np-od').onchange = drawLocked;
      $('#np-addg').onclick = function () { groups.push({ code: '', label: '', set: '' }); drawGroups(); };
      $('#np-groups').addEventListener('input', function (e) {
        var d = e.target.dataset; if (d.g !== undefined) groups[+d.g][d.k] = e.target.value;
      });
      $('#np-groups').addEventListener('click', function (e) {
        var x = e.target.closest('[data-gx]'); if (x) { groups.splice(+x.dataset.gx, 1); drawGroups(); }
      });
      $('#np-go').onclick = function () {
        var body = { name: $('#np-name').value.trim(), folder: $('#np-folder').value.trim(), onedrive: $('#np-od').value.trim(),
          groups: groups.filter(function (g) { return g.code.trim() || g.label.trim(); }) };
        if (!body.name || !body.folder) { $('#np-err').hidden = false; $('#np-err').textContent = 'Give the project a name and choose its folder.'; return; }
        api('/api/projects/new', body, true).then(function (j) { $('#np').close(); location.hash = '#/p/' + j.id + '/prepare'; },
          function (e) { $('#np-err').hidden = false; $('#np-err').textContent = e.message; });
      };
      $('#op-go').onclick = function () {
        var folder = $('#op-folder').value.trim();
        if (!folder) return toast('Choose the project folder first.', true);
        api('/api/projects/open', { folder: folder }).then(function (j) { location.hash = '#/p/' + j.id; }, function () {});
      };
      $$('[data-rm]').forEach(function (b) {
        b.onclick = function () {
          if (!confirm('Take this project off the list? Nothing is deleted; you can open its folder again later.')) return;
          api('/api/projects/remove', { id: b.dataset.rm }).then(home);
        };
      });
    });
  }

  /* ---------- sources list ---------- */
  var MEDIA_WORD = { ok: null, none: 'none found', gone: 'file missing', online: 'not downloaded', nostore: 'locked store not known' };
  function sources() {
    chrome('');
    var s = S.sum, nCod = s.codes.reduce(function (a, c) { return a + c.count; }, 0), hasGroups = s.groups.length > 0;
    var label = {};
    s.groups.forEach(function (g) { label[g.code] = g.label; });
    main.innerHTML = '<h1>' + esc(s.name) + '</h1><p class="lede">' + esc(s.folder) + '</p>' +
      (s.locked_known ? '' : '<div class="notice">' + esc(s.locked_why) + ' <a href="' + link('settings') + '">Go to Settings</a></div>') +
      (s.no_group ? '<div class="notice">' + s.no_group + ' interview' + (s.no_group === 1 ? ' has' : 's have') + ' no group. Qualcite never assigns one. ' +
        'See step 3 on the <a href="' + link('prepare') + '">Prepare</a> page for how to enter it in Excel.</div>' : '') +
      '<div class="grid"><div class="stat"><b>' + s.sources.length + '</b>sources</div>' +
      '<div class="stat"><b>' + s.codes.length + '</b>codes</div><div class="stat"><b>' + nCod + '</b>codings</div>' +
      '<div class="stat"><b>' + (s.users.length || 0) + '</b>coders</div></div>' +
      (s.sources.length ? '<table><tr><th>Source</th>' + (hasGroups ? '<th>Group</th>' : '') + '<th>Wording</th><th>Recording</th><th class="num">Codings</th></tr>' +
        s.sources.map(function (x) {
          var m = x.media || {}, word = MEDIA_WORD[m.state];
          return '<tr><td>' + (x.text ? '<a href="' + link('s/' + x.id) + '"><b>' + esc(x.name) + '</b></a>' : '<b>' + esc(x.name) + '</b>') +
            (x.missing ? ' <span class="pill warn">no longer among the anonymised transcripts</span> <button class="link" data-rmsrc="' + x.id + '">remove</button>' : '') +
            '</td>' + (hasGroups ? '<td>' + (x.group ? '<span class="pill" title="' + esc(label[x.group] || '') + '">' + esc(x.group) + '</span>' : '<span class="pill warn">no group</span>') + '</td>' : '') +
            '<td>' + (x.text ? '<span class="pill">' + (x.wording === 'tidied' ? 'tidied' : "Zoom's turns") + '</span>' :
              '<span class="pill warn">not built into the project yet</span>') + '</td><td>' +
            (m.state === 'ok' ? '<span class="pill">' + m.kind + '</span>' : '<span class="muted small">' + word + '</span>') +
            '</td><td class="num">' + x.codings + '</td></tr>';
        }).join('') + '</table>'
        : '<p class="muted">No sources yet. Start from your Zoom transcripts on the <a href="' + link('prepare') + '">Prepare</a> page.</p>');
    $$('[data-rmsrc]').forEach(function (b) {
      b.onclick = function () {
        if (!confirm('Remove this source and its codings from the project? This cannot be undone.')) return;
        api(P('source/remove'), { id: b.dataset.rmsrc }).then(loadSummary).then(sources);
      };
    });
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
    return api(P('source/' + V.sid)).then(function (d) {
      V.data = d;
      $('#s-name').textContent = d.name;
      $('#s-lede').textContent = 'Anonymised text · ' + d.blocks.length + (d.transcript ? ' turns' : ' paragraphs') + ' · ' + d.codings.length + ' codings';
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
      var a = b.o, z = b.o + cpLen(b.text);
      var here = cods.filter(function (c) { return c.start < z && c.end > a; });
      var cuts = [a, z];
      here.forEach(function (c) { if (c.start > a) cuts.push(c.start); if (c.end < z) cuts.push(c.end); });
      cuts = cuts.filter(function (v, k, arr) { return arr.indexOf(v) === k; }).sort(function (x, y) { return x - y; });
      var body = '';
      for (var k = 0; k < cuts.length - 1; k++) {
        var s = cuts[k], e = cuts[k + 1];
        var act = here.filter(function (c) { return c.start <= s && c.end >= e; });
        var txt = esc(cpCut(b.text, s - a, e - a));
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
      return parseInt(el.dataset.o, 10) + cpOf(node.nodeValue, offset);
    }
    var spans = $$('#tx span[data-o]').filter(function (s) { return range.intersectsNode(s); });
    if (!spans.length) return null;
    var s = last ? spans[spans.length - 1] : spans[0];
    return parseInt(s.dataset.o, 10) + (last ? cpLen(s.textContent) : 0);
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
    return api(P('coding'), { source: V.sid, start: V.sel.start, end: V.sel.end, codes: ids, note: note })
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
    var d = V.data, box = $('#player'), md = d.media || {};
    if (!d.transcript) { box.hidden = true; return; }
    box.hidden = false;
    if (md.state !== 'ok') {              /* say plainly why there is nothing to play */
      box.innerHTML = '<div class="nomedia"><b>' + ({ nostore: 'No locked store on this computer', online: 'Recording not downloaded to this computer',
        none: 'No recording for this interview', gone: 'Recording not found' }[md.state] || 'No recording') + '</b><br>' + esc(md.why || '') + '</div>';
      return;
    }
    var audio = md.kind === 'audio';
    box.innerHTML = '<div class="bar"><span class="clock">00:00:00</span><label><input type="checkbox" id="pl-follow"> follow</label>' +
      '<select id="pl-rate"><option>0.75</option><option selected>1</option><option>1.25</option><option>1.5</option><option>2</option></select></div>';
    var m = document.createElement(audio ? 'audio' : 'video');
    m.controls = true; m.preload = 'metadata'; m.src = keyed('/media/' + S.pid + '/' + V.sid);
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
      e.textContent = 'The recording could not be opened. It may not be downloaded from OneDrive to this computer: in File Explorer, right-click Qualcite-locked and choose Always keep on this device. If the page has been open a long time, reload it (F5).';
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
          return '<th class="num">' + esc(s.name) + '</th>';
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
      api(P('code/' + cid + '/extracts?children=' + (incl ? 1 : 0))).then(function (r) {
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
      infoDialog('d-name', 'Source name contains', '<p class="lead">Restricts the search to sources whose name contains the text, case-insensitively. Names are made of the group and the pseudonym.</p>' +
        '<table><tr><td><code>COORD</code></td><td>every source with COORD in its name, so every interview in that group</td></tr><tr><td><code>Helena</code></td><td>that participant\'s interviews</td></tr><tr><td><em>(empty)</em></td><td>every source</td></tr></table>') +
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
    var qs = 'q=' + encodeURIComponent(f.q) + '&stem=' + f.stem + '&scope=' + f.scope + '&name=' + encodeURIComponent(f.name) +
      '&code=' + encodeURIComponent(f.code) + '&sort=' + f.sort + f.within.map(function (w) { return '&within=' + encodeURIComponent(w); }).join('');
    fetch(P('search?' + qs), { headers: { 'X-Qualcite-Key': KEY } }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); }).then(function (res) {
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
        (r.unit_hits ? '<a href="' + keyed(P('search.csv?' + qs)) + '">Export CSV</a><a href="#" id="copy-names" title="Copy the names of these sources to the clipboard, comma-separated">copy source names</a>' +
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
    function jsSpans(h) {       /* the hit's marks, as JavaScript counts positions */
      return astral(h.text) ? h.spans.map(function (s) { return [jsOf(h.text, s[0]), jsOf(h.text, s[1])]; }) : h.spans;
    }
    function snippet(h) {
      var t = h.text, sp = jsSpans(h), first = sp.length ? sp[0][0] : 0;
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
      api(P('context?source=' + d.source + '&i=' + h.i)).then(function (c) {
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
              '<div class="body">' + (here ? marked(b.text, jsSpans(h), 0, b.text.length) : esc(b.text)) + '</div></div>';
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
    main.innerHTML = '<h1>AI coding</h1><p class="lede">The AI reads anonymised text and nothing else. Qualcite writes that text to a folder in the project, ' +
      'the AI returns a file of codings, and you import it here.</p>' +
      '<p class="small" id="ai-ho">Which interviews are waiting to be coded, and the other way of handing them over (copy and paste to ' + esc(S.sum.paste_ai) + '), are on the <a href="' + link('handover') + '">Hand-over</a> page.</p>' +
      '<div class="card"><h2 style="margin-top:0">1. Write the export' + info('ai-i-1', 'About the export') + '</h2><p class="small muted">Creates the folder <code>ai_export</code> ' +
      'in the project folder: every interview as numbered turns, and the current codebook.</p>' +
      '<button class="primary" id="ai-ex">Write AI export</button><pre class="out" id="ai-exo" hidden></pre></div>' +
      '<div class="card"><h2 style="margin-top:0">2. Have Claude code it' + info('ai-i-2', 'About connecting Claude') + '</h2><p class="small muted">In Claude, with <b>this project folder and nothing else</b> connected, say:</p>' +
      '<blockquote class="say" id="ai-say">' + esc(S.sum.say.code) + '</blockquote><p>' + copyBtn('ai-say', 'Copy the sentence') + '</p>' +
      '<p class="small muted" style="margin-bottom:0">Claude reads <code>ai_export</code>, follows the instructions Qualcite wrote there (<code>HOW-TO-CODE.md</code>) and writes <code>ai_export/codings.json</code>.</p></div>' +
      '<div class="card"><h2 style="margin-top:0">3. Import the codings' + info('ai-i-3', 'About importing codings') + '</h2><label>Codings file (leave blank for ai_export/codings.json)</label>' +
      '<div class="row"><input type="text" id="ai-path">' + browse('ai-path', 'file', '.json') + '</div><label>Record these codings under the name</label><input type="text" id="ai-user" value="' + esc(S.sum.ai_user) + '">' +
      '<p><button class="primary" id="ai-im">Import codings</button></p><div id="ai-imo"></div></div>' +
      infoDialog('ai-i-1', 'Write the export', '<p class="lead">Writes what the AI is asked to code: the anonymised text of every interview that has been built into the project, and your codebook.</p>' +
        '<p>Run it again whenever the transcripts or the codebook have changed. Interviews not yet built into the project (Prepare, step 6) are left out and counted.</p>') +
      infoDialog('ai-i-2', 'Connecting Claude', '<p class="lead">Connect the project folder, and only that. It holds anonymised material and nothing else, so connecting it whole is safe.</p>' +
        '<p>The sentence names the project folder and the instructions Qualcite wrote in it, so Claude does not have to guess where anything is. Copy it and paste it to Claude.</p>' +
        '<p><strong>Never connect</strong> the OneDrive folder, a drive that stands for it (such as O:), or <code>Qualcite-locked</code>. Those hold the raw transcripts, the recordings and the Anonymisation Table.</p>' +
        '<p>Anonymised is not the same as unidentifiable. Check that your ethics approval allows anonymised text to go to an AI before using this page.</p>') +
      infoDialog('ai-i-3', 'Import the codings', '<p class="lead">Reads the file the AI wrote and adds its codings to the project.</p>' +
        '<table><tr><td>Name</td><td>the codings are recorded under this name. It starts as the name set on the Settings page for Claude\'s codings. Keep it different from your own coder name, or these codings cannot be told from your own.</td></tr>' +
        '<tr><td>Not placed</td><td>a coding whose words Qualcite could not find in the turn it names. Nothing is guessed: it is listed and left out.</td></tr>' +
        '<tr><td>Researchers\' turns</td><td>are never coded</td></tr>' +
        '<tr><td>A code not in the codebook</td><td>a coding may use a code that is already in your codebook, or one the file itself declares. Any other is listed as not placed, so a misspelt code is not quietly made into a new one.</td></tr></table><p>Treat the result as a draft: check it, remove what is wrong, and merge or rename codes on the Codebook page.</p>');
    $('#ai-ex').onclick = function () {
      api(P('ai/export'), {}).then(function (r) {
        var o = $('#ai-exo'); o.hidden = false;
        o.textContent = 'Written to the folder ' + r.folder + ' in the project folder\n' + r.sources + ' sources, ' + r.codes + ' codes in the codebook' +
          (r.not_built_yet ? '\n' + r.not_built_yet + ' sources left out: they have not been built into the project yet (Prepare, step 6)' : '');
      });
    };
    $('#ai-im').onclick = function () {
      api(P('ai/import'), { path: $('#ai-path').value.trim() || undefined, user: $('#ai-user').value.trim() }).then(function (r) {
        $('#ai-imo').innerHTML = '<p><b>' + r.added + '</b> codings added, ' + r.duplicates + ' already present, <b>' +
          r.failures.length + '</b> not placed.</p>' +
          (r.failures.length ? '<pre class="out">' + esc(r.failures.join('\n')) + '</pre>' : '') +
          ((r.unused || []).length ? '<p class="small muted">Codes in the file\'s codebook that no coding uses: ' + esc(r.unused.join('; ')) + '</p>' : '') +
          '<table><tr><th>Code</th><th class="num">Codings</th><th class="num">Sources</th></tr>' + r.codes.map(function (c) {
            return '<tr><td>' + esc(c.code) + '</td><td class="num">' + c.codings + '</td><td class="num">' + c.sources + ' of ' + r.n_sources + '</td></tr>';
          }).join('') + '</table>';
        loadSummary();
      });
    };
  }

  /* ---------- hand over: what is waiting for an AI, and the two ways of handing it over ---------- */
  function copyText(text, done) {
    function ok() { toast(done || 'Copied'); }
    function byHand() {
      var ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { if (document.execCommand('copy')) ok(); else throw new Error(); } catch (e) { toast('The browser would not copy it. Select the text and copy it yourself.', true); }
      ta.remove();
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, byHand); else byHand();
  }
  function copyBtn(id, label) { return '<button type="button" class="copy" data-copy="' + id + '">' + (label || 'Copy') + '</button>'; }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-copy]');
    if (!b) return;
    var el = document.getElementById(b.dataset.copy);
    if (el) copyText(/^(TEXTAREA|INPUT)$/.test(el.tagName) ? el.value : el.textContent);
  });
  function handPage() {
    chrome('handover');
    var R = null, ai = S.sum.paste_ai;
    var T = { kind: 'tidy', box: 'pt', src: '', piece: null, last: null }, C = { kind: 'code', box: 'pc', src: '', piece: null, last: null };
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
    function route(id, title, dialog, body) { return '<div class="route" id="' + id + '"><h3>' + title + info(dialog, 'About this way of handing over') + '</h3>' + body + '</div>'; }
    function job(id, n, title, dialog) {
      return '<div class="card job" id="ho-' + id + '"><h2 style="margin-top:0"><span class="num">' + n + '</span>' + title + info(dialog, 'About this job') +
        '<span class="state" id="hs-' + id + '"></span></h2><div id="hw-' + id + '"></div><div class="routes">' +
        route('hc-' + id, 'With Claude', 'ho-i-claude', '<div id="hcb-' + id + '"></div>') +
        (id === 'review' ? route('hp-review', 'By copy and paste', 'ho-i-paste', '<p class="small muted">The second look is not offered by copy and paste: it needs every transcript read in full, side by side. Use Claude, or read the anonymised transcripts yourself.</p>')
          : route('hp-' + id, 'By copy and paste: ' + esc(ai), 'ho-i-paste', (S.sum.paste_url ? '<p class="small" data-open-ai><a href="' + esc(S.sum.paste_url) + '" target="_blank" rel="noopener noreferrer">Open ' + esc(ai) + '</a> <span class="muted">in a new tab. The address is the one on the Settings page; Qualcite itself contacts nothing.</span></p>' : '') + '<div id="' + (id === 'tidy' ? 'pt' : 'pc') + '"></div>')) +
        '</div></div>';
    }
    main.innerHTML = '<h1>Hand over to an AI</h1><p class="lede">What in this project is waiting for an AI, and what to do about it. An AI reads anonymised text and nothing else. ' +
      'There are two ways to hand work over: to Claude, which is given the project folder, or by copy and paste to ' + esc(ai) + '. Qualcite itself never contacts an AI.</p>' +
      '<div id="ho-sum"></div><div id="ho-you"></div>' +
      '<div class="card" id="ho-folder"><h2 style="margin-top:0">The folder an AI is given' + info('ho-i-folder', 'About the folder an AI is given') + '</h2>' +
      '<p class="small muted">For Claude, connect this folder and nothing else. It is the project folder, and it holds anonymised material only.</p>' +
      '<div class="row"><div class="locked-line" style="flex:1"><code id="ho-path">' + esc(S.sum.folder) + '</code></div>' + copyBtn('ho-path', 'Copy the path') + '</div>' +
      '<p class="small" style="margin-bottom:0"><strong>Never connect</strong> the OneDrive folder, a drive that stands for it (such as O:), or <code>Qualcite-locked</code>.</p></div>' +
      job('review', 1, 'A second look at the anonymised text', 'ho-i-review') +
      job('tidy', 2, 'Tidying the wording', 'ho-i-tidy') +
      job('code', 3, 'A first pass at coding', 'ho-i-code') +
      infoDialog('ho-i-folder', 'The folder an AI is given', '<p class="lead">The project folder holds anonymised material and nothing else, and says nothing about where the raw transcripts, the recordings or the Anonymisation Table are. So it is safe to connect whole.</p>' +
        '<table><tr><td>Copy the path</td><td>puts the folder\'s address on the clipboard, to paste where Claude asks which folder to add.</td></tr>' +
        '<tr><td>Never connect</td><td>your OneDrive folder, a drive letter that stands for it, or <code>Qualcite-locked</code>. Any of those would hand over everything identifiable.</td></tr></table>' +
        '<p>Qualcite cannot check what you connect. Anonymised is not the same as unidentifiable: check that your ethics approval allows anonymised text to go to an AI at all.</p>') +
      infoDialog('ho-i-review', 'A second look at the anonymised text', '<p class="lead">Your table can only replace what you put in it. Claude reads the anonymised transcripts and points out what could still identify someone: a misheard name, a role only one person holds.</p>' +
        '<table><tr><td>Waiting</td><td>a transcript whose present wording has not had a second look. Anonymising a transcript again puts it back on the list, because its wording has changed.</td></tr>' +
        '<tr><td>What comes back</td><td>a file of suggestions. Step 4 of the Prepare page lists them and you accept or reject each one.</td></tr>' +
        '<tr><td>Skipped</td><td>if step 4 is ticked Skip on the Prepare page, nothing is listed here.</td></tr></table>' +
        '<p>This is optional. Claude sees whatever your table missed: that is the cost of the check.</p>') +
      infoDialog('ho-i-tidy', 'Tidying the wording', '<p class="lead">Zoom breaks speech into fragments. An AI joins them into readable turns without changing what was said.</p>' +
        '<table><tr><td>Not made ready</td><td>the transcript has not been cut into pieces yet. <em>Get the transcripts ready</em> does that.</td></tr>' +
        '<tr><td>To tidy / tidied in part</td><td>pieces are waiting. A transcript counts as tidied only when every piece has its tidied turns.</td></tr>' +
        '<tr><td>Anonymised again</td><td>the transcript was anonymised after it was made ready. Its earlier tidied turns are never used, because they could still hold what you have since replaced. Make it ready and tidy it again.</td></tr></table>' +
        '<p>This is optional: without it, Qualcite uses Zoom\'s own turns with repeated words removed. Whichever way the tidied turns arrive, the same check is run on them before they are used.</p>') +
      infoDialog('ho-i-code', 'A first pass at coding', '<p class="lead">An AI reads the interviews and your codebook and suggests coded passages. Treat the result as a draft.</p>' +
        '<table><tr><td>Waiting</td><td>an interview that is built into the project and has no coding at all.</td></tr>' +
        '<tr><td>Checked</td><td>every coding is placed on its passage before it is kept: its words must be found in the turn it names, in a participant\'s turn, with a code that is in your codebook or declared with the coding.</td></tr>' +
        '<tr><td>Labelled</td><td>AI codings are recorded under a name of their own (<em>' + esc(S.sum.ai_user) + '</em> for Claude, <em>' + esc(ai) + ' (auto)</em> by copy and paste), so you can tell them from yours. The names are set on the Settings page.</td></tr></table>') +
      infoDialog('ho-i-claude', 'Handing over to Claude', '<p class="lead">Claude, in the Claude desktop app, reads the folder you connect and writes its work back into it.</p>' +
        '<table><tr><td>1. Make it ready</td><td>Qualcite writes, in the project folder, a plain set of instructions for the job and whatever goes with it. Click it again whenever the project has changed.</td></tr>' +
        '<tr><td>2. Connect the folder</td><td>the project folder, and only that.</td></tr>' +
        '<tr><td>3. Say the sentence</td><td>Copy it and paste it to Claude. It names the folder and the instructions to follow, so Claude does not have to guess where anything is.</td></tr>' +
        '<tr><td>4. Come back here</td><td>each job says what to do with what Claude wrote.</td></tr></table>') +
      infoDialog('ho-i-paste', 'Handing over by copy and paste', '<p class="lead">For an AI that cannot be given a folder, such as the University\'s Spark. You carry the text across yourself, a piece at a time.</p>' +
        '<table><tr><td>Copy</td><td>puts the instructions and one piece of anonymised text on the clipboard. Paste it into the AI and send it.</td></tr>' +
        '<tr><td>Paste the reply</td><td>copy the AI\'s whole reply, paste it into the box, and click Check and save. Qualcite finds the answer inside the reply and checks it exactly as it checks Claude\'s work.</td></tr>' +
        '<tr><td>One thread</td><td>keep one conversation for one interview, so a correction can be asked for in the same place.</td></tr></table>' +
        '<p>Qualcite sends nothing anywhere: the text leaves this computer only when you paste it. The name shown for this AI is set on the Settings page. Use one way or the other for an interview, not both.</p>') +
      infoDialog('ho-i-ready', 'Make it ready', '<p class="lead">Writes what the AI needs into the project folder. It changes no transcript and no coding.</p>' +
        '<table><tr><td>Second look</td><td>the instructions (<code>work/review/HOW-TO-REVIEW.md</code>), with the list of transcripts still to read and a copy of Qualcite\'s guidance on identifiers. The same as <em>Make it ready for Claude</em> in step 4 of the Prepare page.</td></tr>' +
        '<tr><td>Tidying</td><td>cuts each anonymised transcript into numbered pieces and writes the instructions (<code>work/tidy/HOW-TO-TIDY.md</code>). The same as <em>Get the transcripts ready</em> on the Prepare page.</td></tr>' +
        '<tr><td>Coding</td><td>writes the AI export: every interview as numbered turns, your codebook, and the instructions (<code>ai_export/HOW-TO-CODE.md</code>). The same as <em>Write AI export</em> on the AI coding page.</td></tr></table>') +
      infoDialog('ho-i-src', 'Which interview', '<p class="lead">Copy and paste works on one interview at a time. The list says how far each has got.</p><p>What you have saved is kept: you can stop at any piece and carry on later from the next one.</p>') +
      infoDialog('ho-i-reply', 'The reply', '<p class="lead">Paste everything the AI replied, from its first character to its last. Anything it wrote around the answer does no harm.</p>' +
        '<table><tr><td>Check and save</td><td>finds the answer in the reply and checks it. If it passes it is saved; if not, nothing is saved and the page says what is wrong.</td></tr>' +
        '<tr><td>Copy the correction request</td><td>puts a message on the clipboard that tells the AI exactly what was wrong. Paste it into the same conversation, then paste the new reply here.</td></tr>' +
        '<tr><td>Accept as they are</td><td>offered for tidying when there are warnings but no errors: for example, a word the AI corrected. Read the warnings first.</td></tr>' +
        '<tr><td>Leave those out</td><td>offered for coding: keeps the codings that could be placed and drops the ones that could not.</td></tr>' +
        '<tr><td>Do this piece again</td><td>sets aside what was saved for it, so you can paste a new reply. For tidying, later pieces of that transcript are set aside too.</td></tr></table>') +
      infoDialog('ho-i-import', 'Import the codings', '<p class="lead">Adds the codings you have kept for this interview to the project, through the same import as Claude\'s.</p>' +
        '<table><tr><td>New codes</td><td>codes the AI proposed. Untick any you do not want: codings that used only those codes are left out with them.</td></tr>' +
        '<tr><td>Recorded under</td><td><em>' + esc(ai) + ' (auto)</em>, so they can be told from your own.</td></tr></table><p>Then read the result as a draft: remove what is wrong, and merge or rename codes on the Codebook page.</p>');

    function namesOf(key, label, warn) {
      var w = R.waiting[key];
      return w.n ? '<p class="names"><span class="pill' + (warn ? ' warn' : '') + '">' + w.n + ' ' + label + '</span> ' + w.names.map(esc).join(', ') + '</p>' : '';
    }
    function claudeSteps(id, readyHtml) {
      return '<ol class="steps"><li>' + readyHtml + '</li><li>Connect the project folder (above) to Claude, and nothing else.</li>' +
        '<li>Say to Claude:<blockquote class="say" id="ho-say-' + id + '">' + esc(R.say[id]) + '</blockquote>' + copyBtn('ho-say-' + id, 'Copy the sentence') + '</li>' +
        '<li>' + esc(R.writes[id]) + '</li><li>' + esc(R.then[id]) + ' <a href="' + link(id === 'code' ? 'ai' : 'prepare') + '">Go there</a></li></ol>';
    }
    function readyBtn(id, label, done, note) {
      return '<button type="button" data-ready="' + id + '">' + label + '</button>' + info('ho-i-ready', 'About making it ready') + ' ' +
        (done ? '<span class="pill ok" id="ho-ready-' + id + '">ready</span>' : '<span class="pill warn" id="ho-ready-' + id + '">' + note + '</span>') +
        '<span class="small muted" id="ho-readyout-' + id + '"></span>';
    }
    function state(id, n, text) { var e = $('#hs-' + id); e.textContent = text; e.className = 'state' + (n ? '' : ' done'); }
    function draw() {
      var w = R.waiting, skip4 = R.skip.indexOf(4) >= 0, skip5 = R.skip.indexOf(5) >= 0;
      $('#ho-sum').innerHTML = '<div class="grid"><div class="stat"><b id="ho-n">' + R.interviews + '</b>anonymised transcripts</div>' +
        '<div class="stat"><b id="ho-ai">' + R.for_ai + '</b>waiting for an AI</div><div class="stat"><b>' + R.review.n + '</b>for a second look</div>' +
        '<div class="stat"><b>' + R.tidy.n + '</b>to tidy</div><div class="stat"><b>' + R.code.n + '</b>to code</div></div>' +
        (!R.interviews ? '<div class="notice">There are no anonymised transcripts yet, so nothing can be handed over. Start on the <a href="' + link('prepare') + '">Prepare</a> page.</div>'
          : !R.for_ai ? '<p class="counts" id="ho-none">Nothing is waiting for an AI.</p>' : '');
      var you = '', store = '';
      if (R.raw_without) you += '<li><b>' + plural(R.raw_without, 'raw transcript') + '</b> in the locked store ' + (R.raw_without === 1 ? 'has' : 'have') + ' no anonymised transcript, so an AI cannot be given ' + (R.raw_without === 1 ? 'it' : 'them') +
        '. The usual cause is a speaker who is not in your table yet: on the Prepare page, find the names again (step 2), fill in the new speaker, build the table and anonymise (step 3).</li>';
      if (R.raw_without === null) store = '<li id="ho-nostore">This computer does not know where the locked store is, so Qualcite cannot say whether every raw transcript has been anonymised, and a suggestion from a second look cannot be accepted or rejected here, because each decision is recorded in the locked store. Everything below works on what is in the project folder. <a href="' + link('settings') + '">Confirm the locked store on the Settings page</a></li>';
      if (w.no_group.n) you += '<li><b>' + plural(w.no_group.n, 'interview has', 'interviews have') + ' no group:</b> ' + w.no_group.names.map(esc).join(', ') + '. Step 3 of Prepare says why and what to do: either the group is blank in the table, or the interview is not matched to a participant.</li>';
      if (w.not_built.n) you += '<li><b>' + plural(w.not_built.n, 'transcript is', 'transcripts are') + ' not built into the project yet:</b> ' + w.not_built.names.map(esc).join(', ') + '. Step 6 of Prepare does that; an interview can only be coded once it is built in.</li>';
      if (w.changed.n) you += '<li><b>' + plural(w.changed.n, 'interview has', 'interviews have') + ' changed since ' + (w.changed.n === 1 ? 'it was' : 'they were') + ' built into the project:</b> ' + w.changed.names.map(esc).join(', ') + '. Run step 6 of Prepare again.</li>';
      $('#ho-you').innerHTML = you || store ? '<div class="card" id="ho-yours"><h2 style="margin-top:0">First, on your side</h2><ul class="plainlist">' + store + you + '</ul>' +
        (you ? '<p style="margin-bottom:0"><a href="' + link('prepare') + '">Go to Prepare</a></p>' : '') + '</div>' : '';
      /* 1: the second look */
      state('review', R.review.n, skip4 ? 'skipped' : R.review.n ? R.review.n + ' waiting' : 'nothing waiting');
      $('#hw-review').innerHTML = skip4 ? '<p class="small muted">Step 4 is ticked Skip on the Prepare page, so no transcript is listed for a second look.</p>'
        : (namesOf('not_reviewed', 'not yet looked at') || '<p class="small muted">Every anonymised transcript has had a second look in its present wording.</p>') +
          (R.review.suggestions ? '<div class="notice" id="ho-sug">' + plural(R.review.suggestions, 'suggestion is', 'suggestions are') + ' waiting for your decision. <a href="' + link('prepare') + '">Go to step 4 of Prepare</a></div>' : '') +
          (R.review.problem ? '<div class="error">' + esc(R.review.problem) + '</div>' : '');
      $('#hcb-review').innerHTML = claudeSteps('review', readyBtn('review', 'Make it ready for Claude', R.review.ready, 'not made ready'));
      /* 2: tidying */
      state('tidy', R.tidy.n, skip5 ? 'skipped' : R.tidy.n ? R.tidy.n + ' waiting' : 'nothing waiting');
      $('#hw-tidy').innerHTML = skip5 ? '<p class="small muted">Step 5 is ticked Skip on the Prepare page: Zoom\'s own turns are used, and nothing is listed for tidying.</p>'
        : (namesOf('not_ready', 'not made ready') + namesOf('tidy_again', 'anonymised again: to be made ready and tidied again', true) + namesOf('to_tidy', 'ready, not tidied') + namesOf('tidy_part', 'tidied in part')) ||
          '<p class="small muted">Every anonymised transcript is tidied.</p>';
      $('#hcb-tidy').innerHTML = claudeSteps('tidy', readyBtn('tidy', 'Get the transcripts ready', R.tidy.ready, 'not made ready'));
      /* 3: coding */
      state('code', R.code.n, R.code.n ? R.code.n + ' waiting' : 'nothing waiting');
      $('#hw-code').innerHTML = namesOf('not_coded', 'built in, with no coding') || '<p class="small muted">Every interview that is built into the project has some coding.</p>';
      $('#hcb-code').innerHTML = claudeSteps('code', readyBtn('code', 'Write the AI export', R.code.ready, R.code.export === 'behind' ? 'the export is behind the project' : 'not written')) +
        (R.code.returned ? '<p class="small muted" style="margin-bottom:0">A file of codings (<code>ai_export/codings.json</code>) is in the project folder. Import it on the <a href="' + link('ai') + '">AI coding</a> page if you have not.</p>' : '');
      fillSelect(T, R.paste.tidy.filter(function (x) { return !skip5; }), function (x) {
        return x.name + ' (' + ({ notready: 'not made ready', again: 'anonymised again: make ready first', done: 'tidied' }[x.stage] || x.saved.length + ' of ' + x.pieces + ' pieces saved') + ')';
      }, skip5 ? 'Step 5 is ticked Skip on the Prepare page.' : 'There are no anonymised transcripts yet.');
      fillSelect(C, R.paste.code.filter(function (x) { return x.stage !== 'notbuilt'; }), function (x) {
        return x.name + ' (' + (x.stage === 'imported' ? 'imported' : x.saved.length + ' of ' + x.sections + ' sections kept') + '; ' + plural(x.codings, 'coding') + ' in the project)';
      }, 'No interview is built into the project yet (Prepare, step 6).');
    }
    /* --- copy and paste --- */
    function fillSelect(X, list, label, none) {
      var box = $('#' + X.box);
      if (!$('#' + X.box + '-src')) {
        box.innerHTML = '<p class="small muted">One interview at a time, one ' + (X.kind === 'tidy' ? 'piece' : 'section') + ' at a time. Qualcite prepares what you paste into ' + esc(ai) + ', and checks what comes back.</p>' +
          '<label>Interview' + info('ho-i-src', 'About choosing the interview') + '</label><select id="' + X.box + '-src"></select><div id="' + X.box + '-body"></div>';
        $('#' + X.box + '-src').onchange = function () { X.src = this.value; X.piece = null; X.last = null; loadPiece(X); };
      }
      var sel = $('#' + X.box + '-src');
      sel.innerHTML = '<option value="">' + (list.length ? 'Choose an interview&hellip;' : esc(none)) + '</option>' + list.map(function (x) {
        return '<option value="' + x.id + '"' + (x.id === X.src ? ' selected' : '') + '>' + esc(label(x)) + '</option>';
      }).join('');
      sel.disabled = !list.length;
    }
    function loadPiece(X, k) {
      var body = $('#' + X.box + '-body');
      if (!X.src) { body.innerHTML = ''; return Promise.resolve(); }
      return api(P('paste/' + X.kind + '?source=' + X.src + (k ? '&k=' + k : '')), null, true).then(function (p) { X.piece = p; drawPiece(X); },
        function (e) { X.piece = null; body.innerHTML = '<div class="notice">' + esc(e.message) + '</div>'; });
    }
    function drawPiece(X) {
      var p = X.piece, b = X.box, word = X.kind === 'tidy' ? 'piece' : 'section', Word = X.kind === 'tidy' ? 'Piece' : 'Section';
      var done = p.all_saved ? (X.kind === 'tidy'
        ? '<div class="counts" id="pt-all">Every piece of this transcript is saved. <button type="button" id="pt-check">Check the tidied wording</button> Then build it into the project: <a href="' + link('prepare') + '">step 6 of Prepare</a>.<span id="pt-checkout"></span></div>'
        : '<div class="counts" id="pc-all"><b>Every section of this interview has its codings.</b><div id="pc-kept"></div></div>') : '';
      $('#' + b + '-body').innerHTML = '<p class="piece-head"><b id="' + b + '-which">' + Word + ' ' + p.k + ' of ' + p.of + '</b> <span class="muted small">' +
        (X.kind === 'tidy' ? 'cues ' + p.first + ' to ' + p.last : 'turns #' + p.first + ' to #' + p.last) + '</span> ' +
        (p.saved ? '<span class="pill ok" id="' + b + '-saved">saved' + (X.kind === 'code' ? ': ' + plural(p.kept, 'coding') : '') + '</span>' : '<span class="pill warn">not done yet</span>') +
        ' <button type="button" class="link" id="' + b + '-prev"' + (p.k <= 1 ? ' disabled' : '') + '>&lsaquo; previous</button> <button type="button" class="link" id="' + b + '-next"' + (p.k >= p.of ? ' disabled' : '') + '>next &rsaquo;</button></p>' +
        '<p><button type="button" class="primary" id="' + b + '-copy">Copy ' + word + ' ' + p.k + '</button> <span class="small muted">then paste it into ' + esc(ai) + ' and send it</span></p>' +
        '<details class="seen"><summary>See what is copied</summary><textarea readonly id="' + b + '-text" class="tall"></textarea></details>' +
        '<label>Paste ' + esc(ai) + '\'s whole reply here' + info('ho-i-reply', 'About the reply') + '</label><textarea id="' + b + '-reply" spellcheck="false" placeholder="Copy the whole reply, and paste it here"></textarea>' +
        '<p><button type="button" class="primary" id="' + b + '-go">Check and save</button>' + (p.saved ? ' <button type="button" id="' + b + '-redo">Do this ' + word + ' again</button>' : '') + '</p>' +
        '<div id="' + b + '-out"></div>' + (p.notes ? '<p class="small muted" id="' + b + '-notes"><b>' + esc(ai) + '\'s notes on this ' + word + ':</b> ' + esc(p.notes) + '</p>' : '') + done;
      $('#' + b + '-text').value = p.text;
      $('#' + b + '-copy').onclick = function () { copyText(p.text, Word + ' ' + p.k + ' copied. Paste it into ' + ai + '.'); };
      $('#' + b + '-prev').onclick = function () { loadPiece(X, p.k - 1); };
      $('#' + b + '-next').onclick = function () { loadPiece(X, p.k + 1); };
      $('#' + b + '-go').onclick = function () { send(X, {}); };
      if ($('#' + b + '-redo')) $('#' + b + '-redo').onclick = function () {
        if (!confirm(X.kind === 'tidy' ? 'Set aside the tidied turns saved for this piece and for the later pieces of this transcript?' : 'Set aside the codings kept for this section?')) return;
        api(P('paste/' + X.kind + '/clear'), { source: X.src, k: p.k }).then(function () { return load(); }).then(function () { return loadPiece(X, p.k); });
      };
      if ($('#pt-check') && X.kind === 'tidy') $('#pt-check').onclick = function () {
        api(P('prep/tidy-check'), {}).then(function (r) { $('#pt-checkout').textContent = ' ' + (r.counts.errors ? 'There are errors to fix: see step 5 of Prepare. ' : '') + 'Across all transcripts: ' + counts(r.counts); });
      };
      if (X.kind === 'code' && p.all_saved) drawKept();
      if (X.last) showResult(X, X.last);
    }
    function send(X, extra) {
      var b = X.box, p = X.piece, reply = $('#' + b + '-reply').value;
      var body = { source: X.src, k: p.k, reply: reply };
      Object.keys(extra).forEach(function (k) { body[k] = extra[k]; });
      $('#' + b + '-go').disabled = true;
      api(P('paste/' + X.kind), body).then(function (r) {
        if (r.saved) {
          toast((X.kind === 'tidy' ? plural(r.rows, 'row') : plural(r.placed, 'coding')) + ' saved');
          X.last = null;
          return load().then(function () { return loadPiece(X, r.left ? null : p.k); });
        }
        X.last = r; showResult(X, r); $('#' + b + '-go').disabled = false;
      }, function () { $('#' + b + '-go').disabled = false; });
    }
    function showResult(X, r) {
      var b = X.box, html = '<div class="error" id="' + b + '-bad"><b>Not saved.</b> ';
      if (X.kind === 'tidy') {
        html += (r.errors.length ? plural(r.errors.length, 'error') : 'No errors') + ', ' + plural(r.warnings.length, 'warning') + (r.rows ? ' in ' + plural(r.rows, 'row') : '') + '.<ul>' +
          r.errors.map(function (e) { return '<li>' + esc(e) + '</li>'; }).join('') + r.warnings.map(function (e) { return '<li class="warn-text">warning: ' + esc(e) + '</li>'; }).join('') + '</ul>';
      } else {
        html += (r.errors.length ? esc(r.errors.join(' ')) : r.placed + ' placed, ' + r.refused.length + ' could not be placed.') + '<ul>' +
          r.refused.map(function (x) { return '<li>' + esc(x.t) + ' &ldquo;' + esc(x.from) + '&rdquo;: ' + esc(x.why) + '</li>'; }).join('') + '</ul>';
      }
      html += '</div><p>' + (r.fix ? '<button type="button" id="' + b + '-fix">Copy the correction request</button> ' : '') +
        (X.kind === 'tidy' && !r.errors.length && r.warnings.length ? '<button type="button" id="pt-accept">Accept the rows as they are</button>' : '') +
        (X.kind === 'code' && !r.errors.length && r.refused.length ? '<button type="button" id="pc-drop">Leave those out and keep the rest</button>' : '') + '</p>';
      $('#' + b + '-out').innerHTML = html;
      if ($('#' + b + '-fix')) $('#' + b + '-fix').onclick = function () { copyText(r.fix, 'Copied. Paste it into the same conversation, then paste the new reply here.'); };
      if ($('#pt-accept') && X.kind === 'tidy') $('#pt-accept').onclick = function () { send(X, { accept: true }); };
      if ($('#pc-drop') && X.kind === 'code') $('#pc-drop').onclick = function () { send(X, { drop: true }); };
    }
    function drawKept() {
      api(P('paste/code/kept?source=' + C.src)).then(function (k) {
        var box = $('#pc-kept');
        if (!box) return;
        box.innerHTML = '<p>' + plural(k.codings, 'coding') + ' kept' + (C.piece.imported ? ', and imported.' : '.') + '</p>' +
          (k['new'].length ? '<p class="small"><b>New codes ' + esc(ai) + ' proposes</b> (untick any you do not want):</p>' + k['new'].map(function (c, i) {
            return '<label class="check"><input type="checkbox" checked data-newcode="' + i + '"> <b>' + esc(c.code) + '</b> <span class="muted">' + esc(c.description || '(no description given)') + '</span></label>';
          }).join('') : '') +
          '<p style="margin-bottom:0"><button type="button" class="primary" id="pc-import"' + (k.codings ? '' : ' disabled') + '>Import ' + plural(k.codings, 'coding') + '</button>' + info('ho-i-import', 'About importing') + '</p><div id="pc-imported"></div>';
        $('#pc-import').onclick = function () {
          var drop = [];
          $$('[data-newcode]', box).forEach(function (c) { if (!c.checked) drop.push(k['new'][+c.dataset.newcode].code); });
          this.disabled = true;
          api(P('paste/code/import'), { source: C.src, drop_codes: drop }).then(function (r) {
            return loadSummary().then(load).then(function () {
              if ($('#pc-imported')) $('#pc-imported').innerHTML = '<p id="pc-done"><b>' + r.added + '</b> codings added under <span class="pill ai">' + esc(r.user) + '</span>, ' + r.duplicates + ' already present, <b>' + r.failures.length + '</b> not placed.</p>' +
                (r.failures.length ? '<pre class="out">' + esc(r.failures.join('\n')) + '</pre>' : '');
            });
          }, function () { if ($('#pc-import')) $('#pc-import').disabled = false; });
        };
      });
    }
    function load() { return api(P('handover')).then(function (r) { if (!$('#ho-sum')) return;   /* the page was left before the answer came */
      R = r; draw(); }); }
    main.onclick = function (e) {
      var b = e.target.closest('[data-ready]');
      if (!b) return;
      var id = b.dataset.ready, label = b.textContent;
      b.disabled = true; b.textContent = 'Working…';
      api(P('handover/ready'), { what: id }).then(function (r) {
        R = r.report; draw();
        var out = $('#ho-readyout-' + id);
        if (out) out.textContent = ' ' + counts(r.counts);
        toast('Ready');
        if (id === 'tidy' && T.src) loadPiece(T);
        if (id === 'code') loadSummary();
      }, function () { b.disabled = false; b.textContent = label; });
    };
    load();
  }

  /* ---------- prepare: Zoom transcripts to anonymised sources ---------- */
  function prepPage() {
    chrome('prepare');
    var st = null;
    main.innerHTML = '<h1>Prepare transcripts</h1><p class="lede">From Zoom\'s transcript files to anonymised sources you can read, play and code, in six steps. ' +
      'Real names are replaced before any AI sees the text, and nothing identifiable is written to the project folder. Work down the page; each step says when it is done. ' +
      'Click a step\'s heading to fold it away.</p>' +
      '<p class="small" id="pp-ho">What is waiting for an AI, and both ways of handing it over, are on the <a href="' + link('handover') + '">Hand-over</a> page.</p>' +
      '<p class="small"><button class="link" data-foldall="1">Fold all</button> &middot; <button class="link" data-foldall="0">Unfold all</button></p><div id="pp"></div>';
    var skippable = { 4: 1, 5: 1 }, fkey = 'qc-prepfold-' + S.pid, folds = {};
    try { folds = JSON.parse(localStorage.getItem(fkey) || '{}') || {}; } catch (e) { folds = {}; }
    function saveFolds() { try { localStorage.setItem(fkey, JSON.stringify(folds)); } catch (e) {} }
    function skipped(n) { return st.skip.indexOf(n) >= 0; }
    function skipNote(n) {
      if (n === 4) return 'Skipped. Claude does not review the anonymised text.';
      return 'Skipped. Step 6 uses Zoom\'s own turns, with repeated words removed.';
    }
    function card(n, title, id, body) {
      var sk = skippable[n] && skipped(n), folded = !!folds[n];
      return '<div class="card step' + (folded ? ' folded' : '') + (sk ? ' skipped' : '') + '" id="st-' + n + '">' +
        '<h2 style="margin-top:0" data-fold="' + n + '" title="Click to fold or unfold this step">' +
        '<button type="button" class="fold" aria-expanded="' + (folded ? 'false' : 'true') + '" aria-label="Fold or unfold step ' + n + '"></button>' +
        '<span class="num">' + n + '</span>' + title + info(id, 'About this step') +
        '<span class="state" id="ss-' + n + '"></span>' +
        (skippable[n] ? '<label class="skip" title="Leave this step out"><input type="checkbox" data-skip="' + n + '"' + (sk ? ' checked' : '') + '> Skip</label>' : '') +
        '</h2><div class="body">' + (sk ? '<p class="small muted" style="margin:0">' + skipNote(n) + '</p>' : body) +
        '<p class="counts" id="sc-' + n + '" hidden></p><pre class="out" id="so-' + n + '" hidden></pre></div></div>';
    }
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
    /* The sentence names an instruction file, so it is offered only once that file is in the project folder. */
    function sayFor(job, after) {
      if (!st.ready[job]) return '<p class="small muted" id="pp-nosay-' + job + '">The sentence to give Claude appears here once you have clicked the button above: until then, the instructions it names are not in the project folder.' + after + '</p>';
      return '<p class="small muted">Then, in Claude, with <b>this project folder and nothing else</b> connected, say:</p>' +
        '<blockquote class="say" id="pp-say-' + job + '">' + esc(st.say[job]) + '</blockquote><p>' + copyBtn('pp-say-' + job, 'Copy the sentence') + after + '</p>';
    }
    function draw() {
      var off = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      var need = st.locked_known && !st.openpyxl ? '<div class="error" style="margin-bottom:12px">Steps 2 and 3 need a small add-on for Python. Close Qualcite, double-click ' +
        '<b>Install-pipeline-requirements.cmd</b> in the <b>tools</b> folder inside the Qualcite folder, and start Qualcite again.</div>' : '';
      var noStore = st.locked_known ? '' : '<div class="notice" style="margin-bottom:12px"><b>Preparing transcripts is not available on this computer yet.</b> ' + esc(st.why) +
        ' <a href="' + link('settings') + '">Go to Settings</a><br>Steps 5 and 6 work on the anonymised transcripts already in the project folder, so they are still available.</div>';
      var unid = st.groups.length ? Math.min(st.not_identified || 0, st.no_group) : 0, blank = st.no_group - unid;
      var groupNote = (blank ? '<div class="notice" id="nogroup"><b>' + plural(blank, 'interview has', 'interviews have') + ' no group.</b> Qualcite never assigns one. To fix it: click <em>Open the table</em>, go to the <b>Participants</b> sheet, ' +
        'choose the group for each participant in the <b>Group</b> column (one of: ' + st.groups.map(esc).join(', ') + '), save and close Excel, then click <em>Anonymise the transcripts</em> again. ' +
        'The transcript is renamed to start with its group and keeps its coding.</div>' : '') +
        (unid ? '<div class="notice" id="noperson"><b>' + plural(unid, 'interview is', 'interviews are') + ' not matched to a participant, so ' + (unid === 1 ? 'it has' : 'they have') + ' no group.</b> ' +
        'This is not about the Group column: the participant may well have a group there. In ' + (unid === 1 ? 'this transcript' : 'each of these transcripts') + ' no speaker label is one of the names on a row of the <b>Participants</b> sheet, ' +
        'so Qualcite cannot tell whose interview it is and has named it <code>Interview</code>. To fix it: click <em>Open the audit folder</em>; the audit file of each such transcript says <em>Interviewee: not identified</em> and lists its speaker labels. ' +
        'Click <em>Open the table</em>, go to the <b>Participants</b> sheet, and add the participant\'s label, exactly as the audit file writes it, to that participant\'s row in the <b>Real-name variants</b> column (after a semicolon if the cell already has something). ' +
        'Save and close Excel, then click <em>Anonymise the transcripts</em> again. The transcript is renamed <code>Group_Pseudonym</code> and keeps its coding.</div>' : '');
      $('#pp').innerHTML = need + noStore +
        card(1, 'Where the identifiable files are', 'p-1',
          (st.locked_known ? '<p class="small muted">The locked store for this project, on this computer. Put the Zoom <code>.vtt</code> transcripts in its <code>raw</code> folder and the recordings in its <code>recordings</code> folder. Nothing is copied from there.</p>' +
            '<div class="locked-line"><code>' + esc(st.locked) + '</code></div>' +
            '<div class="grid"><div class="stat"><b>' + st.raw + '</b>Zoom transcripts in <code>raw</code></div><div class="stat"><b>' + st.recordings + '</b>recordings in <code>recordings</code></div>' +
            '<div class="stat"><b>' + st.with_recording + '</b>interviews matched to a recording</div></div>' +
            '<p><button data-open="locked">Open the locked store</button> <button data-open="raw">Open the raw folder</button> <button data-open="recordings">Open the recordings folder</button> <button class="link" data-reload>Count again</button></p>'
            : '<p class="small muted">' + esc(st.why) + '</p>')) +
        card(2, 'Decide what to replace', 'p-2',
          '<p class="small muted">Qualcite lists every speaker and every likely name in an Excel workbook. You decide what each becomes' + (st.groups.length ? ', and which group each participant belongs to' : '') + '. No AI is involved, and Qualcite never shows what is in the workbook.</p>' +
          '<p><button data-act="scan"' + off + '>Find the names</button> <button data-open="review"' + off + '>Open the review workbook</button> ' +
          '<button class="primary" data-act="build"' + off + '>Build the table from my decisions</button> <button data-open="table"' + off + '>Open the table</button> <button data-open="check"' + off + '>Open the table check</button></p>') +
        card(3, 'Anonymise', 'p-3',
          '<p class="small muted">Applies your table to every transcript and writes the anonymised copies into the project folder. The result is the same every time, so fixing a gap means adding a row and running this again.</p>' +
          '<p><button class="primary" data-act="apply"' + off + '>Anonymise the transcripts</button> <button data-open="audit"' + off + '>Open the audit folder</button> <button data-open="anonymised">Open the anonymised transcripts</button></p>' + groupNote) +
        card(4, 'A second look by Claude (optional)', 'p-4',
          '<p class="small muted">Claude reads only the anonymised text and suggests anything that could still point to a person. Qualcite first writes Claude\'s instructions into the project folder.</p>' +
          '<p><button data-act="review-ready">Make it ready for Claude</button> ' +
          (st.ready.review ? '<span class="pill ok" id="pp-ready-review">ready</span>' : '<span class="pill warn" id="pp-ready-review">not made ready</span>') + '</p>' +
          sayFor('review', '') +
          '<h3>Claude\'s suggestions</h3><div id="pg"></div>' +
          '<p class="small muted" id="pg-rec">Each decision is recorded in the locked store, with the phrase: <span id="pg-recn"></span> <button type="button" data-open="decisions"' + off + '>Open the record of decisions</button></p>' +
          '<h3>A row of your own</h3><p class="small muted">For anything you have found yourself. Then run step 3 again.</p>' +
          '<div class="row"><div><label>Sheet</label><input type="text" id="pa-sheet" list="pa-sheets" value="Organisations"><datalist id="pa-sheets">' +
          ['Organisations', 'Places', 'Third parties', 'Roles and descriptions', 'Dates', 'Contacts', 'Retained verbatim'].map(function (x) { return '<option value="' + x + '">'; }).join('') + '</datalist></div>' +
          '<div><label>Term, exactly as it appears</label><input type="text" id="pa-term"></div>' +
          '<div><label>Replace with</label><input type="text" id="pa-sub" placeholder="[community network A]"></div>' +
          '<div><label>Note (optional)</label><input type="text" id="pa-form"></div><button data-act="add"' + off + '>Add to the table</button></div>' +
          '<p style="margin-bottom:0"><button data-open="candidates">Open the list of phrases worth a look</button></p>') +
        card(5, 'Tidy the wording (optional)', 'p-5',
          '<p class="small muted">Zoom breaks speech into fragments. Claude can join them into readable turns, working on the anonymised text only. ' +
          'Skip this step to use Zoom\'s own turns with repeated words removed.</p>' +
          '<p><button data-act="tidy-prepare">Get the transcripts ready for Claude</button> <button data-act="tidy-check">Check Claude\'s work</button></p>' +
          sayFor('tidy', ' <span class="small muted">Or tidy by copy and paste, on the <a href="' + link('handover') + '">Hand-over</a> page.</span>') + '<div id="pf"></div>') +
        card(6, 'Build into the project', 'p-6',
          '<p class="small muted">Builds the turns of each interview and makes them the text you read, code and search. Run it again after any change above: your coding is carried across to the new wording.</p>' +
          '<label><input type="radio" name="pmode" value="auto"> Use the wording Claude tidied, where a transcript is fully tidied; Zoom\'s turns for the rest</label>' +
          '<label><input type="radio" name="pmode" value="zoom"> No AI: use Zoom\'s turns for every transcript, with repeated words removed</label>' +
          '<p><button class="primary" data-act="finish">Build into the project</button> <a href="' + link('') + '">Go to Sources</a></p>') +
        infoDialog('p-1', 'Where the identifiable files are', '<p class="lead">Raw Zoom transcripts and recordings are identifiable, so they never go in the project folder. They live in this project\'s <strong>locked store</strong> in OneDrive.</p>' +
          '<table><tr><td><code>raw</code></td><td>the transcript files as downloaded from Zoom. They end in <code>.vtt</code>.</td></tr>' +
          '<tr><td><code>recordings</code></td><td>the <code>.mp4</code> or <code>.m4a</code> files. Leave each with the name Zoom gave it: a recording is matched to its interview because its name begins as the transcript\'s does.</td></tr>' +
          '<tr><td>Open&hellip;</td><td>opens the folder in File Explorer on this computer so you can put the files there</td></tr>' +
          '<tr><td>Count again</td><td>after adding files</td></tr></table>' +
          '<p>Qualcite does not copy these files anywhere and never shows what is in them. If a raw transcript or a recording is found inside the project folder, every step stops and tells you to move it out.</p>' +
          '<p>To play a recording it must be downloaded: in File Explorer, right-click <code>Qualcite-locked</code> and choose <em>Always keep on this device</em>.</p>') +
        infoDialog('p-2', 'Decide what to replace', '<p class="lead">This step builds your Anonymisation Table: the list of every name and what replaces it. You make every decision. The table is the audit key for the study and stays in the locked store.</p>' +
          '<table><tr><td>Find the names</td><td>reads the raw transcripts and writes a review workbook listing each speaker and each likely identifier: names, places, organisations, emails, phone numbers, dates.</td></tr>' +
          '<tr><td>Open the review workbook</td><td>opens it in Excel. On <b>Speakers</b>, give each speaker a role and a pseudonym' + (st.groups.length ? ', and choose each participant\'s <b>Group</b>' : '') + '. On <b>Candidates</b>, mark each row replace, keep or ignore. Save and close.</td></tr>' +
          '<tr><td>Build the table</td><td>copies your decisions into the table and checks it for clashes, such as one name with two replacements.</td></tr>' +
          '<tr><td>Open the table / the table check</td><td>the table itself in Excel, and the list of anything the check found.</td></tr></table>' +
          '<p>Best order: do the Speakers sheet, build, then Find the names again. The speakers\' own names drop out and the list is shorter. Running Find the names again never loses a decision.</p>' +
          '<p>An Anonymisation Table from an earlier study can be reused: put it in the locked store before this step, and decisions already made are not asked again.</p>') +
        infoDialog('p-3', 'Anonymise', '<p class="lead">Replaces every term in your table, in every transcript, and writes the anonymised copies into the project folder. The raw files are untouched.</p>' +
          '<table><tr><td>transcripts not written</td><td>a transcript has a speaker who is not in your table. Go back to step 2, find the names again, fill in the new speaker, and build.</td></tr>' +
          '<tr><td>ambiguous</td><td>a first name shared by a researcher and the interviewee. Qualcite decided by who said it; check the audit file.</td></tr>' +
          '<tr><td>possible leftovers</td><td>a term from your table still appears in another form, often an ordinary word such as "mark". Check the audit file.</td></tr>' +
          '<tr><td>interviewee not identified</td><td>no speaker label in the transcript is one of the names on a row of the Participants sheet, so Qualcite cannot say whose interview it is. The transcript is still anonymised, but it is named <code>Interview</code> and has no group. The note under the buttons says how to fix it.</td></tr>' +
          '<tr><td>Names of the files</td><td>each anonymised transcript is named from the table, <code>Group_Pseudonym</code>, never after the Zoom file.</td></tr></table>' +
          '<p>The audit folder is in the locked store and holds real names. Open it yourself; it is never shown to an AI.</p>') +
        infoDialog('p-4', 'A second look by Claude', '<p class="lead">A scan for capital letters cannot catch everything: a role like "the only female principal in the diocese" has no name in it. Claude reads the anonymised text and points out what could still point to someone.</p>' +
          '<table><tr><td>Make it ready for Claude</td><td>writes Claude\'s instructions into the project folder (<code>work/review/HOW-TO-REVIEW.md</code>), with the list of transcripts still to read and a copy of Qualcite\'s guidance on identifiers. The sentence to give Claude appears once that is done. Each time you run step 3 afterwards, Qualcite writes the instructions again, so the list is never out of date. The same as <em>Make it ready for Claude</em> on the Hand-over page.</td></tr>' +
          '<tr><td>Claude\'s suggestions</td><td>Claude writes its suggestions to a file in the project folder, and they are listed here. For each: the phrase exactly as it appears, the sheet of your table it belongs on, what to replace it with, and where Claude saw it.</td></tr>' +
          '<tr><td>Accept</td><td>adds the row to your table. The phrase goes in word for word as the transcript has it, even where that wording is a mishearing by Zoom: it is the original your table has to record. The row in the table says it came from the AI\'s second look and is the transcript\'s wording, and Claude\'s reason is kept in a <em>Notes</em> column beside it. You can change the sheet and the replacement first. The row then leaves the list.</td></tr>' +
          '<tr><td>Changing the replacement</td><td>type in the row\'s <em>Replace with</em> box, for instance to swap a marker such as [third party 4] for a pseudonym of your choosing. Qualcite keeps the change when you leave the box. Where Claude marked other rows as the same person, Qualcite offers to give them the same replacement. Each change is recorded.</td></tr>' +
          '<tr><td>People (the Third parties sheet)</td><td>Claude cannot see your table, so it cannot know a person\'s pseudonym. It is told to give each person a marker of their own, [third party 1], [third party 2] and so on, with every form of one person\'s name under the same marker. Where Claude could not tell who is who, or wrote a general replacement such as [name], [person] or "a pseudonym", the row goes into your table as <b>[a name]</b>, the indefinite marker: it means a person, not said which, so it may stand for many people without saying they are one. The recording is there to check a passage against when you quote it. To keep one person apart, type a marker or a pseudonym in the row. Qualcite still <b>refuses</b> a numbered marker or a pseudonym that two rows share when Claude marked them as different people: the row says why; change the replacement and it can be accepted. Where two rows share a replacement and nothing says whether they are one person, or the replacement is already in your table for another phrase, <em>Accept</em> asks you: one person, or two? <em>Accept all</em> does not ask: it takes such a row as it stands.</td></tr>' +
          '<tr><td>same person: n rows</td><td>Claude marked these rows as one person (a misspelling, a first name alone, a surname alone). They are listed together.</td></tr>' +
          '<tr><td>Ordinary or very short words</td><td>a phrase such as "act", "Star" or "Bill" may be a name in one place and an ordinary word in fifty others, and your table replaces every one. The row says how many times your table would replace it, and in how many of the raw transcripts. Qualcite counts this on your computer; nothing from the raw transcripts is shown or sent. <em>Accept</em> asks you to confirm; <em>Accept all</em> does not ask.</td></tr>' +
          '<tr><td>Reject</td><td>the row leaves the list and is not offered again, even if Claude suggests it another time.</td></tr>' +
          '<tr><td>Accept all</td><td>for a long list: reject the rows you do not want, one by one, then click <em>Accept all</em>. Every row still on the list goes into your table, each exactly as <em>Accept</em> would add it, with the sheet and the replacement shown in its row. Qualcite asks once whether to go ahead, and then asks nothing more: the questions <em>Accept</em> puts for one row (one person or two; an ordinary or very short word) are not put here, because you have read the list. Read the notes in the rows before you click. Only a row that cannot go into your table as it stands is left on the list, and the note under the button counts them: a phrase that is not raw wording (it contains a replacement or a pseudonym); a person\'s row whose replacement is refused; a row with no sheet chosen; and a row your table refuses because the phrase is already in it with a different replacement. The record of decisions marks these rows <em>accepted with the rest</em>, so it shows which rows you decided one by one.</td></tr>' +
          '<tr><td>Reject the n already in the table</td><td>appears beside <em>Accept all</em> when some rows on the list are phrases your table already holds with a different replacement. Your table keeps its own row, so accepting such a suggestion would add nothing, and <em>Accept all</em> leaves them. The button rejects them all at once, after you confirm. Your table is not changed. If one of the table\'s replacements is the one that is wrong, edit the table by hand.</td></tr>' +
          '<tr><td>The record of decisions</td><td>every suggestion you accept or reject is written, with the phrase, what was decided, when and by whom, to <code>second_look.csv</code> in the <code>audit</code> folder of the locked store. It opens in Excel. It is kept there, not in the project folder, because a suggested phrase may be a name your table missed. Close it in Excel before deciding more rows.</td></tr>' +
          '<tr><td>Contains a replacement, or a pseudonym</td><td>a phrase that holds a replacement already made is not the wording of the raw transcript, so it cannot go into your table as it stands. That is so for text in square brackets and for a pseudonym from your table (a participant\'s pseudonym followed by a real surname, for instance). The row has a box for the raw wording: open the raw transcript yourself, type the words as it has them, then <em>Accept</em>. Qualcite checks that what you typed is in the raw transcripts. Or reject the row.</td></tr>' +
          '<tr><td>A row of your own</td><td>the four boxes, for anything you have found yourself.</td></tr></table>' +
          '<p>After accepting, run step 3 again, and step 6 if the interviews are already in the project. A transcript that changes goes back on the list for a second look. Repeat until nothing new turns up.</p>' +
          '<p><b>The list of phrases worth a look</b> is made by step 3 from the anonymised text: capitalised phrases that were not replaced.</p>' +
          '<p>Claude sees whatever step 2 missed. That is the cost of this check, and the reason step 2 comes first. Skip this step if your ethics approval does not allow anonymised text to go to an AI. Connect the project folder only: never the OneDrive folder or the locked store.</p>') +
        infoDialog('p-5', 'Tidy the wording', '<p class="lead">Zoom\'s transcript is a stream of short fragments with stutters and odd punctuation. Tidying joins them into readable turns without changing what was said.</p>' +
          '<table><tr><td>Get the transcripts ready</td><td>cuts each anonymised transcript into numbered pieces for Claude and writes its instructions into the project folder (<code>work/tidy/HOW-TO-TIDY.md</code>). The sentence to give Claude appears once that is done.</td></tr>' +
          '<tr><td>In Claude</td><td>ask it to tidy the transcripts. It works through every piece.</td></tr>' +
          '<tr><td>Check Claude\'s work</td><td>confirms nothing was dropped, added or reordered, and that every replacement marker is still there.</td></tr></table>' +
          '<p>The table below the buttons shows how far each interview has got. If a transcript is anonymised again after it was tidied, its tidied wording is set aside, because it could still hold what you have since replaced: get it ready and tidy it again.</p>') +
        infoDialog('p-6', 'Build into the project', '<p class="lead">Makes the text of each interview that you read, code and search, from its anonymised transcript.</p>' +
          '<table><tr><td>Claude\'s wording</td><td>uses the tidied turns from step 5 for each transcript Claude has finished, and Zoom\'s turns for the others.</td></tr>' +
          '<tr><td>No AI</td><td>uses Zoom\'s turns, split at about 150 words, with repeated words removed.</td></tr></table>' +
          '<p><b>Running it again is safe.</b> If a transcript has changed, its text is replaced and your coding is moved onto the new wording. The old text is kept in the project\'s <code>backups</code> folder, and any coding that could not be placed is listed there.</p>');
      // state of each step
      function state(n, done, text) { var e = $('#ss-' + n); e.textContent = text; e.className = 'state' + (done ? ' done' : ''); }
      var fs = st.files, nAnon = fs.length, nTidied = fs.filter(function (f) { return f.tidied; }).length;
      var nIn = fs.filter(function (f) { return f.in_project && !f.stale; }).length, nStale = fs.filter(function (f) { return f.stale; }).length;
      state(1, st.locked_known && st.raw, st.locked_known ? plural(st.raw, 'Zoom transcript') + ' in the locked store' : 'locked store not known here');
      state(2, st.table, st.table ? 'table built' : st.review ? 'workbook ready to fill in' : st.locked_known ? 'not started' : 'not available here');
      state(3, nAnon && !st.no_group, nAnon ? nAnon + ' anonymised' + (blank ? '; ' + blank + ' with no group' : '') + (unid ? '; ' + unid + ' not matched to a participant' : '') : 'not done');
      state(4, false, 'optional');
      state(5, nAnon && nTidied === nAnon, nAnon ? nTidied + ' of ' + nAnon + ' tidied' : 'optional');
      [4, 5].forEach(function (n) { if (skipped(n)) { var e = $('#ss-' + n); e.textContent = 'skipped'; e.className = 'state skip'; } });
      state(6, nAnon && nIn === nAnon, nIn + ' of ' + nAnon + ' in the project' + (nStale ? '; ' + nStale + ' changed since' : ''));
      if ($('#pf')) $('#pf').innerHTML = nAnon ? '<table><tr><th>Anonymised transcript</th><th class="num">Pieces</th><th class="num">Tidied</th><th>In the project</th></tr>' +
        fs.map(function (f) {
          return '<tr><td>' + esc(f.name) + '</td><td class="num">' + f.chunks + '</td><td class="num">' + f.rows + (f.outdated ? ' <span class="pill warn">anonymised again: tidy again</span>' : '') + '</td><td>' +
            (f.in_project ? (f.wording === 'tidied' ? 'yes, tidied wording' : 'yes, Zoom\'s turns') + (f.stale ? ' <span class="pill warn">changed since: run step 6</span>' : '') : 'no') + '</td></tr>';
        }).join('') + '</table>' : '';
      if ($('#pg')) drawSug();
      if ($('#pg-recn')) $('#pg-recn').textContent = !st.locked_known ? 'not available on this computer.' : st.decisions ? st.decisions + (st.decisions === 1 ? ' decision so far.' : ' decisions so far.') : 'none yet.';
      $$('input[name=pmode]').forEach(function (r) {
        r.checked = r.value === (skipped(5) ? 'zoom' : 'auto');
        if (r.value === 'auto' && skipped(5)) { r.disabled = true; r.parentNode.classList.add('muted'); r.parentNode.title = 'Step 5 is skipped'; }
      });
    }
    /* Step 4: Claude's suggestions. Each row carries what Qualcite found when it judged the row
       on this computer: not raw wording (needs_raw), cannot be accepted as it stands (block),
       a replacement in use for another phrase (ask), an ordinary or very short word (check). */
    var sugTimers = {};
    function sugNotes(r) {
      return (r.certain ? '' : ' <span class="pill">judgement call</span>') +
        (r.group > 1 ? ' <span class="pill" title="The AI marked these rows as one person">same person: ' + r.group + ' rows</span>' : '') +
        (r.needs_raw === 'marker' ? ' <span class="pill warn">contains a replacement</span>'
          : r.needs_raw === 'pseudonym' ? ' <span class="pill warn">contains the pseudonym ' + esc(r.pseudonym) + '</span>'
          : r.found_in ? '' : ' <span class="pill warn">not found in the transcripts now</span>') +
        (r.needs_raw ? '<div class="small sg-ask">Not the wording of the raw transcript. Type the raw wording below, then Accept; or reject the row.</div>' : '') +
        (r.indefinite ? '<div class="small muted sg-indef">Goes in as <strong>[a name]</strong>, the indefinite marker: a person, not said which. To keep this person apart from others, type a marker or a pseudonym instead.</div>' : '') +
        (r.in_table === 'other' ? '<div class="small sg-block sg-intable">Already in your table, with a different replacement. Your table keeps its own, so this row adds nothing: reject it. If the table\'s replacement is the one that should change, edit the table by hand.</div>'
          : r.in_table === 'same' ? '<div class="small muted">Already in your table with this replacement. <em>Accept</em> clears it from the list.</div>' : '') +
        (r.block ? '<div class="small sg-block">' + esc(r.block) + '</div>' : '') +
        (r.ask ? '<div class="small sg-ask">' + esc(r.ask) + ' <em>Accept</em> asks you whether they are one person; <em>Accept all</em> takes the row as it is.</div>' : '') +
        (r.check ? '<div class="small sg-check">' + esc(r.check) + ' <em>Accept all</em> takes the row as it is.</div>' : '');
    }
    var STAY = [['table', 'are already in your table with a different replacement, which your table keeps: reject them together with the button above'],
      ['marker', 'contain a replacement in square brackets, so are not the wording of the raw transcript and need the raw wording typed in'],
      ['pseudonym', 'contain a pseudonym from your table, so are not the wording of the raw transcript and need the raw wording typed in'],
      ['shared', 'share a replacement with a row the AI marked as a different person'],
      ['split', 'contain a semicolon or a bracket, which your table would read as more than one term']];
    function sugStay(sg) {
      var parts = STAY.filter(function (k) { return (sg.stay || {})[k[0]]; }).map(function (k) { return '<li><b>' + sg.stay[k[0]] + '</b> ' + k[1] + '</li>'; });
      return parts.length ? '<ul class="small muted" id="pg-stay">' + parts.join('') + '</ul>' : '';
    }
    function sugAll(sg) {
      var rows = sg.rows, can = rows.filter(function (r) { return r.bulk; }).length;
      return '<button type="button" data-sugall' + (can && st.locked_known ? '' : ' disabled title="' + (st.locked_known ? 'No row on the list can go into your table as it stands' : 'Needs the locked store on this computer') + '"') + '>Accept all (' + can + ')</button> ' +
        ((sg.stay || {}).table && st.locked_known ? '<button type="button" data-sugintable id="pg-intable">Reject the ' + sg.stay.table + ' already in the table</button> ' : '') +
        '<span class="small muted">Reject the ones you do not want first. <em>Accept all</em> then accepts every row left, each with the sheet and the replacement shown in its row, and asks nothing more.' +
        (rows.length - can ? ' ' + (rows.length - can) + ' cannot go into your table as ' + (rows.length - can === 1 ? 'it stands' : 'they stand') + ' and will stay on the list: ' + (rows.length - can === 1 ? 'its row says' : 'each row says') + ' why. Of those:' : '') + '</span>' + sugStay(sg);
    }
    function drawSug() {
      var sg = st.suggestions, rows = sg.rows, offS = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      $('#pg').innerHTML = (sg.problem ? '<div class="error">' + esc(sg.problem) + '</div>' : '') +
        (rows.length ? '<div id="pg-all">' + sugAll(sg) + '</div>' : '') +
        (rows.length ? '<table class="sug"><tr><th>Phrase, as it appears</th><th>Sheet</th><th>Replace with</th><th>Where, and why</th><th></th></tr>' + rows.map(function (r) {
          return '<tr data-row="' + r.id + '"><td><b>' + esc(r.term) + '</b><span class="sg-notes">' + sugNotes(r) + '</span>' +
            (r.needs_raw ? '<div><input type="text" data-raw placeholder="The raw wording, as the raw transcript has it"' + offS + '></div>' : '') + '</td>' +
            '<td><select><option value="">(choose)</option>' + sg.sheets.map(function (x) { return '<option' + (x === r.sheet ? ' selected' : '') + '>' + x + '</option>'; }).join('') + '</select></td>' +
            '<td><input type="text" data-sub value="' + esc(r.substitution) + '"' + offS + '></td>' +
            '<td class="small muted">' + esc(r.where) + (r.why ? '<br>' + esc(r.why) : '') + '</td>' +
            '<td class="acts"><button type="button" data-sug="accept" data-id="' + r.id + '"' + offS + '>Accept</button> ' +
            '<button type="button" data-sug="reject" data-id="' + r.id + '"' + offS + '>Reject</button></td></tr>';
        }).join('') + '</table>'
          : '<p class="small muted" id="pg-none">' + (sg.exists ? 'No suggestions are waiting for a decision.' : 'Claude has not written any suggestions yet.') +
            (sg.accepted ? ' ' + sg.accepted + ' accepted so far.' : '') + '</p>') +
        (sg.rejected_before ? '<p class="small muted">' + sg.rejected_before + ' suggestion' + (sg.rejected_before === 1 ? '' : 's') + ' you rejected before ' + (sg.rejected_before === 1 ? 'is' : 'are') + ' not shown again.</p>' : '');
    }
    /* After a replacement is changed: bring the notes and the boxes up to date without replacing
       the buttons, so a click already on its way to Accept is not lost. */
    function paintSug(sg) {
      var trs = $$('#pg tr[data-row]'), same = trs.length === sg.rows.length && sg.rows.every(function (r, i) { return trs[i].dataset.row === r.id; });
      st.suggestions = sg;
      if (!same) { drawSug(); return; }
      sg.rows.forEach(function (r, i) {
        $('.sg-notes', trs[i]).innerHTML = sugNotes(r);
        var box = $('input[data-sub]', trs[i]);
        if (box !== document.activeElement && !sugTimers[r.id]) box.value = r.substitution;
      });
      if ($('#pg-all')) $('#pg-all').innerHTML = sugAll(sg);
    }
    /* A message about a decision, shown at the foot of the window and left there long enough to read. */
    function sugSay(msg, bad) {
      toast(msg, bad);
      clearTimeout(toast.t); toast.t = setTimeout(function () { $('#toast').hidden = true; }, bad ? 20000 : 6000);
    }
    function sugEdit(id, val, group) {
      delete sugTimers[id];
      return api(P('prep/suggest'), { id: id, action: 'edit', substitution: val, group: !!group }).then(function (r) {
        paintSug(r.suggestions);
        if (!group && r.others && confirm('Give "' + val + '" to the other ' + plural(r.others, 'row') + ' the AI marked as the same person?\n\nEach change is recorded. You can still change any row afterwards.')) return sugEdit(id, val, true);
      }, function () {});
    }
    function load(keep) {
      return api(P('prep/status')).then(function (s) {
        var outs = {};
        if (keep) $$('pre.out, p.counts', main).forEach(function (p) { if (!p.hidden) outs[p.id] = p.textContent; });
        st = s; draw();
        Object.keys(outs).forEach(function (id) { var p = document.getElementById(id); if (p) { p.hidden = false; p.textContent = outs[id]; } });
      });
    }
    var stepOf = { scan: 2, build: 2, check: 2, apply: 3, add: 4, 'review-ready': 4, 'tidy-prepare': 5, 'tidy-check': 5, finish: 6 };
    function fold(n, on) {
      folds[n] = on; var c = $('#st-' + n);
      if (c) { c.classList.toggle('folded', on); $('button.fold', c).setAttribute('aria-expanded', on ? 'false' : 'true'); }
    }
    main.onchange = function (e) {
      var sb = e.target.closest('#pg input[data-sub]');
      if (sb && st) {
        var sid = sb.closest('tr').dataset.row, val = sb.value.replace(/\s+/g, ' ').trim();
        var was = st.suggestions.rows.filter(function (r) { return r.id === sid; })[0];
        clearTimeout(sugTimers[sid]); delete sugTimers[sid];
        if (was && val && val !== was.substitution && st.locked_known) sugTimers[sid] = setTimeout(function () { sugEdit(sid, val); }, 350);
        return;
      }
      var c = e.target.closest('[data-skip]');
      if (!c || !st) return;
      var n = +c.dataset.skip, on = c.checked, skip = st.skip.filter(function (x) { return x !== n; });
      if (on) skip.push(n);
      api(P('prep/set'), { skip: skip }).then(function () { folds[n] = on; saveFolds(); return load(true); }).catch(function () { c.checked = !on; });
    };
    main.onclick = function (e) {
      var fa = e.target.closest('[data-foldall]');
      if (fa) { [1, 2, 3, 4, 5, 6].forEach(function (n) { fold(n, fa.dataset.foldall === '1'); }); saveFolds(); return; }
      var fh = e.target.closest('[data-fold]');
      if (fh && !e.target.closest('label.skip, button.info')) { var fn = +fh.dataset.fold; fold(fn, !folds[fn]); saveFolds(); return; }
      if (e.target.closest('[data-reload]')) { load(true).then(function () { toast('Counted'); }); return; }
      var o = e.target.closest('[data-open]');
      if (o) {
        api(P('prep/open'), { what: o.dataset.open }).then(function (r) {
          toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders and workbooks for you on Windows.', !r.opened);
        }, function () {});
        return;
      }
      var sga = e.target.closest('[data-sugall]');
      if (sga) {
        var shown = $$('#pg tr[data-row]').map(function (tr) { return { id: tr.dataset.row, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value }; });
        var nAll = st.suggestions.rows.filter(function (r) { return r.bulk; }).length, nStay = st.suggestions.rows.length - nAll, lbl = sga.textContent;
        if (!confirm('Accept ' + nAll + ' of the suggestions still on the list?\n\nEach goes into your table with the sheet and the replacement shown in its row, word for word as the transcript has it, and each is recorded in the locked store. Reject the ones you do not want before doing this.' + (nStay ? '\n\n' + nStay + ' will stay on the list, because ' + (nStay === 1 ? 'it cannot' : 'they cannot') + ' go into your table as ' + (nStay === 1 ? 'it stands' : 'they stand') + '.' : '') + '\n\nNothing more will be asked.' )) return;
        Object.keys(sugTimers).forEach(function (k) { clearTimeout(sugTimers[k]); delete sugTimers[k]; });
        sga.disabled = true; sga.textContent = 'Working\u2026';
        api(P('prep/suggest'), { action: 'accept-all', rows: shown }).then(function (r) {
          return load(true).then(function () {
            var pc = $('#sc-4'), pre = $('#so-4'), done = r.counts['added to the table'] + r.counts['already in the table'];
            pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
            pc.textContent = (r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + (done ? '  \u00b7  Run step 3 again.' : '');
            pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim();
            sugSay((r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + ((r.out || '').trim() ? '. The reasons are under the list, below "A row of your own".' : ''), r.ok === false);
          });
        }).catch(function () { sga.disabled = false; sga.textContent = lbl; });
        return;
      }
      var sgt = e.target.closest('[data-sugintable]');
      if (sgt) {
        var nT = (st.suggestions.stay || {}).table;
        if (!confirm('Reject the ' + plural(nT, 'suggestion') + ' whose phrase is already in your table with a different replacement?\n\nYour table is not changed: it keeps the replacement it has. Each rejection is recorded, and these rows are not offered again.')) return;
        sgt.disabled = true;
        api(P('prep/suggest'), { action: 'reject-in-table', rows: $$('#pg tr[data-row]').map(function (tr) { return { id: tr.dataset.row, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value }; }) }).then(function (r) {
          return load(true).then(function () { sugSay(counts(r.counts)); });
        }).catch(function () { sgt.disabled = false; });
        return;
      }
      var sgb = e.target.closest('[data-sug]');
      if (sgb) {
        var tr = sgb.closest('tr'), rawBox = $('input[data-raw]', tr);
        var body = { id: sgb.dataset.id, action: sgb.dataset.sug, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value, raw_term: rawBox ? rawBox.value : '' };
        clearTimeout(sugTimers[body.id]); delete sugTimers[body.id];
        sgb.disabled = true;
        (function send() {
          return api(P('prep/suggest'), body).then(function (r) {
            if (r.need) {            /* only you can answer: one person or two; an ordinary word */
              var q = r.need === 'same_person' ? r.text + '\n\nAre they the same person?\n\nOK: yes, accept this row with that replacement.\nCancel: leave it, so that you can change the replacement.'
                : r.text + '\n\nAccept it all the same?';
              if (confirm(q)) { body[r.need] = true; return send(); }
              sgb.disabled = false; paintSug(r.suggestions); return;
            }
            return load(true).then(function () {
              var pc = $('#sc-4'), pre = $('#so-4');
              if (r.rejected) { toast('Rejected'); return; }
              pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
              pc.textContent = r.ok === false ? 'Not added. The message below says why.' : 'Added to the table. Run step 3 again when you have decided the rest.';
              pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim();
              /* the list can be hundreds of rows long and these two lines are below it: say it where the click was */
              if (r.ok === false) sugSay('Not added. ' + ((r.out || '').trim().split('\n')[0] || 'Your table did not take the row.') + ' The row is still on the list.', true);
              else toast('Added to the table');
            });
          });
        })().catch(function () { sgb.disabled = false; });
        return;
      }
      var b = e.target.closest('[data-act]');
      if (!b) return;
      var act = b.dataset.act, body = {};
      if (act === 'add') body = { sheet: $('#pa-sheet').value, term: $('#pa-term').value, substitution: $('#pa-sub').value, form: $('#pa-form').value };
      if (act === 'finish') body = { mode: ($('input[name=pmode]:checked') || {}).value };
      var label = b.textContent;
      b.disabled = true; b.textContent = 'Working…';
      api(P('prep/' + act), body).then(function (r) {
        var n = stepOf[act], line = counts(r.counts);
        if (r.sources) line += (line ? '\n' : '') + 'In the project: ' + counts(r.sources) + '  ·  with no group: ' + (r.no_group || 0) + (r.not_identified ? '  ·  of which not matched to a participant: ' + r.not_identified : '');
        if (r.recordings) line += (line ? '\n' : '') + 'Recordings: ' + counts(r.recordings);
        return ((act === 'finish' || act === 'apply') ? loadSummary() : Promise.resolve()).then(function () { return load(true); }).then(function () {
          var pc = $('#sc-' + n), pre = $('#so-' + n);
          if (pc) { pc.hidden = !line; pc.textContent = (r.ok === false ? 'Not finished. ' : '') + line; pc.className = 'counts' + (r.ok === false ? ' bad' : ''); }
          if (pre) { pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim(); }
          if (act === 'add' && r.ok) { $('#pa-term').value = ''; $('#pa-sub').value = ''; $('#pa-form').value = ''; }
        });
      }).catch(function () { b.disabled = false; b.textContent = label; });
    };
    load(false);
  }

  /* ---------- export: the project's .qdpx file, and reading one back ---------- */
  function exportPage() {
    chrome('export');
    main.innerHTML = '<h1>Export</h1><p class="lede">What leaves Qualcite is anonymised text, your codebook and your coding. Transcripts come in one way only: as raw Zoom files, through the Prepare page.</p>' +
      '<div class="card"><h2 style="margin-top:0">The project\'s .qdpx file' + info('i-qout', 'About the .qdpx file') + '</h2><p class="small muted">Anonymised text, codebook, codings and a Set for each group, ' +
      'for NVivo, ATLAS.ti or MAXQDA. Qualcite keeps this one file up to date by itself. Recordings are never in it.</p>' +
      '<div id="qx-status"><p class="muted small">Looking&hellip;</p></div>' +
      '<p style="margin-bottom:0"><a id="qx-dl" href="' + keyed(P('export.qdpx')) + '"><button>Download .qdpx</button></a> ' +
      '<button data-open="qdpx">Open the folder it is kept in</button></p></div>' +
      '<div class="card"><h2 style="margin-top:0">Bring codes and codings back from a .qdpx' + info('i-qin', 'About bringing codes and codings back') + '</h2>' +
      '<p class="small muted">For a .qdpx you have worked on in NVivo or another program. Only its codebook and its codings come in, and only onto interviews already in this project whose text is unchanged. ' +
      'No interview and no text is ever taken from the file.</p>' +
      '<label>The .qdpx file' + info('i-qfile', 'About choosing the file') + '</label><div class="row"><input type="text" id="qi-path" spellcheck="false">' + browse('qi-path', 'file', '.qdpx') +
      '<button class="primary" id="qi-check">Check the file</button>' + info('i-qcheck', 'About Check') + '</div>' +
      '<div id="qi-out"></div></div>' +
      '<div class="card"><h2 style="margin-top:0">For an AI' + info('i-ai', 'About the AI export') + '</h2><p class="small muted">The export for AI coding is written from the <a href="' + link('ai') + '">AI coding</a> page.</p></div>' +
      infoDialog('i-qout', 'The project\'s .qdpx file', '<p class="lead">One file in the project\'s <code>qdpx</code> folder, in the REFI-QDA exchange format that NVivo, ATLAS.ti and MAXQDA open. Qualcite rewrites it a moment after any change to the codebook, a coding, an interview\'s text, the groups or the project\'s name. There are no dated copies.</p>' +
        '<table><tr><td>Included</td><td>the anonymised text of every interview built into the project; the codebook with descriptions and colours; every coding with its coder and note; one Set for each participant group, holding that group\'s interviews</td></tr>' +
        '<tr><td>Never included</td><td>recordings, raw transcripts, the Anonymisation Table</td></tr>' +
        '<tr><td>Last written</td><td>when the file was last rewritten. If nothing of substance has changed since, it is left alone.</td></tr>' +
        '<tr><td>Checked against the standard</td><td><b>valid</b>: the file follows the REFI-QDA schema. <b>not validated</b>: the add-on that does the check is not installed; the file is written all the same. <b>not valid</b>: something is wrong with the file and Qualcite lists what; tell whoever looks after Qualcite.</td></tr>' +
        '<tr><td>Download</td><td>gives you this same file, brought up to date first</td></tr></table>' +
        '<p>Everything in the file keeps the same identity from one writing to the next, so another program sees the same interviews, codes and passages again. Anonymised is not the same as unidentifiable: weigh what the text still tells before sharing the file.</p>') +
      infoDialog('i-qin', 'Bring codes and codings back', '<p class="lead">You can code in NVivo, export the project from there as a <code>.qdpx</code>, and bring the result back. Qualcite reads two things from the file: its codebook and its codings.</p>' +
        '<table><tr><td>Interviews</td><td>each interview in the file is matched to the same interview here, by its identity or (for a file from NVivo) by its text, and its words in the file must be exactly the words here. If they differ at all, that interview is left out and counted as refused. An interview that is not in this project is never added.</td></tr>' +
        '<tr><td>Codes</td><td>a code this project does not have is added, in its place in the tree. A code this project already has is left exactly as it is here, whatever the other program shows; differences are listed. Rename codes here, not in NVivo: a code renamed there comes back as a new code.</td></tr>' +
        '<tr><td>Codings</td><td>a coding this project does not have is added, under its coder\'s name. One already here is skipped.</td></tr>' +
        '<tr><td>Never</td><td>nothing is removed. A coding you removed in the other program stays here; it is counted, and you remove it here if you wish.</td></tr></table>' +
        '<p>Check the file first. Nothing is changed until you click Import, and a copy of the project file is put in <code>backups</code> before anything is.</p>') +
      infoDialog('i-qfile', 'The .qdpx file', '<p class="lead">The file to read, anywhere on this computer, for example in Downloads.</p><p>It is only read. Qualcite does not copy it into the project folder and does not change it.</p>') +
      infoDialog('i-qcheck', 'Check, then Import', '<table><tr><td>Check the file</td><td>reads the file and counts what would come in and what would be left out. It changes nothing.</td></tr>' +
        '<tr><td>Import</td><td>appears after a check. It saves a copy of the project file in <code>backups</code>, then adds the new codes and codings.</td></tr></table>') +
      infoDialog('i-ai', 'The AI export', '<p class="lead">A folder called <code>ai_export</code> in the project folder: every interview as numbered turns of anonymised text, and the codebook.</p>' +
        '<p>An AI is given the project folder and nothing else. Never connect the OneDrive folder, a drive that stands for it, or <code>Qualcite-locked</code>.</p>');
    function when(iso) {
      var d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function showStatus(d) {
      var box = $('#qx-status');
      if (!box) return;
      var c = d.counts || {}, html = '';
      if (!d.file || !d.exists) {
        html = '<p class="muted" id="qx-written">' + (d.pending ? 'Being written now&hellip;' : 'Not written yet.') + '</p>';
      } else {
        html = '<p id="qx-written"><b>Last written:</b> ' + esc(when(d.written)) + (d.pending ? ' <span class="pill">being brought up to date&hellip;</span>' : '') +
          '<br><span class="small muted">' + esc(d.file) + ' &middot; ' + (c.sources || 0) + ' interviews, ' + (c.codes || 0) + ' codes, ' + (c.codings || 0) + ' codings, ' + (c.sets || 0) + ' Sets</span></p>' +
          '<p id="qx-valid"><b>Checked against the REFI-QDA standard:</b> ' +
          (d.validated === 'valid' ? '<span class="pill ok">valid</span>' :
            d.validated === 'invalid' ? '<span class="pill warn">not valid</span> ' + d.n_problems + ' problem' + (d.n_problems === 1 ? '' : 's') + ' found. The file was written all the same.' :
              '<span class="pill warn">not validated</span> The file was written, but the add-on that checks it is not installed. Close Qualcite, double-click <b>Install-pipeline-requirements.cmd</b> in the <b>tools</b> folder inside the Qualcite folder, and start Qualcite again.') + '</p>' +
          (d.validated === 'invalid' && (d.problems || []).length ? '<pre class="out">' + esc(d.problems.join('\n')) + '</pre>' : '');
      }
      if (d.error) html += '<div class="error">' + esc(d.error) + '</div>';
      if (box.dataset.was !== html) { box.innerHTML = html; box.dataset.was = html; }
    }
    function loadStatus() { return api(P('qdpx/status'), null, true).then(showStatus, function () {}); }
    loadStatus();
    var timer = setInterval(function () { if (!$('#qx-status')) { clearInterval(timer); return; } loadStatus(); }, 2000);
    function table(title, o) {
      return '<table class="qi"><tr><th>' + title + '</th><th class="num"></th></tr>' + Object.keys(o).map(function (k) {
        return '<tr><td>' + esc(k) + '</td><td class="num">' + o[k] + '</td></tr>';
      }).join('') + '</table>';
    }
    function showCheck(r, path) {
      var nCodes = r.codes['new'], nCod = r.codings['new'], refused = r.sources['refused: text differs'];
      var html = '<div class="grid qi-grid">' + table('Interviews', r.sources) + table('Codes', r.codes) + table('Codings', r.codings) + '</div>';
      if (refused) html += '<div class="notice">' + refused + ' interview' + (refused === 1 ? '' : 's') + ' in the file ' + (refused === 1 ? 'has' : 'have') + ' text that is not exactly the text in this project, so ' + (refused === 1 ? 'its' : 'their') +
        ' codings are left out. This happens when the text was edited in the other program, or when the interview has been anonymised or tidied again here since the file was made.</div>';
      if (r.codings['in the project but not in the file']) html += '<p class="small muted">' + r.codings['in the project but not in the file'] + ' coding(s) are in this project but not in the file. They stay: nothing is ever removed by an import.</p>';
      if (r.differing.length) html += '<h3>Codes that differ: Qualcite\'s version is kept</h3><table><tr><th>In Qualcite</th><th>In the file</th><th>Differs in</th></tr>' + r.differing.map(function (x) {
        return '<tr><td>' + esc(x.qualcite) + '</td><td>' + esc(x.file) + '</td><td>' + esc(x.what.join(', ')) + '</td></tr>';
      }).join('') + '</table>';
      if (r.new_codes.length) html += '<h3>New codes</h3><p class="small">' + r.new_codes.map(esc).join('<br>') + '</p>';
      if (r.applied) {
        html = '<p id="qi-done"><b>Imported:</b> ' + r.added.codes + ' new code' + (r.added.codes === 1 ? '' : 's') + ' and ' + r.added.codings + ' new coding' + (r.added.codings === 1 ? '' : 's') +
          '. A copy of the project file from before the import is in <code>backups</code>.</p>' + html;
      } else {
        html += '<p style="margin-bottom:0">' + (nCodes || nCod ? '<button class="primary" id="qi-go">Import ' + nCodes + ' new code' + (nCodes === 1 ? '' : 's') + ' and ' + nCod + ' new coding' + (nCod === 1 ? '' : 's') + '</button>' +
          info('i-qcheck', 'About Import') : '<span class="muted" id="qi-none">There is nothing new in this file to import.</span>') + '</p>';
      }
      $('#qi-out').innerHTML = html;
      if ($('#qi-go')) $('#qi-go').onclick = function () {
        this.disabled = true;
        api(P('qdpx/import'), { path: path }).then(function (r2) { showCheck(r2, path); return loadSummary().then(loadStatus); }, function () { if ($('#qi-go')) $('#qi-go').disabled = false; });
      };
    }
    $('#qi-check').onclick = function () {
      var path = $('#qi-path').value.trim();
      if (!path) return toast('Choose the .qdpx file first.', true);
      $('#qi-out').innerHTML = '<p class="muted small">Reading the file&hellip;</p>';
      api(P('qdpx/check'), { path: path }).then(function (r) { showCheck(r, path); }, function () { $('#qi-out').innerHTML = ''; });
    };
    main.onclick = function (e) {
      var o = e.target.closest('[data-open]');
      if (o) api(P('prep/open'), { what: o.dataset.open }).then(function (r) { toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders for you on Windows.', !r.opened); }, function () {});
    };
  }

  /* ---------- site: read-only pages of the project, built when asked ---------- */
  function sitePage(q) {
    chrome('site');
    main.innerHTML = '<h1>Site</h1><p class="lede">A set of read-only pages of this project for reading and presenting: every interview as anonymised text with its coded passages highlighted, ' +
      'the codebook, every passage for each code, and a search. Opened through Qualcite, each interview plays against its recording.</p>' +
      '<div class="card"><h2 style="margin-top:0">The site' + info('si-i-site', 'About the site') + '</h2>' +
      '<div id="si-status"><p class="muted small">Looking&hellip;</p></div>' +
      '<p style="margin-bottom:0"><button class="primary" id="si-build">Build the site</button>' + info('si-i-build', 'About building the site') +
      ' <button id="si-open">Open the site</button>' + info('si-i-open', 'About opening the site') +
      ' <button data-open="site">Open the folder it is kept in</button>' + info('si-i-folder', 'About the site folder') + '</p></div>' +
      '<div class="card"><h2 style="margin-top:0">The words on the site' + info('si-i-words', 'About the words on the site') + '</h2>' +
      '<p class="small muted">Qualcite starts each project with a neutral text for the Ethics and About pages. Make it yours: at the least, replace the two paragraphs in square brackets on the Ethics page. ' +
      'The changes appear on the site the next time it is built.</p>' +
      '<div id="si-ph"></div>' +
      '<label>Title of the site' + info('si-i-title', 'About the title') + '</label><input type="text" id="si-title">' +
      '<label>Introduction on the Overview page' + info('si-i-lede', 'About the introduction') + '</label><textarea id="si-lede" rows="2"></textarea>' +
      '<label>Ethics page' + info('si-i-ethics', 'About the Ethics page') + '</label><textarea id="si-ethics" class="tall" spellcheck="true"></textarea>' +
      '<label>About page' + info('si-i-about', 'About the About page') + '</label><textarea id="si-about" class="tall" spellcheck="true"></textarea>' +
      '<p style="margin-bottom:0"><button class="primary" id="si-save">Save the words</button> <button id="si-reset">Put the template back</button>' + info('si-i-reset', 'About the template') + '</p></div>' +
      infoDialog('si-i-site', 'The site', '<p class="lead">The site is a copy of the project as pages: something to read from and present from, with nothing on it that can change the project. You go on working in Qualcite itself.</p>' +
        '<table><tr><td>What is in it</td><td>Overview; Sources; Codebook; a page for each interview and each code; Search; Ethics; About; and, if the project has participant groups, group filters and a Groups page that sets each code against each group.</td></tr>' +
        '<tr><td>Where it is</td><td>in the <code>site</code> folder inside the project folder. It holds anonymised text only.</td></tr>' +
        '<tr><td>Recordings</td><td>are not in the site. Qualcite plays them from the locked store when the site is opened through Qualcite.</td></tr>' +
        '<tr><td>Out of date</td><td>the site is built only when you ask. If the project has changed since, this page says so, and so does the top of every page of the site.</td></tr></table>' +
        '<p><strong>The text is anonymised; the recordings are not.</strong> A real name spoken aloud will be heard. The site is for this computer: do not publish it or show it where the recordings should not be heard. <a href="#/help/site" data-close>More in Help</a>.</p>') +
      infoDialog('si-i-build', 'Build the site', '<p class="lead">Makes the whole site afresh from the project as it is now, and puts it in place of the last one.</p>' +
        '<table><tr><td>Replaced whole</td><td>the new site is written elsewhere first and then moved into place, so a half-built site is never seen. Everything in the <code>site</code> folder is replaced: keep nothing of your own there.</td></tr>' +
        '<tr><td>Only when asked</td><td>unlike the .qdpx file, the site is not rebuilt at every change. It does not shift under you while you are reading or presenting from it.</td></tr>' +
        '<tr><td>Left out</td><td>an interview that has not been built into the project yet (Prepare, step 6) has no page.</td></tr></table>') +
      infoDialog('si-i-open', 'Open the site', '<p class="lead">Opens the site in a new tab, through Qualcite. This is the way to open it when you want the recordings.</p>' +
        '<table><tr><td>Through Qualcite</td><td>each interview has a player. Click a timestamp to play from there; the turn being spoken is marked, and with <em>follow</em> ticked the page keeps up.</td></tr>' +
        '<tr><td>From its folder</td><td>double-clicking <code>index.html</code> in the <code>site</code> folder also opens the site. It can be read and searched, but it is silent, and each interview says why.</td></tr>' +
        '<tr><td>After restarting Qualcite</td><td>a site tab left open is sent back here for a moment and then returns to its page.</td></tr></table>') +
      infoDialog('si-i-folder', 'The folder the site is kept in', '<p class="lead">Opens the <code>site</code> folder in File Explorer on this computer.</p>' +
        '<p>The folder holds anonymised text and no recording, and nothing in it says where a recording is kept. It is still research data: anonymised is not the same as unidentifiable. Qualcite replaces the whole folder each time the site is built.</p>') +
      infoDialog('si-i-words', 'The words on the site', '<p class="lead">Four pieces of text that are yours to write. They are kept in the project file with everything else.</p>' +
        '<table><tr><td>Plain text</td><td>type as you would in an email. A blank line starts a new paragraph.</td></tr>' +
        '<tr><td>Headings</td><td>a line that begins with <code>##</code> is a heading.</td></tr>' +
        '<tr><td>Lists</td><td>lines that begin with a hyphen and a space are a list.</td></tr>' +
        '<tr><td>Nothing else</td><td>the text appears exactly as typed. Web code is shown as text, not obeyed.</td></tr></table>' +
        '<p>Write nothing here that names a participant. These pages are part of the site, and the site is anonymised.</p>') +
      infoDialog('si-i-title', 'Title of the site', '<p class="lead">Shown at the top of every page of the site. Leave it as the project\'s name, or give the site a fuller title.</p>') +
      infoDialog('si-i-lede', 'Introduction on the Overview page', '<p class="lead">One or two sentences under the title on the first page, saying what the reader is looking at.</p>') +
      infoDialog('si-i-ethics', 'The Ethics page', '<p class="lead">Says how the material may be used. The template states that the text is anonymised, that the recordings are not and are played only through Qualcite on this computer, and that the site is not to be shared.</p>' +
        '<p>Two paragraphs are in square brackets for you to replace: the ethics approval for the study, and whether and how an AI was used. Until you replace them, this page reminds you.</p>') +
      infoDialog('si-i-about', 'The About page', '<p class="lead">Says what the site is and how to find one\'s way around it. The template suits most projects; add what a reader of this study needs to know.</p>') +
      infoDialog('si-i-reset', 'Save, or put the template back', '<table><tr><td>Save the words</td><td>keeps what is in the four boxes. A box left empty goes back to the template.</td></tr>' +
        '<tr><td>Put the template back</td><td>discards your wording in all four boxes and returns to Qualcite\'s template. Qualcite asks first.</td></tr></table><p>Either way, build the site again to see the change on its pages.</p>');
    function when(iso) {
      var d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    var filled = false;
    function show(d) {
      var c = d.counts || {}, html;
      if (!d.exists) {
        html = '<p class="muted" id="si-built">Not built yet.</p>';
      } else {
        html = '<p id="si-built"><b>Last built:</b> ' + esc(when(d.built)) + ' ' + (d.stale ? '<span class="pill warn" id="si-stale">out of date</span>' : '<span class="pill ok" id="si-fresh">up to date</span>') +
          '<br><span class="small muted">' + (c.pages || 0) + ' pages &middot; ' + (c.interviews || 0) + ' interviews, ' + (c.codes || 0) + ' codes, ' + (c['coded passages'] || 0) + ' coded passages' +
          (c.groups ? ', ' + c.groups + ' groups' : '') + '</span></p>' +
          (d.stale ? '<div class="notice">The project has changed since the site was built. Click <b>Build the site</b> to bring it up to date.</div>' : '');
      }
      if (d.not_built) html += '<p class="small muted">' + d.not_built + ' interview' + (d.not_built === 1 ? ' has' : 's have') + ' not been built into the project yet (Prepare, step 6), so ' + (d.not_built === 1 ? 'it has' : 'they have') + ' no page.</p>';
      if (!S.sum.locked_known) html += '<div class="notice">' + esc(S.sum.locked_why) + ' The site can still be built and read here; its recordings will be silent.</div>';
      $('#si-status').innerHTML = html;
      $('#si-open').disabled = !d.exists;
      $('#si-ph').innerHTML = d.placeholders ? '<div class="notice" id="si-todo">' + d.placeholders + ' paragraph' + (d.placeholders === 1 ? '' : 's') + ' of the template still ' + (d.placeholders === 1 ? 'waits' : 'wait') +
        ' to be replaced with your own words (the ones in square brackets).</div>' : '';
      if (!filled) {
        filled = true;
        $('#si-title').value = d.text.title; $('#si-lede').value = d.text.lede; $('#si-ethics').value = d.text.ethics; $('#si-about').value = d.text.about;
      }
    }
    function load() { return api(P('site/status')).then(function (d) { show(d); return d; }); }
    function enter(rel) {
      return api(P('site/enter'), {}).then(function () { return '/site/' + S.pid + '/' + (rel || 'index.html'); });
    }
    $('#si-build').onclick = function () {
      var b = this, label = b.textContent;
      b.disabled = true; b.textContent = 'Building…';
      api(P('site/build'), {}).then(function () { toast('The site is built'); return load(); }, function () {})
        .then(function () { b.disabled = false; b.textContent = label; });
    };
    $('#si-open').onclick = function () {
      var tab = window.open('', '_blank');                 /* opened at the click, so the browser allows it */
      enter().then(function (url) { if (tab) tab.location = url; else location.href = url; }, function () { if (tab) tab.close(); });
    };
    $('#si-save').onclick = function () {
      api(P('site/text'), { title: $('#si-title').value === S.sum.name ? '' : $('#si-title').value, lede: $('#si-lede').value, ethics: $('#si-ethics').value, about: $('#si-about').value })
        .then(function (d) { filled = false; show(d); toast('Saved. Build the site to see it there.'); });
    };
    $('#si-reset').onclick = function () {
      if (!confirm('Put Qualcite\'s template back in all four boxes? Your wording for this project\'s site will be discarded.')) return;
      api(P('site/text'), { reset: true }).then(function (d) { filled = false; show(d); toast('The template is back'); });
    };
    main.onclick = function (e) {
      var o = e.target.closest('[data-open]');
      if (o) api(P('prep/open'), { what: o.dataset.open }).then(function (r) { toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders for you on Windows.', !r.opened); }, function () {});
    };
    load().then(function (d) {
      /* A page of the site that was asked for without its pass is sent here; let the browser in and go back to it. */
      var rel = q.open || '';
      if (!rel) return;
      history.replaceState(null, '', link('site'));
      if (!d.exists || !/^[A-Za-z0-9][A-Za-z0-9._\/-]*$/.test(rel) || rel.indexOf('..') >= 0) return;
      enter(rel).then(function (url) { location.replace(url); }, function () {});
    }, function () {});
  }

  /* ---------- settings ---------- */
  function settings() {
    chrome('settings');
    var s = S.sum, groups = s.groups.map(function (g) { return { code: g.code, label: g.label, set: g.set }; });
    main.innerHTML = '<h1>Settings</h1><div class="card" style="max-width:760px"><h2 style="margin-top:0">This project' + info('se-i-proj', 'About these settings') + '</h2>' +
      '<label>Project name</label><input type="text" id="st-name" value="' + esc(s.name) + '">' +
      '<label>Your name as coder (recorded on each passage you code)</label><input type="text" id="st-coder" value="' + esc(s.coder) + '">' +
      '<label>Researcher speaker labels, separated by commas (besides [Researcher 1], Interviewer, Moderator)</label>' +
      '<input type="text" id="st-res" value="' + esc(s.researchers.join(', ')) + '">' +
      '<label>Name Claude\'s codings are recorded under' + info('se-i-aiuser', 'About the name on Claude\'s codings') + '</label><input type="text" id="st-aiuser" value="' + esc(s.ai_user) + '">' +
      '<div class="notice" id="st-same" hidden>This is the same as your name as coder, so Claude\'s codings will not be told apart from your own, here or in NVivo.</div>' +
      '<label>Name of the AI you use by copy and paste' + info('se-i-paste', 'About the AI used by copy and paste') + '</label><input type="text" id="st-paste" value="' + esc(s.paste_ai) + '">' +
      '<label>Its web address, if you want a link to it on the Hand-over page (leave empty for none)</label><input type="text" id="st-pasteurl" value="' + esc(s.paste_url) + '">' +
      '<div class="error" id="st-err" hidden></div>' +
      '<p><button class="primary" id="st-go">Save</button></p>' +
      '<p class="small muted" style="margin-bottom:0">Project folder: ' + esc(s.folder) + '<br>A copy of the project file is kept in its <code>backups</code> folder each time Qualcite opens it.</p></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">Participant groups' + info('se-i-groups', 'About participant groups') + '</h2>' +
      '<table class="groups" id="sg"></table><p><button type="button" id="sg-add">Add a group</button> <button class="primary" id="sg-save">Save the groups</button></p>' +
      '<div class="error" id="sg-err" hidden></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">The locked store on this computer' + info('se-i-locked', 'About the locked store') + '</h2><div id="sl"></div></div>' +
      infoDialog('se-i-proj', 'This project', '<table><tr><td>Project name</td><td>what appears in the bar at the top and in the list of projects. Changing it does not rename any folder.</td></tr>' +
        '<tr><td>Your name as coder</td><td>recorded on every passage you code from then on.</td></tr>' +
        '<tr><td>Researcher speaker labels</td><td>tells Qualcite which speakers are researchers, beyond the usual labels such as [Researcher 1] or Interviewer. Researchers\' turns are shown in grey and are not coded by an AI.</td></tr></table>') +
      infoDialog('se-i-aiuser', 'The name on Claude\'s codings', '<p class="lead">Codings that Claude writes and you import on the AI coding page are recorded under this name. It is shown beside each passage, on the site, and as the coder in NVivo.</p>' +
        '<p>It starts as <em>Claude (auto)</em>. An empty box goes back to that. You may put any name here, but if it is exactly your own name as coder, a passage coded by Claude can no longer be told from one you coded by hand. A name such as <em>Claude for</em> followed by your own keeps the two apart.</p>' +
        '<p>Codings already imported keep the name they were imported under. The box on the AI coding page starts with this name and can be changed for one import.</p>') +
      infoDialog('se-i-paste', 'The AI used by copy and paste', '<p class="lead">The Hand-over page offers a second way of giving work to an AI: you copy a piece of anonymised text, paste it into the AI yourself, and paste its reply back. This is the name the page uses for that AI.</p>' +
        '<p>It starts as <em>Spark</em>, the University of Melbourne\'s own AI service. Change it if you use another. It is a name only: Qualcite never contacts the AI. Codings that come back this way are recorded under this name with <em>(auto)</em> after it.</p>' +
        '<p><b>Its web address</b> is optional. If you give one, the Hand-over page shows a link, <em>Open</em> and the AI\'s name, that opens it in a new tab. It is a link for you to click: Qualcite never asks that address for anything, and nothing is sent to it but what you paste there yourself. It must begin with <code>https:</code> and two slashes.</p>') +
      infoDialog('se-i-groups', 'Participant groups', '<p class="lead">The groups of this study, if it has any. They are yours to define; nothing is assumed.</p>' +
        '<table><tr><td>Code</td><td>a short word of letters and numbers. It is the choice offered in the Group column in Excel, and it starts the name of each of that group\'s transcripts.</td></tr>' +
        '<tr><td>Label and Set name</td><td>the group in words, and the name of its Set in NVivo and other programs.</td></tr>' +
        '<tr><td>Adding a group</td><td>run <em>Build the table</em> on the Prepare page afterwards so the Group column offers it. Existing interviews stay without a group until you enter one in Excel.</td></tr>' +
        '<tr><td>Removing a group</td><td>refused while any interview is still in it. Move those interviews to another group in Excel and anonymise again first.</td></tr></table>') +
      infoDialog('se-i-locked', 'The locked store on this computer', '<p class="lead">Where this project\'s raw transcripts, recordings and Anonymisation Table are. The place is remembered on each computer separately and is never written into the project folder.</p>' +
        '<p>On a computer that has not used this project before, Qualcite does not know where the locked store is. Wait for OneDrive to bring <code>Qualcite-locked</code> down, then click <strong>Confirm the locked store</strong>. Qualcite checks that the folder is this project\'s own before accepting it.</p>' +
        '<p>Until then the project still opens for reading, coding, searching and AI coding. Preparing transcripts and playing recordings wait for the locked store.</p>');
    $('#st-go').onclick = function () {
      $('#st-err').hidden = true;
      api(P('settings'), { name: $('#st-name').value, coder: $('#st-coder').value, researchers: $('#st-res').value.split(','), paste_ai: $('#st-paste').value,
                          paste_url: $('#st-pasteurl').value, ai_user: $('#st-aiuser').value })
        .then(loadSummary).then(function () { toast('Saved'); chrome('settings'); same(); }, function (e) { $('#st-err').hidden = false; $('#st-err').textContent = e.message; });
    };
    function same() {
      var a = $('#st-aiuser').value.trim().replace(/\s+/g, ' ').toLowerCase(), c = $('#st-coder').value.trim().replace(/\s+/g, ' ').toLowerCase();
      $('#st-same').hidden = !a || a !== c;
    }
    $('#st-aiuser').oninput = same; $('#st-coder').oninput = same; same();
    function drawGroups() {
      $('#sg').innerHTML = groups.length ? '<tr><th>Code</th><th>Label</th><th>Set name</th><th class="num">Interviews</th><th></th></tr>' + groups.map(function (g, i) {
        var n = S.sum.sources.filter(function (x) { return x.group === g.code && !x.missing; }).length;
        return '<tr><td><input type="text" data-g="' + i + '" data-k="code" value="' + esc(g.code) + '" size="8"></td>' +
          '<td><input type="text" data-g="' + i + '" data-k="label" value="' + esc(g.label) + '"></td>' +
          '<td><input type="text" data-g="' + i + '" data-k="set" value="' + esc(g.set) + '"></td><td class="num">' + n + '</td>' +
          '<td><button type="button" class="link" data-gx="' + i + '">remove</button></td></tr>';
      }).join('') : '<tr><td class="muted small">This project has no groups.</td></tr>';
    }
    drawGroups();
    $('#sg').addEventListener('input', function (e) { var d = e.target.dataset; if (d.g !== undefined) groups[+d.g][d.k] = e.target.value; });
    $('#sg').addEventListener('click', function (e) { var x = e.target.closest('[data-gx]'); if (x) { groups.splice(+x.dataset.gx, 1); drawGroups(); } });
    $('#sg-add').onclick = function () { groups.push({ code: '', label: '', set: '' }); drawGroups(); };
    $('#sg-save').onclick = function () {
      $('#sg-err').hidden = true;
      api(P('groups'), { groups: groups.filter(function (g) { return g.code.trim() || g.label.trim(); }) }, true).then(function () {
        return loadSummary().then(function () { toast('Groups saved'); settings(); });
      }, function (e) { $('#sg-err').hidden = false; $('#sg-err').textContent = e.message; });
    };
    api(P('prep/status')).then(function (st) {
      $('#sl').innerHTML = st.locked_known ? '<p class="small muted">Known on this computer.</p><div class="locked-line"><code>' + esc(st.locked) + '</code></div>' +
        '<p style="margin-bottom:0"><button data-open="locked">Open the locked store</button></p>'
        : '<div class="notice">' + esc(st.why) + '</div><label>Locked store for this project (in <code>Qualcite-locked</code> in your OneDrive folder)</label>' +
          '<div class="row"><input type="text" id="sl-path" value="' + esc(st.suggested) + '">' + browse('sl-path', 'dir') + '<button class="primary" id="sl-go">Confirm the locked store</button></div>' +
          '<div class="error" id="sl-err" hidden style="margin-top:10px"></div>';
      if ($('#sl-go')) $('#sl-go').onclick = function () {
        $('#sl-err').hidden = true;
        api(P('locked/confirm'), { folder: $('#sl-path').value.trim() }, true).then(function () {
          return loadSummary().then(function () { toast('Locked store confirmed'); settings(); });
        }, function (e) { $('#sl-err').hidden = false; $('#sl-err').textContent = e.message; });
      };
    });
    main.onclick = function (e) {
      var o = e.target.closest('[data-open]');
      if (o) api(P('prep/open'), { what: o.dataset.open }).then(function (r) { toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders for you on Windows.', !r.opened); }, function () {});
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
      $$('.help h2[id]').forEach(function (h) {            /* each section in a wrapper of its own, so that it can fold */
        var s = document.createElement('section'), n = h, next;
        s.className = 'hsec';
        h.parentNode.insertBefore(s, h);
        do { next = n.nextSibling; s.appendChild(n); n = next; } while (n && !(n.nodeType === 1 && n.tagName === 'H2'));
      });
      foldDress();
      var el = section && document.getElementById(section);
      foldOpen(el);
      if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
    });
  }

  /* ---------- folding, on every page that has sections (0.15.0) ----------
     Prepare folds its own steps (above). Everywhere else a card that opens with a heading, and each
     section of Help, folds on a click of its heading, with Fold all and Unfold all above them.
     Folding changes nothing but the screen. What is folded is remembered on this computer, page by page. */
  var FOLD = { key: null, map: {} };
  function foldStore() {
    var k = 'qc-folds:' + (location.hash.replace(/^#\/?/, '').split('?')[0].replace(/^help(\/.*)?$/, 'help') || 'home');
    if (k !== FOLD.key) {
      FOLD.key = k;
      try { FOLD.map = JSON.parse(localStorage.getItem(k) || '{}') || {}; } catch (e) { FOLD.map = {}; }
    }
    return FOLD.map;
  }
  function foldSave() { try { localStorage.setItem(FOLD.key, JSON.stringify(FOLD.map)); } catch (e) {} }
  function foldName(c) {
    var h = c.firstElementChild;
    return c.id || h.id || Array.prototype.filter.call(h.childNodes, function (n) { return n.nodeType === 3; })
      .map(function (n) { return n.nodeValue; }).join(' ').replace(/\s+/g, ' ').trim();
  }
  function foldSet(c, on) {
    c.classList.toggle('folded', on);
    var b = $('button.fold', c.firstElementChild);
    if (b) b.setAttribute('aria-expanded', on ? 'false' : 'true');
    if (on) FOLD.map[c.dataset.foldname] = 1; else delete FOLD.map[c.dataset.foldname];
  }
  function foldOpen(el) {                       /* a link into a folded section opens it */
    var c = el && el.closest('.foldable');
    if (c && c.classList.contains('folded')) { foldStore(); foldSet(c, false); foldSave(); }
  }
  function foldDress() {                        /* safe to run again and again: it changes nothing already dressed */
    var map = foldStore(), live = [];
    $$('#main .card, #main section.hsec').forEach(function (c) {
      var h = c.firstElementChild;
      if (!h || h.tagName !== 'H2' || c.classList.contains('step') || c.closest('dialog')) return;
      if (!c.dataset.foldname) {
        var name = foldName(c);
        if (!name) return;
        c.dataset.foldname = name;
        c.classList.add('foldable');
        if (map[name]) c.classList.add('folded');
      }
      if (!$('button.fold', h)) {
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'fold';
        b.setAttribute('aria-expanded', c.classList.contains('folded') ? 'false' : 'true');
        b.setAttribute('aria-label', 'Fold or unfold this section');
        h.insertBefore(b, h.firstChild);
        h.title = 'Click to fold or unfold this section';
      }
      Array.prototype.slice.call(c.childNodes).forEach(function (n) {     /* loose words fold with the rest */
        if (n.nodeType === 3 && n.nodeValue.trim()) { var s = document.createElement('span'); c.replaceChild(s, n); s.appendChild(n); }
      });
      live.push(c);
    });
    if (!live.length || $('#main .foldbar') || $('#main [data-foldall]')) return;
    var bar = document.createElement('p'), at = $('#main .help .toc') || $('#main > .lede') || $('#main > h1');
    bar.className = 'small foldbar';
    bar.innerHTML = '<button type="button" class="link" data-foldpage="1">Fold all</button> &middot; ' +
      '<button type="button" class="link" data-foldpage="0">Unfold all</button>';
    if (at) at.parentNode.insertBefore(bar, at.nextSibling); else live[0].parentNode.insertBefore(bar, live[0]);
  }
  new MutationObserver(foldDress).observe(main, { childList: true, subtree: true });
  document.addEventListener('click', function (e) {
    var all = e.target.closest('[data-foldpage]');
    if (all) {
      foldStore();
      $$('#main .foldable').forEach(function (c) { foldSet(c, all.dataset.foldpage === '1'); });
      foldSave(); return;
    }
    var h = e.target.closest('.foldable > h2');
    if (!h || e.target.closest('button:not(.fold), a, input, select, textarea, label')) return;
    foldStore(); foldSet(h.parentNode, !h.parentNode.classList.contains('folded')); foldSave();
  });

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
      if ($('.help') && parts[1] && document.getElementById(parts[1])) { foldOpen(document.getElementById(parts[1])); document.getElementById(parts[1]).scrollIntoView(); return; }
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
      if (page === 'handover') return handPage();
      if (page === 'export') return exportPage();
      if (page === 'site') return sitePage(q);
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
