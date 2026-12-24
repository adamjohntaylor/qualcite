/* Qualcite interface. Plain JavaScript, no build step. */
(function () {
  'use strict';
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  var main = $('#main');
  var S = { pid: null, sum: null, display: 'both' };
  /* 6.4.0: the page is given this run's key only at the address Qualcite itself opens, which carries a ticket good
     once. It is kept in this window's own session storage, which the browser keeps apart for each port (a cookie
     it would send to every port of this computer), and the ticket is taken out of the address, so that a reload
     finds the key. With no key this is not a window Qualcite opened: the page says so and does nothing more. */
  var KEY = (document.querySelector('meta[name="qualcite-key"]') || {}).content || '';
  try {
    if (KEY) sessionStorage.setItem('qualcite-key', KEY); else KEY = sessionStorage.getItem('qualcite-key') || '';
  } catch (e) {}
  if (location.pathname !== '/') history.replaceState(null, '', '/' + location.hash);
  if (!KEY) {
    document.getElementById('not-let-in').hidden = false;
    main.hidden = true;
    return;
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  /* The fixed words of the pages (3.6.0, Adam): the headings, the sub-headings, the words on the buttons
     and the text of the pop-ups are not written in this file. They are in app/ui/wording.txt, which the
     researcher can edit; app/wording.py reads it and gives the page each entry as HTML, by name.
     W(name) is an entry as HTML; Wt(name) is the same with no markup, for a tooltip or for words put on
     a button later. {n} and the like in an entry are filled from the second argument. An entry that is
     not in the file shows as its name in square brackets, so a slip is seen at once.
     What stays here: every sentence put together from counts or from the state of the project. */
  var WORDS = {};
  function W(name, fill) {
    var s = WORDS[name];
    if (s === undefined) return '[' + name + ']';
    return fill ? s.replace(/\{([a-z_]+)\}/g, function (m, k) { return fill[k] === undefined ? m : fill[k]; }) : s;
  }
  function Wt(name, fill) { var d = document.createElement('div'); d.innerHTML = W(name, fill); return d.textContent; }
  /* 6.3.0 (Adam): two buttons in the top bar, - and +, that make everything on the page smaller or larger, as Zoom in the
     window's own menu does (Ctrl with - or +), by the same steps. A page cannot ask the browser for its zoom, so this is
     the page's own (CSS zoom on the whole document), kept for this computer; the two multiply where both are used.
     zoomNow() is the factor: what the page measures of the window is divided by it (the factory picture's fit). */
  var ZOOMS = [50, 67, 75, 80, 90, 100, 110, 125, 150, 175, 200], zoomAt = 5;
  function zoomNow() { return ZOOMS[zoomAt] / 100; }
  function zoomSet(i, quiet) {
    zoomAt = Math.max(0, Math.min(ZOOMS.length - 1, i));
    document.documentElement.style.zoom = zoomAt === 5 ? '' : String(zoomNow());
    var o = $('#zoom-out'), n = $('#zoom-in'), now = ' (now ' + ZOOMS[zoomAt] + '%)';
    if (o) { o.disabled = zoomAt === 0; o.title = 'Smaller' + now; }
    if (n) { n.disabled = zoomAt === ZOOMS.length - 1; n.title = 'Larger' + now; }
    if (quiet) return;
    try { localStorage.setItem('qc-zoom', String(ZOOMS[zoomAt])); } catch (e) {}
    window.dispatchEvent(new Event('resize'));          /* what is fitted to the window is fitted again */
  }
  (function () {
    var kept = 100;
    try { kept = +localStorage.getItem('qc-zoom') || 100; } catch (e) {}
    zoomSet(ZOOMS.indexOf(kept) < 0 ? 5 : ZOOMS.indexOf(kept), true);
    if ($('#zoom-out')) $('#zoom-out').addEventListener('click', function () { zoomSet(zoomAt - 1); });
    if ($('#zoom-in')) $('#zoom-in').addEventListener('click', function () { zoomSet(zoomAt + 1); });
  })();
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
        if (r.status === 403 && /out of date/.test(j.error || '')) {
          /* the key this window holds is not this run's (Qualcite was started again, or changed its key):
             it is forgotten, and the page then says how Qualcite is opened */
          try { sessionStorage.removeItem('qualcite-key'); } catch (e) {}
          location.reload();
        }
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
  function P(path) { return '/api/p/' + S.pid + '/' + path; }
  function link(path) { return '#/p/' + S.pid + (path ? '/' + path : ''); }
  function loadSummary() {
    return api(P('summary')).then(function (s) {
      S.sum = s;
      S.codes = {};
      s.codes.forEach(function (c) { S.codes[c.id] = c; });
      return s;
    });
  }
  function browse(id, kind, ext) {
    return '<button type="button" class="browse" data-browse="' + id + '" data-kind="' + kind + '" data-ext="' + (ext || '') + '">' + W('common.browse.button') + '</button>';
  }
  function pick(opt, done) {
    var wantFile = opt.kind === 'file' || opt.kind === 'any', wantDir = opt.kind === 'dir' || opt.kind === 'any';
    var ov = document.createElement('div');
    ov.className = 'overlay';
    ov.innerHTML = '<div class="picker" role="dialog" aria-label="Choose"><h2>' +
      W(opt.kind === 'file' ? 'common.picker.file.heading' : opt.kind === 'any' ? 'common.picker.any.heading' : 'common.picker.folder.heading') + '</h2>' +
      '<div class="row"><input type="text" class="pk-path" spellcheck="false"><button class="pk-up">' + W('common.picker.up.button') + '</button></div>' +
      '<div class="pk-places"></div><div class="pk-list"></div><div class="pk-foot"><span class="muted small pk-note"></span>' +
      '<button class="pk-cancel">' + W('common.cancel.button') + '</button>' + (wantDir ? '<button class="primary pk-ok">' + W('common.picker.choose.button') + '</button>' : '') + '</div></div>';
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
    main.classList.remove('fp-on', 'fp-both');        /* the factory picture is the Workflow page's alone (3.6.4) */
    if ($('#helplink')) $('#helplink').className = active === 'help' ? 'on' : '';
    if (!S.pid || !S.sum) { nav.innerHTML = ''; return; }
    var items = [['', W('nav.workflow.label')], ['settings', W('nav.settings.label')]];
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
      main.innerHTML = '<h1>' + W('projects.heading') + '</h1><p class="lede">Qualcite ' + esc(r.version) +
        '. Everything stays on this computer.</p>' +
        /* 6.6.0 (Adam): Check latest version is here, the first entry under the heading, above the list of
           projects: an update is of the program and not of a project (on the Settings page 6.5.0 to 6.5.3).
           Drawn by drawUpdate. */
        '<div id="upd"><p id="upd-line"><button type="button" class="link" id="upd-go">' + W('projects.update.check.button') + '</button>' + info('h-i-update', 'projects.update') +
        ' <span id="upd-info"></span></p><div id="upd-more"></div></div>' +
        (r.projects.length ? '<table><tr><th>Project</th><th>Project folder</th><th>Locked store</th><th></th></tr>' + r.projects.map(function (p) {
          return '<tr><td>' + (p.found ? '<a href="#/p/' + p.id + '"><b>' + esc(p.name) + '</b></a>' : esc(p.name) +
            ' <span class="pill">folder not found</span>') + '</td><td class="small muted">' + esc(p.root) + '</td><td>' +
            (p.locked_known ? '<span class="pill ok">known on this computer</span>' : '<span class="pill warn">not known here</span>') +
            '</td><td><button class="link" data-rm="' + p.id + '">' + W('projects.remove.button') + '</button></td></tr>';
        }).join('') + '</table>' : '<p class="muted">No projects yet.</p>') +
        '<div class="card"><h2 style="margin-top:0">' + W('projects.new.heading') + info('h-new', 'projects.new') + '</h2>' +
        '<p class="small muted">A project is one study. It has two places: a project folder for anonymised material, and a locked store in OneDrive for everything identifiable.</p>' +
        '<button class="primary" id="np-open">' + W('projects.new.button') + '</button></div>' +
        '<div class="card"><h2 style="margin-top:0">' + W('projects.open.heading') + info('h-open', 'projects.open') + '</h2>' +
        '<p class="small muted">Choose the folder of a Qualcite project that is not in the list above, for example one made on another computer.</p>' +
        '<div class="row"><div><label>Project folder</label><input type="text" id="op-folder"></div>' + browse('op-folder', 'dir') +
        '<button id="op-go">' + W('projects.open.button') + '</button></div></div>' +
        '<dialog id="np" class="syntax wide"><div class="syntax-head"><strong>' + W('new-project.heading') + '</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' +
        '<label>Name of the project' + info('np-i-name', 'new-project.name') + '</label><input type="text" id="np-name" placeholder="Governance">' +
        '<label>Project folder (anonymised material only)' + info('np-i-folder', 'new-project.folder') + '</label>' +
        '<div class="row"><input type="text" id="np-folder" placeholder="O:\\Research\\MyStudy\\Qualcite">' + browse('np-folder', 'dir') + '</div>' +
        '<label>Participant groups (optional)' + info('np-i-groups', 'new-project.groups') + '</label>' +
        '<table class="groups" id="np-groups"></table><p style="margin:6px 0 0"><button type="button" id="np-addg">' + W('groups.add.button') + '</button></p>' +
        '<label>Where identifiable material will be kept' + info('np-i-od', 'new-project.locked-store') + '</label>' +
        '<div class="locked-line" id="np-locked"></div>' +
        '<div class="row" style="margin-top:6px"><div><label>OneDrive folder on this computer</label><input type="text" id="np-od" value="' + esc(r.onedrive) + '"></div>' + browse('np-od', 'dir') + '</div>' +
        '<div class="error" id="np-err" hidden style="margin-top:12px"></div>' +
        '<p style="margin-bottom:0"><button class="primary" id="np-go">' + W('new-project.create.button') + '</button> <button type="button" data-close>' + W('common.cancel.button') + '</button></p></dialog>' +
        infoDialog('h-new', 'projects.new') +
        infoDialog('h-open', 'projects.open') +
        infoDialog('np-i-name', 'new-project.name') +
        infoDialog('np-i-folder', 'new-project.folder') +
        infoDialog('np-i-groups', 'new-project.groups') +
        infoDialog('np-i-od', 'new-project.locked-store') +
        infoDialog('h-i-update', 'projects.update');
      updateLink();
      var groups = [];
      function drawGroups() {
        $('#np-groups').innerHTML = groups.length ? '<tr><th>Code</th><th>Label</th><th>Set name</th><th></th></tr>' + groups.map(function (g, i) {
          return '<tr><td><input type="text" data-g="' + i + '" data-k="code" value="' + esc(g.code) + '" size="8"></td>' +
            '<td><input type="text" data-g="' + i + '" data-k="label" value="' + esc(g.label) + '"></td>' +
            '<td><input type="text" data-g="' + i + '" data-k="set" value="' + esc(g.set) + '"></td>' +
            '<td><button type="button" class="link" data-gx="' + i + '">' + W('groups.remove.button') + '</button></td></tr>';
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
        api('/api/projects/new', body, true).then(function (j) { $('#np').close(); location.hash = '#/p/' + j.id; },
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
  /* A question before something long is started (2.9.39). The browser's own box has a fixed size and
     put a long message behind a scroll bar; this one is as tall as its words. Resolves true or false. */
  function ask(title, body, yes) {
    return new Promise(function (done) {
      var d = document.createElement('dialog');
      d.className = 'syntax ask'; d.id = 'ask';
      d.innerHTML = '<div class="syntax-head"><strong>' + title + '</strong></div>' + body +
        '<p class="ask-go"><button type="button" class="primary" id="ask-ok">' + yes + '</button> <button type="button" id="ask-no">' + W('common.cancel.button') + '</button></p>';
      document.body.appendChild(d);
      function end(v) { d.close(); d.remove(); done(v); }
      d.querySelector('#ask-ok').onclick = function () { end(true); };
      d.querySelector('#ask-no').onclick = function () { end(false); };
      d.addEventListener('cancel', function (e) { e.preventDefault(); end(false); });      /* Esc */
      d.showModal();
      d.querySelector('#ask-ok').focus();
    });
  }
  /* A pop-up and the i button that opens it. Both are given the name of the pop-up's entries in
     wording.txt without its ending: 'step1' is step1.pop-up-hint (what the i button says when the pointer
     rests on it), step1.pop-up-title and step1.pop-up. */
  function infoDialog(id, name, fill) {
    return '<dialog id="' + id + '" class="syntax"><div class="syntax-head"><strong>' + W(name + '.pop-up-title', fill) +
      '</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' + W(name + '.pop-up', fill) + '</dialog>';
  }
  /* Gatehouse's icon. The same drawing as gatehouse/ui/gatehouse.svg, kept here as well because the two
     programs share no file (tests/test_gatehouse.py holds the two alike). */
  var GATE_ICON = '<svg class="gate-icon" viewBox="0 0 32 32" width="18" height="18" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M3 28V6h2v2h1.5V6h2v2H10V6h2v7h1.5v-2H15v2h2v-2h1.5v2H20V6h2v2h1.5V6h2v2H27V6h2v22zM13 28v-7a3 3 0 0 1 6 0v7zM6.75 13h1.5v5h-1.5zM23.75 13h1.5v5h-1.5z"/>' +
    '<path fill="none" stroke="currentColor" stroke-width="1" d="M15 18.2V28M17 18.2V28M13 23h6M13 25.5h6"/></svg>';
  /* 3.5.4 (Adam): on its card of the Workflow page the icon is as large as the numbered circle of the card
     above it, 26 pixels, with the castle filling the box. */
  var GATE_ICON_CARD = GATE_ICON.replace('class="gate-icon" viewBox="0 0 32 32" width="18" height="18"', 'class="gate-icon card-size" viewBox="3 4 26 26" width="26" height="26"');
  /* 3.6.2 (Adam): the two optional cards that had a + in their circle have an icon of their own in it, white on
     the circle, drawn here (no file, no font): two sparks for the outside AI, and an arrow rising out of an open
     box for the export. The circle is the numbered circle of a step, so its size and place are unchanged. */
  var AI_ICON = '<svg class="card-glyph" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M10 5.5Q11.6 11.9 18 13.5Q11.6 15.1 10 21.5Q8.4 15.1 2 13.5Q8.4 11.9 10 5.5Z"/>' +
    '<path fill="currentColor" d="M18.5 2.5Q19.2 5.3 22 6Q19.2 6.7 18.5 9.5Q17.8 6.7 15 6Q17.8 5.3 18.5 2.5Z"/></svg>';
  var EXPORT_ICON = '<svg class="card-glyph" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" d="M4 14v4.5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V14M12 15.5V4M7.5 8.5L12 4l4.5 4.5"/></svg>';
  function info(id, name) {
    var label = esc(Wt(name + '.pop-up-hint'));
    return '<button type="button" class="info small" data-dialog="' + id + '" title="' + label + '" aria-label="' + label + '">i</button>';
  }
  document.addEventListener('click', function (e) {
    var d = e.target.closest('[data-dialog]');
    if (d) { e.preventDefault(); document.getElementById(d.dataset.dialog).showModal(); return; }
    var c = e.target.closest('[data-close]');
    if (c) { c.closest('dialog').close(); return; }
    if (e.target.tagName === 'DIALOG') e.target.close();          /* a click on the backdrop */
  });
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
  function copyBtn(id, label) { return '<button type="button" class="copy" data-copy="' + id + '">' + (label || W('common.copy.button')) + '</button>'; }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-copy]');
    if (!b) return;
    var el = document.getElementById(b.dataset.copy);
    if (el) copyText(/^(TEXTAREA|INPUT)$/.test(el.tagName) ? el.value : el.textContent);
  });
  /* ---------- the workflow: four steps, then what they made (2.9.37; four since 3.1.0) ----------
     Main line, on this computer, with real names: 1 Zoom files, 2 Draft the table, 3 Check the table,
     4 the run (headed Build the project), which ends with the project, the .qdpx file and the site built. The report of the run
     is the last segment of that bar, and the site (open it, build it again, its words) is under the
     site segment, and the NVivo files under the qdpx segment (2.9.41). Then the optional cards, each in
     its own colour with what it is at the right of its heading (3.5.3): coding by an outside AI and
     Gatehouse, on anonymised copies only; and the bundle (a package, on the page), with real names.
     The skeleton is drawn once. What changes is drawn into its own boxes, so what the researcher has
     typed (a reply being pasted, the words of the site, a file's path) is never swept away. */
  function workPage() {
    chrome('');
    var st = null, R = null, SI = null, ai = S.sum.paste_ai;
    var C = { kind: 'code', box: 'pc', src: '', piece: null, last: null };   /* the paste box: coding only (the tidying one left the page at 2.9.16, its code at 4.2.1) */
    var sugTimers = {}, siteFilled = false, alive = true, nowAt = null, opened = false;
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
    function when(iso) {
      var d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function card(n, name, id, body) {       /* name: the card's entries in wording.txt, as 'step2' */
      /* 3.5.5 (Adam): the card's name is in a span of its own (wf-name), so that app.css can stand it and the words
         after it (wf-what) on the same line of writing; each was centred by itself, and the smaller words sat higher.
         3.1.0 (Adam): Zoom files is step 1, so the number shown is one more than the card's own (st-1 is step 2).
         3.5.4 (Adam): the four numbered cards are shaded light green (main-step), as the optional ones are yellow and pink. */
      return '<div class="card wf main-step" id="st-' + n + '"><h2 style="margin-top:0"><span class="num">' + (n + 1) + '</span><span class="wf-name">' + W(name + '.heading') + '</span><span class="wf-what">' + W(name + '.sub-heading') + '</span>' + info(id, name) +
        '<span class="state" id="ss-' + n + '"></span></h2><div class="body">' + body + '</div></div>';
    }
    function outs(n) { return '<p class="counts" id="sc-' + n + '" hidden></p><details class="raw" id="sd-' + n + '" hidden><summary>' + W('common.printed.heading') + '</summary><pre class="out" id="so-' + n + '"></pre></details>'; }
    function printed(n, text, open) {
      var d = $('#sd-' + n), pre = $('#so-' + n), t = (text || '').trim();
      if (!d || !pre) return;
      pre.textContent = t; d.hidden = !t; d.open = !!(t && open);
    }
    function job(k, name, id, box) {
      return '<div class="job" id="job-' + k + '"><h3>' + W(name + '.heading') + info(id, name) + '<span class="state" id="ss-4' + k + '"></span></h3>' +
        '<div id="jr-' + k + '" class="routesw"></div><div id="jb-' + k + '"></div>' + outs('4' + k) +
        (box ? '<div class="pastebox" id="' + box + '-wrap" hidden><h4>' + W('outside.paste.heading') + '</h4><div id="' + box + '"></div></div>' : '') + '</div>';
    }
    /* The eight parts of the run, in order. The first name of each is the run's own (unattended.py), as the
       bar and the run's record give it, and stays here. What each part does (step4.part.<second name>.sub-heading)
       and the words on the button that does it by itself (.button) are in wording.txt (2.9.37; 3.6.0). */
    var PARTS = [['the model', 'model'], ['mishearings', 'mishearings'], ['apply', 'apply'], ['tidy', 'tidy'], ['twins', 'twins'],
      ['project', 'project'], ['qdpx', 'qdpx'], ['site', 'site']];
    var PART_NAMES = PARTS.map(function (k) { return k[0]; });
    var selPart = null;                       /* the segment of the bar that is open: 0 to 7, 'all', or none */
    function zone(cls, text) { return '<div class="zone ' + cls + '">' + text + '</div>'; }
    /* 3.5.3 (Adam): the two 'Optional' banners are gone. Each card under them is coloured as its banner
       was, and the banner's words stand at the right of the card's own heading, after its state. */
    function opt(cls, id, text) {
      return '<span class="wf-end">' + (id ? '<span class="state" id="' + id + '"></span>' : '') +
        '<span class="wf-opt ' + cls + '"><span class="padlock" aria-hidden="true">&#128274;</span>' + text + '</span></span>';
    }
    var OPT_LOCK = W('optional.anonymised.label'), OPT_REAL = W('optional.real-names.label');

    /* 3.6.3: the factory picture, when it is chosen on the Settings page (a setting of this computer). It stands
       where the Now line stands, and the Now line becomes its heading. Words and bars: the page as before. */
    var FP = { len: null, els: {}, dist: 0, raf: 0 };
    var FP_SPEED = 17;     /* how fast the belt runs while a part is being done: a carrier's space in two seconds */
    /* The belt seen from the side (Adam, 2026-12-21): four level belts, the parcels standing on them, and at the end of
       each a lift that lowers the parcels one above another to the belt below (a vertical indexing conveyor). FP_BELT is
       the line the parcels follow, not drawn: along a belt, down a lift, along the next. */
    var FP_BELT = 'M 40 110 H 650 V 280 H 30 V 480 H 650 V 730 H 140';
    /* each belt: [y, from x, to x (the way it runs), where its legs stand]; each lift: [x, from y, to y, the side its belts are on] */
    var FP_BELTS = [[110, 34, 626, [48, 195, 345, 500, 600]], [280, 626, 54, [590, 460, 340, 222, 90]],
      [480, 54, 626, [100, 285, 415, 560]], [730, 626, 134, [590, 350, 180]]];
    var FP_LIFTS = [[650, 110, 280, -1], [30, 280, 480, 1], [650, 480, 730, -1]];
    /* station: [x, y, kind]; 0 Zoom files, 1 Draft, 2 Check, 3 to 10 the eight parts, 11 the report */
    var FP_AT = [[120, 110, 'hopper'], [270, 110, 'bench-find'], [420, 110, 'bench-tick'],
      [520, 280, 'gears'], [400, 280, 'ear'], [280, 280, 'stamp'], [165, 280, 'brush'],
      [220, 480, 'copier'], [350, 480, 'oven'], [480, 480, 'crate'], [430, 730, 'screen'], [270, 730, 'printer']];
    var FP_WALL1 = 380, FP_WALL2 = 605, FP_H = 872;
    var FP_WIN = '<rect class="fp-paper" x="-34" y="-56" width="68" height="28" rx="2"/>';
    var FP_PITCH = 34;     /* from one carrier of a lift to the next, and so from one parcel to the next */
    var FP_SHOWN = 5;      /* parcels drawn on each side of the machine at work; the heading gives the whole count */
    /* 3.6.8 (Adam): a third way, both side by side: words and bars on the left half, the picture on the right half,
       the page the whole width of the window. FACTORY: the picture is drawn; REPLACE: it takes the place of the cards. */
    var REPLACE = S.display === 'factory', BOTH = S.display === 'both', FACTORY = REPLACE || BOTH;
    main.innerHTML = '<h1>' + esc(S.sum.name) + '</h1><p class="lede">' + W('workflow.sub-heading') + '</p>' +
      /* 4.1.1: with the picture alone the notices stand above it, as Help has always said; they were under it,
         where the picture, fitted to the window, could push them out of sight. */
      (REPLACE ? '<div id="wf-need"></div><div id="factory" class="factory"><div id="fp-head"><div id="wf-now"></div><p class="small" id="fp-count" hidden></p></div><div id="fp-picture">' + fpPicture() + '</div></div>'
        : '<div id="wf-now"></div><div id="wf-need"></div>') +
      zone('yours', W('workflow.main-line.label')) +
      '<div class="card wf main-step" id="wf-store"><h2 style="margin-top:0"><span class="num">1</span><span class="wf-name">' + W('step1.heading') + '</span><span class="wf-what">' + W('step1.sub-heading') + '</span>' + info('p-0', 'step1') +
        '<span class="state" id="ss-0"></span></h2><div class="body"><div id="b0"></div>' +
        /* 3.1.0 (Adam): files are copied into the inbox from this page. Static, so a copy under way is not redrawn. */
        '<input type="file" id="up-files" multiple hidden accept=".vtt,.txt,.mp4,.m4v,.mov,.webm,.m4a,.mp3,.wav,.ogg,.aac,.flac"><div id="up-out"></div>' + outs(0) + '</div></div>' +
      card(1, 'step2', 'p-1', '<div id="b1"></div>' + outs(1) +
        '<details class="opt" id="opt-1"><summary>' + W('step2.local-model.heading') + '</summary><div id="b1m"></div></details>') +
      card(2, 'step3', 'p-2', '<div id="b2"></div>' + outs(2) +
        '<details class="opt" id="opt-2"><summary>' + W('step3.own-row.heading') + info('p-2row', 'step3.own-row') + '</summary><p class="small muted">Add a term you have found yourself. Then start the run again.</p>' +
        '<div class="row"><div><label>Sheet</label><input type="text" id="pa-sheet" list="pa-sheets" value="Organisations"><datalist id="pa-sheets">' +
        ['Organisations', 'Places', 'Third parties', 'Roles and descriptions', 'Dates', 'Contacts', 'Retained verbatim'].map(function (x) { return '<option value="' + x + '">'; }).join('') + '</datalist></div>' +
        '<div><label>Term, exactly as it appears</label><input type="text" id="pa-term"></div>' +
        '<div><label>Replace with</label><input type="text" id="pa-sub" placeholder="[community network A]"></div>' +
        '<div><label>Note (optional)</label><input type="text" id="pa-form"></div><button data-act="add" id="pa-add">' + W('step3.own-row.button') + '</button></div></details>' +
        '<div id="madewrap" hidden><h3>' + W('step3.model-rows.heading') + info('p-2made', 'step3.model-rows') + '</h3><div id="pm"></div></div>' +
        '<div id="sugwrap"><h3>' + W('step3.suggestions.heading') + info('p-2sug', 'step3.suggestions') + '</h3><div id="pg"></div>' +
        '<p class="small muted" id="pg-rec">Every decision is recorded in the locked store: <span id="pg-recn"></span> <button type="button" class="link" data-open="decisions" id="pg-open">' + W('step3.suggestions.record.button') + '</button></p></div>' +
        '<div id="heldwrap" hidden><h3>' + W('step3.corrections.heading') + info('p-2held', 'step3.corrections') + '</h3><div id="ph"></div></div>') +
      card(3, 'step4', 'p-3', '<div id="b3run"></div><div id="run-out"></div><div id="b3note"></div>' +
        '<div id="stages">' + PARTS.map(function (k, i) {
          var own = k[0] === 'apply' ? '<div id="b3"></div>' + outs(3) : k[0] === 'project' ? job('c', 'step4.interviews', 'p-4c')
            : k[0] === 'qdpx' ? '<div id="qx-status"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><a id="qx-dl" href="' + keyed(P('export.qdpx')) + '"><button class="primary">' + W('step4.nvivo-files.download.button') + '</button></a> <button data-open="qdpx">' + W('step4.nvivo-files.folder.button') + '</button> <button type="button" data-only="qdpx" id="only-6">' + W('step4.part.qdpx.button') + '</button></p>' +
              '<p class="small muted">The anonymised project, for NVivo, ATLAS.ti or MAXQDA. It is kept in the project folder.</p>' +
              '<details class="opt" id="opt-nv"><summary>' + W('step4.nvivo-recordings.heading') + info('i-nv', 'step4.nvivo-recordings') + '<span class="state" id="ss-nv"></span></summary>' +
              '<p class="small muted">A second file, with real names and each interview linked to its recording. The run does not write it: it is written when you click, into the <code>nvivo</code> folder of the locked store. Never show it to an AI.</p>' +
              '<div id="nv-status"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><button id="nv-build">' + W('step4.nvivo-recordings.write.button') + '</button> <button data-open="nvivo" id="nv-folder">' + W('step4.nvivo-recordings.folder.button') + '</button></p></details>' +
              '<details class="opt" id="opt-qin"><summary>' + W('step4.codes-back.heading') + info('i-qin', 'step4.codes-back') + '</summary>' +
              '<p class="small muted">For a .qdpx you have coded in NVivo or another program. Only its codes and codings are imported, and only for interviews whose text has not changed.</p>' +
              '<div class="row"><input type="text" id="qi-path" spellcheck="false" placeholder="The .qdpx file">' + browse('qi-path', 'file', '.qdpx') + '<button id="qi-check">' + W('step4.codes-back.check.button') + '</button></div><div id="qi-out"></div></details>'
            : k[0] === 'site' ? '<div id="b5"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><button class="primary" id="si-open">' + W('step4.site.open.button') + '</button> <button type="button" data-only="site" id="only-7">' + W('step4.site.build.button') + '</button></p>' +
              '<p class="small muted" id="si-where">The site is where you read, play, code and correct the interviews. It shows the tidied wording with real names, and is kept in the <code>web</code> folder of the locked store. Never show it to an AI.</p>' +
              '<details class="opt" id="opt-site"><summary>' + W('step4.site-words.heading') + info('si-i-words', 'step4.site-words') + '</summary>' +
              '<p class="small muted">The title, introduction, Ethics page and About page of the site. They are written to its pages when the site is next built: by a run, or by <em>Build the site again</em> above.</p>' +
              '<p><button data-open="site" id="si-folder">' + W('step4.site-words.folder.button') + '</button></p>' +
              '<div id="si-ph"></div>' +
              '<label>Title of the site</label><input type="text" id="si-title">' +
              '<label>Introduction on the Overview page</label><textarea id="si-lede" rows="2"></textarea>' +
              '<label>Ethics page</label><textarea id="si-ethics" class="tall" spellcheck="true"></textarea>' +
              '<label>About page</label><textarea id="si-about" class="tall" spellcheck="true"></textarea>' +
              '<p style="margin-bottom:0"><button class="primary" id="si-save">' + W('step4.site-words.save.button') + '</button> <button id="si-reset">' + W('step4.site-words.template.button') + '</button></p></details>'
            : '<p><button type="button" data-only="' + k[0] + '" id="only-' + i + '">' + W('step4.part.' + k[1] + '.button') + '</button></p>';
          return '<div class="stage" id="part-' + i + '" hidden><h4><span class="pnum">' + (i + 1) + '</span>' + k[0] + (k[0] === 'site' ? info('p-5', 'step4.site') : k[0] === 'qdpx' ? info('p-6', 'step4.nvivo-files') : '') + '<span class="state" id="ps-' + i + '"></span>' +
            '<button type="button" class="link small" data-part="shut">' + W('common.close.button') + '</button></h4>' +
            '<p class="small muted">' + W('step4.part.' + k[1] + '.sub-heading') + '</p><div id="pn-' + i + '"></div>' + own + '<div id="po-' + i + '"></div></div>';
        }).join('') +
        '<div class="stage" id="part-all" hidden><h4>' + W('step4.report.heading') + info('p-report', 'step4.report') + '<button type="button" class="link small" data-part="shut">' + W('common.close.button') + '</button></h4><div id="b4"></div></div></div>') +
      '<div class="card wf opt-lock" id="st-side"><h2 style="margin-top:0"><span class="num icon">' + AI_ICON + '</span><span class="wf-name">' + W('outside.heading') + '</span><span class="wf-what">' + W('outside.sub-heading') + '</span>' + info('p-4', 'outside') + opt('lock', '', OPT_LOCK) + '</h2><div class="body"><div id="bside"></div>' + job('d', 'outside.first-pass', 'p-4d', 'pc') + '<div id="side-site"></div>' +
        '<details class="opt" id="opt-look"><summary>' + W('outside.check.heading') + info('p-look', 'outside.check') + '<span class="state" id="ss-look"></span></summary>' +
        '<div id="blook"></div><p><span id="look-state" class="small muted"></span></p><div id="look-out"></div></details>' +
        '<details class="opt" id="opt-ans"><summary>' + W('outside.answers.heading') + info('p-ans', 'outside.answers') + '<span class="state" id="ss-ans"></span></summary>' +
        '<p class="small muted">Paste here the answer your own AI gave to a prompt written in Gatehouse. Qualcite reads it in the return form the prompt ends with, and keeps it beside the prompt.</p>' +
        '<label for="ans-prompt">The prompt it answers</label><select id="ans-prompt"></select>' +
        '<label for="ans-text">The answer</label><textarea id="ans-text" rows="8" spellcheck="false" placeholder="Paste the whole answer here, as your AI gave it."></textarea>' +
        '<p><button type="button" class="primary" id="ans-read">' + W('outside.read-answer.button') + '</button>' + info('p-ans-read', 'outside.read-answer') + '</p>' +
        '<div id="ans-out"></div>' +
        '<details class="opt" id="opt-rb"><summary>' + W('outside.roll-back.heading') + info('p-rb', 'outside.roll-back') + '<span class="state" id="ss-rb"></span></summary>' +
        '<div id="rb-list"></div></details></details></div></div>' +
      /* 3.3.7 (Adam): Gatehouse is a card of its own under the outside coding card, its heading set as that card's. */
      '<div class="card wf opt-lock" id="st-gate"><h2 style="margin-top:0">' + GATE_ICON_CARD + '<span class="wf-name">' + W('gatehouse.heading') + '</span><span class="wf-what">' + W('gatehouse.sub-heading') + '</span>' + info('p-gate', 'gatehouse') + opt('lock', 'ss-gate', OPT_LOCK) + '</h2>' +
        '<div class="body"><div id="bgate"></div><div class="error" id="gate-err" hidden style="margin-top:10px"></div></div></div>' +
      /* 3.4.0 (Adam): a read-only copy of the site, with its recordings, for a co-researcher. A card of its own,
         at the bottom of the page, closed. Real names: so in another colour than the two cards above, which
         are anonymised only. Headed 'Export project as single package' since 3.5.3 (Adam). */
      '<div class="card wf opt-real" id="st-bundle"><h2 style="margin-top:0"><span class="num icon">' + EXPORT_ICON + '</span><span class="wf-name">' + W('package.heading') + '</span><span class="wf-what">' + W('package.sub-heading') + '</span>' + info('p-bundle', 'package') + opt('real', 'ss-bundle', OPT_REAL) + '</h2>' +
        '<div class="body"><details class="opt" id="opt-bundle"><summary>' + W('package.write.heading') + '</summary>' +
        '<p class="small muted">A folder, and a zip of it, that a co-researcher unzips on their own Windows computer and opens with LAUNCH. It holds the site, with real names, and the recording of every interview. Nothing in it can be changed, and nothing else of the study is in it.</p>' +
        '<label for="bd-approval">Ethics approval reference' + info('p-bundle-ref', 'package.approval') + '</label><input type="text" id="bd-approval" readonly aria-describedby="bd-approval-where" value="' + esc(S.sum.approval || '') + '" placeholder="' + esc(W('package.approval.empty.label')) + '">' +
        '<p class="small muted" id="bd-approval-where" style="margin:4px 0 0">' + W('package.approval.where.label') + ' <a href="' + link('settings') + '">' + W('package.approval.settings.label') + '</a></p>' +
        '<label for="bd-holders">Who may hold this copy</label><input type="text" id="bd-holders" maxlength="300" placeholder="The co-researchers\' names">' +
        '<label for="bd-folder">The folder to write it into</label><div class="row"><input type="text" id="bd-folder" spellcheck="false">' + browse('bd-folder', 'dir') + '</div>' +
        '<label class="check"><input type="checkbox" id="bd-zip" checked> Also make a zip of it, to send</label>' +
        '<p><button type="button" class="primary" id="bd-write">' + W('package.write.button') + '</button>' + info('p-bundle-write', 'package.write') + '</p>' +
        '</details><div id="bd-out"></div><div id="bd-list"></div></div></div>' +   /* the bar shows with Write a package closed too */
      DIALOGS();
    /* 3.6.4: with the picture, a click on a station opens the same panel as its segment, under the picture. The
       panels are the same elements, moved; the bars stay in step 4, hidden, so every id is where it was. */
    main.classList.toggle('fp-on', REPLACE);
    main.classList.toggle('fp-both', BOTH);
    if (BOTH) {        /* the whole page goes to the left half; the picture, with no heading of its own, to the right, from the top */
      var split = document.createElement('div'), left = document.createElement('div'), right = document.createElement('div');
      split.className = 'fp-split'; left.className = 'fp-left'; right.className = 'fp-right';
      right.innerHTML = '<div id="factory" class="factory"><div id="fp-head" hidden><p class="small" id="fp-count" hidden></p></div><div id="fp-picture">' + fpPicture() + '</div></div>';
      var kids = Array.prototype.filter.call(main.children, function (c) { return c.tagName !== 'DIALOG'; });
      main.insertBefore(split, kids[0]);
      kids.forEach(function (c) { left.appendChild(c); });
      split.appendChild(left); split.appendChild(right);
    }
    if (FACTORY) {
      /* 3.6.7 (Adam): the picture replaces the cards; the controls are reached from it. Every card is there, hidden,
         and a click on a station shows its card alone under the picture (fpShow). */
      /* 3.6.7 (Adam): the picture is scaled to fit the window both ways, so all of it is in view without scrolling,
         however the window is shaped; it grows and shrinks with the window and gives way to nothing. */
      var fpFit = function () {
        var svg = $('#fp-svg');
        if (!svg) return;
        var z = zoomNow();        /* 6.3.0: the window and what is measured on the screen, in the page's own pixels */
        var top = ($('#fp-picture').getBoundingClientRect().top + window.scrollY) / z;
        if (BOTH) {    /* the right half stays in view while the left scrolls: the picture fits the window under the top bar */
          var bar = $('#top') ? $('#top').offsetHeight : 0;
          $('.fp-right').style.top = (bar + 12) + 'px';
          /* and stays whole at the foot of the page, where the right half stops at the end of the left */
          top = bar + 12 + parseFloat(getComputedStyle(main).paddingBottom) + ($('#credit') ? $('#credit').offsetHeight : 0);
        }
        /* 5.0.0: the picture stands in a card; the card's own edge and padding are taken off, so all of it is still in view */
        var tall = Math.max(240, window.innerHeight / z - top - 16);
        if (BOTH) {    /* 5.0.0 (Adam): no empty space beside the picture. Its column is as wide as the picture itself, never more than
                          half the page; where half the page is the limit the picture is as wide as that and less tall. */
          var box = svg.viewBox.baseVal, shape = box.width / box.height, gap = parseFloat(getComputedStyle($('.fp-split')).columnGap) || 0;
          var wide = Math.min(tall * shape, ($('.fp-split').clientWidth - gap) / 2);
          svg.style.maxHeight = 'none';
          svg.style.width = Math.floor(wide) + 'px'; svg.style.height = Math.floor(wide / shape) + 'px';
          fpLead();
        } else svg.style.maxHeight = tall + 'px';
      };
      /* 5.0.0 (Adam): side by side, the foot of the last card is level with the foot of the picture, as the window grows and
         shrinks, and the room this gives is shared between the space inside each card and the space between one card and the
         next, in balance: the space above and below a card's heading is the same as the space between two cards (FP_PAD_MIN
         to FP_PAD_MAX pixels; past that the rest goes between the cards), and a card's sides widen with it. Where the cards
         are taller than the picture (one is open, or the window is very short) they keep their usual spacing and run on
         below it. The numbers are given to app.css as --fp-pad, --fp-side and --fp-gap on the left column (.fp-fit). */
      var FP_PAD_MIN = 8, FP_PAD_MAX = 30, FP_GAP_MIN = 3;
      var fpLead = function () {
        var left = $('.fp-left'), svg = $('#fp-svg');
        if (!left || !svg) return;
        var cards = $$('.card.wf', left).filter(function (c) { return c.offsetParent !== null; }), n = cards.length;
        var plain = function () { if (left.classList.contains('fp-fit')) left.classList.remove('fp-fit'); };
        if (n < 2) return plain();
        var inside = 0, z = zoomNow();  /* the cards' own height, without the space above and below what is in them */
        cards.forEach(function (c) { var cs = getComputedStyle(c); inside += c.getBoundingClientRect().height / z - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom); });
        var room = (svg.getBoundingClientRect().height - (cards[0].getBoundingClientRect().top - left.getBoundingClientRect().top)) / z - inside;
        var pad = room / (3 * n - 1), gap = pad;                       /* 2 pads a card and 1 gap between: all the same */
        if (pad > FP_PAD_MAX) { pad = FP_PAD_MAX; gap = (room - 2 * n * pad) / (n - 1); }
        if (pad < FP_PAD_MIN) { pad = FP_PAD_MIN; gap = (room - 2 * n * pad) / (n - 1); }
        if (gap < FP_GAP_MIN) return plain();
        /* a number is changed only where it differs by a third of a pixel, so that setting it cannot start it off again */
        var set = function (k, v) { if (Math.abs((parseFloat(left.style.getPropertyValue(k)) || 0) - v) > 0.33) left.style.setProperty(k, v.toFixed(2) + 'px'); };
        set('--fp-pad', pad); set('--fp-gap', gap); set('--fp-side', Math.max(20, Math.min(32, pad * 1.25)));
        if (!left.classList.contains('fp-fit')) left.classList.add('fp-fit');
      };
      window.addEventListener('resize', fpFit);
      /* 5.0.0 (Adam): where the attention is among the cards, it is in the picture too. The card that is open has its
         station drawn darker, with thicker lines; while the pointer or the keyboard is on another card, that card's
         station is, in its place. Step 4's card is the nine machines of the run and their heading. The other way about,
         the pointer on a station marks its card. Kept as data-focus and data-hot, which the redrawing of the picture
         (drawFactory sets class) leaves alone. */
      var FP_OF = { 'wf-store': ['#fp-0'], 'st-1': ['#fp-1'], 'st-2': ['#fp-2'],
                    'st-3': ['.fp-step4', '#fp-3', '#fp-4', '#fp-5', '#fp-6', '#fp-7', '#fp-8', '#fp-9', '#fp-10', '#fp-11'],
                    'st-side': ['#fp-dock-side'], 'st-gate': ['#fp-dock-gate'], 'st-bundle': ['#fp-dock-bundle'] };
      var fpHot = null, fpPartHot = null;       /* the card, and the part of the run in its bar, under the pointer or the keyboard */
      /* A part pressed keeps its machine alone only while the attention stays on step 4's card: as soon as the pointer or the
         keyboard leaves the card, step 4 is all nine machines again (Adam), until a part is pressed once more. */
      var fpPartKept = false;
      var fpFocus = function () {
        var pic = $('#fp-svg'), lit = {}, run = false;
        if (!pic) return;
        (fpHot ? [fpHot] : $$('.card.wf').filter(function (c) { return c.offsetParent !== null && !c.classList.contains('folded'); }))
          .forEach(function (c) { if (c.id === 'st-3') run = true; else (FP_OF[c.id] || []).forEach(function (q) { lit[q] = 1; }); });
        if (run) {
          /* Step 4: the drawings of the machines go into and out of the darker state (Adam). One machine where one part is in
             hand (the part under the pointer in the bar; else the part pressed, whose panel is open; else the part being done,
             so a run is followed from the model on); otherwise all nine, from the model to the report, and nothing else. */
          var one = fpPartHot !== null ? $('.fp-st[data-part="' + fpPartHot + '"]', pic) : null;
          one = one || (fpPartKept ? $('.fp-st.sel[data-part]', pic) : null) || $('.fp-st.fp-doing[data-part]', pic);
          if (one) lit['#' + one.id] = 1;
          else FP_OF['st-3'].forEach(function (q) { if (q !== '.fp-step4') lit[q] = 1; });        /* the nine machines, from the model to the report */
        }
        Object.keys(FP_OF).forEach(function (id) {
          FP_OF[id].forEach(function (q) {
            var g = $(q, pic), back = /^#fp-\d+$/.test(q) ? $(q.replace('#fp-', '#fp-b-'), pic) : null;      /* what stands behind the belt is the station's too */
            if (g) g.toggleAttribute('data-focus', !!lit[q]);
            if (back) back.toggleAttribute('data-focus', !!lit[q]);
          });
        });
      };
      $$('.card.wf').forEach(function (c) {
        if (!FP_OF[c.id]) return;
        var on = function () { fpHot = c; fpFocus(); }, off = function () { if (fpHot === c) { fpHot = null; fpFocus(); } };
        c.addEventListener('mouseenter', on); c.addEventListener('mouseleave', off);
        c.addEventListener('focusin', on); c.addEventListener('focusout', off);
        new MutationObserver(fpFocus).observe(c, { attributes: true, attributeFilter: ['class'] });      /* opened or closed */
        if (c.id === 'st-3') {            /* the parts of the run in its bar: the one under the pointer or the keyboard */
          var part = function (e) {
            var li = e.target.closest && e.target.closest('#run-parts li[data-part]'), p = li ? li.dataset.part : null;
            if (p !== fpPartHot) { fpPartHot = p; fpFocus(); }
          };
          c.addEventListener('mouseover', part); c.addEventListener('focusin', part);
          var press = function (e) { if (e.target.closest && e.target.closest('[data-part]')) { fpPartKept = true; fpFocus(); } };
          c.addEventListener('click', press); $('#fp-svg').addEventListener('click', press);       /* in the bar, or on a machine in the picture */
          var gone = function (e) {
            if (e.type === 'focusout' && e.relatedTarget && c.contains(e.relatedTarget)) return;          /* still within the card */
            fpPartHot = null; fpPartKept = false; fpFocus();
          };
          c.addEventListener('mouseleave', gone); c.addEventListener('focusout', gone);
        }
        FP_OF[c.id].forEach(function (q) {
          var g = $(q, $('#fp-svg'));
          if (!g) return;
          g.addEventListener('mouseenter', function () { c.toggleAttribute('data-hot', true); });
          g.addEventListener('mouseleave', function () { c.toggleAttribute('data-hot', false); });
        });
      });
      /* a part pressed (sel) or begun (fp-doing) is told by the class of its station, which drawFactory sets */
      new MutationObserver(fpFocus).observe($('#fp-svg'), { attributes: true, attributeFilter: ['class'], subtree: true });
      fpFocus();
      if (window.ResizeObserver) {
        var fpSeen = new ResizeObserver(fpFit); fpSeen.observe($('#fp-head')); if ($('#wf-need')) fpSeen.observe($('#wf-need'));
        if (BOTH) new ResizeObserver(fpLead).observe($('.fp-left'));        /* a card opened or closed, or its contents drawn */
      }
      fpFit();
    }

    /* ----- what each i button says ----- */
    function DIALOGS() {
      var g = S.sum.groups.length;
      return infoDialog('p-bundle', 'package') +
        infoDialog('p-bundle-ref', 'package.approval') +
        infoDialog('p-bundle-write', 'package.write') +
        infoDialog('p-ans', 'outside.answers') +
        infoDialog('p-ans-read', 'outside.read-answer') +
        infoDialog('p-rb', 'outside.roll-back') +
        infoDialog('p-0', 'step1') +
        infoDialog('p-1', 'step2', { if_groups: g ? W('step2.pop-up-groups.label') : '' }) +
        infoDialog('p-2', 'step3') +
        infoDialog('p-2row', 'step3.own-row') +
        infoDialog('p-2held', 'step3.corrections') +
        infoDialog('p-2made', 'step3.model-rows') +
        infoDialog('p-2sug', 'step3.suggestions') +
        infoDialog('p-3', 'step4') +
        infoDialog('p-4', 'outside') +
        infoDialog('p-report', 'step4.report') +
        infoDialog('p-look', 'outside.check') +
        infoDialog('p-gate', 'gatehouse') +
        infoDialog('p-4c', 'step4.interviews') +
        infoDialog('p-4d', 'outside.first-pass', { ai_user: esc(S.sum.ai_user), ai: esc(ai) }) +
        infoDialog('ho-i-src', 'outside.paste.interview') +
        infoDialog('ho-i-reply', 'outside.paste.reply') +
        infoDialog('ho-i-import', 'outside.paste.import', { ai: esc(ai) }) +
        infoDialog('p-5', 'step4.site') +
        infoDialog('si-i-words', 'step4.site-words') +
        infoDialog('p-6', 'step4.nvivo-files') +
        infoDialog('i-nv', 'step4.nvivo-recordings') +
        infoDialog('i-qin', 'step4.codes-back');
    }

    function state(n, done, text) { var e = $('#ss-' + n); if (e) { e.textContent = text; e.className = 'state' + (done ? ' done' : ''); } }
    function namesOf(key, label, warn) {
      var w = R.waiting[key];
      return w.n ? '<p class="names"><span class="pill' + (warn ? ' warn' : '') + '">' + w.n + ' ' + label + '</span> ' + w.names.map(esc).join(', ') + '</p>' : '';
    }
    function routeSwitch(jobId, options) {
      var now = st.route[jobId];
      return '<span class="small muted">How this is done:</span> ' + options.map(function (o) {
        return '<label class="rt"><input type="radio" name="rt-' + jobId + '" data-route="' + jobId + '" value="' + o[0] + '"' + (now === o[0] ? ' checked' : '') + '> ' + o[1] + '</label>';
      }).join(' ');
    }
    function sentence(jobId, ready, notYet) {
      if (!ready) return '<span class="small muted" id="nosay-' + jobId + '">' + notYet + '</span>';
      return 'Say to Claude:<blockquote class="say" id="say-' + jobId + '">' + esc(st.say[jobId]) + '</blockquote>' + copyBtn('say-' + jobId, W('outside.first-pass.copy-sentence.button'));
    }
    function pill(ok, yes, no, id) { return ok ? '<span class="pill ok" id="' + id + '">' + yes + '</span>' : '<span class="pill warn" id="' + id + '">' + no + '</span>'; }
    var CONNECT = '<li>Connect the project folder (above) to Claude, and nothing else.</li>';

    /* ----- the line at the top: the one thing that most needs doing now ----- */
    function now() {
      var fs = st.files, nAnon = fs.length, w = R.waiting, sg = st.suggestions.rows.length, msg, n;
      if (!st.locked_known) { msg = 'This computer has not been told where the locked store is. Every step needs it. <a href="' + link('settings') + '">Confirm it on the Settings page</a>.'; n = 0; }
      else if (st.inbox || st.misplaced) { msg = (st.inbox ? plural(st.inbox, 'new file is', 'new files are') + ' in the inbox' : plural(st.misplaced, 'file is', 'files are') + ' in the wrong folder of the locked store') + '. Sort the inbox (step 1).'; n = 'store'; }
      else if (!st.raw) { msg = 'Add your Zoom files (step 1): click <em>Add Zoom files from this computer</em>, then sort the inbox.'; n = 'store'; }
      else if (!st.review && !st.table) { msg = 'Find the names in the transcripts (step 2).'; n = 1; }
      else if (!st.table) { msg = 'Fill in the review workbook in Excel, then build the table (step 3).'; n = 2; }
      else if (st.run && st.run.running) { msg = 'The run is in progress: ' + esc(st.run.what) + ' (part ' + Math.min(st.run.done + 1, st.run.of) + ' of ' + st.run.of + '). Do not close Qualcite.'; n = 3; }
      else if (st.draft && st.draft.running) { msg = 'The local model is reading the transcripts (' + st.draft.done + ' of ' + st.draft.of + ').'; n = 1; }
      else if (sg) { msg = plural(sg, 'suggestion needs', 'suggestions need') + ' a decision (step 3).'; n = 2; }
      else if ((st.held || []).length) { msg = plural(st.held.length, 'word in a correction you made on the site needs', 'words in corrections you made on the site need') + ' a decision (step 3).'; n = 2; }
      else if (!nAnon || !st.run.last) { msg = 'When the table is correct, start the run (step 4).'; n = 3; }
      else if (R.raw_without) { msg = plural(R.raw_without, 'transcript has', 'transcripts have') + ' not been anonymised. Usually a speaker is missing from the table: find the names again, fill in the new speaker, build the table, and start the run.'; n = 1; }
      else if (!st.run.last.ok) { msg = 'The last run did not finish' + (st.run.last['stopped at'] ? ' (it stopped at: ' + esc(st.run.last['stopped at']) + ')' : '') + '. Start it again. It carries on from where it stopped.'; n = 3; }
      else if (stale() || w.not_built.n || w.changed.n) { msg = (stale() ? 'The table or the transcripts have changed since ' + plural(stale(), 'interview was', 'interviews were') + ' tidied' : plural(w.not_built.n + w.changed.n, 'interview in the project is', 'interviews in the project are') + ' out of date') + '. Start the run again. It redoes only what has changed.'; n = 3; }
      else if (st.unreviewed) { msg = plural(st.unreviewed, 'row the local model added during the run needs', 'rows the local model added during the run need') + ' checking (step 3).'; n = 2; }
      else if (st.no_group) { msg = plural(st.no_group, 'interview has', 'interviews have') + ' no group. Step 4 says how to fix it.'; n = 3; }
      else if (SI && !SI.exists) { msg = 'The site has not been built. Start the run, or build the site by itself (step 4: click site in the bar).'; n = 'sitepart'; }
      else if (st.look && st.look.running) { msg = 'The local model is checking the anonymised copies. Do not close Qualcite.'; n = 'side'; }
      else if (st.route.code !== 'none' && R.code.n) { msg = 'The main workflow is done. ' + plural(R.code.n, 'interview has', 'interviews have') + ' no coding yet.'; n = 'side'; }
      else { msg = 'Everything is up to date.' + (SI && SI.exists ? ' The site is ready: in step 4, click the green site segment.' : ''); n = null; }
      nowAt = n;
      $('#wf-now').innerHTML = '<div class="now' + (n === null ? ' done' : '') + '" id="now"><b>Now:</b> <span id="now-text">' + msg + '</span>' +
        (n ? ' <button type="button" class="go" data-goto="' + n + '">' + W('workflow.go.button', { where: n === 'side' ? W('workflow.go.outside.label') : n === 'site' || n === 'sitepart' ? W('workflow.go.site.label') : W('workflow.go.step.label', { n: n === 'store' ? 1 : n + 1 }) }) + '</button>'
          : SI && SI.exists ? ' <button type="button" class="go" data-goto="sitepart">' + W('workflow.go.button', { where: W('workflow.go.site.label') }) + '</button>' : '') + '</div>';
      drawFactory();
    }

    /* ----- 3.1.0 (Adam): Zoom files copied into the inbox of the locked store from this page -----
       The files go from this computer's browser to Qualcite on this computer, one at a time, and are written
       into the inbox only. Their names are shown here and sent in a header; nothing of them is put in an
       address or in the project folder. The originals are not touched. */
    var uploading = false;
    function size(n) { return n >= 1073741824 ? (n / 1073741824).toFixed(1) + ' GB' : n >= 1048576 ? Math.round(n / 1048576) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'; }
    function sendFile(file, tell) {
      return new Promise(function (done) {
        var x = new XMLHttpRequest();
        x.open('POST', P('inbox/upload'));
        x.setRequestHeader('X-Qualcite', '1'); x.setRequestHeader('X-Qualcite-Key', KEY);
        x.setRequestHeader('X-Qualcite-Name', encodeURIComponent(file.name));
        x.setRequestHeader('Content-Type', 'application/octet-stream');
        x.upload.onprogress = function (e) { if (e.lengthComputable) tell(e.loaded / e.total); };
        x.onload = function () {
          var j = {}; try { j = JSON.parse(x.responseText); } catch (err) {}
          done(x.status === 200 ? '' : (j.error || 'It could not be copied.'));
        };
        x.onerror = x.onabort = function () { done('It could not be copied: the copy was cut short. Try it again.'); };
        x.send(file);
      });
    }
    function addFiles(list) {
      var files = Array.prototype.slice.call(list || []), o = $('#up-out');
      if (!files.length || uploading || !o) return;
      uploading = true; draw(); if (typeof drawFactory === 'function') drawFactory();
      api(P('inbox/offer'), { names: files.map(function (f) { return f.name; }) }).then(function (r) {
        var why = files.map(function (f, i) { return f.size ? (r.files[i] || {}).why || '' : 'The file is empty.'; });
        var how = why.map(function (w) { return w ? 'failed' : ''; }), part = files.map(function () { return 0; });
        function show(end) {
          var ok = how.filter(function (h) { return h === 'done'; }).length, bad = how.filter(function (h) { return h === 'failed'; }).length, n = files.length;
          o.innerHTML = '<p class="small muted" id="up-count">' + (end ? plural(ok, 'file') + ' copied into the inbox' + (bad ? ', ' + bad + ' not copied' : '') + '.'
            : 'Copying into the inbox: ' + (ok + bad) + ' of ' + n + ' finished. Do not close Qualcite.') + '</p>' +
            '<ol class="segs thin" id="up-bar" aria-label="Files: ' + (ok + bad) + ' of ' + n + ' finished">' + files.map(function (f, i) {
              return '<li class="' + how[i] + '" title="' + esc(f.name) + ' (' + size(f.size) + ')' + (why[i] ? ': ' + esc(why[i]) : '') + '"><span class="seg"><i style="width:' + Math.round((how[i] === 'done' || how[i] === 'failed' ? 1 : part[i]) * 100) + '%"></i></span></li>';
            }).join('') + '</ol>' +
            (bad && end ? '<div class="notice" id="up-bad"><b>Not copied:</b><ul class="small" style="margin:4px 0 0">' + files.map(function (f, i) { return why[i] ? '<li>' + esc(f.name) + ': ' + esc(why[i]) + '</li>' : ''; }).join('') + '</ul></div>' : '') +
            (end && ok ? '<p class="small" id="up-next">Now click <em>Sort the inbox</em>. The files you chose are still where they were (for example in <em>Downloads</em>): they are identifiable, so delete them there once you have seen them counted here.</p>' : '');
        }
        show(false);
        var i = -1;
        function next() {
          i += 1;
          while (i < files.length && why[i]) i += 1;
          if (i >= files.length) return;
          how[i] = 'doing'; show(false);
          return sendFile(files[i], function (p) { part[i] = p; var bar = $('#up-bar li:nth-child(' + (i + 1) + ') .seg i'); if (bar) bar.style.width = Math.round(p * 100) + '%'; }).then(function (err) {
            why[i] = err; how[i] = err ? 'failed' : 'done'; show(false);
            return next();
          });
        }
        return Promise.resolve(next()).then(function () { show(true); });
      }, function () {}).then(function () {
        uploading = false; $('#up-files').value = ''; if (typeof drawFactory === 'function') drawFactory();
        return load(true);
      });
    }

    function stale() { var t = st.tidied || {}; return Math.max(0, (t['raw transcripts'] || 0) - (t['tidied and current'] || 0)); }
    function draw() {
      var off = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      var fs = st.files, nAnon = fs.length;
      var nIn = fs.filter(function (f) { return f.in_project && !f.stale; }).length, nStale = fs.filter(function (f) { return f.stale; }).length;
      var w = R.waiting, rt = st.route;
      $('#wf-need').innerHTML = (st.locked_known && !st.openpyxl ? '<div class="error" style="margin-bottom:12px">Steps 2 to 4 need an add-on that is not installed. Close Qualcite, double-click ' +
        '<b>Install-pipeline-requirements.cmd</b> in the <b>tools</b> folder inside the Qualcite folder, and start Qualcite again.</div>' : '') +
        (st.locked_known ? '' : '<div class="notice" style="margin-bottom:12px"><b>The four steps cannot be used on this computer yet.</b> ' + esc(st.why) + ' <a href="' + link('settings') + '">Go to Settings</a></div>');
      now();
      /* the locked store */
      $('#b0').innerHTML = st.locked_known ? '<div class="locked-line"><code>' + esc(st.locked) + '</code></div>' +
        '<p class="small muted">Add the files you downloaded from Zoom, then sort the inbox. A copy is made in the locked store; nothing is copied into the project folder.</p>' +
        '<div class="grid"><div class="stat' + (st.inbox ? ' hot' : '') + '"><b id="n-inbox">' + st.inbox + '</b>waiting in <code>inbox</code></div>' +
        '<div class="stat"><b id="n-raw">' + st.raw + '</b>transcripts in <code>raw</code></div><div class="stat"><b id="n-rec">' + st.recordings + '</b>video in <code>recordings</code></div>' +
        '<div class="stat"><b id="n-audio">' + st.audio + '</b>audio in <code>audio</code></div><div class="stat"><b id="n-chat">' + st.chat + '</b>chat files in <code>chat</code></div>' +
        '<div class="stat"><b id="n-with">' + st.with_recording + ' of ' + st.interviews + '</b>interviews in the project have a recording</div></div>' +
        (st.raw > st.interviews ? '<div class="notice" id="notyet">' + plural(st.raw - st.interviews, 'transcript in <code>raw</code> is', 'transcripts in <code>raw</code> are') + ' not in the project yet. A transcript becomes an interview, and is paired with its recording, when you do steps 2 to 4.</div>' : '') +
        (st.misplaced ? '<div class="notice" id="misplaced">' + plural(st.misplaced, 'file is', 'files are') + ' in the wrong folder. <em>Sort the inbox</em> moves ' + (st.misplaced === 1 ? 'it' : 'them') + '.</div>' : '') +
        '<p style="margin-bottom:0"><button id="up-go"' + (st.inbox || st.misplaced ? '' : ' class="primary"') + (uploading ? ' disabled' : '') + '>' + W('step1.add-files.button') + '</button> ' +
        '<button class="' + (st.inbox || st.misplaced ? 'primary' : '') + '" data-act="sort"' + (uploading ? ' disabled' : '') + '>' + W('step1.sort.button') + '</button> <button data-open="inbox">' + W('step1.inbox.button') + '</button> ' +
        '<button data-open="locked">' + W('step1.locked-store.button') + '</button> <button class="link" data-reload>' + W('step1.count.button') + '</button></p>'
        : '<p class="small muted" style="margin:0">' + esc(st.why) + '</p>';
      state(0, !!st.raw && !st.inbox && !st.misplaced, !st.locked_known ? 'not available here' : st.inbox ? st.inbox + ' to sort' : st.misplaced ? st.misplaced + ' in the wrong folder' : st.raw ? plural(st.raw, 'transcript') : 'no files yet');
      /* 1 to 3 */
      $('#b1').innerHTML = '<p class="small muted">Qualcite lists every speaker and every likely name in an Excel workbook. In it you say who is a participant' + (st.groups.length ? ', which group each belongs to,' : '') + ' and what should be replaced.</p>' +
        '<p><button class="primary" data-act="scan"' + off + '>' + W('step2.find.button') + '</button> <button data-open="review"' + off + '>' + W('step2.workbook.button') + '</button></p>';
      $('#b1m').innerHTML = '<p class="small muted">The local model reads the transcripts and suggests names the scan missed. Its suggestions appear in step 3. Nothing leaves this computer.</p>' +
        '<p><button id="dr-go" data-draft="' + (st.draft.running ? 'stop' : 'start') + '"' + off + (st.draft.stopping ? ' disabled' : '') + '>' + W(st.draft.running ? 'step2.local-model.stop.button' : 'step2.local-model.start.button') + '</button> <span id="dr-state" class="small muted"></span></p><div id="dr-out"></div>';
      if (st.draft.running || st.draft.error) $('#opt-1').open = true;
      drawDraft();
      state(1, st.review || st.table, st.review ? 'workbook written' : st.table ? 'done' : st.locked_known ? 'not started' : 'not available here');
      $('#b2').innerHTML = '<p class="small muted">The table lists every name and what replaces it. Build it from the review workbook, decide the suggestions below, and read it through. When it is correct, go to step 4.</p>' +
        '<p><button class="primary" data-act="build"' + off + '>' + W('step3.build.button') + '</button> <button data-open="table"' + off + '>' + W('step3.table.button') + '</button> <button data-open="check"' + off + '>' + W('step3.check.button') + '</button></p>' +
        '<p class="small muted">Close Excel before you build. The table and the table check show real names.</p>';
      state(2, st.table, st.table ? 'table built' : st.locked_known ? 'not built' : 'not available here');
      $('#pa-add').disabled = !st.locked_known;
      $('#pg-open').disabled = !st.locked_known;
      $('#sugwrap').hidden = !st.suggestions.rows.length && !st.draft.last;
      drawSug();
      drawMade();
      drawHeld();
      $('#pg-recn').textContent = !st.locked_known ? 'not available on this computer.' : st.decisions ? st.decisions + (st.decisions === 1 ? ' decision so far.' : ' decisions so far.') : 'none yet.';
      var unid = st.groups.length ? Math.min(st.not_identified || 0, st.no_group) : 0, blank = st.no_group - unid;
      var run = st.run, canRun = st.locked_known && st.table && !st.draft.running;
      $('#b3run').innerHTML = '<p class="small muted">Start this when the table is correct. Qualcite anonymises and tidies every transcript, then builds the project, the <code>.qdpx</code> file and the site. It can take a day for a whole study.</p>' +
        '<p><button class="primary" id="run-go" data-run="' + (run.running ? 'stop' : 'start') + '"' + (canRun || run.running ? '' : ' disabled title="Needs the locked store and a table"') + (run.stopping ? ' disabled' : '') + '>' + W(run.running ? 'step4.stop.button' : run.last && !run.last.ok ? 'step4.start-again.button' : 'step4.start.button') + '</button> <span id="run-state" class="small muted"></span></p>';
      drawRun();
      $('#b3').innerHTML = '<p><button data-act="apply"' + off + (st.run.running ? ' disabled' : '') + '>' + W('step4.part.apply.button') + '</button></p>' +
        '<p class="small">Open: <button class="link" data-open="audit"' + off + '>' + W('step4.part.apply.audit.button') + '</button> &middot; <button class="link" data-open="anonymised">' + W('step4.part.apply.anonymised.button') + '</button> &middot; <button class="link" data-open="candidates">' + W('step4.part.apply.phrases.button') + '</button></p>';
      $('#b3note').innerHTML = '' +
        (blank ? '<div class="notice" id="nogroup"><b>' + plural(blank, 'interview has', 'interviews have') + ' no group.</b> To fix it: click <em>Open the table</em> (step 3). On the <b>Participants</b> sheet, choose a <b>Group</b> for each participant (' + st.groups.map(esc).join(', ') + '). Save, close Excel, and start the run again.</div>' : '') +
        (unid ? '<div class="notice" id="noperson"><b>' + plural(unid, 'interview is', 'interviews are') + ' not matched to a participant.</b> ' +
          'Qualcite cannot tell whose interview ' + (unid === 1 ? 'it is' : 'each one is') + ', because no speaker label in it matches a name on the <b>Participants</b> sheet. To fix it:<br>' +
          '1. In the bar above, click <em>apply</em>, then <em>the audit folder</em>. The audit file of each such transcript says <em>Interviewee: not identified</em> and lists its speaker labels.<br>' +
          '2. Click <em>Open the table</em> (step 3). On the <b>Participants</b> sheet, add that label to the <b>Real-name variants</b> cell of the right participant, after a semicolon if the cell is not empty.<br>' +
          '3. Save, close Excel, and start the run again.</div>' : '');
      state(3, run.last && run.last.ok && !run.running && !stale(), run.running ? 'running' : !run.last ? (nAnon ? nAnon + ' anonymised; not run yet' : 'not run yet') : (run.last.ok ? 'finished ' : 'stopped ') + when(run.last.when) + (blank ? '; ' + blank + ' with no group' : '') + (unid ? '; ' + unid + ' not matched to a participant' : ''));
      drawReport();
      /* the side line: the folder an outside AI is given */
      $('#bside').innerHTML = '<p class="small muted">Give an outside AI this folder and nothing else. It holds anonymised material only. <strong>Never connect</strong> the OneDrive folder, a drive letter for it (such as O:), or <code>Qualcite-locked</code>.</p>' +
        '<div class="row"><div class="locked-line" style="flex:1"><code id="ho-path">' + esc(S.sum.folder) + '</code></div>' + copyBtn('ho-path', W('outside.copy-path.button')) + '</div>' +
        (st.unreviewed ? '<div class="notice" id="side-waits">' + plural(st.unreviewed, 'row the local model added still needs', 'rows the local model added still need') + ' checking in step 3. Nothing is exported for an outside AI until then.</div>' : '');
      drawLook();
      /* 4c */
      var gone = S.sum.sources.filter(function (x) { return x.missing; });
      $('#jr-c').innerHTML = '';
      $('#jb-c').innerHTML = '<p><button data-act="finish"' + (st.run.running ? ' disabled' : '') + '>' + W('step4.part.project.button') + '</button></p>' +
        (nAnon ? '<table id="pf"><tr><th>Anonymised transcript</th><th>In the project</th></tr>' +
          fs.map(function (f) {
            return '<tr><td>' + esc(f.name) + '</td><td>' +
              (f.in_project ? (f.wording === 'model' ? 'yes, tidied on this computer' : 'yes, Zoom\'s turns') + (f.stale ? ' <span class="pill warn">changed since: start the run again</span>' : '') : 'no') + '</td></tr>';
          }).join('') + '</table>' : '') +
        (gone.length ? '<p class="small" id="gone">In the project, but no longer among the anonymised transcripts: ' + gone.map(function (x) {
          return '<b>' + esc(x.name) + '</b> <button class="link" data-rmsrc="' + x.id + '">' + W('step4.interviews.remove.button') + '</button>';
        }).join('; ') + '</p>' : '');
      state('4c', nAnon && nIn === nAnon, nIn + ' of ' + nAnon + ' in the project' + (nStale ? '; ' + nStale + ' changed since' : ''));
      /* the side line: coding */
      $('#jr-d').innerHTML = routeSwitch('code', [['claude', 'with Claude'], ['paste', 'by copy and paste: ' + esc(ai)], ['none', 'no AI: by hand, on the site']]);
      var codedNames = namesOf('not_coded', 'built in, with no coding') || (nIn ? '<p class="small muted">Every interview that is built into the project has some coding.</p>' : '');
      $('#jb-d').innerHTML = rt.code === 'none' ? '<p class="small muted">No AI is used. Code by hand on the site: in step 4, click the green <em>site</em> segment and open it, then select words in an interview and click a code.</p>'
        : codedNames + (rt.code === 'claude' ? '<ol class="steps"><li><button type="button" class="primary" data-act="ai-export"' + (st.look.running ? ' disabled title="The local model is checking the copies"' : '') + '>' + W('outside.first-pass.export.button') + '</button> ' +
            pill(R.code.ready, 'ready', R.code['export'] === 'behind' ? 'the export is behind the project' : 'not written', 'ready-code') +
            '<div id="ex-out"></div></li>' + CONNECT +
            '<li>' + sentence('code', R.code.ready || R.code['export'] === 'behind', 'The sentence to give Claude appears here once the export is written.') + '</li>' +
            '<li>Claude writes a file of codings (<code>ai_export/codings.json</code>)' + (R.code.returned ? ': <b>one is there now</b>' : '') + '. Import it: ' +
            '<span class="row" style="margin-top:6px"><input type="text" id="ai-user" value="' + esc(S.sum.ai_user) + '" title="The name these codings are recorded under" style="max-width:200px"> <button type="button" class="primary" id="ai-im">' + W('outside.first-pass.import.button') + '</button></span><div id="ai-imo"></div></li></ol>'
            : '<ol class="steps">' +
            '<li>' + (S.sum.paste_url ? '<a href="' + esc(S.sum.paste_url) + '" target="_blank" rel="noopener noreferrer">Open ' + esc(ai) + '</a> in a new tab, and k' : 'K') + 'eep one conversation for one interview.</li>' +
            '<li>Choose the interview below, and carry each section across. Each paste carries your codebook with it.</li><li>When every section has its codings, import them below.</li></ol>') +
          '<p class="small muted">Coding by hand and the codebook are on the site (step 4: the <em>site</em> segment).</p>';
      $('#pc-wrap').hidden = rt.code !== 'paste';
      $('#opt-look').hidden = rt.code === 'none';
      var canLook = (st.locked_known && st.look.state.twins && !st.run.running && !st.draft.running) || st.look.running;
      $('#blook').innerHTML = '<p class="small muted">Your choice. The export does not wait for this. The local model reads each anonymised copy and lists anything that could still identify someone; what it finds appears as suggestions in step 3. A first check of a whole study can take hours.</p>' +
        '<p><button type="button" id="look-go" data-look="' + (st.look.running ? 'stop' : 'start') + '"' + (canLook ? '' : ' disabled title="Start the run (step 4) first"') + (st.look.stopping ? ' disabled' : '') + '>' + W(st.look.running ? 'outside.check.stop.button' : 'outside.check.start.button') + '</button></p>';
      if (st.look.running) $('#opt-look').open = true;
      drawLook();
      state('4d', rt.code !== 'none' && nIn && !R.code.n, rt.code === 'none' ? 'by hand' : R.code.n ? R.code.n + ' waiting' : nIn ? 'nothing waiting' : 'nothing yet');
      /* the copy-and-paste box keeps what is in it */
      fillSelect(C, R.paste.code.filter(function (x) { return x.stage !== 'notbuilt'; }), function (x) {
        return x.name + ' (' + (x.stage === 'imported' ? 'imported' : x.saved.length + ' of ' + x.sections + ' sections kept') + '; ' + plural(x.codings, 'coding') + ' in the project)';
      }, 'No interview is built into the project yet: start the run (step 4).');
    }
    /* Step 3: the local model's suggestions. Each row carries what Qualcite found when it judged the row
       on this computer: cannot be accepted as it stands (block), a replacement in use for another phrase
       (ask), an ordinary or very short word (check). (Until 4.2.3 rows from a file Claude wrote stood here too.) */
    function sugNotes(r) {
      return (r.origin === 'local' ? ' <span class="pill ok" title="Found by the local model in the transcripts">local model</span>' : '') +
        (r.certain ? '' : ' <span class="pill">judgement call</span>') +
        (r.group > 1 ? ' <span class="pill" title="These rows were marked as one person or thing">same ' + (r.origin === 'local' ? 'person or thing' : 'person') + ': ' + r.group + ' rows</span>' : '') +
        (r.normal && r.normal !== r.term ? '<div class="small muted sg-normal">Normal form: <b>' + esc(r.normal) + '</b></div>' : '') +
        (r.only ? '<div class="small sg-check sg-only">Also an ordinary word or name, so it is replaced only where it was found: ' + plural(r.only.split(';').length, 'cue') + '.</div>' : '') +
        (r.indefinite ? '<div class="small muted sg-indef">Goes in as <strong>[a name]</strong>, the indefinite marker: a person, not said which. To keep this person apart from others, type a marker or a pseudonym instead.</div>' : '') +
        (r.in_table === 'other' ? '<div class="small sg-block sg-intable">Already in the table with a different replacement, which the table keeps. Reject this row. To change the replacement, edit the table.</div>'
          : r.in_table === 'same' ? '<div class="small muted">Already in the table with this replacement. <em>Accept</em> clears it from the list.</div>' : '') +
        (r.block ? '<div class="small sg-block">' + esc(r.block) + '</div>' : '') +
        (r.ask ? '<div class="small sg-ask">' + esc(r.ask) + ' <em>Accept</em> asks you whether they are one person; <em>Accept all</em> takes the row as it is.</div>' : '') +
        (r.check ? '<div class="small sg-check">' + esc(r.check) + ' <em>Accept all</em> takes the row as it is.</div>' : '');
    }
    var STAY = [['table', 'are already in the table with a different replacement: reject them with the button above'],
      ['marker', 'contain a replacement in square brackets, so are not the exact wording of the transcript: type the exact wording in'],
      ['pseudonym', 'contain a replacement from the table, so are not the exact wording of the transcript: type the exact wording in'],
      ['shared', 'share a replacement with a row the AI marked as a different person'],
      ['split', 'contain a semicolon or a bracket, which the table would read as more than one term']];
    function sugStay(sg) {
      var parts = STAY.filter(function (k) { return (sg.stay || {})[k[0]]; }).map(function (k) { return '<li><b>' + sg.stay[k[0]] + '</b> ' + k[1] + '</li>'; });
      return parts.length ? '<ul class="small muted" id="pg-stay">' + parts.join('') + '</ul>' : '';
    }
    function sugAll(sg) {
      var rows = sg.rows, can = rows.filter(function (r) { return r.bulk; }).length;
      return '<button type="button" data-sugall' + (can && st.locked_known ? '' : ' disabled title="' + (st.locked_known ? 'No row on the list can go into the table as it stands' : 'Needs the locked store on this computer') + '"') + '>' + W('step3.suggestions.accept-all.button', { n: can }) + '</button> ' +
        ((sg.stay || {}).table && st.locked_known ? '<button type="button" data-sugintable id="pg-intable">' + W('step3.suggestions.reject-in-table.button', { n: sg.stay.table }) + '</button> ' : '') +
        '<span class="small muted">Reject the ones you do not want first. <em>Accept all</em> then accepts every row left, each with the sheet and the replacement shown in its row, and asks nothing more.' +
        (rows.length - can ? ' ' + (rows.length - can) + ' cannot go into the table as ' + (rows.length - can === 1 ? 'it stands' : 'they stand') + ' and will stay on the list: ' + (rows.length - can === 1 ? 'its row says' : 'each row says') + ' why. Of those:' : '') + '</span>' + sugStay(sg);
    }
    /* Above the list: how many decisions are still being written, and the last three that can be taken back. */
    var sugQ = Promise.resolve(), sugBusy = 0;
    function sugExtras() {
      var e = $('#pg-extras'), sg = st.suggestions, undo = sg.undo || [], all = $('#pg-all');
      if (!e) return;
      e.innerHTML = (sugBusy ? '<p class="small muted" id="pg-saving">Writing ' + plural(sugBusy, 'decision') + ' to the table\u2026 You can carry on, but do not close this page until this line has gone.</p>' : '') +
        (undo.length ? '<p class="small" id="pg-undo">Last decisions: ' + undo.map(function (u) {
          return '<span class="pill">' + esc(u.term) + ' (' + esc(u.action) + ') <button type="button" class="link" data-sug="undo" data-id="' + esc(u.id) + '">' + W('step3.undo.button') + '</button></span>';
        }).join(' ') + '</p>' : '');
      if (all && sg.rows.length) all.innerHTML = sugAll(sg);
    }
    function drawSug() {
      var sg = st.suggestions, rows = sg.rows, offS = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      $('#pg').innerHTML = '<div id="pg-extras"></div>' +
        (rows.length ? '<div id="pg-all">' + sugAll(sg) + '</div>' : '') +
        (rows.length ? '<table class="sug"><tr><th>Phrase, as it appears</th><th>Sheet</th><th>Replace with</th><th>Where, and why</th><th></th></tr>' + rows.map(function (r) {
          var cx = (r.context || []).map(function (c) {
            return '<div class="small made-cx">' + esc(c.before) + '<mark>' + esc(c.hit) + '</mark>' + esc(c.after) +
              ' <span class="muted">(' + esc(c.speaker) + ', ' + esc(c.time) + ', ' + esc(c.file) + ')</span></div>';
          }).join('') + (r.places > 3 ? '<div class="small muted">' + r.places + ' places in all; the first three shown.</div>' : '');
          return '<tr data-row="' + r.id + '"><td><b>' + esc(r.term) + '</b><span class="sg-notes">' + sugNotes(r) + '</span>' + cx +
            '</td>' +
            '<td><select><option value="">(choose)</option>' + sg.sheets.map(function (x) { return '<option' + (x === r.sheet ? ' selected' : '') + '>' + x + '</option>'; }).join('') + '</select></td>' +
            '<td><input type="text" data-sub value="' + esc(r.substitution) + '"' + offS + '></td>' +
            '<td class="small muted">' + (r.context && r.context.length ? '' : esc(r.where) + '<br>') + esc(r.why || '') + '</td>' +
            '<td class="acts"><button type="button" data-sug="accept" data-id="' + r.id + '"' + offS + '>' + W('step3.suggestions.accept.button') + '</button> ' +
            '<button type="button" data-sug="reject" data-id="' + r.id + '"' + offS + '>' + W('step3.suggestions.reject.button') + '</button></td></tr>';
        }).join('') + '</table>'
          : '<p class="small muted" id="pg-none">' + (st.draft.last ? 'No suggestions need a decision.' : 'No suggestions yet. The local model makes them in step 2.') +
            (sg.accepted ? ' ' + sg.accepted + ' accepted so far.' : '') + '</p>');
      sugExtras();
    }
    /* Step 3: a correction made on the site that brings in a word the table does not know. The word
       comes from the locked store for this screen; nothing of it is written to the project folder. */
    var madeQ = Promise.resolve(), madeBusy = 0, madeSeen = false;
    function drawMade() {
      var rows = st.made || [], undo = st.undo || [], offS = st.locked_known ? '' : ' disabled';
      if (rows.length || madeBusy) madeSeen = true;        // the section is for rows left by an earlier version, and for the tidying run to come
      if (!madeSeen) undo = [];
      $('#madewrap').hidden = !rows.length && !undo.length && !madeBusy;
      $('#pm').innerHTML = (madeBusy ? '<p class="small muted" id="pm-saving">Writing ' + plural(madeBusy, 'decision') + ' to the table\u2026 You can carry on, but do not close this page until this line has gone.</p>' : '') + (undo.length ? '<p class="small" id="pm-undo">Removed: ' + undo.map(function (u) {
          return '<span class="pill">' + esc(u.term) + ' <button type="button" class="link" data-made="undo" data-id="' + esc(u.id) + '"' + offS + '>' + W('step3.undo.button') + '</button></span>';
        }).join(' ') + '</p>' : '') +
        (rows.length ? '<p class="small muted">The local model took each wording below to be a misheard version of a name in the table, and has already replaced it. Click <b>Reviewed</b> if it is right or <b>Remove</b> if it is wrong. If you remove any, start the run again afterwards.</p>' +
        '<p><button type="button" data-made="review-all"' + offS + '>' + W('step3.model-rows.review-all.button', { n: rows.length }) + '</button></p>' +
        '<table class="sug made"><tr><th>Wording, as Zoom wrote it, where it stands</th><th>The name that was meant</th><th>Sheet, and what replaces it</th><th></th></tr>' + rows.map(function (r) {
          var cx = (r.context || []).map(function (c) {
            return '<div class="small made-cx">' + esc(c.before) + '<mark>' + esc(c.hit) + '</mark>' + esc(c.after) +
              ' <span class="muted">(' + esc(c.speaker) + ', ' + esc(c.time) + ', ' + esc(c.file) + ')</span></div>';
          }).join('');
          return '<tr data-maderow="' + esc(r.id) + '"><td><b>' + esc(r.term) + '</b>' +
            (cx || '<div class="small muted">Not found in the raw transcripts now.</div>') +
            '<div class="small muted">' + (r.cues === null ? 'Replaced everywhere: ' + plural(r.places, 'place') + (r.places > 3 ? ', the first three shown' : '') : 'Replaced only at ' + plural(r.cues, 'cue') + (r.places > 3 ? ', the first three shown' : '')) + '.</div></td>' +
            '<td>' + esc(r.normal) + '</td>' +
            '<td class="small">' + esc(r.sheet) + ': ' + (r.substitution ? esc(r.substitution) : '<em>nothing replaces it; its normal form is kept</em>') + '</td>' +
            '<td class="acts"><button type="button" data-made="review"' + offS + '>' + W('step3.model-rows.reviewed.button') + '</button> <button type="button" data-made="remove"' + offS + '>' + W('step3.model-rows.remove.button') + '</button></td></tr>';
        }).join('') + '</table>' : '');
    }
    /* Step 2: the model on this computer reading the raw transcripts. The page is told how far it has
       got, and counts; nothing from a transcript. */
    var draftTimer = null;
    function drawDraft() {
      var d = st.draft, e = $('#dr-state'), o = $('#dr-out');
      if (!e) return;
      e.textContent = d.running ? (d.stopping ? 'Stopping…' : 'Reading: ' + d.done + ' of ' + d.of + ' (' + (d.what === 'mishearings' ? 'looking for misheard names' : 'finding names') + '). Do not close Qualcite.')
        : d.error ? '' : d.last ? 'Last run ' + esc(String(d.last.when).replace('T', ' ').slice(0, 16)) + (d.last.stopped ? ' (stopped part-way)' : '') + '.' : 'Not run yet.';
      var c = d.counts || (d.last && d.last.counts);
      o.innerHTML = (d.error ? '<div class="error" id="dr-err">' + esc(d.error) + '</div>' : '') +
        (c && !d.running ? '<details id="dr-counts"><summary class="small">' + W('step2.local-model.counted.heading') + '</summary><table class="small">' + Object.keys(c).sort().map(function (k) { return '<tr><td>' + esc(k) + '</td><td class="num">' + c[k] + '</td></tr>'; }).join('') + '</table></details>' : '');
      clearTimeout(draftTimer);
      if (d.running) draftTimer = setTimeout(function () {
        api(P('prep/draft')).then(function (r) {
          var was = st.draft.running; st.draft = r;
          if (was && !r.running) return load(true).then(function () { toast(r.error ? 'The model stopped' : 'The model has finished', !!r.error); });
          var b = $('#dr-go'); if (b) { b.dataset.draft = r.running ? 'stop' : 'start'; b.disabled = !!r.stopping; }
          drawDraft();
        }, function () {});
      }, 2500);
    }
    var runTimer = null;
    function took(t) { return t === undefined ? '' : t >= 90 ? plural(Math.round(t / 60), 'minute') : plural(Math.round(t), 'second'); }
    /* How each part stands: from the run in hand, else from the last whole run. */
    function partStates() {
      var d = st.run, L = d.last, secs = (L && L['seconds for each part']) || {};
      return PART_NAMES.map(function (k, i) {
        if (d.running) {
          if (d.only) return d.only === k ? 'doing' : '';
          return i < d.done ? 'done' : i === d.done ? 'doing' : '';
        }
        if (!L) return '';
        if (!L.ok && L['stopped at'] === k) return 'failed';
        return L.ok || (L.parts || {})[k] !== undefined || secs[k] !== undefined ? 'done' : '';
      });
    }
    function selectPart(which) {
      selPart = which === 'shut' || String(which) === String(selPart) ? null : which;
      $$('#stages .stage').forEach(function (p) { p.hidden = p.id !== 'part-' + selPart; });
      $$('#run-parts li').forEach(function (li) { li.classList.toggle('sel', li.dataset.part === String(selPart)); });
      $$('#fp-picture [data-part]').forEach(function (g) { g.classList.toggle('sel', g.dataset.part === String(selPart)); });
    }
    /* What a segment of the bar says when the pointer rests on it; a station of the factory picture says the same
       (3.6.4). 3.0.1 (Adam): no line of instructions under the bar; what a click on each segment gives is said
       when the pointer rests on it. */
    var WORD = { done: 'finished', doing: 'being done now', failed: 'the run stopped here', '': 'not done' };
    function partTip(k, how) {
      var TIP = { 'the model': 'Click to check that the local model starts.',
        mishearings: 'Click to see how many misheard names it found, or to look for them again by itself.',
        apply: 'Click to see what it counted, to anonymise the transcripts again by itself, or to open the audit folder.',
        tidy: 'Click to see how many passages were kept, or to tidy the wording again by itself.',
        twins: 'Click to see what it made, or to make the anonymised copies again by itself.',
        project: 'Click for the list of interviews in the project, or to build into the project again by itself.',
        qdpx: 'Click for the NVivo files: the .qdpx file to download, the NVivo file with recordings, and bringing codes back from NVivo.',
        site: SI && SI.exists ? 'Click to open the site, or to build it again.' : 'Click to build the site by itself. It can be opened once it is built.' };
      return k + ': ' + WORD[how] + '. ' + TIP[k];
    }
    function reportReady() { var d = st.run; return !!d.last && !(d.running && !d.only); }
    function reportTip() {
      return reportReady() ? 'report: written. Click to read the report of the last whole run.' : 'report: not written yet. It is written when a run ends; click it then to read it.';
    }

    /* ----- 3.6.4: the factory picture (chosen on the Settings page; docs/HOWTO-factory-picture.md) -----
       The same state as the Now line and the run's bar, drawn as a belt that winds down the page through a
       station for each step and each part of the run. Nothing here is a second source of truth: every station's
       state comes from what the bar and the cards already use (partStates, reportReady, the cards' states, nowAt).
       Colours are the bar's: amber being done, red stopped, green lamp finished, faded not reached; blue where a
       step needs the researcher (Adam, 2026-12-18). The wall is crossed after tidy, and the site and the report are
       back in the locked store, since both hold real names (Adam, 2026-12-18). Words: steps 1 to 4 from wording.txt,
       the parts by the run's own names. Parcels are interviews, by number only. */
    function fpShell(closed) {
      var roof = '<polygon class="fp-shell" points="-46,-62 46,-62 56,-70 -36,-70"/><polygon class="fp-lite" points="-46,-62 46,-62 56,-70 -36,-70"/>';
      var side = closed ? '<polygon class="fp-shell" points="46,-62 56,-70 56,6 46,14"/><polygon class="fp-dark" points="46,-62 56,-70 56,6 46,14"/>'
        : '<polygon class="fp-shell" points="46,-62 56,-70 56,-30 46,-22"/><polygon class="fp-dark" points="46,-62 56,-70 56,-30 46,-22"/>';
      var face = closed ? '<rect class="fp-shell" x="-46" y="-62" width="92" height="76"/>'
        : '<rect class="fp-shell" x="-46" y="-62" width="92" height="40"/><rect class="fp-shell" x="-46" y="-22" width="8" height="36"/><rect class="fp-shell" x="38" y="-22" width="8" height="36"/>';
      return roof + side + face;
    }
    /* [closed, behind the belt (back), in front of it]: the machine's own parts. Classes starting fp-m are the parts
       that move while the part is being done (build step 3); still, they are a drawing. */
    function fpMachine(kind) {
      var M = {
        hopper: [0, '', '<rect class="fp-m fp-m-drop fp-paper" x="-9" y="-118" width="18" height="12" rx="1"/><polygon class="fp-tint" points="-22,-98 22,-98 10,-72 -10,-72"/><rect class="fp-tint" x="-30" y="-52" width="60" height="20" rx="2"/>'],
        gears: [0, '', '<circle class="fp-m fp-m-spin fp-ink-line" cx="-12" cy="-86" r="13" stroke-width="7" stroke-dasharray="5 3"/><circle class="fp-ink" cx="-12" cy="-86" r="4"/>' +
          '<circle class="fp-m fp-m-spinr fp-ink-line" cx="16" cy="-80" r="8" stroke-width="6" stroke-dasharray="4 3"/>' + FP_WIN + '<g class="fp-ink-line" stroke-width="2"><line x1="-24" y1="-48" x2="24" y2="-48"/><line x1="-24" y1="-40" x2="16" y2="-40"/></g>'],
        ear: [0, '', '<polygon class="fp-shell" points="34,-100 34,-72 6,-80 6,-92"/><g class="fp-ink-line" stroke-width="2.5"><path class="fp-m fp-m-w1" d="M -2 -94 Q -9 -86 -2 -78"/><path class="fp-m fp-m-w2" d="M -12 -100 Q -22 -86 -12 -72"/><path class="fp-m fp-m-w3" d="M -22 -104 Q -35 -86 -22 -68"/></g>' +
          '<circle class="fp-paper" cx="0" cy="-42" r="10"/><circle class="fp-tint" cx="0" cy="-42" r="5"/>'],
        stamp: [0, '', '<rect class="fp-tint" x="-10" y="-100" width="20" height="30" rx="2"/><g class="fp-m fp-m-stamp"><rect class="fp-ink" x="-3" y="-62" width="6" height="30"/><rect class="fp-tint" x="-24" y="-36" width="48" height="13" rx="2"/><rect class="fp-ink" x="-15" y="-26" width="30" height="3"/></g>'],
        brush: [0, '', '<rect class="fp-ink-soft" x="-12" y="-86" width="24" height="16" rx="2"/><g class="fp-m fp-m-spin fp-ink-line" stroke-width="2.5"><line x1="0" y1="-40" x2="0" y2="-8"/><line x1="-16" y1="-24" x2="16" y2="-24"/><line x1="-11" y1="-35" x2="11" y2="-13"/><line x1="11" y1="-35" x2="-11" y2="-13"/></g><circle class="fp-ink" cx="0" cy="-24" r="4"/>'],
        copier: [1, '', '<rect class="fp-paper" x="-30" y="-86" width="24" height="14"/><rect class="fp-paper" x="6" y="-86" width="24" height="14"/><rect class="fp-tint" x="-34" y="-32" width="68" height="7"/><rect class="fp-m fp-m-scan fp-ink" x="-34" y="-34" width="10" height="11"/>'],
        oven: [1, '', '<rect class="fp-ink-soft" x="18" y="-94" width="12" height="24"/><circle class="fp-m fp-m-rise fp-ink-soft" cx="24" cy="-100" r="5"/><rect class="fp-m fp-m-flick fp-tint" x="-34" y="-52" width="50" height="50" rx="4"/><circle class="fp-ink-soft" cx="30" cy="-40" r="4"/><circle class="fp-ink-soft" cx="30" cy="-26" r="4"/>'],
        crate: [0, '', '<rect class="fp-tint" x="-24" y="-88" width="48" height="18" rx="1"/><rect class="fp-m fp-m-lid fp-tint" x="-24" y="-94" width="48" height="6" rx="1"/><rect class="fp-tint" x="-26" y="-54" width="52" height="22" rx="2"/><text class="fp-small" x="0" y="-38" text-anchor="middle">qdpx</text>'],
        screen: [0, '', '<rect class="fp-ink-soft" x="-4" y="-78" width="8" height="8"/><rect class="fp-ink-soft" x="-28" y="-112" width="56" height="36" rx="3"/><rect class="fp-paper" x="-24" y="-108" width="48" height="28"/>' +
          '<rect class="fp-m fp-m-type fp-tint" x="-20" y="-103" width="36" height="4"/><rect class="fp-m fp-m-type2 fp-tint" x="-20" y="-95" width="26" height="4"/><circle class="fp-ink-soft" cx="-8" cy="-40" r="3"/><circle class="fp-tint" cx="6" cy="-40" r="3"/>'],
        printer: [0, '', '<g class="fp-m fp-m-print"><rect class="fp-paper" x="-16" y="-96" width="32" height="24"/></g><rect class="fp-ink" x="-20" y="-72" width="40" height="4"/><g class="fp-ink-line" stroke-width="2"><line x1="-24" y1="-48" x2="24" y2="-48"/><line x1="-24" y1="-40" x2="12" y2="-40"/></g>']
      }[kind];
      return { back: '<rect class="fp-ink-soft" x="-36" y="-70" width="92" height="76"/>', front: fpShell(M[0]) + M[1] + M[2], lamp: [38, -56] };
    }
    /* Steps 2 and 3: a workbench with a person at it, not a machine. The researcher's own judgement is drawn apart
       from what the computer does (settled with Adam, 2026-12-18). The belt runs in front of the bench. */
    function fpBench(kind) {
      var what = kind === 'bench-find' ? '<g class="fp-m fp-m-sweep"><circle class="fp-ink-line" cx="-6" cy="-44" r="8" stroke-width="3"/><line class="fp-ink-line" x1="0" y1="-38" x2="8" y2="-30" stroke-width="3.5"/></g>'
        : '<path class="fp-m fp-m-tick fp-ink-line fp-tick" d="M -16 -42 L -9 -35 L 4 -50" stroke-width="3.5"/>';
      return { back: '<g class="fp-person"><circle cx="26" cy="-76" r="9"/><path d="M 12 -28 L 12 -54 Q 12 -64 26 -64 Q 40 -64 40 -54 L 40 -28 Z"/></g>' +
          '<rect class="fp-shell" x="-46" y="-30" width="92" height="8" rx="1"/><rect class="fp-shell" x="-42" y="-22" width="7" height="36"/><rect class="fp-shell" x="35" y="-22" width="7" height="36"/>' +
          '<rect class="fp-paper" x="-30" y="-56" width="34" height="26" rx="1" transform="rotate(-4 -13 -43)"/>' + what,
        front: '', lamp: [-40, -40] };
    }
    /* Show one card alone under the factory picture (none: card null), unfolded as goTo unfolds it. */
    function fpShow(card) {
      $$('#main .card.wf').forEach(function (c) { c.classList.toggle('fp-open', c === card); });
      if (card) foldOpen(card);
    }
    function fpClick(fs) {
      var nv = !!fs.dataset.fpnv, part = nv ? '6' : fs.dataset.part;
      var card = part !== undefined ? $('#st-3') : document.getElementById({ store: 'wf-store', side: 'st-side', gate: 'st-gate', bundle: 'st-bundle' }[fs.dataset.goto] || 'st-' + fs.dataset.goto);
      if (!card) return;
      var want = part === undefined ? null : part === 'all' ? 'all' : +part;
      if (card.classList.contains('fp-open') && String(selPart) === String(want) && !nv) {   /* the same again: close */
        fpShow(null); if (selPart !== null) selectPart('shut'); return;
      }
      fpShow(card);
      if (String(selPart) !== String(want)) selectPart(want === null ? 'shut' : want);
      if (nv) $('#opt-nv').open = true;
      var at = nv ? $('#opt-nv') : want !== null ? $('#part-' + want) : card;
      (at || card).scrollIntoView({ block: 'start', behavior: 'smooth' });
    }
    /* Side by side (3.6.8): a station does what its segment or card does on the left: a machine opens its part's panel
       in step 4 (a second click closes it), a workbench, a dock or 4 Build the project goes to its card. */
    function fpClickBoth(fs) {
      var nv = !!fs.dataset.fpnv, part = nv ? '6' : fs.dataset.part;
      if (part === undefined) { goTo(fs.dataset.goto); return; }
      foldOpen($('#st-3'));
      var want = part === 'all' ? 'all' : +part;
      if (!nv || String(selPart) !== '6') selectPart(want);
      if (nv) $('#opt-nv').open = true;
      var at = nv ? $('#opt-nv') : String(selPart) === String(want) ? $('#part-' + want) : $('#st-3');
      if (at) at.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }
    function fpLabel(i) {
      if (i < 3) return (i + 1) + ' ' + Wt(['step1', 'step2', 'step3'][i] + '.heading');
      return i < 11 ? PART_NAMES[i - 3] : 'report';
    }
    /* One line of a long label, kept to about n letters a line. */
    function fpWrap(text, n) {
      var lines = [''];
      String(text).split(' ').forEach(function (w) { var l = lines[lines.length - 1]; if (l && (l + ' ' + w).length > n) lines.push(w); else lines[lines.length - 1] = l ? l + ' ' + w : w; });
      return lines;
    }
    /* 5.0.1 (Adam): a box may carry its card's icon inside it, at the left or the right, its name moved a little the other
       way to make room: icon is [which, 'left' or 'right'], which being 'ai' (the two sparks, white on the blue circle, as on
       the card), 'export' (5.0.2: the arrow rising out of a box, white on the blue circle, as on its card) or 'gate'
       (Gatehouse's own, blue). */
    function fpDockIcon(icon, x, y, w) {
      if (!icon) return '';
      var cx = icon[1] === 'left' ? x - w / 2 + 19 : x + w / 2 - 19;
      if (icon[0] === 'ai' || icon[0] === 'export') return '<g class="fp-dock-icon"><circle class="fp-dock-disc" cx="' + cx + '" cy="' + y + '" r="10.5"/>' +
        (icon[0] === 'ai' ? AI_ICON : EXPORT_ICON).replace('class="card-glyph" viewBox="0 0 24 24" width="16" height="16"', 'class="fp-dock-glyph" viewBox="0 0 24 24" x="' + (cx - 7.5) + '" y="' + (y - 7.5) + '" width="15" height="15"') + '</g>';
      return '<g class="fp-dock-icon">' + GATE_ICON.replace('class="gate-icon" viewBox="0 0 32 32" width="18" height="18"', 'class="fp-dock-gate" viewBox="3 4 26 26" x="' + (cx - 11) + '" y="' + (y - 11) + '" width="22" height="22"') + '</g>';
    }
    function fpDock(id, x, y, w, cls, label, data, from, icon) {
      var lines = fpWrap(label, Math.floor(w / 7)), tx = x + (icon ? (icon[1] === 'left' ? 11 : -11) : 0);
      return '<g class="fp-dock ' + cls + '" id="' + id + '" ' + data + ' role="button" tabindex="0">' +
        '<title>' + esc(label) + '</title>' +
        '<line class="fp-spur" x1="' + from[0] + '" y1="' + from[1] + '" x2="' + x + '" y2="' + (y - 18) + '"/>' +
        '<rect class="fp-dock-box" x="' + (x - w / 2) + '" y="' + (y - 18) + '" width="' + w + '" height="36" rx="4"/>' +
        '<rect class="fp-dock-side" x="' + (x + w / 2) + '" y="' + (y - 14) + '" width="5" height="32"/>' +
        fpDockIcon(icon, x, y, w) +
        lines.map(function (l, k) { return '<text class="fp-dock-text" x="' + tx + '" y="' + (y + 4 - (lines.length - 1) * 7 + k * 14) + '" text-anchor="middle">' + esc(l) + '</text>'; }).join('') + '</g>';
    }
    /* One level belt from the side: its legs, the loop of the belt round its rollers, and the tread that moves. The loop
       is drawn starting with its top, in the direction the belt runs, so that the tread runs the right way. */
    function fpConveyor(c) {
      var y = c[0], a = Math.min(c[1], c[2]) + 5, b = Math.max(c[1], c[2]) - 5, t = y + 4, u = y + 14, right = c[1] < c[2];
      var loop = right ? 'M ' + a + ' ' + t + ' H ' + b + ' A 5 5 0 0 1 ' + b + ' ' + u + ' H ' + a + ' A 5 5 0 0 1 ' + a + ' ' + t + ' Z'
        : 'M ' + b + ' ' + t + ' H ' + a + ' A 5 5 0 0 0 ' + a + ' ' + u + ' H ' + b + ' A 5 5 0 0 0 ' + b + ' ' + t + ' Z';
      return '<g class="fp-conv">' +
        c[3].map(function (x) { return '<rect class="fp-leg" x="' + (x - 1.5) + '" y="' + u + '" width="3" height="15"/><rect class="fp-leg" x="' + (x - 5) + '" y="' + (u + 14) + '" width="10" height="2.5" rx="1"/>'; }).join('') +
        '<path class="fp-belt-body" d="' + loop + '"/><line class="fp-rollers" x1="' + (a + 10) + '" y1="' + (y + 9) + '" x2="' + (b - 6) + '" y2="' + (y + 9) + '"/>' +
        '<path class="fp-tread" d="' + loop + '"/>' +
        [a, b].map(function (x) { return '<circle class="fp-pulley" cx="' + x + '" cy="' + (y + 9) + '" r="3.2"/>'; }).join('') + '</g>';
    }
    /* One lift from the side: a frame the parcels go down inside, open towards its two belts, its chain and wheel moving
       with the belts. The parcels in it and its carriers are drawn by fpRender. */
    function fpLift(l) {
      var x = l[0], y1 = l[1], y2 = l[2], top = y1 - 36, bot = y2 + 16, o = x - l[3] * 20, n = x + l[3] * 20, s = '';
      function r(cls, rx, ry, w, h) { return '<rect class="' + cls + '" x="' + rx + '" y="' + ry + '" width="' + w + '" height="' + h + '"/>'; }
      s += r('fp-lift-back', x - 20, top, 40, bot - top) + '<line class="fp-lift-chain" x1="' + x + '" y1="' + (top + 8) + '" x2="' + x + '" y2="' + (bot - 2) + '"/>';
      s += r('fp-lift-post', o - 2.5, top, 5, bot - top) + r('fp-lift-post', n - 2.5, top, 5, y1 - 16 - top) + r('fp-lift-post', n - 2.5, y1 + 16, 5, y2 - y1 - 32);
      s += r('fp-lift-post', x - 24, top - 5, 48, 6) + r('fp-lift-post', x - 24, bot, 48, 3) +
        '<circle class="fp-lift-wheel" cx="' + x + '" cy="' + (top + 8) + '" r="5"/><circle class="fp-ink" cx="' + x + '" cy="' + (top + 8) + '" r="1.6"/>';
      return '<g class="fp-lift">' + s + '</g>';
    }
    function fpPicture() {
      var sts = FP_AT.map(function (a, i) {
        var d = a[2].indexOf('bench') === 0 ? fpBench(a[2]) : fpMachine(a[2]);
        var data = i === 0 ? 'data-goto="store"' : i < 3 ? 'data-goto="' + i + '"' : i < 11 ? 'data-part="' + (i - 3) + '"' : 'data-part="all"';
        return { i: i, x: a[0], y: a[1], d: d, data: data };
      });
      var real = Wt('workflow.factory.real-names.label'), anon = Wt('workflow.factory.anonymised.label');
      return '<svg id="fp-svg" viewBox="-8 0 698 ' + FP_H + '" role="group" aria-labelledby="fp-title"><title id="fp-title">' + esc(Wt('workflow.factory.label')) + '</title>' +
        '<rect class="fp-band fp-real" x="-8" y="4" width="698" height="' + (FP_WALL1 - 4) + '" rx="12"/>' +
        '<rect class="fp-band fp-anon" x="-8" y="' + FP_WALL1 + '" width="698" height="' + (FP_WALL2 - FP_WALL1) + '"/>' +
        '<rect class="fp-band fp-real" x="-8" y="' + FP_WALL2 + '" width="698" height="' + (FP_H - 4 - FP_WALL2) + '" rx="12"/>' +
        '<text class="fp-band-text" x="676" y="24" text-anchor="end">' + esc(real) + '</text>' +
        '<text class="fp-band-text" x="676" y="' + (FP_WALL1 + 20) + '" text-anchor="end">' + esc(anon) + '</text>' +
        '<text class="fp-band-text" x="14" y="' + (FP_H - 12) + '">' + esc(real) + '</text>' +
        '<g class="fp-step4" data-goto="3" role="button" tabindex="0"><title>' + esc('4 ' + Wt('step4.heading')) + '</title><text x="40" y="182">4 ' + esc(Wt('step4.heading')) + '</text></g>' +
        sts.map(function (s) { return '<g class="fp-back" id="fp-b-' + s.i + '" transform="translate(' + s.x + ',' + s.y + ')">' + s.d.back + '</g>'; }).join('') +
        '<path id="fp-belt" class="fp-path" d="' + FP_BELT + '"/>' + FP_BELTS.map(fpConveyor).join('') + FP_LIFTS.map(fpLift).join('') +
        /* the two walls, each with its gate where the belt passes through */
        /* 5.0.3 (Adam: "not quite centred"): each gate stands with the belt in its middle. The belt crosses the first wall at
           x 15 and the second at x 665 (the middles of its two bends); the gates had stood 3 to the right of that. */
        '<line class="fp-wall" x1="64" y1="' + FP_WALL1 + '" x2="690" y2="' + FP_WALL1 + '"/>' +
        '<g class="fp-gate" id="fp-gate-1"><rect x="0" y="' + (FP_WALL1 - 17) + '" width="6" height="32"/><rect x="54" y="' + (FP_WALL1 - 17) + '" width="6" height="32"/><rect x="-4" y="' + (FP_WALL1 - 21) + '" width="68" height="6"/></g>' +
        '<line class="fp-wall" x1="-8" y1="' + FP_WALL2 + '" x2="616" y2="' + FP_WALL2 + '"/>' +
        '<g class="fp-gate" id="fp-gate-2"><rect x="620" y="' + (FP_WALL2 - 17) + '" width="6" height="32"/><rect x="674" y="' + (FP_WALL2 - 17) + '" width="6" height="32"/><rect x="616" y="' + (FP_WALL2 - 21) + '" width="68" height="6"/></g>' +
        /* the optional cards, as docks: the anonymised ones off the project, the two with real names off the site */
        fpDock('fp-dock-side', 230, 575, 150, 'fp-anon-dock', Wt('outside.heading'), 'data-goto="side"', [335, 522], ['ai', 'left']) +
        fpDock('fp-dock-gate', 410, 575, 150, 'fp-anon-dock', Wt('gatehouse.heading'), 'data-goto="gate"', [365, 522], ['gate', 'right']) +
        fpDock('fp-dock-nvivo', 580, 815, 170, 'fp-real-dock', Wt('step4.nvivo-recordings.heading'), 'data-fpnv="1"', [500, 522]) +
        fpDock('fp-dock-bundle', 380, 815, 170, 'fp-real-dock', Wt('package.heading'), 'data-goto="bundle"', [425, 772], ['export', 'left']) +
        '<g id="fp-parcels"></g>' +
        sts.map(function (s) {
          return '<g class="fp-st" id="fp-' + s.i + '" ' + s.data + ' role="button" tabindex="0" transform="translate(' + s.x + ',' + s.y + ')"><title id="fp-t-' + s.i + '"></title>' +
            s.d.front + '<circle class="fp-lamp" cx="' + s.d.lamp[0] + '" cy="' + s.d.lamp[1] + '" r="4.5"/>' +
            '<rect class="fp-pill" x="-66" y="20" width="132" height="24" rx="12"/><text class="fp-name" x="0" y="37" text-anchor="middle">' + esc(fpLabel(s.i)) + '</text>' +
            '<path class="fp-marker" d="' + (s.i === 1 || s.i === 2 ? 'M -2 -104 L 14 -104 L 6 -92 Z' : 'M -8 -122 L 8 -122 L 0 -110 Z') + '"/></g>';
        }).join('') + '</svg>';
    }
    /* Where each station sits along the belt, measured once the picture is on the page. */
    function fpMeasure() {
      var belt = $('#fp-belt');
      if (!belt || FP.len) return;
      var L = belt.getTotalLength(), samples = [];
      for (var s = 0; s <= L; s += 2) { var q = belt.getPointAtLength(s); samples.push([s, q.x, q.y]); }
      FP.L = L; FP.belt = belt;
      FP.len = FP_AT.map(function (a) {
        var best = 1e9, at = 0;
        samples.forEach(function (p) { var d = (p[1] - a[0]) * (p[1] - a[0]) + (p[2] - a[1]) * (p[2] - a[1]); if (d < best) { best = d; at = p[0]; } });
        return at;
      });
      /* the two gates along the belt: real names before the first and after the second */
      FP.gate1 = samples.filter(function (p) { return p[2] >= FP_WALL1; })[0][0];
      FP.gate2 = samples.filter(function (p) { return p[0] > FP.gate1 && p[2] >= FP_WALL2; })[0][0];
      /* the lifts along the belt: [from, to] for each stretch that goes straight down */
      FP.lifts = [];
      samples.forEach(function (p, k) {
        if (!k || Math.abs(p[1] - samples[k - 1][1]) > 0.01) return;
        var last = FP.lifts[FP.lifts.length - 1];
        if (last && last[1] === samples[k - 1][0]) last[1] = p[0]; else FP.lifts.push([samples[k - 1][0], p[0]]);
      });
    }
    /* How each station stands: '' (not reached, faded), done (half faded, green lamp), doing (amber), failed (red),
       needs (blue: a step needs the researcher). From the same state as the cards, the Now line and the bar. */
    var fpBusy = null;      /* the station whose button's request is under way: step 1's Sort the inbox (3.6.15), step 2's Find the names (3.6.14), step 3's build of the table (3.6.13) */
    var FP_BUSY = { sort: 0, scan: 1, build: 2 };
    function fpStates() {
      var how = partStates(), d = st.run, out = [];
      var s0 = !!st.raw && !st.inbox && !st.misplaced, s1 = !!(st.review || st.table), s2 = !!st.table;
      out.push(fpBusy === 0 || uploading ? 'doing' : nowAt === 0 || nowAt === 'store' ? 'needs' :   /* 3.6.15: while files are added or sorted */ s0 ? 'done' : '');
      out.push(fpBusy === 1 || (st.draft && st.draft.running) ? 'doing' : nowAt === 1 ? 'needs' : s1 ? 'done' : '');
      out.push(fpBusy === 2 ? 'doing' : nowAt === 2 ? 'needs' : s2 ? 'done' : '');   /* 3.6.13: while the table is built */
      how.forEach(function (h) { out.push(h); });
      out.push(reportReady() ? 'done' : '');
      /* the run to be started, or started again: the first part needs you to press Start (step 4) */
      if (nowAt === 3 && !d.running && how.indexOf('failed') < 0) out[3] = 'needs';
      if (nowAt === 'sitepart') out[10] = 'needs';
      return out;
    }
    function fpTitle(i, how) {
      if (i < 3) return fpLabel(i) + ': ' + ($('#ss-' + i) ? $('#ss-' + i).textContent : '') + (how === 'needs' ? '. This step needs you.' : '') + ' Click to go to the step.';
      if (i < 11) return partTip(PART_NAMES[i - 3], how === 'needs' ? '' : how) + (how === 'needs' ? ' Start the run in step 4.' : '');
      return reportTip();
    }
    /* The parcels and the lifts' carriers (Adam, 2026-12-21: they move). FP.scene says what is to be shown, from
       drawFactory; FP.dist is how far the belt has run since it started, 0 while nothing moves. Everything stands on
       one row of places a carrier apart (FP_PITCH) that runs with the belt, so a parcel that reaches a lift is on a
       carrier of its own, and the carriers that hold nothing go down empty: each fades in beside the upper belt and
       out at the lower one. While a part goes through the interviews, eleven parcels run through its machine: each
       fades in at the start of the stretch as one fades out at its end. Before the machine they are the interviews
       still to do, the last of them the one in hand; after it, those done. An element is kept by its place in the
       row and moved, not drawn again, so that the pointer can rest on it. */
    var FP_BOX = '<title></title><path class="fp-carrier" d="M -13 -2 V 5 H 13 V -2"/><g class="fp-p-body"><rect x="-8" y="-8" width="16" height="12" rx="1"/><rect class="fp-p-tape" x="-2" y="-8" width="4" height="12"/><line x1="-8" y1="-4.5" x2="8" y2="-4.5"/></g>';
    function fpRender() {
      var g = $('#fp-parcels'), sc = FP.scene, P = FP_PITCH;
      if (!g || !sc) return;
      var dist = FP.dist || 0, q = Math.floor(dist / P), f = dist - q * P, want = {}, taken = {};
      function place(key, len, cls, title, op) {
        var e = FP.els[key], at = Math.max(0, Math.min(FP.L, len)), pt = FP.belt.getPointAtLength(at);
        if (!e || !e.isConnected) {
          e = FP.els[key] = document.createElementNS('http://www.w3.org/2000/svg', cls ? 'g' : 'path');
          if (cls) e.innerHTML = FP_BOX; else { e.setAttribute('class', 'fp-carrier fp-carrier-empty'); e.setAttribute('d', 'M -13 -2 V 5 H 13 V -2'); }
          if (cls) g.appendChild(e); else g.insertBefore(e, g.firstChild);
        }
        want[key] = 1;
        e.setAttribute('transform', 'translate(' + pt.x.toFixed(1) + ',' + pt.y.toFixed(1) + ')');
        e.style.opacity = op >= 1 ? '' : Math.max(0, op).toFixed(2);
        if (!cls) return;
        var lift = FP.lifts.some(function (l) { return at > l[0] && at <= l[1]; });
        cls = 'fp-parcel ' + (len > FP.gate1 && len < FP.gate2 ? 'fp-p-anon' : 'fp-p-real') + (lift ? ' fp-in-lift' : '') + cls;
        if (e.getAttribute('class') !== cls) e.setAttribute('class', cls);
        if (e.firstChild.textContent !== title) e.firstChild.textContent = title;
      }
      if (sc.A !== undefined) {
        var s0 = Math.max(sc.A - 6 * P, 0), s1 = Math.min(sc.A + 5 * P, FP.L), first = sc.A - 6 * P;   /* step 1 stands near the start of the belt */
        for (var j = 0; j < 11; j++) {
          var p = first + f + j * P, num, hand = false, fade = Math.min((p - s0) / (P / 2), (s1 - p) / (P / 2), 1);
          if (p < s0 || p > s1) continue;
          if (sc.all) { place('b' + (j - q), p, ' ', sc.all, fade); continue; }
          if (p >= sc.A) num = sc.at - Math.floor((p - sc.A) / P);
          else if (p >= sc.A - P) { num = sc.at + 1; hand = true; }
          else num = sc.at + 2 + Math.floor((sc.A - P - p - 0.001) / P);
          taken[Math.round(p * 10)] = 1;
          if (num < 1 || num > sc.n) continue;
          place('b' + (j - q), p, hand ? ' fp-inhand' : ' ', sc.unit + ' ' + num + ' of ' + sc.n + (hand ? ': in hand' : ''), fade);
        }
      }
      for (var k = 0; k < (sc.end || 0); k++) { taken[Math.round((sc.from - k * P) * 10)] = 1; place('e' + k, sc.from - k * P, ' ', 'Interview ' + (sc.total - k) + ' of ' + sc.total, 1); }
      FP.lifts.forEach(function (l, li) {
        var m = Math.ceil((l[0] + 1 - sc.from - f) / P);
        for (var c = sc.from + f + m * P; c < l[1] - 1; c += P, m++) if (!taken[Math.round(c * 10)]) place('c' + li + '_' + (m - q), c, '', '', Math.min((c - l[0]) / 12, (l[1] - c) / 12, 1));
      });
      Object.keys(FP.els).forEach(function (key) { if (!want[key]) { if (FP.els[key].parentNode) FP.els[key].parentNode.removeChild(FP.els[key]); delete FP.els[key]; } });
    }
    function fpTick(now) {
      FP.raf = 0;
      if (!alive || !FP.go || !FP.belt || !FP.belt.isConnected) return;
      FP.dist += Math.min(now - (FP.t === undefined ? now : FP.t), 100) * FP_SPEED / 1000; FP.t = now;
      fpRender();
      FP.raf = requestAnimationFrame(fpTick);
    }
    function drawFactory() {
      var pic = $('#fp-picture');
      if (!FACTORY || !pic || !st || !$('#fp-svg')) return;
      fpMeasure();
      var states = fpStates(), d = st.run, mode = '';
      states.forEach(function (h, i) {
        var g = $('#fp-' + i), b = $('#fp-b-' + i);
        g.setAttribute('class', 'fp-st ' + (h ? 'fp-' + h : 'fp-idle') + (String(selPart) === g.dataset.part ? ' sel' : ''));
        if (b) b.setAttribute('class', 'fp-back ' + (h ? 'fp-' + h : 'fp-idle'));
        $('#fp-t-' + i).textContent = fpTitle(i, h);
        if (i === 11) { if (reportReady()) g.setAttribute('data-part', 'all'); else g.removeAttribute('data-part'); }
        if (!mode && (h === 'doing' || h === 'failed' || h === 'needs')) mode = h;
      });
      var side = $('#fp-dock-side');
      if (side) side.setAttribute('class', 'fp-dock fp-anon-dock' + (nowAt === 'side' ? ' fp-needs' : st.look && st.look.running ? ' fp-doing' : ''));
      $('#factory').dataset.mode = mode || (nowAt === null ? 'done' : '');
      /* the heading: the Now line, and while a part goes through the interviews, the second bar's line */
      var c = $('#run-count'), fc = $('#fp-count');
      if (fc) { fc.textContent = d.running && c ? c.textContent : ''; fc.hidden = !fc.textContent; }
      /* parcels: interviews, by number only. Before the machine at work, those still to do; after it, those done. */
      var n = d.inner_of || 0, at = Math.min(d.inner || 0, n), i0 = states.indexOf('doing');
      var cur = d.only || PART_NAMES[Math.min(d.done || 0, PART_NAMES.length - 1)];
      var byInterview = d.running && n && ['the model', 'qdpx', 'site'].indexOf(cur) < 0 && i0 >= 3 && i0 < 11;
      var sc = { from: 0 };
      if (byInterview) sc = { from: FP.len[i0], A: FP.len[i0], n: n, at: at, unit: cur === 'apply' ? 'Transcript' : 'Interview' };
      /* Every other station that is at work has the parcels run through it as well (Adam, 2026-12-21): steps 1 to 3
         while their own work is under way, and the parts of the run that count their own steps and not interviews (the
         model, qdpx, site). None of these parcels is in hand and none is numbered. */
      else if (i0 >= 0 && i0 < 11) sc = { from: FP.len[i0], A: FP.len[i0], all: i0 < 3 ? (st.raw ? plural(+st.raw || 0, 'transcript') + ' from Zoom' : 'Transcripts from Zoom') : st.interviews ? plural(st.interviews, 'interview') + ' in the project' : 'The interviews' };
      else if (!d.running && d.last && d.last.ok && st.interviews) sc = { from: FP.L - 6, end: Math.min(FP_SHOWN + 1, st.interviews) };
      var was = FP.scene; FP.scene = sc;
      if (sc.end) { sc.total = st.interviews; }
      FP.go = mode === 'doing' && !document.hidden && !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
      if (!FP.go || !was || was.from !== sc.from) { FP.dist = 0; FP.t = undefined; }
      fpRender();
      if (FP.go && !FP.raf) { FP.t = undefined; FP.raf = requestAnimationFrame(fpTick); }
      /* 3.6.5: motion is true. The belt, the parcel in hand and the working machine move only while a part is being
         done; never while a step waits for you, nor when a run has stopped or finished; not while the tab is hidden
         (Qualcite's page is not being looked at); and not at all where the computer asks for reduced motion (app.css). */
      $('#fp-picture').classList.toggle('fp-moving', mode === 'doing' && !document.hidden);
    }
    if (!document.fpVisibility) {                       /* once for the page: the tab hidden or shown again */
      document.fpVisibility = true;
      document.addEventListener('visibilitychange', function () { if (typeof document.fpRedraw === 'function') document.fpRedraw(); });
    }
    document.fpRedraw = function () { if (alive && $('#fp-picture')) drawFactory(); };
    function drawRun() {
      var d = st.run, e = $('#run-state'), o = $('#run-out');
      if (!e) return;
      e.textContent = d.running ? (d.stopping ? 'Stopping\u2026' : (d.only ? 'One part by itself: ' : 'Part ' + Math.min(d.done + 1, d.of) + ' of ' + d.of + ': ') + d.what + '. Do not close Qualcite.')
        : d.last ? 'Last run ' + when(d.last.when) + (d.last.ok ? ', finished' : d.last.stopped ? ', stopped part-way' : ', not finished') + '.' : 'Not run yet.';
      /* 2.9.36: a bar of eight segments, one for each part; the part in hand fills as it goes through
         the interviews. Under it, while a part goes interview by interview, a bar with one segment for
         each interview; the one being tidied fills piece by piece.
         2.9.37: the bar stays on the page, coloured by how each part ended in the last run, and each
         segment is a button that opens its part underneath (the usual way a pipeline is shown). */
      var n = d.inner_of || 0, at = Math.min(d.inner || 0, n), bit = d.pieces ? Math.min(d.piece / d.pieces, 1) : 0;
      var share = n ? Math.min((at + bit) / n, 1) : 0, how = partStates();
      function seg(cls, fill, label, tip, part) { return '<li class="' + cls + '"' + (tip ? ' title="' + tip + '"' : '') + (part !== undefined ? ' data-part="' + part + '" role="button" tabindex="0"' : '') + '><span class="seg"><i style="width:' + Math.round(fill * 100) + '%"></i></span>' + (label ? '<span class="lab">' + label + '</span>' : '') + '</li>'; }
      var bars = '<ol class="segs pick" id="run-parts" aria-label="The eight parts of the run, then its report">' + PART_NAMES.map(function (k, i) {
        return seg(how[i] + (String(selPart) === String(i) ? ' sel' : ''), how[i] === 'done' || how[i] === 'failed' ? 1 : how[i] === 'doing' ? share : 0, k, partTip(k, how[i]), i);
      }).join('') +
        /* 2.9.41 (Adam): the report is the last segment. Green once a run has ended and its report is
           written; only then is it a button. It never opens by itself. */
        (function () {
          var ready = reportReady();
          return seg('report' + (ready ? ' done' : '') + (selPart === 'all' ? ' sel' : ''), ready ? 1 : 0, 'report',
            reportTip(), ready ? 'all' : undefined).replace('<li ', '<li id="run-report" ');
        })() + '</ol>';
      if (selPart === 'all' && !(d.last && !(d.running && !d.only))) selectPart('shut');
      if (d.running && n) {
        /* 3.1.0 (Adam): every part has this second bar while it is being done, not only misheard names and
           tidying. Its segments are what that part counts: interviews, transcripts, or the steps of the part
           (the same steps, in the same order, as STEPS in modelserver.py, qdpx.py and sitebuild.py). */
        var cur = d.only || PART_NAMES[Math.min(d.done || 0, PART_NAMES.length - 1)];
        var UNIT = { apply: ['Transcript', 'Transcripts'], 'the model': ['Step', 'Steps'], qdpx: ['Step', 'Steps'], site: ['Step', 'Steps'] }[cur] || ['Interview', 'Interviews'];
        var STEPS = { 'the model': ['looking for a model server that is already going', 'starting the model server and waiting for it to answer', 'checking that it is the chosen model'],
          qdpx: ['reading the project', 'building the file', 'checking it against the REFI-QDA standard', 'writing the file'],
          site: ['putting the real wording back', 'making the pages', 'writing the pages', 'putting the site in place'] }[cur];
        var items = [];
        for (var i = 0; i < n; i++) items.push(seg(i < at ? 'done' : i === at ? 'doing' : '', i < at ? 1 : i === at ? bit : 0, '', UNIT[0] + ' ' + (i + 1) + ' of ' + n + (STEPS && STEPS[i] ? ': ' + STEPS[i] : '')));
        var pc = Math.round(bit * 100);
        bars += '<p class="small muted" id="run-count">' + UNIT[1] + ' in this part: ' + at + ' of ' + n + ' finished' +
          (STEPS && STEPS[at] ? '. Now: ' + STEPS[at] + (d.pieces ? ', ' + pc + '% done' : '') : d.pieces ? '. The one in hand: ' + pc + (cur === 'tidy' ? '% tidied' : '% done') : '') + '.</p>' +
          '<ol class="segs thin" id="run-items" aria-label="' + UNIT[1] + ': ' + at + ' of ' + n + ' finished">' + items.join('') + '</ol>';
      }
      o.innerHTML = bars +
        (!d.running && (d.error || (d.last && d.last.why)) ? '<div class="error" id="run-err">' + esc(d.error || d.last.why) + '</div>' : '');
      drawFactory();
      PART_NAMES.forEach(function (k, i) { var b = $('#only-' + i); if (b) b.disabled = d.running || !(st.locked_known && st.table) || st.draft.running; });
      clearTimeout(runTimer);
      if (d.running) runTimer = setTimeout(function () {
        if (!alive || !$('#run-state')) return;
        api(P('prep/run'), null, true).then(function (r) {
          var was = st.run.running, alone = st.run.only; st.run = r;
          if (was && !r.running) return load(true).then(function () {
            if (alone) { toast(r.one && r.one.ok ? 'That part is done' : 'That part did not finish', !(r.one && r.one.ok)); return; }
            toast(r.last && r.last.ok && !r.error ? 'The run has finished. The site is built.' : 'The run stopped', !(r.last && r.last.ok));
          });
          var b = $('#run-go'); if (b) { b.dataset.run = r.running ? 'stop' : 'start'; b.disabled = !!r.stopping; }
          drawRun(); drawReport(); now();
        }, function () { drawRun(); });
      }, 1000);    /* 3.1.0: every second, not every two and a half, so that the short parts are seen */
    }
    var lookTimer = null;
    function drawLook() {
      var d = st.look, e = $('#look-state'), o = $('#look-out');
      if (!e) return;
      var s = d.state || {}, n = s.twins || 0, done = s['looked at in their present wording'] || 0, left = s['left for you to find in the transcript'] || 0;
      e.textContent = d.running ? (d.stopping ? 'Stopping\u2026' : 'Reading ' + Math.min(d.done + 1, d.of) + ' of ' + d.of + '.' + ' Do not close Qualcite.')
        : !n ? 'No anonymised copies yet. Start the run (step 4) first.' : done + ' of ' + n + (n === 1 ? ' anonymised copy has' : ' anonymised copies have') + ' been checked in ' + (n === 1 ? 'its' : 'their') + ' present wording.';
      var sl = $('#ss-look'); if (sl) { sl.textContent = d.running ? 'checking' : !n ? '' : done === n ? 'all ' + n + ' checked' : done ? done + ' of ' + n + ' checked' : 'not taken'; sl.className = 'state' + (n && done === n ? ' done' : ''); sl.hidden = !sl.textContent; }
      var held = /^Not written/.test(d.error || '');
      var c = d.last && d.last.counts;
      o.innerHTML = (d.error && !d.running ? '<div class="' + (held ? 'notice' : 'error') + '" id="look-err">' + esc(d.error) + (held ? ' <button type="button" class="link" data-goto="2">' + W('common.go-step3.button') + '</button>' : '') + '</div>' : '') +
        (left && !d.running ? '<div class="notice" id="look-left">' + plural(left, 'wording the model pointed to is', 'wordings the model pointed to are') + ' not in the transcript in those exact words, so Qualcite could not turn ' + (left === 1 ? 'it' : 'them') + ' into a suggestion. ' + (left === 1 ? 'It is' : 'They are') + ' listed in <code>work/twin/second-look.json</code> in the project folder. Check each place. If it identifies someone, add the wording with <em>Add a row of your own</em> (step 3).</div>' : '') +
        (c && !d.running ? '<details class="raw" id="look-counts"><summary>What the last check counted (' + when(d.last.when) + ')</summary><table class="small">' + rowsOf(c) + '</table></details>' : '');
      clearTimeout(lookTimer);
      if (d.running) lookTimer = setTimeout(function () {
        if (!alive || !$('#look-state')) return;
        api(P('prep/look'), null, true).then(function (r) {
          var was = st.look.running; st.look = r;
          if (was && !r.running) return load(true).then(function () { toast(r.error ? 'The check stopped' : 'The check of the anonymised copies has finished', !!r.error); });
          var b = $('#look-go'); if (b) b.disabled = !!r.stopping;
          drawLook();
        }, function () { drawLook(); });
      }, 2500);
    }
    /* Why a change to the table was not made, in words the researcher can act on. */
    function reason(text) {
      var t = String(text || '').trim(), last = t.split('\n').filter(function (x) { return x.trim(); }).pop() || '';
      if (/Permission denied|PermissionError|being used by another process|WinError 32|Errno 13/i.test(t)) return 'The table could not be saved. It is probably open in Excel: close Excel and try again.';
      if (/no longer waiting/i.test(t)) return 'The list was out of date. Reload the page (F5) and try again.';
      if (/open in Excel/i.test(t)) return last;
      return last ? 'Reason: ' + last : 'Close Excel, reload the page (F5) and try again.';
    }
    function rowsOf(o) { return Object.keys(o || {}).map(function (k) { var v = o[k]; return '<tr><td>' + esc(k) + '</td><td class="num">' + esc(v !== null && typeof v === 'object' ? JSON.stringify(v) : v) + '</td></tr>'; }).join(''); }
    function drawReport() {
      var L = st.run.last, e = $('#b4'), one = st.run.one, how = partStates();
      if (!e) return;
      var secs = (L && L['seconds for each part']) || {};
      PART_NAMES.forEach(function (k, i) {
        var ps = $('#ps-' + i), pn = $('#pn-' + i), po = $('#po-' + i), c = L && (L.parts || {})[k], t = took(secs[k]);
        if (ps) { ps.textContent = how[i] === 'failed' ? 'the run stopped here' : how[i] === 'doing' ? 'being done now' : how[i] === 'done' ? 'finished' + (t ? ', ' + t : '') : L ? 'not reached' : 'no run yet'; ps.className = 'state' + (how[i] === 'done' ? ' done' : ''); }
        if (pn) pn.innerHTML = k !== 'site' && k !== 'qdpx' && c && Object.keys(c).length ? '<p class="small muted">In the run of ' + when(L.when) + ':</p><table class="small" id="rp-part-' + i + '">' + rowsOf(c) + '</table>' : '';
        if (po) po.innerHTML = one && one.part === k && !st.run.running ? '<p class="counts' + (one.ok ? '' : ' bad') + '" id="one-' + i + '">' + (one.ok ? 'Done by itself' : one.stopped ? 'Stopped' : 'Not finished') + ', after ' + took(one.seconds) + '.' + (Object.keys(one.counts || {}).length ? ' ' + counts(one.counts) : '') + '</p>' : '';
      });
      if (!L) { e.innerHTML = '<p class="small muted" id="rp-none">No run yet. The report appears here when a run ends.</p>'; return; }
      var rp = L.report || {}, mins = Math.round((L.seconds || 0) / 60);
      /* the report is a record of the run as it ended; a count that goes on changing afterwards is said to be of then */
      var shown = {}; Object.keys(rp).forEach(function (k) { shown[k === UNREV ? 'rows the local model added (all unreviewed when the run ended)' : k] = rp[k]; });
      var facts = {}; ['qualcite', 'model file', 'chosen in Phase 0', 'model file sha256', 'server build', 'context', 'server started by Qualcite', 'server started again',
        'server command (the key is read from a file and is not in it)', 'prompts', 'seed', 'temperature', 'piece words', 'bounds'].forEach(function (k) { if (L[k] !== undefined && L[k] !== '') facts[k] = L[k]; });
      e.innerHTML = '<p id="rp-head">The run of <b>' + when(L.when) + '</b> ' + (L.ok ? 'finished' : L.stopped ? 'was stopped' + (L['stopped at'] ? ' at: ' + esc(L['stopped at']) : '') : 'did not finish' + (L['stopped at'] ? ' (at: ' + esc(L['stopped at']) + ')' : '')) + ', after ' + (mins ? plural(mins, 'minute') : plural(L.seconds || 0, 'second')) + '.</p>' +
        (st.unreviewed ? '<div class="notice" id="rp-review">' + plural(st.unreviewed, 'row the local model added still needs', 'rows the local model added still need') + ' checking. Do that in <button type="button" class="link" data-goto="2">step 3</button>.</div>' : '') +
        '<table class="small" id="rp-table">' + rowsOf(shown) + '</table>' +
        '<details class="raw" id="rp-made"><summary>' + W('step4.report.settings.heading') + '</summary><table class="small">' + rowsOf(facts) + '</table></details>' +
        '<p class="small muted">These numbers describe the run when it ended. For what each part counted, click its segment in the bar. A copy of this record is kept in the <code>run</code> folder of the locked store.</p>';
    }
    var UNREV = 'rows made by the local model, not yet reviewed';
    var HELD_SHEETS = ['Third parties', 'Organisations', 'Places', 'Roles and descriptions', 'Dates', 'Contacts'];
    function drawHeld() {
      var rows = st.held || [];
      $('#heldwrap').hidden = !rows.length;
      $('#ph').innerHTML = rows.length ? '<p class="small muted">Each of these corrections is on the site and in the locked store, and has not reached the anonymised project. Decide each word.</p>' +
        '<table class="sug held"><tr><th>Word, as you typed it</th><th>Interview, and the turn</th><th>Sheet</th><th>Replace with</th><th></th></tr>' + rows.map(function (r) {
          return '<tr data-heldrow="' + esc(r.id) + '"><td><b>' + esc(r.word) + '</b></td><td class="small muted">' + esc(r.source) + ', ' + esc(r.time) + '</td>' +
            '<td><select>' + HELD_SHEETS.map(function (x) { return '<option>' + x + '</option>'; }).join('') + '</select></td>' +
            '<td><input type="text" data-heldsub placeholder="[place A]"></td>' +
            '<td class="acts"><button type="button" data-held="replace">' + W('step3.corrections.replace.button') + '</button> <button type="button" data-held="keep">' + W('step3.corrections.keep.button') + '</button> ' +
            '<button type="button" data-held="ignore">' + W('step3.corrections.ignore.button') + '</button></td></tr>';
        }).join('') + '</table>' : '';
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
    function fillSelect(X, list, label, none) {
      var box = $('#' + X.box);
      if (!$('#' + X.box + '-src')) {
        box.innerHTML = '<p class="small muted">One interview at a time, one section at a time. Qualcite prepares what you paste into ' + esc(ai) + ', and checks what comes back.</p>' +
          '<label>Interview' + info('ho-i-src', 'outside.paste.interview') + '</label><select id="' + X.box + '-src"></select><div id="' + X.box + '-body"></div>';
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
      var p = X.piece, b = X.box, word = 'section', Word = 'Section';
      var done = p.all_saved ? '<div class="counts" id="pc-all"><b>Every section of this interview has its codings.</b><div id="pc-kept"></div></div>' : '';
      $('#' + b + '-body').innerHTML = '<p class="piece-head"><b id="' + b + '-which">' + Word + ' ' + p.k + ' of ' + p.of + '</b> <span class="muted small">' +
        'turns #' + p.first + ' to #' + p.last + '</span> ' +
        (p.saved ? '<span class="pill ok" id="' + b + '-saved">saved: ' + plural(p.kept, 'coding') + '</span>' : '<span class="pill warn">not done yet</span>') +
        ' <button type="button" class="link" id="' + b + '-prev"' + (p.k <= 1 ? ' disabled' : '') + '>' + W('outside.paste.previous.button') + '</button> <button type="button" class="link" id="' + b + '-next"' + (p.k >= p.of ? ' disabled' : '') + '>' + W('outside.paste.next.button') + '</button></p>' +
        '<p><button type="button" class="primary" id="' + b + '-copy">Copy ' + word + ' ' + p.k + '</button> <span class="small muted">then paste it into ' + esc(ai) + ' and send it</span></p>' +
        '<details class="seen"><summary>' + W('outside.paste.seen.heading') + '</summary><textarea readonly id="' + b + '-text" class="tall"></textarea></details>' +
        '<label>Paste ' + esc(ai) + '\'s whole reply here' + info('ho-i-reply', 'outside.paste.reply') + '</label><textarea id="' + b + '-reply" spellcheck="false" placeholder="Copy the whole reply, and paste it here"></textarea>' +
        '<p><button type="button" class="primary" id="' + b + '-go">' + W('outside.paste.save.button') + '</button>' + (p.saved ? ' <button type="button" id="' + b + '-redo">Do this ' + word + ' again</button>' : '') + '</p>' +
        '<div id="' + b + '-out"></div>' + (p.notes ? '<p class="small muted" id="' + b + '-notes"><b>' + esc(ai) + '\'s notes on this ' + word + ':</b> ' + esc(p.notes) + '</p>' : '') + done;
      $('#' + b + '-text').value = p.text;
      $('#' + b + '-copy').onclick = function () { copyText(p.text, Word + ' ' + p.k + ' copied. Paste it into ' + ai + '.'); };
      $('#' + b + '-prev').onclick = function () { loadPiece(X, p.k - 1); };
      $('#' + b + '-next').onclick = function () { loadPiece(X, p.k + 1); };
      $('#' + b + '-go').onclick = function () { send(X, {}); };
      if ($('#' + b + '-redo')) $('#' + b + '-redo').onclick = function () {
        if (!confirm('Set aside the codings kept for this section?')) return;
        api(P('paste/' + X.kind + '/clear'), { source: X.src, k: p.k }).then(function () { return load(); }).then(function () { return loadPiece(X, p.k); });
      };
      if (p.all_saved) drawKept();
      if (X.last) showResult(X, X.last);
    }
    function send(X, extra) {
      var b = X.box, p = X.piece, reply = $('#' + b + '-reply').value;
      var body = { source: X.src, k: p.k, reply: reply };
      Object.keys(extra).forEach(function (k) { body[k] = extra[k]; });
      $('#' + b + '-go').disabled = true;
      api(P('paste/' + X.kind), body).then(function (r) {
        if (r.saved) {
          toast(plural(r.placed, 'coding') + ' saved');
          X.last = null;
          return load().then(function () { return loadPiece(X, r.left ? null : p.k); });
        }
        X.last = r; showResult(X, r); $('#' + b + '-go').disabled = false;
      }, function () { $('#' + b + '-go').disabled = false; });
    }
    function showResult(X, r) {
      var b = X.box, html = '<div class="error" id="' + b + '-bad"><b>Not saved.</b> ';
      html += (r.errors.length ? esc(r.errors.join(' ')) : r.placed + ' placed, ' + r.refused.length + ' could not be placed.') + '<ul>' +
        r.refused.map(function (x) { return '<li>' + esc(x.t) + ' &ldquo;' + esc(x.from) + '&rdquo;: ' + esc(x.why) + '</li>'; }).join('') + '</ul>';
      html += '</div><p>' + (r.fix ? '<button type="button" id="' + b + '-fix">' + W('outside.paste.correction.button') + '</button> ' : '') +
        (!r.errors.length && r.refused.length ? '<button type="button" id="pc-drop">' + W('outside.paste.leave-out.button') + '</button>' : '') + '</p>';
      $('#' + b + '-out').innerHTML = html;
      if ($('#' + b + '-fix')) $('#' + b + '-fix').onclick = function () { copyText(r.fix, 'Copied. Paste it into the same conversation, then paste the new reply here.'); };
      if ($('#pc-drop')) $('#pc-drop').onclick = function () { send(X, { drop: true }); };
    }
    function drawKept() {
      api(P('paste/code/kept?source=' + C.src)).then(function (k) {
        var box = $('#pc-kept');
        if (!box) return;
        box.innerHTML = '<p>' + plural(k.codings, 'coding') + ' kept' + (C.piece.imported ? ', and imported.' : '.') + '</p>' +
          (k['new'].length ? '<p class="small"><b>New codes ' + esc(ai) + ' proposes</b> (untick any you do not want):</p>' + k['new'].map(function (c, i) {
            return '<label class="check"><input type="checkbox" checked data-newcode="' + i + '"> <b>' + esc(c.code) + '</b> <span class="muted">' + esc(c.description || '(no description given)') + '</span></label>';
          }).join('') : '') +
          '<p style="margin-bottom:0"><button type="button" class="primary" id="pc-import"' + (k.codings ? '' : ' disabled') + '>Import ' + plural(k.codings, 'coding') + '</button>' + info('ho-i-import', 'outside.paste.import') + '</p><div id="pc-imported"></div>';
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
/* 2.9.41: the file's state is said in the lines above, under the qdpx segment */
    }
    function loadStatus() { return api(P('qdpx/status'), null, true).then(showStatus, function () {}); }
    function showNvivo(d) {
      var box = $('#nv-status');
      if (!box) return;
      var c = d.counts || {}, html = '<div class="locked-line"><code id="nv-path">' + esc(d.folder || '') + '</code></div>';
      if (!d.store) html += '<div class="notice" id="nv-nostore">This computer does not know where the locked store is. This file holds real names and is written there, so it cannot be written here until the store is confirmed (Settings).</div>';
      else if (!d.exists) html += '<p class="muted" id="nv-written">Not written yet.</p>';
      else html += '<p id="nv-written"><b>Last written:</b> ' + esc(when(d.built)) + ' ' + (d.stale ? '<span class="pill warn" id="nv-stale">out of date</span>' : '<span class="pill ok" id="nv-fresh">up to date</span>') +
        '<br><span class="small muted">' + esc(d.file) + ' &middot; ' + (c.interviews || 0) + ' interviews, ' + (c['interviews with a recording'] || 0) + ' with a recording, ' + (c.rows || 0) + ' rows, ' + (c.codes || 0) + ' codes, ' + (c.codings || 0) + ' codings on ' + (c['coded rows'] || 0) + ' rows' +
        (c['passages not placed'] ? '; <b>' + plural(c['passages not placed'], 'coded passage') + ' could not be placed</b>' : '') + '</span>' +
        (d.validated === 'invalid' ? '<br><span class="pill warn">not valid</span> <span class="small">against the REFI-QDA standard; the file was written all the same.</span>' : d.validated === 'valid' ? '<br><span class="small muted">Checked against the REFI-QDA standard: valid. Not yet known: whether NVivo opens it.</span>' : '') + '</p>';
      box.innerHTML = html;
      $('#nv-build').disabled = !d.store || !d.built_in;
      $('#nv-folder').disabled = !d.exists;
      state('nv', d.exists && !d.stale, !d.store ? '' : !d.exists ? 'not written' : d.stale ? 'out of date' : 'up to date');
    }
    function loadNvivo() { return api(P('nvivo/status'), null, true).then(showNvivo, function () {}); }
    loadNvivo();
    $('#nv-build').onclick = function () {
      var b = this, label = b.textContent;
      b.disabled = true; b.textContent = Wt('common.writing.button');
      api(P('nvivo/build'), {}).then(function (d) { toast('The NVivo file with recordings is written'); showNvivo(d); }, function () { b.disabled = false; })
        .then(function () { b.textContent = label; });
    };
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
      if (r.differing.length) html += '<h3>' + W('step4.codes-back.differ.heading') + '</h3><table><tr><th>In Qualcite</th><th>In the file</th><th>Differs in</th></tr>' + r.differing.map(function (x) {
        return '<tr><td>' + esc(x.qualcite) + '</td><td>' + esc(x.file) + '</td><td>' + esc(x.what.join(', ')) + '</td></tr>';
      }).join('') + '</table>';
      if (r.new_codes.length) html += '<h3>' + W('step4.codes-back.new.heading') + '</h3><p class="small">' + r.new_codes.map(esc).join('<br>') + '</p>';
      if (r.applied) {
        html = '<p id="qi-done"><b>Imported:</b> ' + r.added.codes + ' new code' + (r.added.codes === 1 ? '' : 's') + ' and ' + r.added.codings + ' new coding' + (r.added.codings === 1 ? '' : 's') +
          '. A copy of the project file from before the import is in <code>backups</code>.</p>' + html;
      } else {
        html += '<p style="margin-bottom:0">' + (nCodes || nCod ? '<button class="primary" id="qi-go">Import ' + nCodes + ' new code' + (nCodes === 1 ? '' : 's') + ' and ' + nCod + ' new coding' + (nCod === 1 ? '' : 's') + '</button>' +
          info('i-qin', 'step4.codes-back') : '<span class="muted" id="qi-none">There is nothing new in this file to import.</span>') + '</p>';
      }
      $('#qi-out').innerHTML = html;
      if ($('#qi-go')) $('#qi-go').onclick = function () {
        this.disabled = true;
        api(P('qdpx/import'), { path: path }).then(function (r2) { showCheck(r2, path); return loadSummary().then(loadStatus); }, function () { if ($('#qi-go')) $('#qi-go').disabled = false; });
      };
    }
    /* ----- the site, in its own folder (under the site segment of the bar since 2.9.41) ----- */
    function showSite(d) {
      SI = d;
      var c = d.counts || {}, rs = d.restoring || {}, html = '<div class="locked-line"><code id="si-path">' + esc(d.folder) + '</code></div>';
      if (!d.exists) {
        html += '<p class="muted" id="si-built">Not built yet. The run (step 4) builds it, into the folder above, in the locked store.</p>';
      } else {
        html += '<p id="si-built"><b>Last built:</b> ' + esc(when(d.built)) + ' ' + (d.stale ? '<span class="pill" id="si-stale">pages older than the project</span>' : '<span class="pill ok" id="si-fresh">up to date</span>') +
          '<br><span class="small muted">' + (c.pages || 0) + ' pages &middot; ' + (c.interviews || 0) + ' interviews, ' + (c.codes || 0) + ' codes, ' + (c['coded passages'] || 0) + ' coded passages' +
          (c.groups ? ', ' + c.groups + ' groups' : '') + '<br><span id="si-restored">Real wording put back in ' + plural(rs.restored || 0, 'place') +
          (rs['not restored'] ? '; <b>' + plural(rs['not restored'], 'marker') + ' left as ' + (rs['not restored'] === 1 ? 'it is' : 'they are') + '</b>, to check against the recording' : '') +
          (rs['turns edited'] ? '; ' + plural(rs['turns edited'], 'turn') + ' corrected by you' + (rs['corrections held'] ? ' (' + rs['corrections held'] + ' held: step 3)' : '') : '') +
          (rs['corrections set aside'] ? '; <b>' + plural(rs['corrections set aside'], 'correction') + ' set aside</b>: the site marks each' : '') + '</span></span></p>' +
          (d.stale ? '<p class="small muted" id="si-stalenote">The project has changed since these pages were written (coding, a correction or a run). <b>Open the site</b> shows the project as it is now all the same. To rewrite the pages in its folder as well, click <b>Build the site again</b>.</p>' : '');
      }
      if (d.not_built) html += '<p class="small muted">' + plural(d.not_built, 'interview has', 'interviews have') + ' not been built into the project yet (step 4: start the run), so ' + (d.not_built === 1 ? 'it has' : 'they have') + ' no page.</p>';
      if (!d.store) html += '<div class="notice" id="si-nostore">This computer does not know where the locked store is. The site holds real names and is written there, so it cannot be built or opened here until the store is confirmed (Settings).</div>';
      if (d.no_record) html += '<div class="notice" id="si-norecord">' + plural(d.no_record, 'interview was', 'interviews were') + ' anonymised before Qualcite 2 and ' + (d.no_record === 1 ? 'has' : 'have') + ' no record of what was replaced, so ' + (d.no_record === 1 ? 'its' : 'their') + ' real wording cannot be put back yet. Start the run (step 4) once: the record is written then.</div>';
      if (d.earlier && d.earlier.length) html += '<p class="small muted" id="si-old">Qualcite 1 built a site outside the locked store, with anonymised text: ' + d.earlier.map(function (f) { return '<code>' + esc(f) + '</code>'; }).join(', ') + '. It is no longer used or kept up to date; delete it yourself when you are ready.</p>';
      $('#b5').innerHTML = html;
      $('#si-open').disabled = !d.exists;
      $('#si-folder').disabled = !d.exists;
      $('#si-ph').innerHTML = d.placeholders ? '<div class="notice" id="si-todo">' + plural(d.placeholders, 'paragraph') + ' of the template still ' + (d.placeholders === 1 ? 'waits' : 'wait') +
        ' to be replaced with your own words (the ones in square brackets).</div>' : '';
      if (!siteFilled) {
        siteFilled = true;
        $('#si-title').value = d.text.title; $('#si-lede').value = d.text.lede; $('#si-ethics').value = d.text.ethics; $('#si-about').value = d.text.about;
      }
      var ob7 = $('#only-7'); if (ob7) ob7.textContent = Wt(d.exists ? 'step4.site.build-again.button' : 'step4.site.build.button');
      /* after codings have come back from an outside AI: the one follow-up there is */
      var ss = $('#side-site');
      if (ss) ss.innerHTML = d.exists && d.stale && st && st.route.code !== 'none' ? '<p class="small muted" id="side-stale">Imported codings show on the site the next time you open it. To rewrite the pages in its folder as well, build the site again: <button type="button" class="link" data-goto="sitepart">step 4, the <b>site</b> segment</button>.</p>' : '';
      if (st && R) now();
    }
    $('#si-open').onclick = function () {
      api(P('site/open'), {}).then(function () { toast('The site is opening in a window of its own'); }, function () {});
    };
    $('#si-save').onclick = function () {
      api(P('site/text'), { title: $('#si-title').value === S.sum.name ? '' : $('#si-title').value, lede: $('#si-lede').value, ethics: $('#si-ethics').value, about: $('#si-about').value })
        .then(function (d) { siteFilled = false; showSite(d); toast('Saved. It is written to the pages when the site is next built.'); });
    };
    $('#si-reset').onclick = function () {
      if (!confirm('Put Qualcite\'s template back in all four boxes? Your wording for this project\'s site will be discarded.')) return;
      api(P('site/text'), { reset: true }).then(function (d) { siteFilled = false; showSite(d); toast('The template is back'); });
    };
    $('#qi-check').onclick = function () {
      var path = $('#qi-path').value.trim();
      if (!path) return toast('Choose the .qdpx file first.', true);
      $('#qi-out').innerHTML = '<p class="muted small">Reading the file&hellip;</p>';
      api(P('qdpx/check'), { path: path }).then(function (r) { showCheck(r, path); }, function () { $('#qi-out').innerHTML = ''; });
    };

    /* ----- one reading of everything the page shows ----- */
    function load(keep) {
      return Promise.all([api(P('prep/status')), api(P('handover')), loadSummary()]).then(function (both) {
        if (!$('#st-1')) return;                         /* the page was left before the answer came */
        var kept = {};
        if (keep) $$('p.counts', main).forEach(function (p) { if (!p.hidden && p.id) kept[p.id] = [p.textContent, p.className]; });
        st = both[0]; R = both[1];
        draw();
        loadGate(); loadAns(); if (!bundleTimer) loadBundle();
        var oa = $('#opt-ans');                          /* a prompt written in Gatehouse since the page loaded is listed when the part is opened */
        if (oa && !oa.dataset.watched) { oa.dataset.watched = '1'; oa.addEventListener('toggle', function () { if (oa.open) loadAns(); }); }
        Object.keys(kept).forEach(function (id) { var p = document.getElementById(id); if (p) { p.hidden = false; p.textContent = kept[id][0]; p.className = kept[id][1]; } });
        return api(P('site/status'), null, true).then(showSite, function () {}).then(function () {
          /* the step to do next is the one that is open. 3.5.1 (Adam): never step 4, the run, which starts folded:
             not when it is next, and not to show what was made when nothing is left to do. */
          if (!opened) { opened = true; if (nowAt && nowAt !== 3 && nowAt !== 'sitepart' && nowAt !== 'site') goTo(nowAt, true); }
        });
      });
    }
    /* Gatehouse: a separate program. This page starts it, links to its own page, and stops it. */
    function drawGate(w) {
      if (!$('#bgate')) return;
      var el = $('#ss-gate');
      el.textContent = w.running ? 'started' : 'not started'; el.className = 'state' + (w.running ? ' done' : '');
      $('#bgate').innerHTML = w.running
        ? '<p class="small muted">Gatehouse is running for this project, as a separate program. Its page has the dialogue that writes prompts; its settings are on Qualcite\'s Settings page.</p>' +
          '<p><a class="btn" id="gate-open" href="http://localhost:' + w.port + '/" target="_blank" rel="noopener">' + W('gatehouse.open.button') + '</a> <button type="button" id="gate-stop" data-gate="stop">' + W('gatehouse.stop.button') + '</button></p>'
        : '<p class="small muted">A separate program for working out prompts with an outside AI. It can read this project\'s AI export and a folder of its own, and nothing else. On its page you hold a dialogue with an outside AI that ends in a prompt for your own AI.</p>' +
          '<p><button type="button" id="gate-start" data-gate="start">' + W('gatehouse.start.button') + '</button></p>';
    }
    function loadGate() { return api(P('gatehouse'), null, true).then(drawGate, function () {}); }
    /* A bundle for a co-researcher (3.4.0); its card is headed 'Export project as single package' since 3.5.3. The boxes are drawn once and never swept away; only the line
       of progress and the list of bundles are drawn again, every second while one is being written. */
    function sizeOf(b) { return b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : b >= 1e6 ? Math.round(b / 1e6) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB'; }
    var bundleTimer = null;
    /* 3.4.1 (Adam: "The writing of the bundle needs a progress tracker"): a bar of segments, as the run's,
       one for each stage: the pages, the recordings, the zip. Done green, the one in hand amber and filling.
       The recordings and the zip fill by the bytes copied, so one long video still moves. */
    var BUNDLE_STAGE = { pages: 'the pages', recordings: 'the recordings', zip: 'the zip' };
    function bundleBar(d) {
      return '<ol class="segs" id="bd-bar" aria-label="Writing the package: ' + esc(BUNDLE_STAGE[d.stages[d.stage]] || '') + '">' + d.stages.map(function (k, i) {
        var cls = i < d.stage ? 'done' : i > d.stage ? '' : d.error ? 'failed' : 'doing';
        var fill = i < d.stage ? 1 : i > d.stage ? 0 : d.error ? 1 : d.fill;
        return '<li class="' + cls + '"><span class="seg"><i style="width:' + Math.round(fill * 100) + '%"></i></span><span class="lab">' + esc(k) + '</span></li>';
      }).join('') + '</ol>';
    }
    function bundleLine(d) {
      var k = d.stages[d.stage], s = 'Writing the package: ' + esc(d.what);
      if ((k === 'recordings' || k === 'zip') && d.of_bytes) s += ', ' + sizeOf(d.bytes) + ' of ' + sizeOf(d.of_bytes) + ' (' + Math.round(100 * d.bytes / d.of_bytes) + '%)';
      return s + '. You can go on working meanwhile.';
    }
    function drawBundle(d) {
      if (!$('#bd-list')) return;
      var w = d.written || [];
      $('#ss-bundle').textContent = d.running ? 'writing' : w.length ? plural(w.length, 'package') + ' written' : '';
      $('#bd-write').disabled = !!d.running || !d.store;
      $('#bd-out').innerHTML = !d.store ? '<p class="small muted" id="bd-said">Qualcite does not know where this project\'s locked store is on this computer. Confirm it on the Settings page.</p>'
        : d.running ? bundleBar(d) + '<p class="counts" id="bd-said">' + bundleLine(d) + '</p>'
        : d.error ? (d.stages.length ? bundleBar(d) : '') + '<div class="error" id="bd-said">' + esc(d.error) + '</div>'
        : d.last ? '<div class="good" id="bd-said">The package is written: ' + plural(d.last.counts.interviews, 'interview') + ', ' + d.last.counts['with a recording'] + ' with a recording (' + d.last.counts.video + ' video, ' + d.last.counts.audio + ' audio only), ' + sizeOf(d.last.bytes) + '.' +
            (d.last.counts['without a recording'] ? ' ' + plural(d.last.counts['without a recording'], 'interview') + ' had no recording to copy.' : '') + '</div>' : '';
      $('#bd-list').innerHTML = w.length ? '<h3>' + W('package.written.heading') + '</h3><table class="plain" id="bd-table">' + w.map(function (b, i) {
        return '<tr><td>' + esc(when(b.made)) + '</td><td>For ' + esc(b.holders) + '<br><span class="small muted">Approval ' + esc(b.approval) + ' &middot; ' + plural(b.counts.interviews, 'interview') + ', ' + b.counts['with a recording'] + ' with a recording &middot; ' + sizeOf(b.bytes) +
          (b.zip ? (b.zip_there ? ' &middot; zip made' : ' &middot; zip no longer there') : '') + (b.folder_there ? '' : ' &middot; folder no longer there') + '</span></td>' +
          '<td><button type="button" data-bundle="' + i + '" data-what="folder"' + (b.folder_there ? '' : ' disabled') + '>' + W('package.written.folder.button') + '</button></td></tr>';
      }).join('') + '</table>' : '';
      clearTimeout(bundleTimer);
      bundleTimer = d.running ? setTimeout(function () { if ($('#bd-list')) loadBundle(); }, 1000) : null;
    }
    function loadBundle() { return api(P('bundle/status'), null, true).then(drawBundle, function () {}); }
    /* Answers from your AI (Gatehouse, step 3): the kept prompts and the codebook's copies, read from the
       project's files. Only the list and the result are drawn again; what is pasted is never swept away. */
    var KIND_NAMES = { themes: 'Theme development', question: 'A question of the data', codebook: 'Reorganising the codebook', coding: 'Improving the coding prompt' };
    function whenStamp(st) { return st.slice(6, 8).replace(/^0/, '') + ' ' + ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][Number(st.slice(4, 6)) - 1] + ' ' + st.slice(0, 4) + ', ' + st.slice(9, 11) + ':' + st.slice(11, 13); }
    function drawAns(d) {
      if (!$('#ans-prompt')) return;
      var keep = $('#ans-prompt').value;
      $('#ans-prompt').innerHTML = d.prompts.length ? d.prompts.map(function (p) {
        var v = p.dialogue + '|' + p.stamp;
        return '<option value="' + esc(v) + '"' + (v === keep ? ' selected' : '') + '>' + esc(whenStamp(p.stamp)) + ': ' + esc(KIND_NAMES[p.kind] || p.kind) +
          (p.edited ? ', edited' : '') + (p.answers ? ' (' + p.answers + ' answer' + (p.answers === 1 ? '' : 's') + ' kept)' : '') + '</option>';
      }).join('') : '<option value="">No prompt is kept yet. Write one in Gatehouse.</option>';
      $('#ans-read').disabled = !d.prompts.length;
      $('#ss-ans').textContent = d.prompts.length ? d.prompts.length + ' prompt' + (d.prompts.length === 1 ? '' : 's') + ' kept' : 'none yet';
      $('#ss-rb').textContent = d.copies.length ? d.copies.length + ' cop' + (d.copies.length === 1 ? 'y' : 'ies') : 'none yet';
      $('#rb-list').innerHTML = d.copies.length ? '<table class="plain" id="rb-table">' + d.copies.map(function (c) {
        return '<tr><td>' + esc(whenStamp(c.name)) + '</td><td>' + esc(c.why) + '<br><span class="small muted">' + c.codes + ' codes, ' + c.codings + ' codings</span></td>' +
          '<td><button type="button" data-rb="' + esc(c.name) + '">' + W('outside.roll-back.restore.button') + '</button></td></tr>';
      }).join('') + '</table>' : '<p class="small muted" id="rb-none">No copies yet. One is kept each time codebook changes are pasted.</p>';
    }
    function loadAns() { return api(P('answers'), null, true).then(drawAns, function () {}); }
    function ansSaid(r) {
      if (r.form === 'themes') return 'Kept: ' + r.entries + ' (' + r.themes + ' theme' + (r.themes === 1 ? '' : 's') + ', ' + r.memos + ' memo' + (r.memos === 1 ? '' : 's') + ', ' + r.notes + ' note' + (r.notes === 1 ? '' : 's') + '), citing ' + r.passages + ' passage' + (r.passages === 1 ? '' : 's') + '. The words quoted are not checked: check them against the interviews. They appear on the Themes page when the site is next built.';
      if (r.form === 'codebook') return 'Applied: ' + r.changes + ' change' + (r.changes === 1 ? '' : 's') + ' (' + ['new', 'rename', 'describe', 'move', 'merge'].map(function (k) { return r['made ' + k] + ' ' + k; }).join(', ') + '). Codings before ' + r['codings before'] + ', after ' + r['codings after'] +
        (r.joined ? ' (' + r.joined + ' passage' + (r.joined === 1 ? ' was' : 's were') + ' coded to both merged codes and now ' + (r.joined === 1 ? 'has' : 'have') + ' one coding, with both notes)' : '') + '. A copy of the codebook as it was is kept: see Roll back the codebook.';
      return 'Imported: ' + r.added + ' coding' + (r.added === 1 ? '' : 's') + ' added, ' + r.duplicates + ' already there, ' + r.failures + ' not placed.' + (r.failures_listed && r.failures_listed.length ? ' ' + r.failures_listed.join('; ') : '');
    }
    function say(n, r, line) {
      var pc = $('#sc-' + n), pre = $('#so-' + n);
      if (pc) { pc.hidden = !line; pc.textContent = (r.ok === false ? 'Not finished. ' : '') + line; pc.className = 'counts' + (r.ok === false ? ' bad' : ''); }
      printed(n, r.out, r.ok === false);
    }
    function goTo(n, quiet) {
      var named = { store: 'wf-store', side: 'st-side', gate: 'st-gate', bundle: 'st-bundle', site: 'st-3', report: 'st-3', sitepart: 'st-3' };
      var id = named[n] || (String(n).length > 1 ? 'job-' + String(n).slice(1) : 'st-' + n), e = document.getElementById(id);
      if (!e) return;
      if (FACTORY && !quiet) fpShow(e.closest('.card.wf'));      /* the page's own opening of the next step shows nothing */
      if ((n === 'sitepart' || n === 'site') && selPart !== 7) selectPart(7);            /* the site is built by itself from its segment of the bar */
      if (n === 'report' && selPart !== 'all') selectPart('all');      /* the button asked for is in the closed part */
      foldOpen(e);
      for (var d = e.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true;
      if (quiet) return;
      e.scrollIntoView({ block: 'start', behavior: 'smooth' });
      e.classList.remove('flash'); void e.offsetWidth; e.classList.add('flash');
    }
    var stepOf = { sort: 0, scan: 1, build: 2, check: 2, add: 2, apply: 3, finish: '4c', 'ai-export': '4d' };
    main.onchange = function (e) {
      if (e.target.id === 'up-files') { addFiles(e.target.files); return; }
      var sb = e.target.closest('#pg input[data-sub]');
      if (sb && st) {
        var sid = sb.closest('tr').dataset.row, val = sb.value.replace(/\s+/g, ' ').trim();
        var was = st.suggestions.rows.filter(function (r) { return r.id === sid; })[0];
        clearTimeout(sugTimers[sid]); delete sugTimers[sid];
        if (was && val && val !== was.substitution && st.locked_known) sugTimers[sid] = setTimeout(function () { sugEdit(sid, val); }, 350);
        return;
      }
      var c = e.target.closest('[data-route]');
      if (!c || !st) return;
      var route = {}; route[c.dataset.route] = c.value;
      api(P('prep/set'), { route: route }).then(function () { return load(true); }).catch(function () { load(true); });
    };
    main.onkeydown = function (e) {              /* a segment of the bar answers to the keyboard as a button does */
      var li = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('#run-parts li[data-part]');
      if (li) { e.preventDefault(); selectPart(li.dataset.part === 'all' ? 'all' : +li.dataset.part); return; }
      /* 3.6.4: a station or a dock of the factory picture answers to the keyboard as the segment does */
      var fp = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('#fp-svg [role="button"]');
      if (fp) { e.preventDefault(); fp.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
    };
    main.onclick = function (e) {
      /* 3.6.7: a station of the factory picture shows its card alone under the picture; a click on the same station
         again closes it. A machine of the run shows step 4's card with its part's panel open. */
      var fs = FACTORY && e.target.closest && e.target.closest('#fp-svg [role="button"]');
      /* 3.6.12: the part of a station drawn behind the belt (all of a workbench, steps 2 and 3) answers as its station */
      var fb = FACTORY && !fs && e.target.closest && e.target.closest('#fp-svg .fp-back');
      if (fb) fs = document.getElementById(fb.id.replace('fp-b-', 'fp-'));
      if (fs) { if (REPLACE) fpClick(fs); else fpClickBoth(fs); return; }
      var go = e.target.closest('[data-goto]');
      if (go) { goTo(go.dataset.goto); return; }
      if (e.target.closest('#up-go')) { $('#up-files').click(); return; }      /* the browser's own box for choosing files */
      var pt = e.target.closest('[data-part]');
      if (pt) { selectPart(pt.dataset.part === 'shut' || pt.dataset.part === 'all' ? pt.dataset.part : +pt.dataset.part); return; }
      var ob = e.target.closest('[data-only]');
      if (ob) {
        var slow = { mishearings: 1, tidy: 1 }[ob.dataset.only];
        (slow ? ask(W('step4.part-alone.question-title'), W('step4.part-alone.question'), W('step4.part-alone.button')) : Promise.resolve(true)).then(function (go) {
          if (!go) return;
          ob.disabled = true;
          api(P('prep/run'), { action: 'start', only: ob.dataset.only }).then(function (r) { st.run = r; draw(); }, function () { ob.disabled = false; });
        });
        return;
      }
      if (e.target.closest('[data-reload]')) { load(true).then(function () { toast('Counted'); }); return; }
      var rm = e.target.closest('[data-rmsrc]');
      if (rm) {
        if (!confirm('Remove this interview and its codings from the project? This cannot be undone.')) return;
        api(P('source/remove'), { id: rm.dataset.rmsrc }).then(function () { return load(true); });
        return;
      }
      var o = e.target.closest('[data-open]');
      if (o) {
        api(P('prep/open'), { what: o.dataset.open }).then(function (r) {
          toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders and workbooks for you on Windows.', !r.opened);
        }, function () {});
        return;
      }
      if (e.target.closest('#ai-im')) {
        var ib = e.target.closest('#ai-im');
        ib.disabled = true;
        api(P('ai/import'), { user: $('#ai-user').value.trim() }).then(function (r) {
          var html = '<p id="ai-done"><b>' + r.added + '</b> codings added, ' + r.duplicates + ' already present, <b>' + r.failures.length + '</b> not placed.</p>' +
            (r.failures.length ? '<pre class="out">' + esc(r.failures.join('\n')) + '</pre>' : '') +
            ((r.unused || []).length ? '<p class="small muted">Codes in the file\'s codebook that no coding uses: ' + esc(r.unused.join('; ')) + '</p>' : '') +
            '<table><tr><th>Code</th><th class="num">Codings</th><th class="num">Interviews</th></tr>' + r.codes.map(function (c) {
              return '<tr><td>' + esc(c.code) + '</td><td class="num">' + c.codings + '</td><td class="num">' + c.sources + ' of ' + r.n_sources + '</td></tr>';
            }).join('') + '</table>';
          return load(true).then(function () { if ($('#ai-imo')) $('#ai-imo').innerHTML = html; });
        }, function () { ib.disabled = false; });
        return;
      }
      var sga = e.target.closest('[data-sugall]');
      if (sga) {
        var shown = $$('#pg tr[data-row]').map(function (tr) { return { id: tr.dataset.row, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value }; });
        var nAll = st.suggestions.rows.filter(function (r) { return r.bulk; }).length, nStay = st.suggestions.rows.length - nAll, lbl = sga.textContent;
        if (!confirm('Accept ' + nAll + ' of the suggestions still on the list?\n\nEach is added to the table with the sheet and replacement shown in its row. Reject the ones you do not want first.' + (nStay ? '\n\n' + nStay + ' will stay on the list, because ' + (nStay === 1 ? 'it cannot' : 'they cannot') + ' go into the table as ' + (nStay === 1 ? 'it stands' : 'they stand') + '.' : '') + '' )) return;
        Object.keys(sugTimers).forEach(function (k) { clearTimeout(sugTimers[k]); delete sugTimers[k]; });
        sga.disabled = true; sga.textContent = Wt('common.working.button');
        api(P('prep/suggest'), { action: 'accept-all', rows: shown }).then(function (r) {
          return load(true).then(function () {
            var pc = $('#sc-2'), done = r.counts['added to the table'] + r.counts['already in the table'];
            pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
            pc.textContent = (r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + (done ? '  ·  Run step 4 again.' : '');
            printed(2, r.out, true);
            sugSay((r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + ((r.out || '').trim() ? '. The reasons are at the top of step 3, under its buttons.' : ''), r.ok === false);
          });
        }).catch(function () { sga.disabled = false; sga.textContent = lbl; });
        return;
      }
      var sgt = e.target.closest('[data-sugintable]');
      if (sgt) {
        var nT = (st.suggestions.stay || {}).table;
        if (!confirm('Reject the ' + plural(nT, 'suggestion') + ' that are already in the table with a different replacement?\n\nThe table is not changed. These rows will not be suggested again.')) return;
        sgt.disabled = true;
        api(P('prep/suggest'), { action: 'reject-in-table', rows: $$('#pg tr[data-row]').map(function (tr) { return { id: tr.dataset.row, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value }; }) }).then(function (r) {
          return load(true).then(function () { sugSay(counts(r.counts)); });
        }).catch(function () { sgt.disabled = false; });
        return;
      }
      var rb = e.target.closest('[data-run]');
      if (rb) {
        (rb.dataset.run === 'start' ? ask(W('step4.begin.question-title'), W('step4.begin.question'), W('step4.begin.button')) : Promise.resolve(true)).then(function (go) {
          if (!go) return;
          rb.disabled = true;
          api(P('prep/run'), { action: rb.dataset.run }).then(function (r) { st.run = r; draw(); }, function () { rb.disabled = false; });
        });
        return;
      }
      if (e.target.id === 'ans-read') {
        var pv = ($('#ans-prompt').value || '').split('|'), rb0 = e.target;
        rb0.disabled = true;
        api(P('answers/read'), { dialogue: pv[0], stamp: pv[1], text: $('#ans-text').value }, true).then(function (r) {
          rb0.disabled = false; $('#ans-text').value = '';
          $('#ans-out').innerHTML = '<div class="good" id="ans-said">' + esc(ansSaid(r)) + '</div>';
          drawAns(r);
        }, function (err) {
          rb0.disabled = false;
          $('#ans-out').innerHTML = '<div class="error" id="ans-said">' + esc(err.message) + ' Nothing was changed or kept.</div>';
        });
        return;
      }
      var rbb = e.target.closest('[data-rb]');
      if (rbb) {
        rbb.disabled = true;
        api(P('answers/rollback'), { name: rbb.dataset.rb }, true).then(function (r) {
          $('#ans-out').innerHTML = '<div class="good" id="ans-said">' + esc('Restored the copy of ' + whenStamp(r.restored) + ': ' + r.codes + ' codes, ' + r.codings + ' codings, of which ' + r['carried over'] +
            ' made since the copy were carried over' + (r['not carried (their code is not in the copy)'] ? ', and ' + r['not carried (their code is not in the copy)'] + ' were not, because their code is not in the copy' : '') +
            '. The codebook as it was a moment ago is kept as a copy too, at the top of the list.') + '</div>';
          loadAns();
        }, function (err) { rbb.disabled = false; $('#ans-out').innerHTML = '<div class="error" id="ans-said">' + esc(err.message) + '</div>'; });
        return;
      }
      if (e.target.closest('#bd-write')) {
        var bw = $('#bd-write');
        bw.disabled = true;
        api(P('bundle/write'), { holders: $('#bd-holders').value, folder: $('#bd-folder').value, zip: $('#bd-zip').checked }, true)
          .then(drawBundle, function (err) { bw.disabled = false; $('#bd-out').innerHTML = '<div class="error" id="bd-said">' + esc(err.message) + '</div>'; });
        return;
      }
      var bo = e.target.closest('[data-bundle]');
      if (bo) {
        api(P('bundle/open'), { n: Number(bo.dataset.bundle), what: bo.dataset.what }, true).then(function () {}, function (err) { toast(err.message, true); });
        return;
      }
      var sb = e.target.closest('[data-gate]');
      if (sb) {
        sb.disabled = true; $('#gate-err').hidden = true;
        api(P('gatehouse/' + sb.dataset.gate), {}, true).then(drawGate, function (err) { sb.disabled = false; $('#gate-err').hidden = false; $('#gate-err').textContent = err.message; });
        return;
      }
      var lb = e.target.closest('[data-look]');
      if (lb) {
        lb.disabled = true;
        api(P('prep/look'), { action: lb.dataset.look }).then(function (r) { st.look = r; draw(); }, function () { lb.disabled = false; });
        return;
      }
      var db = e.target.closest('[data-draft]');
      if (db) {
        if (db.dataset.draft === 'start' && !confirm('Have the local model read the transcripts?\n\nIt takes a few minutes for each interview and can be stopped. Its suggestions appear in step 3. Nothing enters the table until you accept it, and nothing leaves this computer.')) return;
        db.disabled = true;
        api(P('prep/draft'), { action: db.dataset.draft }).then(function (r) { st.draft = r; db.disabled = false; db.dataset.draft = r.running ? 'stop' : 'start'; db.textContent = Wt(r.running ? 'step2.local-model.stop.button' : 'step2.local-model.start.button'); drawDraft(); now(); }, function () { db.disabled = false; });
        return;
      }
      var mb = e.target.closest('[data-made]');
      if (mb) {
        var mtr = mb.closest('tr'), what = mb.dataset.made, mid = mtr ? mtr.dataset.maderow : (mb.dataset.id || '');
        if (what === 'review-all' && !confirm('Mark every row on this list as reviewed?\n\nOnly do this if you have read each one. They all stay in the table.')) return;
        /* Reviewed and Remove take the row off the screen at once and are sent to the table behind the
           scenes, one after another, so the next row can be judged without waiting for the last. */
        var gone = null, at = -1;
        if (what === 'review' || what === 'remove') {
          at = st.made.findIndex(function (r) { return r.id === mid; });
          if (at < 0) return;
          gone = st.made.splice(at, 1)[0];
          st.unreviewed = st.made.length;
        } else mb.disabled = true;
        madeBusy += 1; drawMade(); now();
        madeQ = madeQ.then(function () { return api(P('prep/made'), { id: mid, action: what }); }).then(function (r) {
          if (r.ok === false) { var why = new Error(reason(r.out)); why.said = true; throw why; }
          st.undo = r.undo; if (r.made) st.made = r.made;
          st.unreviewed = r.made ? r.unreviewed : st.made.length;
        }).catch(function (err) {
          if (gone) { st.made.splice(Math.min(at, st.made.length), 0, gone); st.unreviewed = st.made.length; }
          toast((gone ? '"' + gone.term + '" was not changed and is back on the list. ' : 'Not done. ') + reason(err && err.message), true);
        }).then(function () { madeBusy -= 1; drawMade(); drawReport(); now(); });
        return;
      }
      var hb = e.target.closest('[data-held]');
      if (hb) {
        var htr = hb.closest('tr');
        hb.disabled = true;
        api(P('prep/held'), { id: htr.dataset.heldrow, action: hb.dataset.held, sheet: $('select', htr).value, substitution: $('input[data-heldsub]', htr).value }).then(function (r) {
          return load(true).then(function () {
            var pc = $('#sc-2'), c = r.counts || {};
            pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
            pc.textContent = r.ok === false ? 'Not added. The message below says why.'
              : hb.dataset.held === 'ignore' ? 'The correction stays on the site only.'
              : (hb.dataset.held === 'replace' ? 'Added to the table. Run step 4 again when you have decided the rest. ' : 'Kept as an ordinary word. ') +
                (c['corrections now in the project'] ? plural(c['corrections now in the project'], 'correction is', 'corrections are') + ' now in the anonymised project.' : 'The correction is still held: another word in it waits.');
            printed(2, r.out, r.ok === false);
            toast(r.ok === false ? 'Not added' : 'Done', r.ok === false);
          });
        }).catch(function () { hb.disabled = false; });
        return;
      }
      var sgb = e.target.closest('[data-sug]');
      if (sgb) {
        if (sgb.dataset.sug === 'undo') {
          sgb.disabled = true; sugBusy += 1; sugExtras();
          sugQ = sugQ.then(function () { return api(P('prep/suggest'), { id: sgb.dataset.id, action: 'undo' }); }).then(function (r) {
            st.suggestions = r.suggestions;
            if (r.ok === false) sugSay('Not undone. ' + ((r.out || '').trim().split('\n')[0] || ''), true);
          }).catch(function () {}).then(function () { sugBusy -= 1; drawSug(); now(); });
          return;
        }
        var tr = sgb.closest('tr');
        var body = { id: sgb.dataset.id, action: sgb.dataset.sug, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value, quick: true };
        clearTimeout(sugTimers[body.id]); delete sugTimers[body.id];
        /* The row leaves the screen at once; the decision is written behind the scenes, one after
           another. Only that row is taken out of the page, so what is typed in other rows stays. */
        var rows = st.suggestions.rows, at = rows.findIndex(function (r) { return r.id === body.id; });
        if (at < 0) return;
        var gone = rows[at];
        gone.sheet = body.sheet; gone.substitution = body.substitution;
        var out = function () { var i = rows.indexOf(gone); if (i >= 0) rows.splice(i, 1); var t = $('#pg tr[data-row="' + body.id + '"]'); if (t) t.remove(); sugExtras(); now(); };
        var home = function () { if (rows.indexOf(gone) < 0) rows.splice(Math.min(at, rows.length), 0, gone); drawSug(); now(); };
        (function send() {
          out(); sugBusy += 1; sugExtras();
          sugQ = sugQ.then(function () { return api(P('prep/suggest'), body); }).then(function (r) {
            sugBusy -= 1;
            if (r.need) {            /* only you can answer: one person or two; an ordinary word */
              home();
              var q = r.need === 'same_person' ? r.text + '\n\nAre they the same person?\n\nOK: yes, accept this row with that replacement.\nCancel: leave it, so that you can change the replacement.'
                : r.text + '\n\nAccept it all the same?';
              if (confirm(q)) { body[r.need] = true; send(); }
              return;
            }
            if (r.ok === false) { home(); sugSay('Not added. ' + ((r.out || '').trim().split('\n')[0] || 'The table could not be changed. If it is open in Excel, close Excel and try again.') + ' The row is back on the list.', true); return; }
            st.suggestions.undo = r.undo || [];
            if (!r.rejected) st.suggestions.accepted = (st.suggestions.accepted || 0) + 1;
            if (!rows.length) drawSug(); else sugExtras();
            now();
          }, function () { sugBusy -= 1; home(); });
        })();
        return;
      }
      var b = e.target.closest('[data-act]');
      if (!b) return;
      var act = b.dataset.act, body2 = {};
      if (act === 'add') body2 = { sheet: $('#pa-sheet').value, term: $('#pa-term').value, substitution: $('#pa-sub').value, form: $('#pa-form').value };
      var label = b.textContent;
      b.disabled = true; b.textContent = Wt('common.working.button');
      if (FP_BUSY[act] !== undefined) { fpBusy = FP_BUSY[act]; drawFactory(); }
      api(P(act === 'ai-export' ? 'ai/export' : 'prep/' + act), body2).then(function (r) {
        var n = stepOf[act], line = counts(r.counts);
        if (act === 'ai-export') line = 'Written to the folder ' + r.folder + ' in the project folder: ' + plural(r.sources, 'interview') + ', ' + plural(r.codes, 'code') + ' in the codebook' +
          (r.not_built_yet ? '; ' + r.not_built_yet + ' left out, not yet built into the project (step 4)' : '') +
          (r.names_replaced ? '. ' + plural(r.names_replaced, 'code name, description or note') + ' held a name from your table, now replaced as in the interviews (the codebook as it was is kept in the locked store, folder backups)' : '') +
          (r.second_look && r.second_look.copies ? '. The optional check by the local model: ' + (r.second_look.checked === r.second_look.copies ? 'taken for every copy' : r.second_look.checked ? 'taken for ' + r.second_look.checked + ' of ' + r.second_look.copies + ' copies' : 'not taken') : '');
        if (act !== 'ai-export' && r.sources) line += (line ? '\n' : '') + 'In the project: ' + counts(r.sources) + '  ·  with no group: ' + (r.no_group || 0) + (r.not_identified ? '  ·  of which not matched to a participant: ' + r.not_identified : '');
        if (r.recordings) line += (line ? '\n' : '') + 'Recordings: ' + counts(r.recordings);
        return load(true).then(function () {
          if (FP_BUSY[act] !== undefined) { fpBusy = null; drawFactory(); }
          say(n, r, line);
          if (act === 'add' && r.ok) { $('#pa-term').value = ''; $('#pa-sub').value = ''; $('#pa-form').value = ''; }
          if (b.isConnected) { b.disabled = false; b.textContent = label; }
        });
      }).catch(function (err) {
        if (FP_BUSY[act] !== undefined) { fpBusy = null; drawFactory(); }
        b.disabled = false; b.textContent = label;
        /* why the export was not written stays on the page, beside its button, until it is tried again */
        var o = $('#ex-out');
        if (act === 'ai-export' && o && err && err.message) o.innerHTML = '<div class="notice" id="ex-why">' + esc(err.message) + ' <button type="button" class="link" data-goto="2">' + W('common.go-step3.button') + '</button></div>';
      });
    };
    /* The page opens as a list of steps, each one line. When the project has been read, the step
       the Now line names is opened. Nothing of this is remembered: it is the same every time. */
    foldDress(); foldStore();
    $$('#main .foldable').forEach(function (c) { foldSet(c, true); });
    /* Until the first answer comes: say that the project is being read. It is replaced by the line
       "Now: ..." when everything the page shows has arrived. */
    $('#wf-now').innerHTML = '<div class="now loading" id="wf-loading" role="status"><span class="spin" aria-hidden="true"></span> <b>Loading the project\u2026</b> <span class="small muted">A large study can take a minute the first time.</span></div>';
    load(false).catch(function () {
      var w = $('#wf-loading');
      if (w) w.innerHTML = '<b>The project could not be loaded.</b> <span class="small">The message at the bottom of the page says why. Reload the page (F5) to try again.</span>';
    });
  }

  /* 6.5.0 (Adam, 2026-12-24): the link Check latest version; on the Projects page since 6.6.0, before that the first entry on the Settings page.
     The first press has Qualcite's updater (a program apart) ask GitHub which version is the latest published; where a
     newer one is, the link reads Update available and the second press installs it: Qualcite closes and opens again.
     Nothing is asked of GitHub until the link is pressed. The page sends nothing with either press: no version, no
     address, no path. What the page shows is drawn from where the update stands (GET /api/update, which asks nobody). */
  var UPD_STEPS = { ask: 'projects.update.step.ask.label', download: 'projects.update.step.download.label', verify: 'projects.update.step.verify.label',
                    unpack: 'projects.update.step.unpack.label', git: 'projects.update.step.git.label', closing: 'projects.update.step.closing.label' };
  var updTimer = null, updLatest = '';
  function updWhen(iso) { var d = new Date(iso); return isNaN(d) ? esc(iso) : d.toLocaleDateString('en-AU', { day: 'numeric', month: 'long', year: 'numeric' }); }
  function drawUpdate(u, asking) {
    var go = $('#upd-go'), line = $('#upd-info'), more = $('#upd-more');
    if (!go) return;
    var f = u.found, fill = { have: esc(u.have), latest: esc(f ? f.latest : updLatest) }, html = '';
    S.version = u.have;
    if (f) updLatest = f.latest;
    go.disabled = false; go.dataset.act = 'check';
    if (asking) {                                        /* after a press, while asking */
      go.textContent = Wt('projects.update.checking.button'); go.disabled = true; line.innerHTML = '';
    } else if (u.state !== 'idle') {                     /* after the second press */
      go.textContent = Wt('projects.update.updating.button'); go.disabled = true;
      line.innerHTML = W(UPD_STEPS[u.step] || UPD_STEPS.ask, fill) + (u.step === 'download' && u.of ? ' ' + Math.min(100, Math.round(100 * u.done / u.of)) + '%' : '');
    } else if (u.error) {                                /* the update was not made */
      go.textContent = Wt('projects.update.check.button');
      line.innerHTML = W('projects.update.in-use.label', fill);
      html = '<div class="error" id="upd-err">' + W('projects.update.failed.label') + ' ' + esc(u.error) + '</div>';
    } else if (u.could_not) {                            /* GitHub could not be reached */
      go.textContent = Wt('projects.update.check.button');
      line.innerHTML = W('projects.update.in-use.label', fill);
      html = '<div class="notice" id="upd-not">' + W('projects.update.could-not.label') + ' <span class="small">' + esc(u.could_not) + '</span></div>';
    } else if (f && f.newer) {                           /* a newer version is published */
      go.textContent = Wt('projects.update.available.button'); go.dataset.act = 'go';
      line.innerHTML = W('projects.update.newer.label', fill) + ' <a id="upd-notes" href="' + esc(f.notes) + '" target="_blank" rel="noopener noreferrer">' + W('projects.update.changed.label') + '</a>';
      html = '<p id="upd-again">' + W('projects.update.again.label') + '</p>';
    } else if (f) {                                      /* this is the latest version */
      go.textContent = Wt('projects.update.check.button');
      line.innerHTML = '<span id="upd-latest">' + W('projects.update.latest.label', fill) + '</span>';
    } else {                                             /* nothing asked yet */
      go.textContent = Wt('projects.update.check.button');
      line.innerHTML = W('projects.update.in-use.label', fill);
    }
    /* how the last update on this computer went, until another has been asked about */
    var L = u.last;
    if (L && !asking && u.state === 'idle' && !u.error && !(f && f.newer)) {
      var lf = { have: esc(u.have), latest: esc(L.to), from: esc(L.from), when: updWhen(L.when), where: '<code>' + esc(L.kept) + '</code>' };
      if (L.ok && L.to === u.have) {
        html += '<p class="small muted" id="upd-last">' + W('projects.update.last-ok.label', lf) + (L.kept ? ' ' + W('projects.update.last-kept.label', lf) : '') + '</p>';
        var words = L.edited.filter(function (x) { return /(wording|help)\.txt$/.test(x); }).map(function (x) { return x.split('/').pop(); });
        if (words.length) html += '<div class="notice" id="upd-edited">' + W('projects.update.last-edited.label', { n: words.map(function (x) { return '<code>' + esc(x) + '</code>'; }).join(' and '), where: lf.where }) + '</div>';
        if (L.needs.length) html += '<div class="notice" id="upd-needs">' + W('projects.update.last-needs.label', { n: esc(L.needs.join('; ')) }) + '</div>';
      } else if (!L.ok && L.from === u.have) {
        html += '<div class="notice" id="upd-last">' + W('projects.update.last-failed.label', lf) + ' ' + esc(L.why) + '</div>';
      }
    }
    more.innerHTML = html;
  }
  function updateWatch() {                               /* while an update is made ready: once a second, until Qualcite closes */
    clearInterval(updTimer);
    updTimer = setInterval(function () {
      if (!$('#upd-go')) { clearInterval(updTimer); return; }
      api('/api/update', undefined, true).then(function (u) {
        drawUpdate(u);
        if (u.state === 'idle') clearInterval(updTimer);
      }, function () {                                   /* Qualcite has closed: what the page last said stays */
        clearInterval(updTimer);
        drawUpdate({ have: S.version, state: 'closing', step: 'closing', found: null, last: null });
      });
    }, 1000);
  }
  function updateLink() {
    clearInterval(updTimer);
    api('/api/update', undefined, true).then(function (u) { drawUpdate(u); if (u.state !== 'idle') updateWatch(); }, function () {});
    $('#upd-go').onclick = function () {
      var go = $('#upd-go');
      if (go.disabled) return;
      if (go.dataset.act === 'go') {                     /* the second press: no question is asked; the sentence beside it says what happens */
        drawUpdate({ have: S.version, state: 'fetching', step: 'ask', found: null, last: null });
        api('/api/update/go', {}, true).then(function (u) { drawUpdate(u); updateWatch(); },
          function (e) { drawUpdate({ have: S.version, state: 'idle', error: e.message, found: null, last: null }); });
        return;
      }
      drawUpdate({ have: S.version, state: 'idle', found: null, last: null }, true);
      api('/api/update/check', {}, true).then(function (u) { drawUpdate(u); },
        function (e) { drawUpdate({ have: S.version, state: 'idle', could_not: e.message, found: null, last: null }); });
    };
  }

  function settings() {
    chrome('settings');
    var s = S.sum, groups = s.groups.map(function (g) { return { code: g.code, label: g.label, set: g.set }; });
    main.innerHTML = '<h1>' + W('settings.heading') + '</h1>' +
      /* 6.6.0 (Adam): the link that looks for a newer version is on the Projects page; a line here says so */
      '<p class="small muted" id="upd-moved">' + W('settings.update-moved.label') + '</p>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">' + W('settings.project.heading') + info('se-i-proj', 'settings.project') + '</h2>' +
      '<label>Project name</label><input type="text" id="st-name" value="' + esc(s.name) + '">' +
      '<label for="st-approval">' + W('settings.project.approval.label') + info('se-i-approval', 'package.approval') + '</label><input type="text" id="st-approval" maxlength="300" value="' + esc(s.approval || '') + '" placeholder="' + esc(W('settings.project.approval.example.label')) + '">' +
      '<label>Your name as coder (recorded on each passage you code)</label><input type="text" id="st-coder" value="' + esc(s.coder) + '">' +
      '<label>Researcher speaker labels, separated by commas (besides [Researcher 1], Interviewer, Moderator)</label>' +
      '<input type="text" id="st-res" value="' + esc(s.researchers.join(', ')) + '">' +
      '<label>Name Claude\'s codings are recorded under' + info('se-i-aiuser', 'settings.claude-name') + '</label><input type="text" id="st-aiuser" value="' + esc(s.ai_user) + '">' +
      '<div class="notice" id="st-same" hidden>This is the same as your name as coder, so Claude\'s codings will not be told apart from your own, here or in NVivo.</div>' +
      '<label>Name of the AI you use by copy and paste' + info('se-i-paste', 'settings.paste-ai') + '</label><input type="text" id="st-paste" value="' + esc(s.paste_ai) + '">' +
      '<label>Its web address, if you want a link to it on the Workflow page (leave empty for none)</label><input type="text" id="st-pasteurl" value="' + esc(s.paste_url) + '">' +
      '<div class="error" id="st-err" hidden></div>' +
      '<p><button class="primary" id="st-go">' + W('settings.project.save.button') + '</button></p>' +
      '<p class="small muted" style="margin-bottom:0">Project folder: ' + esc(s.folder) + '<br>A copy of the project file is kept in its <code>backups</code> folder each time Qualcite opens it.</p></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">' + W('settings.groups.heading') + info('se-i-groups', 'settings.groups') + '</h2>' +
      '<table class="groups" id="sg"></table><p><button type="button" id="sg-add">' + W('groups.add.button') + '</button> <button class="primary" id="sg-save">' + W('settings.groups.save.button') + '</button></p>' +
      '<div class="error" id="sg-err" hidden></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">' + W('settings.locked-store.heading') + info('se-i-locked', 'settings.locked-store') + '</h2><div id="sl"></div></div>' +
      /* 3.6.3: how the Workflow page shows where things stand. A setting of this computer, for every project. */
      '<div class="card" style="max-width:760px" id="sd-card"><h2 style="margin-top:0">' + W('settings.display.heading') + info('se-i-display', 'settings.display') + '</h2>' +
      '<p class="small muted">' + W('settings.display.sub-heading') + '</p>' +
      '<div id="sd-choice" role="radiogroup">' + [['words', 'settings.display.words.label'], ['factory', 'settings.display.factory.label'], ['both', 'settings.display.both.label']].map(function (o) {
        return '<label class="check"><input type="radio" name="sd-display" value="' + o[0] + '"' + (S.display === o[0] ? ' checked' : '') + '> ' + W(o[1]) + '</label>';
      }).join('') + '</div><div class="error" id="sd-err" hidden style="margin-top:10px"></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">' + W('settings.local-model.heading') + info('se-i-model', 'settings.local-model') + '</h2><div id="sm"><p class="small muted wait"><span class="spin" aria-hidden="true"></span> Asking the model server...</p></div></div>' +
      '<div class="card" style="max-width:760px" id="sgh-card"><h2 style="margin-top:0">' + GATE_ICON + W('settings.gatehouse.heading') + info('se-i-gate', 'settings.gatehouse') + '</h2><div id="sgh"><p class="small muted wait"><span class="spin" aria-hidden="true"></span> Asking Gatehouse...</p></div></div>' +
      infoDialog('se-i-gate', 'settings.gatehouse') +
      infoDialog('se-i-display', 'settings.display') +
      infoDialog('se-i-model', 'settings.local-model') +
      infoDialog('se-i-modeltest', 'settings.local-model.test') +
      infoDialog('se-i-proj', 'settings.project') +
      infoDialog('se-i-approval', 'package.approval') +
      infoDialog('se-i-aiuser', 'settings.claude-name') +
      infoDialog('se-i-paste', 'settings.paste-ai') +
      infoDialog('se-i-groups', 'settings.groups') +
      infoDialog('se-i-locked', 'settings.locked-store');
    $('#st-go').onclick = function () {
      $('#st-err').hidden = true;
      api(P('settings'), { name: $('#st-name').value, approval: $('#st-approval').value, coder: $('#st-coder').value, researchers: $('#st-res').value.split(','), paste_ai: $('#st-paste').value,
                          paste_url: $('#st-pasteurl').value, ai_user: $('#st-aiuser').value })
        .then(loadSummary).then(function () { toast('Saved'); chrome('settings'); same(); }, function (e) { $('#st-err').hidden = false; $('#st-err').textContent = e.message; });
    };
    function same() {
      var a = $('#st-aiuser').value.trim().replace(/\s+/g, ' ').toLowerCase(), c = $('#st-coder').value.trim().replace(/\s+/g, ' ').toLowerCase();
      $('#st-same').hidden = !a || a !== c;
    }
    $('#st-aiuser').oninput = same; $('#st-coder').oninput = same; same();
    $('#sd-choice').onchange = function (e) {
      var v = e.target.value, was = S.display;
      $('#sd-err').hidden = true;
      api('/api/display', { workflow: v }, true).then(function (d) { S.display = d.workflow; toast('Saved'); },
        function (err) { S.display = was; $('#sd-err').hidden = false; $('#sd-err').textContent = err.message;
          $$('#sd-choice input').forEach(function (x) { x.checked = x.value === was; }); });
    };
    function drawGroups() {
      $('#sg').innerHTML = groups.length ? '<tr><th>Code</th><th>Label</th><th>Set name</th><th class="num">Interviews</th><th></th></tr>' + groups.map(function (g, i) {
        var n = S.sum.sources.filter(function (x) { return x.group === g.code && !x.missing; }).length;
        return '<tr><td><input type="text" data-g="' + i + '" data-k="code" value="' + esc(g.code) + '" size="8"></td>' +
          '<td><input type="text" data-g="' + i + '" data-k="label" value="' + esc(g.label) + '"></td>' +
          '<td><input type="text" data-g="' + i + '" data-k="set" value="' + esc(g.set) + '"></td><td class="num">' + n + '</td>' +
          '<td><button type="button" class="link" data-gx="' + i + '">' + W('groups.remove.button') + '</button></td></tr>';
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
        '<p style="margin-bottom:0"><button data-open="locked">' + W('settings.locked-store.open.button') + '</button></p>'
        : '<div class="notice">' + esc(st.why) + '</div><label>Locked store for this project (in <code>Qualcite-locked</code> in your OneDrive folder)</label>' +
          '<div class="row"><input type="text" id="sl-path" value="' + esc(st.suggested) + '">' + browse('sl-path', 'dir') + '<button class="primary" id="sl-go">' + W('settings.locked-store.confirm.button') + '</button></div>' +
          '<div class="error" id="sl-err" hidden style="margin-top:10px"></div>';
      if ($('#sl-go')) $('#sl-go').onclick = function () {
        $('#sl-err').hidden = true;
        api(P('locked/confirm'), { folder: $('#sl-path').value.trim() }, true).then(function () {
          return loadSummary().then(function () { toast('Locked store confirmed'); settings(); });
        }, function (e) { $('#sl-err').hidden = false; $('#sl-err').textContent = e.message; });
      };
    });
    function drawModel(m) {
      var yn = function (v) { return v === true ? 'yes' : v === false ? '<strong>NO</strong>' : 'not known'; };
      var html = '';
      if (!m.set_up) {
        html = '<div class="notice" id="sm-none">Not set up on this computer yet. Setting up makes this computer\'s own settings file and a key for the model server. Nothing is sent anywhere.</div>' +
          '<p style="margin-bottom:0"><button class="primary" id="sm-setup">' + W('settings.local-model.set-up.button') + '</button></p>';
      } else {
        /* 5.0.0 (Adam: the card was "actually unhelpful"). The server runs only while a step needs it, so the card no longer
           leads with whether it is answering this minute, which was nearly always NO. It says whether the model is ready to
           be used, how its last use went (kept by modelserver.note), and has a button that starts it, checks it and stops it.
           What can only be told while it runs, and the files, are under the fold; a fault of a running server is said first. */
        var fault = m.answering && (!m.key_accepted || m.asks_for_key === false), can = m.can_start === '', L = m.last;
        var at = function (iso) { var d = new Date(iso); return isNaN(d) ? esc(iso) : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' }); };
        var lastLine = '';
        if (L) {
          var c = L.checks, bad = [];
          if (c) {
            if (!c.answering) bad.push('it did not answer');
            else {
              if (!c.key_accepted) bad.push('it did not take Qualcite\'s key');
              if (c.asks_for_key !== true) bad.push('it answered a request that had no key');
              if (!c.chosen || c.digest !== 'matches') bad.push('it is not the model Qualcite was measured with');
            }
          }
          lastLine = L['for'] === 'a test'
            ? 'Last tested ' + at(L.when) + '. ' + (L.ok ? 'All four checks passed.' : '<strong>It did not pass:</strong> ' + esc(L.why || bad.join('; ') || 'the reason was not kept') + '.')
            : 'Last started ' + at(L.when) + ', for ' + esc(L['for']) + '. ' + (L.ok ? 'It worked.' : '<strong>It did not work:</strong> ' + esc(L.why || 'the reason was not kept'));
        } else lastLine = 'Qualcite has not started the model on this computer yet.';
        var name = m.model_file || (L && L['model file']) || '', measured = m.model_file ? m.chosen : (L && L.checks ? L.checks.chosen && L.checks.digest === 'matches' : null);
        html = (fault ? '<div class="error" id="sm-why">' + esc(m.why) + '</div>' : '') +
          '<p id="sm-start">' + (can ? '<span class="pill ok">' + (m.answering ? W('settings.local-model.running.label') : W('settings.local-model.ready.label')) + '</span> ' + W('settings.local-model.starts-itself.label')
            : '<span class="pill warn">' + (m.answering ? W('settings.local-model.running.label') : W('settings.local-model.not-ready.label')) + '</span> Qualcite cannot start the server itself yet. ' + esc(m.can_start || '')) + '</p>' +
          '<p id="sm-last" class="small' + (L && !L.ok ? '' : ' muted') + '">' + lastLine + '</p>' +
          (name ? '<p id="sm-name" class="small muted">Model: ' + esc(name) + (measured === true ? ', the one Qualcite was measured with.' : measured === false ? ', which is <strong>not</strong> the model Qualcite was measured with (' + esc(m.chosen_file) + ').' : '.') + '</p>' : '') +
          '<p><button id="sm-test"' + (can || m.answering ? '' : ' disabled title="Say where the model\'s files are first, below."') + '>' + W('settings.local-model.test.button') + '</button>' + info('se-i-modeltest', 'settings.local-model.test') + '</p>' +
          '<div id="sm-testing" hidden><p class="small muted wait"><span class="spin" aria-hidden="true"></span> ' + W('settings.local-model.testing.label') + '</p></div>' +
          '<details class="opt" id="sm-more"' + (can && !fault ? '' : ' open') + '><summary>' + W('settings.local-model.files.heading') + '</summary>' +
          '<table class="groups" id="sm-table"><tr><td>Address (this computer only)</td><td><code>' + esc(m.address) + '</code></td></tr>' +
          '<tr><td>The server is running at this moment</td><td>' + (m.answering ? 'yes' : 'no (it runs only while a step needs it)') + '</td></tr>' +
          '<tr><td>It takes Qualcite\'s key</td><td>' + (m.answering ? yn(m.key_accepted) : 'told only while it runs') + '</td></tr>' +
          '<tr><td>It refuses a request without the key</td><td>' + (m.answering ? yn(m.asks_for_key) : 'told only while it runs') + '</td></tr>' +
          (m.model_file ? '<tr><td>Model file</td><td>' + esc(m.model_file) + (m.chosen ? ' (the model chosen for Qualcite)' : ' (<strong>not</strong> the model chosen for Qualcite, which is ' + esc(m.chosen_file) + ')') + '</td></tr>' : '') +
          '</table>' +
          '<p><button id="sm-check">' + W('settings.local-model.check.button') + '</button></p>' +
          '<p class="small muted">For the run (step 4 of the Workflow page), Qualcite starts the model server if none is running and stops it when the run ends. Say where the two files are on this computer. Neither may be in a OneDrive folder.</p>' +
          '<label>The model server\'s program (<code>llama-server.exe</code>)</label><div class="row"><input type="text" id="sm-server" spellcheck="false" value="' + esc(m.server_program || '') + '">' + browse('sm-server', 'file', '.exe') + '</div>' +
          '<label>The model file (<code>.gguf</code>)</label><div class="row"><input type="text" id="sm-model" spellcheck="false" value="' + esc(m.model_path || '') + '">' + browse('sm-model', 'file', '.gguf') + '</div>' +
          '<p><button class="primary" id="sm-paths">' + W('settings.local-model.places.button') + '</button></p>' +
          (m.start_command ? '<details id="sm-cmd"><summary class="small">' + W('settings.local-model.command.heading') + '</summary><div class="locked-line"><code>' + esc(m.start_command) + '</code></div><p class="small muted">The key is read by the server from the file named at the end. It is never on the command line.</p></details>' : '') +
          '<p class="small muted">If you start the model server yourself instead, add these words to its command:</p>' +
          '<div class="locked-line"><code id="sm-words">--api-key-file "' + esc(m.key_file) + '"</code></div></details>';
      }
      html += '<div class="error" id="sm-err" hidden style="margin-top:10px"></div>';
      $('#sm').innerHTML = html;
      if ($('#sm-setup')) $('#sm-setup').onclick = function () {
        api('/api/model/setup', {}, true).then(function (r) { toast('Set up on this computer'); drawModel(r); }, function (e) { $('#sm-err').hidden = false; $('#sm-err').textContent = e.message; });
      };
      if ($('#sm-paths')) $('#sm-paths').onclick = function () {
        $('#sm-err').hidden = true;
        api('/api/model/setup', { server: $('#sm-server').value.trim(), model_file: $('#sm-model').value.trim() }, true).then(function (r) { toast('Saved'); drawModel(r); }, function (e) { $('#sm-err').hidden = false; $('#sm-err').textContent = e.message; });
      };
      if ($('#sm-check')) $('#sm-check').onclick = function () { $('#sm-check').disabled = true; api('/api/model').then(drawModel, function () {}); };
      if ($('#sm-test')) $('#sm-test').onclick = function () {       /* starts the server, asks what it is, stops it: a minute or two with the real model */
        $('#sm-test').disabled = true; $('#sm-err').hidden = true; $('#sm-testing').hidden = false;
        api('/api/model/test', {}, true).then(function (r) { drawModel(r); toast(r.last && r.last.ok ? 'The model passed its test' : 'The model did not pass its test', !(r.last && r.last.ok)); },
          function (e) { $('#sm-testing').hidden = true; $('#sm-test').disabled = false; $('#sm-err').hidden = false; $('#sm-err').textContent = e.message; });
      };
    }
    api('/api/model').then(drawModel, function (e) { $('#sm').innerHTML = '<div class="error">' + esc(e.message) + '</div>'; });
    /* 4.2.0 (Adam: "Gatehouse's settings folder needs to be adjustable in Settings"): where Gatehouse keeps its
       settings and key on this computer. The usual folder is on drive O:, which a co-researcher's computer may
       not have; another can be chosen here. It is a setting of this computer (model.Machine). Nothing is moved
       or copied when it changes. Drawn too when Gatehouse could not answer, which is when it is most needed. */
    function gatePlace(g) {
      var cur = g.chosen ? g.kept_in : (g.folder || '');
      return '<h3>' + W('settings.gatehouse.folder.heading') + '</h3>' +
        (g.kept_in ? '<p class="small muted" style="margin-bottom:0" id="sgh-which">' + (g.chosen ? 'In the folder chosen for this computer:' : 'In the usual folder:') + '</p>' +
          '<div class="locked-line"><code id="sgh-place">' + esc(g.kept_in) + '</code></div>' : '') +
        '<details class="opt" id="sgh-move"' + (g.kept_in ? '' : ' open') + '><summary>' + W('settings.gatehouse.folder.change.label') + '</summary>' +
        '<label for="sgh-folder">' + W('settings.gatehouse.folder.label') + '</label>' +
        '<div class="row"><input type="text" id="sgh-folder" spellcheck="false" autocomplete="off" value="' + esc(cur) + '">' + browse('sgh-folder', 'dir') +
        '<button type="button" class="primary" id="sgh-foldergo">' + W('settings.gatehouse.folder.use.button') + '</button></div>' +
        '<p><button type="button" id="sgh-folderusual"' + (cur ? '' : ' disabled') + '>' + W('settings.gatehouse.folder.usual.button') + '</button></p>' +
        '<div class="error" id="sgh-foldererr" hidden></div></details>';
    }
    function gatePlaceWire() {
      function fail(text) { $('#sgh-foldererr').hidden = false; $('#sgh-foldererr').textContent = text; }
      function go(folder) {
        $('#sgh-foldererr').hidden = true;
        api('/api/gatehouse/place', { folder: folder }, true).then(function (r) {
          drawGate(r);
          toast(r.has_key ? 'Gatehouse now uses that folder, and the key kept in it' : 'Gatehouse now uses that folder. No key is kept in it yet: save your key');
        }, function (e) { fail(e.message); });
      }
      $('#sgh-foldergo').onclick = function () {
        var v = $('#sgh-folder').value.trim();
        if (!v) return fail('Type or choose a folder first.');
        go(v);
      };
      $('#sgh-folderusual').onclick = function () { go(''); };
    }
    function drawGate(g) {
      var p = g.providers.filter(function (x) { return x.id === g.provider; })[0] || g.providers[0];
      $('#sgh').innerHTML =
        '<label for="sgh-provider">Provider</label>' +
        '<select id="sgh-provider">' + g.providers.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x.id === g.provider ? ' selected' : '') + '>' + esc(x.label) + '</option>'; }).join('') + '</select>' +
        '<label for="sgh-address">Address</label>' +
        '<input type="text" id="sgh-address" spellcheck="false" autocomplete="off" value="' + esc(g.address) + '">' +
        '<label for="sgh-model">Model</label>' +
        '<input type="text" id="sgh-model" spellcheck="false" autocomplete="off" list="sgh-models" value="' + esc(g.model) + '">' +
        '<datalist id="sgh-models">' + p.models.map(function (m) { return '<option value="' + esc(m) + '">'; }).join('') + '</datalist>' +
        ((p.notes || {})[g.model] ? '<p class="small notice" id="sgh-note">' + esc(p.notes[g.model]) + '</p>' : '') +
        '<p><button type="button" class="primary" id="sgh-save">' + W('settings.gatehouse.save.button') + '</button></p>' +
        '<div class="error" id="sgh-err" hidden></div>' +
        '<h3>' + W('settings.gatehouse.key.heading') + ' <span class="pill ' + (g.has_key ? 'ok' : 'warn') + '" id="sgh-state">' + (g.has_key ? 'A key is kept' : 'No key is kept yet') + '</span></h3>' +
        '<p class="small" id="sgh-keynote">' + W('settings.gatehouse.key-change.label') + '</p>' +
        (g.changed ? '<div class="error" id="sgh-changed">On ' + esc(g.changed.when) + ' the address was changed from ' + esc(g.changed.was) + ' to ' + esc(g.address) + ', and the saved key was forgotten. If you did not change it, do not type your key: put the address right and save first.</div>' : '') +
        '<div class="row"><input type="password" id="sgh-key" autocomplete="off" spellcheck="false" placeholder="' + (g.has_key ? 'Type or paste a new key to replace the one kept' : 'Type or paste your API key') + '">' +
        '<button type="button" class="primary" id="sgh-keygo">' + W('settings.gatehouse.save-key.button') + '</button></div>' +
        '<p><button type="button" id="sgh-check"' + (g.has_key ? '' : ' disabled') + '>' + W('settings.gatehouse.check-key.button') + '</button> &nbsp; ' +
        '<button type="button" id="sgh-forget"' + (g.has_key ? '' : ' disabled') + '>' + W('settings.gatehouse.forget-key.button') + '</button></p>' +
        '<div id="sgh-out"></div>' +
        gatePlace(g);
      gatePlaceWire();
      function out(kind, text) { $('#sgh-out').innerHTML = '<div class="' + kind + '" id="sgh-said">' + esc(text) + '</div>'; }
      function ask(body) { return api('/api/gatehouse/settings', body, true); }
      $('#sgh-provider').onchange = function () {
        var q = g.providers.filter(function (x) { return x.id === $('#sgh-provider').value; })[0];
        if (q) $('#sgh-address').value = q.address;
      };
      $('#sgh-save').onclick = function () {
        $('#sgh-err').hidden = true;
        ask({ do: 'save', provider: $('#sgh-provider').value, address: $('#sgh-address').value, model: $('#sgh-model').value })
          .then(function (r) { drawGate(r); toast(r.key_forgotten ? W('settings.gatehouse.key-forgotten.label') : 'Gatehouse\'s settings saved'); if (r.key_forgotten) out('error', W('settings.gatehouse.key-forgotten.label')); }, function (e) { $('#sgh-err').hidden = false; $('#sgh-err').textContent = e.message; });
      };
      $('#sgh-keygo').onclick = function () {
        var typed = $('#sgh-key').value;
        $('#sgh-key').value = '';
        ask({ do: 'key', key: typed, provider: g.provider, address: g.address }).then(function (r) { drawGate(r); toast('Key saved'); }, function (e) {
          /* refused because the address is not the one this card showed: draw what is kept now, then say why */
          api('/api/gatehouse/settings', null, true).then(function (now) { drawGate(now); $('#sgh-out').innerHTML = '<div class="error" id="sgh-said">' + esc(e.message) + '</div>'; }, function () { out('error', e.message); });
        });
      };
      $('#sgh-key').onkeydown = function (e) { if (e.key === 'Enter') $('#sgh-keygo').click(); };
      $('#sgh-forget').onclick = function () {
        ask({ do: 'forget' }).then(function (r) { drawGate(r); toast('Key forgotten'); }, function (e) { out('error', e.message); });
      };
      $('#sgh-check').onclick = function () {
        var b = $('#sgh-check');
        b.disabled = true; b.textContent = Wt('settings.gatehouse.checking.button');
        ask({ do: 'check' }).then(function (r) {
          out(r.has_model ? 'good' : 'notice', 'The provider accepted the key. It lists ' + r.models + (r.models === 1 ? ' model. ' : ' models. ') +
            (r.has_model ? 'The model named above is on the list.' : 'The model named above is not on its list: check the name.'));
        }, function (e) { out('error', e.message); }).then(function () { b.disabled = false; b.textContent = Wt('settings.gatehouse.check-key.button'); });
      };
    }
    api('/api/gatehouse/settings').then(drawGate, function (e) {
      /* Gatehouse could not answer (its folder's drive is not on this computer, say): the reason, and the way out */
      api('/api/gatehouse/place').then(function (r) { return r; }, function () { return { folder: '' }; }).then(function (r) {
        $('#sgh').innerHTML = '<div class="error" id="sgh-cannot">' + esc(e.message) + '</div>' + gatePlace({ folder: r.folder });
        gatePlaceWire();
      });
    });
    main.onclick = function (e) {
      var o = e.target.closest('[data-open]');
      if (o) api(P('prep/open'), { what: o.dataset.open }).then(function (r) { toast(r.opened ? 'Opened on this computer' : 'Qualcite can only open folders for you on Windows.', !r.opened); }, function () {});
    };
  }

  /* ---------- help ---------- */
  function helpPage(section) {
    chrome('help');
    /* 3.6.1 (Adam): Help is app/ui/help.txt, laid out as wording.txt and read by app/wording.py. The page
       is put together here in the file's order: the top, then each section's heading and text. The
       middle part of a section's name is its address (#/help/<id>). */
    fetch('/ui/help.json').then(function (r) { return r.json(); }).then(function (j) {
      var H = j.words || {};
      function h(name) { return H[name] === undefined ? '[' + name + ']' : H[name]; }
      var html = '<div class="help"><h1>' + h('help.heading') + '</h1><p class="lede">' + h('help.sub-heading') + '</p><nav class="toc" id="help-toc"></nav>';
      Object.keys(H).forEach(function (k) {
        var m = /^help\.([a-z0-9-]+)\.heading$/.exec(k);
        if (m) html += '<h2 id="' + m[1] + '">' + H[k] + '</h2>' + h('help.' + m[1] + '.text');
      });
      main.innerHTML = html + '</div>';
      if ((j.problems || []).length) { toast('help.txt: ' + j.problems[0], true); clearTimeout(toast.t); toast.t = setTimeout(function () { $('#toast').hidden = true; }, 20000); }
      $('#help-toc').innerHTML = $$('.help h2[id]').map(function (h) {
        return '<a href="#/help/' + h.id + '">' + esc(h.textContent) + '</a>';
      }).join('');
      $$('.help h2[id]').forEach(function (h) {            /* each section in a wrapper of its own, so that it can fold */
        var s = document.createElement('section'), n = h, next;
        s.className = 'hsec';
        h.parentNode.insertBefore(s, h);
        do { next = n.nextSibling; s.appendChild(n); n = next; } while (n && !(n.nodeType === 1 && n.tagName === 'H2'));
        /* 6.5.2 (Adam): each section ends with a link back to the top of Help, at the right; the line
           between two sections is the one above the next heading */
        var top = document.createElement('p');
        top.className = 'small totop';
        top.innerHTML = '<a href="#/help">' + W('common.back-to-top.label') + '</a>';
        top.firstChild.addEventListener('click', function (e) { e.preventDefault(); window.scrollTo(0, 0); });
        s.appendChild(top);
      });
      foldDress();
      var el = section && document.getElementById(section);
      foldOpen(el);
      if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
    });
  }

  /* ---------- folding, on every page that has sections (0.15.0) ----------
     A card that opens with a heading (each step of the workflow among them), and each
     section of Help, folds on a click of its heading, with Collapse all and Expand all above them.
     Folding changes nothing but the screen. What is folded is remembered on this computer, page by page,
     but not on the Workflow page, where since 3.6.11 one card is open at a time (foldOthers). */
  var FOLD = { key: null, map: {} };
  /* 3.5.1 (Adam): "Step 4 is opening unfolded by default. have it folded by default". These cards start
     folded each time their page is opened, whatever was left open last time; a click on the heading, or a
     link into the card, opens them as any other. */
  var FOLD_FIRST = { 'st-3': true };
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
    if (c && c.classList.contains('folded')) { foldStore(); foldSet(c, false); foldOthers(c); foldSave(); }
  }
  /* 3.6.11 (Adam): on the Workflow page "the only time all bars and their contents are open is when 'Expand all'
     is pressed. Beyond that ... whether pressed via the factory or via the bars, opening one element closes all the
     others". A card of the Workflow page opened in any way (its heading, a station of the picture, a Go to button)
     folds every other card; each opens folded, but for the one the page opens for the next step. */
  function foldOthers(c) {
    if (!c.classList.contains('wf')) return;
    $$('#main .card.wf.foldable').forEach(function (o) { if (o !== c && !o.classList.contains('folded')) foldSet(o, true); });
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
        if (map[name] || FOLD_FIRST[name] || c.classList.contains('wf')) c.classList.add('folded');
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
    var bar = document.createElement('p'), at = $('#main .help .toc') || $('#main > #upd') || $('#main > .lede') || $('#main > h1');     /* 6.6.0: under the Projects page's link */
    bar.className = 'small foldbar';
    bar.innerHTML = '<button type="button" class="link" data-foldpage="1">' + W('common.fold-all.button') + '</button> &middot; ' +
      '<button type="button" class="link" data-foldpage="0">' + W('common.unfold-all.button') + '</button>';
    if (at) at.parentNode.insertBefore(bar, at.nextSibling); else live[0].parentNode.insertBefore(bar, live[0]);
  }
  new MutationObserver(foldDress).observe(main, { childList: true, subtree: true });
  document.addEventListener('click', function (e) {
    var all = e.target.closest('[data-foldpage]');
    if (all) {
      foldStore();
      $$('#main .foldable').forEach(function (c) { foldSet(c, all.dataset.foldpage === '1'); });
      /* 3.6.11: on the Workflow page Expand all opens what is inside the cards too, and Collapse all closes it */
      $$('#main .card.wf details').forEach(function (d) { d.open = all.dataset.foldpage === '0'; });
      foldSave(); return;
    }
    var h = e.target.closest('.foldable > h2');
    if (!h || e.target.closest('button:not(.fold), a, input, select, textarea, label')) return;
    foldStore();
    var opening = h.parentNode.classList.contains('folded');
    foldSet(h.parentNode, !opening);
    if (opening) foldOthers(h.parentNode);
    foldSave();
  });

  /* ---------- router ---------- */
  function route() {
    var h = location.hash.replace(/^#\/?/, '').split('?')[0];
    var parts = h.split('/').filter(Boolean);
    main.onclick = null; main.onkeydown = null; main.onchange = null;
    if (parts[0] !== 'help') window.scrollTo(0, 0);
    if (parts[0] === 'help') {
      if ($('.help') && parts[1] && document.getElementById(parts[1])) { foldOpen(document.getElementById(parts[1])); document.getElementById(parts[1]).scrollIntoView(); return; }
      return helpPage(parts[1]);
    }
    if (parts[0] !== 'p' || !parts[1]) return home();
    S.pid = parts[1];
    loadSummary().then(function () {
      if (parts[2] === 'settings') return settings();
      return workPage();                              /* every other address of a project is its workflow */
    }).catch(function (e) { console.error(e); if (!S.sum) location.hash = '#/'; });
  }
  /* The words first (3.6.0), then the page. If they cannot be had, the page is still drawn, with each
     name in square brackets where its words would be, and a line at the foot of the window says why. */
  fetch('/ui/wording.json').then(function (r) { return r.json(); }).then(function (j) {
    if (!j.words) throw new Error('no words');
    WORDS = j.words;
    if ((j.problems || []).length) { toast('wording.txt: ' + j.problems[0], true); clearTimeout(toast.t); toast.t = setTimeout(function () { $('#toast').hidden = true; }, 20000); }
  }, function () {
    toast('The words of the page could not be read (app/ui/wording.txt). Names in square brackets stand in for them.', true);
  }).then(function () {
    /* 3.6.3: how the Workflow page shows where things stand, a setting of this computer. Words and bars
       unless the factory picture has been chosen on the Settings page; words and bars if it cannot be read. */
    return api('/api/display', null, true).then(function (d) { S.display = d.workflow; }, function () {});
  }).then(function () {
    window.addEventListener('hashchange', route);
    route();
  });
  /* 5.1.0: in a window of its own (Edge's app mode) a link that opens a new tab would fall into an ordinary
     Edge window, with tabs and an address bar. So there Gatehouse's page is given a window like this one, and a
     link to a website is opened in the researcher's own browser, both by Qualcite. In a browser nothing changes. */
  var OWN_WINDOW = !!(window.matchMedia && window.matchMedia('(display-mode: standalone)').matches);
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[target="_blank"]');
    if (!a) return;
    var href = a.href, gate = a.id === 'gate-open', m = location.hash.match(/^#\/p\/(\w+)/);
    if (gate && m) {
      /* 6.4.0: Gatehouse's page opens only at an address with a ticket, which Gatehouse makes each time and
         Qualcite asks it for. In a window of its own Qualcite opens the window; in a browser this page does. */
      e.preventDefault();
      var tab = OWN_WINDOW ? null : window.open('', '_blank');     /* opened at the click, or the browser blocks it */
      api('/api/p/' + m[1] + '/gatehouse/window', {}, true).then(function (j) {
        if (j.opened) { if (tab) tab.close(); return; }
        if (j.url && tab) { tab.opener = null; tab.location = j.url; }
        else if (j.url) window.open(j.url, '_blank', 'noopener');
        else { if (tab) tab.close(); toast(W('gatehouse.not-running.label'), true); }
      }, function () { if (tab) tab.close(); });
      return;
    }
    if (!OWN_WINDOW || !/^https:\/\//.test(href)) return;
    e.preventDefault();
    var fall = function () { window.open(href, '_blank', 'noopener'); };
    api('/api/outside', { href: href }, true).then(function (j) { if (!j.opened) fall(); }, fall);
  });
})();
