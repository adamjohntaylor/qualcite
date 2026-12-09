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
    var items = [['', 'Workflow'], ['settings', 'Settings']];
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
          '<p>Steps 4 and 6 of the workflow work straight away, on the anonymised material in the project folder. Steps 1 to 3, and the site (step 5), also need the project\'s locked store; if this computer does not know where it is, Qualcite says so and offers <strong>Confirm the locked store</strong> on the Settings page.</p>' +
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
  /* ---------- the workflow: six steps, each thing done in one place (1.0.0) ----------
     1 Scan, 2 Build, 3 Apply on this computer, with real names; the lock; 4 Hand over, on anonymised
     text only (second look, tidy, build into the project, first-pass coding), each job with Claude, by
     copy and paste, or with no AI; then 5 the site, in a folder of its own, and 6 the .qdpx file.
     The skeleton is drawn once. What changes is drawn into its own boxes, so what the researcher has
     typed (a reply being pasted, the words of the site, a file's path) is never swept away. */
  function workPage() {
    chrome('');
    var st = null, R = null, SI = null, ai = S.sum.paste_ai;
    var T = { kind: 'tidy', box: 'pt', src: '', piece: null, last: null }, C = { kind: 'code', box: 'pc', src: '', piece: null, last: null };
    var sugTimers = {}, siteFilled = false, alive = true;
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
    function when(iso) {
      var d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function card(n, name, title, id, body) {
      return '<div class="card wf" id="st-' + n + '"><h2 style="margin-top:0"><span class="num">' + n + '</span>' + name + '<span class="wf-what">' + title + '</span>' + info(id, 'About this step') +
        '<span class="state" id="ss-' + n + '"></span></h2><div class="body">' + body + '</div></div>';
    }
    function outs(n) { return '<p class="counts" id="sc-' + n + '" hidden></p><pre class="out" id="so-' + n + '" hidden></pre>'; }
    function job(k, title, id, box) {
      return '<div class="job" id="job-' + k + '"><h3>' + title + info(id, 'About this job') + '<span class="state" id="ss-4' + k + '"></span></h3>' +
        '<div id="jr-' + k + '" class="routesw"></div><div id="jb-' + k + '"></div>' + outs('4' + k) +
        (box ? '<div class="pastebox" id="' + box + '-wrap" hidden><h4>By copy and paste</h4><div id="' + box + '"></div></div>' : '') + '</div>';
    }
    function zone(cls, text) { return '<div class="zone ' + cls + '">' + text + '</div>'; }

    main.innerHTML = '<h1>' + esc(S.sum.name) + '</h1><p class="lede">From Zoom\'s files to a site with every interview tidied and in step with its recording, on this computer. ' +
      'Two lines. <b>The main line</b>, down this page, uses no outside AI: you check the table, and Qualcite does the rest. <b>The side line</b>, below it, sends anonymised twins out to be coded and brings the codings back. The line below says what most needs doing now.</p>' +
      '<div id="wf-now"></div><div id="wf-need"></div>' +
      zone('yours', 'The main line &middot; your computer &middot; real names &middot; no outside AI') +
      '<div class="card" id="wf-store"><h2 style="margin-top:0">The inbox, and where the identifiable files are' + info('p-0', 'About the locked store') + '</h2><div id="b0"></div>' + outs(0) + '</div>' +
      card(1, 'Draft the table', 'The scan, and what the model on this computer adds', 'p-1', '<div id="b1"></div>' + outs(1)) +
      card(2, 'Check the table', 'The one thing that waits for you', 'p-2', '<div id="b2"></div>' + outs(2) +
        '<h3>A row of your own' + info('p-2row', 'About a row of your own') + '</h3><p class="small muted">For anything you have found yourself while reading. Then start the run again.</p>' +
        '<div class="row"><div><label>Sheet</label><input type="text" id="pa-sheet" list="pa-sheets" value="Organisations"><datalist id="pa-sheets">' +
        ['Organisations', 'Places', 'Third parties', 'Roles and descriptions', 'Dates', 'Contacts', 'Retained verbatim'].map(function (x) { return '<option value="' + x + '">'; }).join('') + '</datalist></div>' +
        '<div><label>Term, exactly as it appears</label><input type="text" id="pa-term"></div>' +
        '<div><label>Replace with</label><input type="text" id="pa-sub" placeholder="[community network A]"></div>' +
        '<div><label>Note (optional)</label><input type="text" id="pa-form"></div><button data-act="add" id="pa-add">Add to the table</button></div>' +
        '<div id="madewrap" hidden><h3>Rows the model put into your table during the run, for your review' + info('p-2made', 'About rows the model made') + '</h3><div id="pm"></div></div>' +
        '<div id="sugwrap"><h3>Suggestions from the model on this computer' + info('p-2sug', 'About the suggestions') + '</h3><div id="pg"></div>' +
        '<p class="small muted" id="pg-rec">Each decision is recorded in the locked store, with the phrase: <span id="pg-recn"></span> <button type="button" data-open="decisions" id="pg-open">Open the record of decisions</button></p></div>' +
        '<div id="heldwrap" hidden><h3>Corrections from the site, held for a decision' + info('p-2held', 'About held corrections') + '</h3><div id="ph"></div></div>') +
      card(3, 'The run', 'From your table to the site, with nobody watching', 'p-3', '<div id="b3run"></div><div id="run-out"></div>' +
        '<h3>One part by itself' + info('p-3parts', 'About one part by itself') + '</h3><div id="b3"></div>' + outs(3) + job('c', 'Build into the project', 'p-4c')) +
      card(4, 'The report', 'What the last run did, and what made it', 'p-report', '<div id="b4"></div>') +
      card(5, 'Site', 'Write the site, with real names, to the locked store', 'p-5', '<div id="b5"><p class="muted small">Looking&hellip;</p></div>' +
        '<p><button class="primary" id="si-build">Build the site</button> <button id="si-open">Open the site</button> <button data-open="site" id="si-folder">Open its folder</button></p>' +
'<p class="small muted" id="si-where">The site shows the words as they were spoken, tidied on this computer, with real names put back by Qualcite itself. No outside AI takes part, and nothing of it is written to the project folder. It is kept in the folder <code>web</code> of the locked store: never connect that to an AI, and never paste from the site or show a picture of it to one.</p>' +
        '<details id="si-words"><summary>The words on the site' + info('si-i-words', 'About the words on the site') + '</summary><div id="si-ph"></div>' +
        '<label>Title of the site</label><input type="text" id="si-title">' +
        '<label>Introduction on the Overview page</label><textarea id="si-lede" rows="2"></textarea>' +
        '<label>Ethics page</label><textarea id="si-ethics" class="tall" spellcheck="true"></textarea>' +
        '<label>About page</label><textarea id="si-about" class="tall" spellcheck="true"></textarea>' +
        '<p style="margin-bottom:0"><button class="primary" id="si-save">Save the words</button> <button id="si-reset">Put the template back</button></p></details>') +
      card(6, 'NVivo file', 'The project as a .qdpx, kept up to date by itself', 'p-6', '<div id="qx-status"><p class="muted small">Looking&hellip;</p></div>' +
        '<p><a id="qx-dl" href="' + keyed(P('export.qdpx')) + '"><button>Download .qdpx</button></a> <button data-open="qdpx">Open the folder it is kept in</button></p>' +
        '<h3>For NVivo, with the recordings' + info('i-nv', 'About the NVivo file with recordings') + '</h3>' +
        '<div id="nv-status"><p class="muted small">Looking&hellip;</p></div>' +
        '<p><button class="primary" id="nv-build">Write the NVivo file with recordings</button> <button data-open="nvivo" id="nv-folder">Open the folder it is kept in</button></p>' +
        '<p class="small muted">A second file, with real names: each interview as its recording with the transcript beside it, row by row in time, in the same wording as the site. It is written to the folder <code>nvivo</code> of the locked store: never connect that to an AI.</p>' +
        '<h3>Bring codes and codings back from a .qdpx' + info('i-qin', 'About bringing codes and codings back') + '</h3>' +
        '<p class="small muted">For a .qdpx you have worked on in NVivo or another program. Only its codebook and its codings come in, and only onto interviews already in this project whose text is unchanged.</p>' +
        '<div class="row"><input type="text" id="qi-path" spellcheck="false" placeholder="The .qdpx file">' + browse('qi-path', 'file', '.qdpx') + '<button class="primary" id="qi-check">Check the file</button></div><div id="qi-out"></div>') +
      zone('lock', '<span class="padlock" aria-hidden="true">&#128274;</span> The side line. Anonymised twins only: an outside AI is given the project folder and nothing else, and its one job is coding.') +
      '<div class="card wf" id="st-side"><h2 style="margin-top:0"><span class="num">+</span>Coding by an outside AI<span class="wf-what">Export the twins, import the codings</span>' + info('p-4', 'About the side line') + '</h2><div class="body"><div id="bside"></div>' + job('d', 'A first pass at coding', 'p-4d', 'pc') + '</div></div>' +
      DIALOGS();

    /* ----- what each i button says ----- */
    function DIALOGS() {
      var g = S.sum.groups.length;
      return infoDialog('p-0', 'Where the identifiable files are', '<p class="lead">Everything Zoom gives you is identifiable, so none of it goes in the project folder. It lives in this project\'s <strong>locked store</strong> in OneDrive, sorted by kind.</p>' +
          '<table><tr><td><code>inbox</code></td><td>where you drop new Zoom downloads, just as they come: transcripts, video, audio and chat together.</td></tr>' +
          '<tr><td>Sort the inbox</td><td>moves each file to the folder for its kind. A file is moved, never copied, and never put in place of another: where one of the same name is already stored, the newcomer stays in the inbox. Anything that is not a Zoom transcript, recording or chat stays there too.</td></tr>' +
          '<tr><td><code>raw</code></td><td>the transcripts: files ending in <code>.vtt</code> (Zoom\'s <code>_Recording.transcript.vtt</code>). Steps 1 and 3 read these.</td></tr>' +
          '<tr><td><code>recordings</code></td><td>the video (<code>.mp4</code>). The site plays an interview against this.</td></tr>' +
          '<tr><td><code>audio</code></td><td>Zoom\'s audio-only files (<code>.m4a</code>). Kept for later use; the site plays one only where an interview has no video.</td></tr>' +
          '<tr><td><code>chat</code></td><td>Zoom\'s chat files (<code>_RecordingnewChat.vtt</code> or <code>.txt</code>). Kept for later use. Qualcite never reads them. A chat ends in <code>.vtt</code> as a transcript does, so it is told apart by its name, and steps 1 and 3 stop if one is found among the transcripts.</td></tr>' +
          '<tr><td>Count again</td><td>after adding files</td></tr></table>' +
          '<p>Leave every file with the name Zoom gave it: a recording is matched to its interview because its name begins as the transcript\'s does. Qualcite never shows what is in these files.</p>' +
          '<p>To play a recording on the site it must be downloaded: in File Explorer, right-click <code>Qualcite-locked</code> and choose <em>Always keep on this device</em>.</p>') +
        infoDialog('p-1', 'Step 1: Draft the table', '<p class="lead">Reads the raw transcripts and writes a review workbook listing each speaker and each likely identifier: names, places, organisations, emails, phone numbers, dates. No AI is involved, and Qualcite never shows what is in the workbook.</p>' +
          '<table><tr><td>Find the names</td><td>writes the workbook. Running it again never loses a decision.</td></tr>' +
          '<tr><td>Open the review workbook</td><td>opens it in Excel. On <b>Speakers</b>, say who is a participant' + (g ? ' and choose each participant\'s <b>Group</b>' : '') + '; Qualcite gives each participant a code (<code>P3</code>, <code>SL2</code>) when the table is built, so there is no pseudonym to think up. On <b>Candidates</b>, mark each row replace, keep or ignore. Save and close.</td></tr></table>' +
          '<p>Best order: do the Speakers sheet, run step 2, then come back and find the names again. The speakers\' own names drop out and the list is shorter.</p>' +
          '<h3>Add what the model on this computer finds</h3><p>The scan sees what a rule can see: capital letters, the shape of an e-mail address. The language model on this computer reads the raw transcripts as wording, and adds what a rule cannot see: a name Zoom wrote without its capital, a phone number spoken as words, a role only one person holds, and a name Zoom misheard. <strong>Nothing leaves this computer:</strong> the model runs here, and Qualcite speaks to it and to nothing else.</p>' +
          '<table><tr><td>Before you start</td><td>the model server must be running with Qualcite\'s key (the Settings page says how it stands). Do the Speakers sheet and step 2 first, so that the speakers\' own names are in your table.</td></tr>' +
          '<tr><td>How long</td><td>a few minutes for each interview, twice over: once to find, once to look for mishearings. Windows is kept awake while it runs. You can stop it; what has been read is kept, and a transcript that has not changed is not read again.</td></tr>' +
          '<tr><td>What comes of it</td><td>suggestions in step 2\'s list, each with a replacement written by Qualcite, for you to accept or reject: new names and mishearings alike. Drafting writes nothing into your table.</td></tr>' +
          '<tr><td>The scan stays</td><td>the model adds to the review workbook\'s list and takes nothing off it. What the scan listed and the model did not is still in the workbook, and the line under the button counts it.</td></tr>' +
          '<tr><td>What it is not</td><td>a guarantee. In the test before it was built the model found names well and missed the one role that singled a person out. Read the anonymised transcripts yourself, as before.</td></tr></table>') +
        infoDialog('p-2', 'Step 2: Check the table', '<p class="lead">Copies your decisions into your Anonymisation Table: the list of every name and what replaces it. The table is the audit key for the study and stays in the locked store. Everything that adds a row to it is in this step.</p>' +
          '<table><tr><td>Build the table</td><td>copies the decisions in the review workbook into the table and checks it for clashes, such as one name with two replacements.</td></tr>' +
          '<tr><td>Open the table / the table check</td><td>the table itself in Excel, and the list of anything the check found.</td></tr>' +
          '<tr><td>A row of your own</td><td>the four boxes, for anything you have found yourself.</td></tr>' +
          '<tr><td>Suggestions</td><td>one list for everything that waits for you: what the model on this computer found in the raw transcripts (step 1), new names and mishearings alike, each shown in the sentence it stands in; Nothing on it goes into your table until you accept it.</td></tr></table>' +
          '<p>An Anonymisation Table from an earlier study can be reused: put it in the locked store before this step, and decisions already made are not asked again.</p>') +
        infoDialog('p-2row', 'A row of your own', '<p class="lead">Adds one row to your table: the sheet it belongs on, the term exactly as the raw transcript has it, and what replaces it.</p><p>Then run step 3 again, and 4c if the interviews are already in the project.</p>') +
        infoDialog('p-2held', 'Corrections from the site, held for a decision', '<p class="lead">On the site (step 5) you can correct a turn against its recording. A correction reaches the anonymised project only through your table. When one brings in a capitalised word, or an e-mail address, web address or phone number, that your table does not hold and that is not already in that interview\'s anonymised text, nothing crosses: the correction stays in the locked store and on the site, and the word is listed here.</p>' +
          '<table><tr><td>Replace</td><td>it is a name or another identifier. Choose the sheet and say what replaces it. A row goes into your table, and the correction then crosses with the word replaced. Run step 3 again afterwards, as after any new row, so that the other interviews are checked for it too.</td></tr>' +
          '<tr><td>Keep</td><td>it is an ordinary word (a month, the start of a sentence, a general term). It may cross as it is, here and in later corrections.</td></tr>' +
          '<tr><td>Ignore the correction</td><td>the correction stays on the site only. The anonymised project keeps the turn as it was.</td></tr>' +
          '<tr><td>What is shown here</td><td>the word itself, the interview and the time of the turn. It is read from the locked store for this screen and is not written to the project folder. Never paste it into an AI.</td></tr>' +
          '<tr><td>What is not caught</td><td>a name typed without its capital letter. Read your corrections as you read the anonymised transcripts.</td></tr></table>') +
        infoDialog('p-2made', 'Rows the model on this computer put into your table', '<p class="lead">During the run (step 3) nobody is there to ask. So where the model, reading an interview once more, finds a mishearing of a name your table already holds, Qualcite puts a row for it into your table at once, marked as the model\'s and not reviewed, and the run goes on with it. You review these rows afterwards, here. On the first real study about one in three such rows was wrong, so do read them.</p>' +
          '<table><tr><td>What is shown</td><td>the wording Zoom wrote, <b>in the sentence it stands in</b> (up to three places, with the speaker, the time and the transcript, so you can judge it without opening anything), the name that was meant (its normal form), what replaces it, and whether the row applies everywhere or only at the cues where it was found. It is read from the locked store for this screen. Never paste it into an AI.</td></tr>' +
          '<tr><td>Only where it was found</td><td>a wording that is also an ordinary word or name (a mishearing that came out as "Heather", say) is replaced only at the cues the model pointed to. Everywhere else it is left as it is. The cues are in the row\'s <em>Only at</em> column.</td></tr>' +
          '<tr><td>Reviewed</td><td>you have looked and the row is right. It stays in the table and leaves this list.</td></tr>' +
          '<tr><td>Remove</td><td>the row is wrong. It is taken out of the table at once, with no question asked (a backup is kept), and the model will not make it again. The last three removes are shown above the list, each with <em>Undo</em>, which puts the row back as it was.</td></tr>' +
          '<tr><td>To change one</td><td>open the table: the row is on the sheet named here, with <em>local model</em> in its <em>Source</em> column. Type <em>yes</em> in <em>Reviewed</em> when you have put it right.</td></tr>' +
          '<tr><td>Until they are reviewed</td><td>nothing is written for an outside AI to code (the side line). The site does not wait: it is built with these rows applied.</td></tr>' +
          '<tr><td>After removing one</td><td>start the run again. It asks the model again only about the pieces the row touched.</td></tr></table>') +
        infoDialog('p-2sug', 'Suggestions', '<p class="lead">One list. <b>The model on this computer</b> reads the raw transcripts (step 1) and its rows show the wording as the raw transcript has it; they are kept in the locked store and shown on this screen only. (A project that had an outside second look before version 3 may still show rows from it here; they are decided in the same way.) For each row: the phrase exactly as it appears, the sheet of your table it belongs on, what to replace it with, and where it was seen.</p>' +
          '<table><tr><td>Accept, Reject and Undo</td><td>the row leaves the screen at once and the decision is written to your table behind the scenes. A line above the list says how many are still being written: do not close the page until it has gone. The last three decisions on the model\'s rows are listed there, each with <em>Undo</em>: a rejected row comes back to the list, an accepted row is taken out of your table again and comes back. A row from Claude\'s second look, a row accepted onto <em>Retained verbatim</em>, and <em>Accept all</em> cannot be undone here.</td></tr>' +
          '<tr><td>From the model on this computer</td><td>the replacement is written by Qualcite, not by the model: a marker of its own for each person or thing, [third party 4], [council A], [place B], and the same one for every form of it. Forms the model or Qualcite tied together are marked <em>same person or thing</em>. A <em>normal form</em> is the full, correct name the row\'s wording stands for. A role has no replacement until you write one. Each row is shown in the sentence it stands in (up to three places), so you can judge it here. Never paste this list into an AI, or show it a picture of it.</td></tr>' +
          '<tr><td>A mishearing</td><td>where Zoom wrote something else and a name was meant, the model says so from the context, and the row is listed beside that name with the name\'s own replacement. If the wording is also an ordinary word or name, the row applies only at the cues where it was found. If the name is one that is kept as it is, the row goes on the sheet <em>Normal forms</em> and nothing replaces the wording. Judge these with care: on the first real study about one in three was wrong.</td></tr>' +
          '<tr><td>Accept</td><td>adds the row to your table. The phrase goes in word for word as the transcript has it, even where that wording is a mishearing by Zoom: it is the original your table has to record. You can change the sheet and the replacement first. The row then leaves the list.</td></tr>' +
          '<tr><td>Changing the replacement</td><td>type in the row\'s <em>Replace with</em> box, for instance to swap a marker such as [third party 4] for a pseudonym of your choosing. Qualcite keeps the change when you leave the box. Where Claude marked other rows as the same person, Qualcite offers to give them the same replacement. Each change is recorded.</td></tr>' +
          '<tr><td>People (the Third parties sheet)</td><td>Claude cannot see your table, so it cannot know a person\'s pseudonym. It gives each person a marker of their own, [third party 1], [third party 2] and so on. Where it could not tell who is who, or wrote a general replacement such as [name], the row goes into your table as <b>[a name]</b>, the indefinite marker: a person, not said which. The recording is there to check a passage against when you quote it. To keep one person apart, type a marker or a pseudonym in the row. Qualcite still <b>refuses</b> a numbered marker or a pseudonym that two rows share when Claude marked them as different people. Where nothing says whether two rows are one person, <em>Accept</em> asks you; <em>Accept all</em> does not.</td></tr>' +
          '<tr><td>Ordinary or very short words</td><td>a phrase such as "act", "Star" or "Bill" may be a name in one place and an ordinary word in fifty others, and your table replaces every one. The row says how many times your table would replace it, and in how many of the raw transcripts. <em>Accept</em> asks you to confirm; <em>Accept all</em> does not ask.</td></tr>' +
          '<tr><td>Reject</td><td>the row leaves the list and is not offered again.</td></tr>' +
          '<tr><td>Accept all</td><td>for a long list: reject the rows you do not want, one by one, then click <em>Accept all</em>. Every row still on the list goes into your table, each exactly as <em>Accept</em> would add it. Qualcite asks once whether to go ahead, and then asks nothing more. Only a row that cannot go into your table as it stands is left on the list, and the note under the button counts them.</td></tr>' +
          '<tr><td>Reject the n already in the table</td><td>appears beside <em>Accept all</em> when some rows are phrases your table already holds with a different replacement. The button rejects them all at once, after you confirm. Your table is not changed.</td></tr>' +
          '<tr><td>Contains a replacement, or a pseudonym</td><td>such a phrase is not the wording of the raw transcript, so it cannot go into your table as it stands. The row has a box for the raw wording: open the raw transcript yourself, type the words as it has them, then <em>Accept</em>. Or reject the row.</td></tr>' +
          '<tr><td>The record of decisions</td><td>every suggestion you accept or reject is written to <code>second_look.csv</code> in the <code>audit</code> folder of the locked store. Close it in Excel before deciding more rows.</td></tr></table>' +
          '<p>When the list is empty and the table reads right to you, start the run (step 3).</p>') +
        infoDialog('p-3', 'Step 3: The run', '<p class="lead">When you have checked the table, one click does the rest of the main line, and you need not watch it. Everything happens on this computer.</p>' +
          '<table><tr><td>1. The model</td><td>Qualcite checks the language model\'s server. If none is running it starts one, with the words that keep it shut in, and stops it again when the run ends. A server you started yourself is used as it is and left running. The Settings page says where the server\'s program and the model file are.</td></tr>' +
          '<tr><td>2. Mishearings</td><td>the model reads every raw transcript once more, looking for mishearings of the names your table holds. Each one it finds goes into your table at once, marked as the model\'s and not reviewed, and is applied. You review those rows afterwards in step 2.</td></tr>' +
          '<tr><td>3. Anonymise and normalise</td><td>what step 3 used to be: your table applied to every transcript. The anonymised copies go to the project folder; the normalised ones stay in the locked store.</td></tr>' +
          '<tr><td>4. Tidy</td><td>the model tidies the wording a piece of about 40 words at a time, with every name of your table hidden from it. Each piece is checked; the model\'s wording is kept only where every check passes, and otherwise the piece stays exactly as it was.</td></tr>' +
          '<tr><td>5. Twins</td><td>each interview\'s anonymised twin is made from its tidied wording by your table.</td></tr>' +
          '<tr><td>6 to 8</td><td>the project\'s text is built from the twins, with your coding carried across; the .qdpx file is brought up to date; the site is built.</td></tr>' +
          '<tr><td>How long</td><td>on this laptop, about eighteen minutes for an hour of interview to tidy, and a few minutes for each interview to look for mishearings. Windows is kept awake. You can leave this page; do not close Qualcite.</td></tr>' +
          '<tr><td>Stop, and start again</td><td><em>Stop the run</em> ends it after the question being asked. Everything answered is kept, so starting again goes on from there: only what has changed is done again. The same is true after a change to your table.</td></tr>' +
          '<tr><td>If the server falls over</td><td>a server Qualcite started is started again and the run goes on. A server you started is yours: the run stops and says so.</td></tr>' +
          '<tr><td>What does not wait</td><td>the site is built with the model\'s rows applied. What waits for your review of them is the export for an outside AI (the side line).</td></tr></table>') +
        infoDialog('p-3parts', 'One part by itself', '<p class="lead">The run does both of these. They are here for the times you want one of them alone, with no model: after adding a row of your own, to see what step 3 counts; or to build the project\'s text again after a correction.</p>' +
          '<table><tr><td>Anonymise the transcripts</td><td>applies your table to every transcript and writes the anonymised copies into the project folder and the normalised ones into the locked store. The raw files are untouched, and the result is the same every time.</td></tr>' +
          '<tr><td>transcripts not written</td><td>a transcript has a speaker who is not in your table. Go back to step 1, find the names again, fill in the new speaker, and build the table.</td></tr>' +
          '<tr><td>ambiguous</td><td>a first name shared by a researcher and the interviewee. Qualcite decided by who said it; check the audit file.</td></tr>' +
          '<tr><td>possible leftovers</td><td>a term from your table still appears in another form, often an ordinary word such as "mark". Check the audit file.</td></tr>' +
          '<tr><td>interviewee not identified</td><td>no speaker label in the transcript is one of the names on a row of the Participants sheet. The transcript is still anonymised, but it is named <code>Interview</code> and has no group. The note under the buttons says how to fix it.</td></tr>' +
          '<tr><td>Names of the files</td><td>each anonymised transcript is named from the table by the code of its participant (<code>P3</code>, <code>SL2</code>), never after the Zoom file.</td></tr></table>' +
          '<p>The audit folder is in the locked store and holds real names; it is never shown to an AI.</p>') +
        infoDialog('p-4', 'The side line: coding by an outside AI', '<p class="lead">The main line needs no outside AI. This is the one job an outside AI is given: to read the anonymised twins and your codebook and suggest coded passages. What it sends back is put onto the site through each twin\'s map.</p>' +
          '<table><tr><td>With Claude</td><td>Claude, in the Claude desktop app, is given the project folder and one sentence. Qualcite first writes the interviews, your codebook and a plain set of instructions into the project folder; the sentence names them.</td></tr>' +
          '<tr><td>By copy and paste</td><td>for an AI that cannot be given a folder, such as the University\'s Spark. You carry the text across yourself, a section at a time, and Qualcite checks what comes back exactly as it checks Claude\'s work.</td></tr>' +
          '<tr><td>No AI</td><td>coding is done by hand, on the site.</td></tr>' +
          '<tr><td>The folder an AI is given</td><td>the project folder, and only that. It holds anonymised material and nothing else. <strong>Never connect</strong> your OneDrive folder, a drive letter that stands for it, or <code>Qualcite-locked</code>.</td></tr>' +
          '<tr><td>It waits for your review</td><td>nothing is written for an outside AI while a row the model put into your table during the run is unreviewed (step 2).</td></tr></table>' +
          '<p>Qualcite itself never contacts an outside AI, and cannot check what you connect to one. Anonymised is not the same as unidentifiable: check that your ethics approval allows anonymised text to go to the AI you use.</p>') +
        infoDialog('p-look', 'A second look at the twins, on this computer', '<p class="lead">Your table can only replace what is in it. Before an interview\'s twin is written out for an outside AI, the language model on this computer reads the twin and lists anything in it that could still identify someone. This takes the place of the second look an outside AI used to take: nothing leaves this computer.</p>' +
          '<table><tr><td>What it reads</td><td>the anonymised twins, a piece at a time, with the same finding prompt as drafting the table and a note that the text is already anonymised.</td></tr>' +
          '<tr><td>What Qualcite takes off its list</td><td>everything Qualcite itself wrote: replacements in square brackets, participants\' codes, researchers\' labels. The model lists many of those; you never see them.</td></tr>' +
          '<tr><td>What comes of it</td><td>suggestions in step 2\'s list, in the wording of the raw transcript and with a replacement written by Qualcite. Nothing goes into your table until you accept it. After accepting, start the run again and take the second look again: only the twins that changed are read.</td></tr>' +
          '<tr><td>Wording it cannot place</td><td>where tidying reworded a passage, the model\'s words may not be in the raw transcript as written. Those are counted and listed in the project folder (<code>work/twin/second-look.json</code>, anonymised wording) for you to look at.</td></tr>' +
          '<tr><td>The export waits</td><td>nothing is written for an outside AI for an interview whose twin has not had this second look in its present wording.</td></tr>' +
          '<tr><td>What it is not</td><td>a guarantee. When it was measured the model found every name put back into a twin, and missed a role that fitted one person. Read the twins yourself too: step 3 opens the anonymised transcripts.</td></tr></table>') +
        infoDialog('p-report', 'The report', '<p class="lead">What the last run did, in numbers, and the record of what made it. No wording from an interview is in it.</p>' +
          '<table><tr><td>Kept and reverted</td><td>a piece is <em>kept</em> where the model\'s tidied wording passed every check. It is <em>reverted</em>, put back exactly as it was, where any check failed; the list says which check, and how often.</td></tr>' +
          '<tr><td>Share of words changed</td><td>within the kept pieces, how much of the wording differs from what Zoom wrote: stutters and fillers taken out, punctuation set right.</td></tr>' +
          '<tr><td>Possible leftovers</td><td>places where a term of your table still stands in another form. Each transcript\'s audit file, in the locked store, lists them.</td></tr>' +
          '<tr><td>What made it</td><td>the model file and its digest, the server\'s build and the command it was started with (the key is read from a file and is never in it), the prompts by version, the seed, the size of piece and the bounds of the checks. The same is kept in the folder <code>run</code> of the locked store for every run, for your methods record.</td></tr></table>') +
        infoDialog('p-4c', 'Build into the project', '<p class="lead">Makes the text of each interview that is coded, searched and shown on the site. The run does this; the button is for doing it alone.</p>' +
          '<table><tr><td>Which wording</td><td>the interview\'s twin, tidied on this computer, where the run has made one that is current; Zoom\'s own turns otherwise.</td></tr>' +
          '<tr><td>Running it again is safe</td><td>if a transcript has changed, its text is replaced and your coding is moved onto the new wording. The old text is kept in the project\'s <code>backups</code> folder, and any coding that could not be placed is listed there.</td></tr></table>') +
        infoDialog('p-4d', 'A first pass at coding', '<p class="lead">An AI reads the interviews and your codebook and suggests coded passages. Treat the result as a draft. Coding by hand is done on the site (step 5), where the codebook is kept too.</p>' +
          '<table><tr><td>Write the AI export</td><td>writes every interview\'s twin as numbered turns, your codebook, and Claude\'s instructions (<code>ai_export/HOW-TO-CODE.md</code>) into the project folder. Run it again whenever the transcripts or the codebook have changed.</td></tr>' +
          '<tr><td>Import codings</td><td>reads the file Claude wrote and adds its codings to the project. A coding whose words cannot be found in the turn it names is listed and left out; nothing is guessed. Researchers\' turns are never coded.</td></tr>' +
          '<tr><td>Recorded under</td><td>a name of its own (<em>' + esc(S.sum.ai_user) + '</em> for Claude, <em>' + esc(ai) + ' (auto)</em> by copy and paste), so AI codings can be told from yours. The names are set on the Settings page.</td></tr>' +
          '<tr><td>Waiting</td><td>an interview that is built into the project and has no coding at all.</td></tr></table>') +
        infoDialog('ho-i-src', 'Which interview', '<p class="lead">Copy and paste works on one interview at a time. The list says how far each has got.</p><p>What you have saved is kept: you can stop at any piece and carry on later from the next one. Keep one conversation for one interview.</p>') +
        infoDialog('ho-i-reply', 'The reply', '<p class="lead">Paste everything the AI replied, from its first character to its last. Anything it wrote around the answer does no harm.</p>' +
          '<table><tr><td>Check and save</td><td>finds the answer in the reply and checks it. If it passes it is saved; if not, nothing is saved and the page says what is wrong.</td></tr>' +
          '<tr><td>Copy the correction request</td><td>puts a message on the clipboard that tells the AI exactly what was wrong. Paste it into the same conversation, then paste the new reply here.</td></tr>' +
          '<tr><td>Accept as they are</td><td>offered for tidying when there are warnings but no errors: for example, a word the AI corrected. Read the warnings first.</td></tr>' +
          '<tr><td>Leave those out</td><td>offered for coding: keeps the codings that could be placed and drops the ones that could not.</td></tr>' +
          '<tr><td>Do this piece again</td><td>sets aside what was saved for it, so you can paste a new reply. For tidying, later pieces of that transcript are set aside too.</td></tr></table>') +
        infoDialog('ho-i-import', 'Import the codings', '<p class="lead">Adds the codings you have kept for this interview to the project, through the same import as Claude\'s.</p>' +
          '<table><tr><td>New codes</td><td>codes the AI proposed. Untick any you do not want: codings that used only those codes are left out with them.</td></tr>' +
          '<tr><td>Recorded under</td><td><em>' + esc(ai) + ' (auto)</em>, so they can be told from your own.</td></tr></table>') +
        infoDialog('p-5', 'Step 5: the site', '<p class="lead">Qualcite writes the project out as a site like the one AnonTranscripts built: every interview with its coded passages highlighted, the codebook, every passage for each code, a search, and Ethics and About pages. Since version 2 the site shows the words as they were spoken. The site is not part of Qualcite. It has a folder of its own and a program of its own.</p>' +
          '<table><tr><td>Real names</td><td>the project folder still holds anonymised text only, and that is all an AI is ever given. When the site is built, Qualcite puts back what step 3 replaced, from the record step 3 keeps in the locked store. A marker it cannot trace with certainty is left in square brackets and counted here.</td></tr>' +
          '<tr><td>Where it is</td><td>the folder <code>web</code> in the locked store, and nowhere else. It is identifiable: never connect it to an AI, never paste from it or show a picture of it to one.</td></tr>' +
          '<tr><td>Build the site</td><td>makes the whole site afresh from the project as it is now and puts it in place of the last one. Keep nothing of your own in its folder.</td></tr>' +
          '<tr><td>Open the site</td><td>starts the site\'s own program, in a green window of its own: the same as double-clicking <code>Open-site.cmd</code> in the site\'s folder. Qualcite does not have to be running. Started this way the site shows the project as it is now, plays each interview against its recording, and takes coding: select words on an interview\'s page and click a code. The codebook is kept on its Codebook page.</td></tr>' +
          '<tr><td>From its folder</td><td>double-clicking <code>index.html</code> opens the pages as they were last built. They can be read and searched, but are silent and cannot be coded.</td></tr>' +
          '<tr><td>Out of date</td><td>the pages in the folder are written only when you ask. If the project has changed since, this step says so.</td></tr></table>' +
          '<p><strong>Real names, in the text and in the recordings.</strong> The site is for the research team, on this computer. Do not publish or share it.</p>') +
        infoDialog('si-i-words', 'The words on the site', '<p class="lead">The title, the introduction on the Overview page, and the Ethics and About pages are yours to write. Qualcite starts each project with a neutral text; at the least, replace the two paragraphs in square brackets on the Ethics page.</p>' +
          '<table><tr><td>Plain text</td><td>type as you would in an email. A blank line starts a new paragraph.</td></tr>' +
          '<tr><td>Headings</td><td>a line that begins with <code>##</code> is a heading.</td></tr>' +
          '<tr><td>Lists</td><td>lines that begin with a hyphen and a space are a list.</td></tr>' +
          '<tr><td>Save / template</td><td>a box left empty goes back to the template. <em>Put the template back</em> does so for all four.</td></tr></table>' +
          '<p>Write nothing here that names a participant.</p>') +
        infoDialog('p-6', 'Step 6: the NVivo file', '<p class="lead">One file in the project\'s <code>qdpx</code> folder, in the REFI-QDA exchange format that NVivo, ATLAS.ti and MAXQDA open. You never have to make it: Qualcite rewrites it a moment after any change to the codebook, a coding, an interview\'s text, the groups or the project\'s name. There are no dated copies.</p>' +
          '<table><tr><td>Included</td><td>the anonymised text of every interview built into the project; the codebook with descriptions and colours; every coding with its coder and note; one Set for each participant group</td></tr>' +
          '<tr><td>Never included</td><td>recordings, raw transcripts, the Anonymisation Table</td></tr>' +
          '<tr><td>Checked against the standard</td><td><b>valid</b>: the file follows the REFI-QDA schema. <b>not validated</b>: the add-on that does the check is not installed; the file is written all the same. <b>not valid</b>: something is wrong with the file and Qualcite lists what.</td></tr>' +
          '<tr><td>Download</td><td>gives you this same file, brought up to date first</td></tr></table>') +
        infoDialog('i-nv', 'The NVivo file with recordings', '<p class="lead">For working in NVivo against the recordings. It holds real names, so it is written in the locked store (the folder <code>nvivo</code>) and nowhere else. It is made when you click the button, from the same wording as the site.</p>' +
          '<table><tr><td>Each interview</td><td>one video (or audio) item that points to its recording where it lies in the locked store. The recording is linked, never copied into the file.</td></tr>' +
          '<tr><td>Its transcript</td><td>beside the recording, one row for each turn, each row tied to its time, in the wording tidied on this computer with real names, and with your corrections. Click a row in NVivo to play from there.</td></tr>' +
          '<tr><td>Coding</td><td>every coding, under its coder\'s name. NVivo codes this kind of transcript by whole rows, so a turn is cut into separate rows wherever a coded passage begins or ends inside it. The time of a row that begins inside a turn is worked out and is approximate.</td></tr>' +
          '<tr><td>Also in it</td><td>the codebook; a Case for each interview with its group; a Set for each group; a memo about the file; and for each interview a memo of the notes on its codings.</td></tr>' +
          '<tr><td>No recording</td><td>an interview with no recording is written as an ordinary text, coded by position.</td></tr>' +
          '<tr><td>One way only</td><td>Qualcite never reads this file back. To bring coding done in NVivo into Qualcite, work on the anonymised <code>.qdpx</code> above. Qualcite replaces this file each time you click the button, so save your NVivo project under its own name.</td></tr>' +
          '<tr><td>Not yet known</td><td>whether NVivo opens it without complaint. It follows the layout that was tested with NVivo 15.7 in November 2026 and it is checked against the REFI-QDA standard, but NVivo itself is the test.</td></tr></table>') +
        infoDialog('i-qin', 'Bring codes and codings back', '<p class="lead">You can code in NVivo, export the project from there as a <code>.qdpx</code>, and bring the result back. Qualcite reads two things from the file: its codebook and its codings.</p>' +
          '<table><tr><td>Interviews</td><td>each interview in the file is matched to the same interview here, and its words in the file must be exactly the words here. If they differ at all, that interview is left out and counted as refused. An interview that is not in this project is never added.</td></tr>' +
          '<tr><td>Codes</td><td>a code this project does not have is added. A code this project already has is left exactly as it is here; differences are listed. Rename codes on the site, not in NVivo: a code renamed there comes back as a new code.</td></tr>' +
          '<tr><td>Codings</td><td>a coding this project does not have is added, under its coder\'s name. One already here is skipped.</td></tr>' +
          '<tr><td>Never</td><td>nothing is removed, and no text is ever taken from the file.</td></tr></table>' +
          '<p>Check the file first. Nothing is changed until you click Import, and a copy of the project file is put in <code>backups</code> before anything is.</p>');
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
      return 'Say to Claude:<blockquote class="say" id="say-' + jobId + '">' + esc(st.say[jobId]) + '</blockquote>' + copyBtn('say-' + jobId, 'Copy the sentence');
    }
    function pill(ok, yes, no, id) { return ok ? '<span class="pill ok" id="' + id + '">' + yes + '</span>' : '<span class="pill warn" id="' + id + '">' + no + '</span>'; }
    var CONNECT = '<li>Connect the project folder (above) to Claude, and nothing else.</li>';

    /* ----- the line at the top: the one thing that most needs doing now ----- */
    function now() {
      var fs = st.files, nAnon = fs.length, w = R.waiting, sg = st.suggestions.rows.length, msg, n;
      if (!st.locked_known) { msg = 'This computer does not know where the project\'s locked store is, so steps 1 to 3 are not available here. <a href="' + link('settings') + '">Confirm it on the Settings page</a>.'; n = 0; }
      else if (st.inbox || st.misplaced) { msg = (st.inbox ? plural(st.inbox, 'new download waits', 'new downloads wait') + ' in the inbox' : plural(st.misplaced, 'file is', 'files are') + ' in the wrong folder of the locked store') + '. Sort the inbox.'; n = 'store'; }
      else if (!st.raw) { msg = 'Put your Zoom downloads (transcripts, recordings, chat) in the <code>inbox</code> of the locked store, and sort it.'; n = 'store'; }
      else if (!st.review && !st.table) { msg = 'Find the names in the Zoom transcripts.'; n = 1; }
      else if (!st.table) { msg = 'Fill in the review workbook in Excel, then build the table.'; n = 2; }
      else if (st.run && st.run.running) { msg = 'The run is going: ' + esc(st.run.what) + ' (part ' + Math.min(st.run.done + 1, st.run.of) + ' of ' + st.run.of + '). You can leave this page; do not close Qualcite.'; n = 3; }
      else if (st.draft && st.draft.running) { msg = 'The model on this computer is reading the raw transcripts (' + st.draft.done + ' of ' + st.draft.of + ').'; n = 1; }
      else if (sg) { msg = plural(sg, 'suggestion waits', 'suggestions wait') + ' for your decision.'; n = 2; }
      else if ((st.held || []).length) { msg = plural(st.held.length, 'word in a correction you made on the site waits', 'words in corrections you made on the site wait') + ' for your decision. Until then the correction is not in the anonymised project.'; n = 2; }
      else if (!nAnon || !st.run.last) { msg = 'When the table reads right to you, start the run: it goes from your table to the built site by itself.'; n = 3; }
      else if (R.raw_without) { msg = plural(R.raw_without, 'raw transcript has', 'raw transcripts have') + ' no anonymised transcript yet. The usual cause is a speaker who is not in your table: find the names again, fill in the new speaker, build the table, and start the run.'; n = 1; }
      else if (!st.run.last.ok) { msg = 'The last run did not finish' + (st.run.last['stopped at'] ? ' (it stopped at: ' + esc(st.run.last['stopped at']) + ')' : '') + '. Start it again: it goes on from where it stopped.'; n = 3; }
      else if (stale() || w.not_built.n || w.changed.n) { msg = (stale() ? 'Your table or the transcripts have changed since ' + plural(stale(), 'interview was', 'interviews were') + ' tidied' : plural(w.not_built.n + w.changed.n, 'interview is', 'interviews are') + ' not in the project in ' + (w.not_built.n + w.changed.n === 1 ? 'its' : 'their') + ' present wording') + '. Start the run again: it does again only what has changed.'; n = 3; }
      else if (st.unreviewed) { msg = plural(st.unreviewed, 'row the model put into your table during the run waits', 'rows the model put into your table during the run wait') + ' for your review. Until then nothing is written for an outside AI to code.'; n = 2; }
      else if (st.no_group) { msg = plural(st.no_group, 'interview has', 'interviews have') + ' no group. Step 3 says why and what to do.'; n = 3; }
      else if (SI && !SI.exists) { msg = 'The site has not been built yet.'; n = 5; }
      else if (SI && SI.stale) { msg = 'The pages in the site\'s folder are older than the project.'; n = 5; }
      else if (st.look && st.look.running) { msg = 'The model on this computer is taking a second look at the twins.'; n = 'side'; }
      else if (st.route.code !== 'none' && st.look.state.twins > st.look.state['looked at in their present wording']) { msg = 'The main line is done. On the side line, ' + plural(st.look.state.twins - st.look.state['looked at in their present wording'], 'twin has', 'twins have') + ' not had a second look on this computer yet; until then nothing is written for an outside AI.'; n = 'side'; }
      else if (st.route.code !== 'none' && R.code.n) { msg = 'The main line is done. On the side line, ' + plural(R.code.n, 'interview has', 'interviews have') + ' no coding yet.'; n = 'side'; }
      else { msg = 'Nothing is waiting. The project, its NVivo file and its site are up to date.'; n = null; }
      $('#wf-now').innerHTML = '<div class="now' + (n === null ? ' done' : '') + '" id="now"><b>Now:</b> <span id="now-text">' + msg + '</span>' +
        (n ? ' <button type="button" class="go" data-goto="' + n + '">Go to ' + (n === 'store' ? 'the inbox' : n === 'side' ? 'the side line' : 'step ' + n) + '</button>' : '') + '</div>';
    }

    function stale() { var t = st.tidied || {}; return Math.max(0, (t['raw transcripts'] || 0) - (t['tidied and current'] || 0)); }
    function draw() {
      var off = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      var fs = st.files, nAnon = fs.length, nTidied = fs.filter(function (f) { return f.tidied; }).length;
      var nIn = fs.filter(function (f) { return f.in_project && !f.stale; }).length, nStale = fs.filter(function (f) { return f.stale; }).length;
      var w = R.waiting, rt = st.route;
      $('#wf-need').innerHTML = (st.locked_known && !st.openpyxl ? '<div class="error" style="margin-bottom:12px">Steps 1 to 3 need a small add-on for Python. Close Qualcite, double-click ' +
        '<b>Install-pipeline-requirements.cmd</b> in the <b>tools</b> folder inside the Qualcite folder, and start Qualcite again.</div>' : '') +
        (st.locked_known ? '' : '<div class="notice" style="margin-bottom:12px"><b>Steps 1 to 3 are not available on this computer yet.</b> ' + esc(st.why) + ' <a href="' + link('settings') + '">Go to Settings</a></div>');
      now();
      /* the locked store */
      $('#b0').innerHTML = st.locked_known ? '<div class="locked-line"><code>' + esc(st.locked) + '</code></div>' +
        '<p class="small muted">Drop new Zoom downloads into the <code>inbox</code>, then sort it: each file is moved to the folder for its kind.</p>' +
        '<div class="grid"><div class="stat' + (st.inbox ? ' hot' : '') + '"><b id="n-inbox">' + st.inbox + '</b>waiting in <code>inbox</code></div>' +
        '<div class="stat"><b id="n-raw">' + st.raw + '</b>transcripts in <code>raw</code></div><div class="stat"><b id="n-rec">' + st.recordings + '</b>video in <code>recordings</code></div>' +
        '<div class="stat"><b id="n-audio">' + st.audio + '</b>audio in <code>audio</code></div><div class="stat"><b id="n-chat">' + st.chat + '</b>chat files in <code>chat</code></div>' +
        '<div class="stat"><b>' + st.with_recording + '</b>interviews matched to a recording</div></div>' +
        (st.misplaced ? '<div class="notice" id="misplaced">' + plural(st.misplaced, 'file is', 'files are') + ' in the wrong folder (a chat file among the transcripts, or an audio file among the video). <em>Sort the inbox</em> moves ' + (st.misplaced === 1 ? 'it' : 'them') + '.</div>' : '') +
        '<p style="margin-bottom:0"><button class="' + (st.inbox || st.misplaced ? 'primary' : '') + '" data-act="sort">Sort the inbox</button> <button data-open="inbox">Open the inbox</button> ' +
        '<button data-open="locked">Open the locked store</button> <button class="link" data-reload>Count again</button></p>'
        : '<p class="small muted" style="margin:0">' + esc(st.why) + '</p>';
      /* 1 to 3 */
      $('#b1').innerHTML = '<p class="small muted">Qualcite lists every speaker and every likely name in an Excel workbook. On its Speakers sheet you say who is a participant' + (st.groups.length ? ' and which group each belongs to' : '') + '; Qualcite gives each participant a code.</p>' +
        '<p><button class="primary" data-act="scan"' + off + '>Find the names</button> <button data-open="review"' + off + '>Open the review workbook</button></p>' +
        '<p class="small muted">Then, if the language model on this computer is set up: it reads the raw transcripts and adds what a scan cannot see. Nothing leaves this computer.</p>' +
        '<p><button id="dr-go" data-draft="' + (st.draft.running ? 'stop' : 'start') + '"' + off + (st.draft.stopping ? ' disabled' : '') + '>' + (st.draft.running ? 'Stop the model' : 'Add what the model on this computer finds') + '</button> <span id="dr-state" class="small muted"></span></p><div id="dr-out"></div>';
      drawDraft();
      state(1, st.review || st.table, st.review ? 'workbook written' : st.table ? 'done' : st.locked_known ? 'not started' : 'not available here');
      $('#b2').innerHTML = '<p class="small muted">Your Anonymisation Table says what each name becomes, and which spellings are one name. Build it from the review workbook, decide the suggestions below, and read it through. When it reads right, go to step 3: nothing else waits for you.</p>' +
        '<p><button class="primary" data-act="build"' + off + '>Build the table from my decisions</button> <button data-open="table"' + off + '>Open the table</button> <button data-open="check"' + off + '>Open the table check</button></p>' +
        '<p class="small muted">The table check is written afresh from your table each time you open it. It shows real wording.</p>';
      state(2, st.table, st.table ? 'table built' : st.locked_known ? 'not built' : 'not available here');
      $('#pa-add').disabled = !st.locked_known;
      $('#pg-open').disabled = !st.locked_known;
      $('#sugwrap').hidden = !st.suggestions.rows.length && !st.suggestions.exists && !st.draft.last;
      drawSug();
      drawMade();
      drawHeld();
      $('#pg-recn').textContent = !st.locked_known ? 'not available on this computer.' : st.decisions ? st.decisions + (st.decisions === 1 ? ' decision so far.' : ' decisions so far.') : 'none yet.';
      var unid = st.groups.length ? Math.min(st.not_identified || 0, st.no_group) : 0, blank = st.no_group - unid;
      var run = st.run, canRun = st.locked_known && st.table && !st.draft.running;
      $('#b3run').innerHTML = '<p class="small muted">For when your table reads right to you. Qualcite starts the language model if it is not running, looks once more for mishearings of the names in your table, anonymises and normalises every transcript, tidies the wording, makes the anonymised twins, builds the project and its .qdpx file, and builds the site. Nothing leaves this computer.</p>' +
        '<p><button class="primary" id="run-go" data-run="' + (run.running ? 'stop' : 'start') + '"' + (canRun || run.running ? '' : ' disabled title="Needs the locked store and a table"') + (run.stopping ? ' disabled' : '') + '>' + (run.running ? 'Stop the run' : run.last && !run.last.ok ? 'Start the run again' : 'Start the run') + '</button> <span id="run-state" class="small muted"></span></p>';
      drawRun();
      $('#b3').innerHTML = '<p class="small muted">The run does both of these. Each is here for when you want it alone, with no model.</p>' +
        '<p><button data-act="apply"' + off + '>Anonymise the transcripts</button> <button data-open="audit"' + off + '>Open the audit folder</button> <button data-open="anonymised">Open the anonymised transcripts</button> <button data-open="candidates">Open the list of phrases worth a look</button></p>' +
        (blank ? '<div class="notice" id="nogroup"><b>' + plural(blank, 'interview has', 'interviews have') + ' no group.</b> Qualcite never assigns one. To fix it: click <em>Open the table</em> (step 2), go to the <b>Participants</b> sheet, ' +
          'choose the group for each participant in the <b>Group</b> column (one of: ' + st.groups.map(esc).join(', ') + '), save and close Excel, then anonymise again. The transcript is renamed to start with its group and keeps its coding.</div>' : '') +
        (unid ? '<div class="notice" id="noperson"><b>' + plural(unid, 'interview is', 'interviews are') + ' not matched to a participant, so ' + (unid === 1 ? 'it has' : 'they have') + ' no group.</b> ' +
          'This is not about the Group column. In ' + (unid === 1 ? 'this transcript' : 'each of these transcripts') + ' no speaker label is one of the names on a row of the <b>Participants</b> sheet, ' +
          'so Qualcite cannot tell whose interview it is and has named it <code>Interview</code>. To fix it: click <em>Open the audit folder</em>; the audit file of each such transcript says <em>Interviewee: not identified</em> and lists its speaker labels. ' +
          'Open the table (step 2), go to the <b>Participants</b> sheet, and add the participant\'s label, exactly as the audit file writes it, to that participant\'s row in the <b>Real-name variants</b> column (after a semicolon if the cell already has something). ' +
          'Save and close Excel, then anonymise again. The transcript is renamed by the code of its participant and keeps its coding.</div>' : '');
      state(3, run.last && run.last.ok && !run.running && !stale(), run.running ? 'running' : !run.last ? (nAnon ? nAnon + ' anonymised; not run yet' : 'not run yet') : (run.last.ok ? 'finished ' : 'stopped ') + when(run.last.when) + (blank ? '; ' + blank + ' with no group' : '') + (unid ? '; ' + unid + ' not matched to a participant' : ''));
      drawReport();
      /* the side line: the folder an outside AI is given */
      $('#bside').innerHTML = '<p class="small muted">The folder an outside AI is given: the project folder, and nothing else. It holds anonymised material only. <strong>Never connect</strong> the OneDrive folder, a drive that stands for it (such as O:), or <code>Qualcite-locked</code>.</p>' +
        '<div class="row"><div class="locked-line" style="flex:1"><code id="ho-path">' + esc(S.sum.folder) + '</code></div>' + copyBtn('ho-path', 'Copy the path') + '</div>' +
        '<h3>A second look at the twins, on this computer' + info('p-look', 'About the second look') + '</h3>' +
        '<p class="small muted">Before a twin goes out, the language model on this computer reads it and lists anything in it that could still identify someone. What it finds comes to step 2 for your decision. Nothing leaves this computer.</p>' +
        '<p><button id="look-go" data-look="' + (st.look.running ? 'stop' : 'start') + '"' + ((st.locked_known && st.look.state.twins && !st.run.running && !st.draft.running) || st.look.running ? '' : ' disabled title="Needs twins: start the run (step 3) first"') + (st.look.stopping ? ' disabled' : '') + '>' + (st.look.running ? 'Stop the second look' : 'Take a second look at the twins') + '</button> <span id="look-state" class="small muted"></span></p><div id="look-out"></div>' +
        (st.unreviewed ? '<div class="notice" id="side-waits">' + plural(st.unreviewed, 'row the model put into your table waits', 'rows the model put into your table wait') + ' for your review (step 2). Until then nothing is written for an outside AI.</div>' : '');
      drawLook();
      /* 4c */
      var gone = S.sum.sources.filter(function (x) { return x.missing; });
      $('#jr-c').innerHTML = '';
      $('#jb-c').innerHTML = '<p class="small muted">Makes the text of each interview that is coded and shown on the site, from its twin where there is one. Your coding is carried across to the new wording.</p>' +
        '<p><button data-act="finish">Build into the project</button></p>' +
        (nAnon ? '<table id="pf"><tr><th>Anonymised transcript</th><th>In the project</th></tr>' +
          fs.map(function (f) {
            return '<tr><td>' + esc(f.name) + '</td><td>' +
              (f.in_project ? (f.wording === 'model' ? 'yes, tidied on this computer' : f.wording === 'tidied' ? 'yes, tidied wording' : 'yes, Zoom\'s turns') + (f.stale ? ' <span class="pill warn">changed since: start the run again</span>' : '') : 'no') + '</td></tr>';
          }).join('') + '</table>' : '') +
        (gone.length ? '<p class="small" id="gone">In the project, but no longer among the anonymised transcripts: ' + gone.map(function (x) {
          return '<b>' + esc(x.name) + '</b> <button class="link" data-rmsrc="' + x.id + '">remove it and its codings</button>';
        }).join('; ') + '</p>' : '');
      state('4c', nAnon && nIn === nAnon, nIn + ' of ' + nAnon + ' in the project' + (nStale ? '; ' + nStale + ' changed since' : ''));
      /* the side line: coding */
      $('#jr-d').innerHTML = routeSwitch('code', [['claude', 'with Claude'], ['paste', 'by copy and paste: ' + esc(ai)], ['none', 'no AI: by hand, on the site']]);
      var codedNames = namesOf('not_coded', 'built in, with no coding') || (nIn ? '<p class="small muted">Every interview that is built into the project has some coding.</p>' : '');
      $('#jb-d').innerHTML = rt.code === 'none' ? '<p class="small muted">No AI codes the interviews. Code by hand on the site: build it and open it in step 5, select words on an interview\'s page, and click a code.</p>'
        : codedNames + (rt.code === 'claude' ? '<ol class="steps"><li><button type="button" data-act="ai-export">Write the AI export</button> ' +
            pill(R.code.ready, 'ready', R.code['export'] === 'behind' ? 'the export is behind the project' : 'not written', 'ready-code') + '</li>' + CONNECT +
            '<li>' + sentence('code', R.code.ready || R.code['export'] === 'behind', 'The sentence to give Claude appears here once the export is written.') + '</li>' +
            '<li>Claude writes a file of codings (<code>ai_export/codings.json</code>)' + (R.code.returned ? ': <b>one is there now</b>' : '') + '. Import it: ' +
            '<span class="row" style="margin-top:6px"><input type="text" id="ai-user" value="' + esc(S.sum.ai_user) + '" title="The name these codings are recorded under" style="max-width:200px"> <button type="button" class="primary" id="ai-im">Import codings</button></span><div id="ai-imo"></div></li></ol>'
            : '<ol class="steps"><li>' + (S.sum.paste_url ? '<a href="' + esc(S.sum.paste_url) + '" target="_blank" rel="noopener noreferrer">Open ' + esc(ai) + '</a> in a new tab, and k' : 'K') + 'eep one conversation for one interview.</li>' +
            '<li>Choose the interview below, and carry each section across. Each paste carries your codebook with it.</li><li>When every section has its codings, import them below.</li></ol>') +
          '<p class="small muted">Coding by hand, and the codebook itself, are on the site (step 5).</p>';
      $('#pc-wrap').hidden = rt.code !== 'paste';
      state('4d', rt.code !== 'none' && nIn && !R.code.n, rt.code === 'none' ? 'by hand' : R.code.n ? R.code.n + ' waiting' : nIn ? 'nothing waiting' : 'nothing yet');
      /* the copy-and-paste box keeps what is in it */
      fillSelect(C, R.paste.code.filter(function (x) { return x.stage !== 'notbuilt'; }), function (x) {
        return x.name + ' (' + (x.stage === 'imported' ? 'imported' : x.saved.length + ' of ' + x.sections + ' sections kept') + '; ' + plural(x.codings, 'coding') + ' in the project)';
      }, 'No interview is built into the project yet: start the run (step 3).');
    }
    /* Step 4: Claude's suggestions. Each row carries what Qualcite found when it judged the row
       on this computer: not raw wording (needs_raw), cannot be accepted as it stands (block),
       a replacement in use for another phrase (ask), an ordinary or very short word (check). */
    function sugNotes(r) {
      return (r.origin === 'local' ? ' <span class="pill ok" title="Found by the language model on this computer, in the raw transcripts">model on this computer</span>' : '') +
        (r.certain ? '' : ' <span class="pill">judgement call</span>') +
        (r.group > 1 ? ' <span class="pill" title="These rows were marked as one person or thing">same ' + (r.origin === 'local' ? 'person or thing' : 'person') + ': ' + r.group + ' rows</span>' : '') +
        (r.normal && r.normal !== r.term ? '<div class="small muted sg-normal">Normal form: <b>' + esc(r.normal) + '</b></div>' : '') +
        (r.only ? '<div class="small sg-check sg-only">Also an ordinary word or name, so it is replaced only where it was found: ' + plural(r.only.split(';').length, 'cue') + '.</div>' : '') +
        (r.needs_raw === 'marker' ? ' <span class="pill warn">contains a replacement</span>'
          : r.needs_raw === 'pseudonym' ? ' <span class="pill warn">contains the pseudonym ' + esc(r.pseudonym) + '</span>'
          : r.found_in || r.origin === 'local' ? '' : ' <span class="pill warn">not found in the transcripts now</span>') +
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
    /* Above the list: how many decisions are still being written, and the last three that can be taken back. */
    var sugQ = Promise.resolve(), sugBusy = 0;
    function sugExtras() {
      var e = $('#pg-extras'), sg = st.suggestions, undo = sg.undo || [], all = $('#pg-all');
      if (!e) return;
      e.innerHTML = (sugBusy ? '<p class="small muted" id="pg-saving">Writing ' + plural(sugBusy, 'decision') + ' to your table\u2026 carry on; do not close this page until this line has gone.</p>' : '') +
        (undo.length ? '<p class="small" id="pg-undo">Last decisions: ' + undo.map(function (u) {
          return '<span class="pill">' + esc(u.term) + ' (' + esc(u.action) + ') <button type="button" class="link" data-sug="undo" data-id="' + esc(u.id) + '">Undo</button></span>';
        }).join(' ') + '</p>' : '');
      if (all && sg.rows.length) all.innerHTML = sugAll(sg);
    }
    function drawSug() {
      var sg = st.suggestions, rows = sg.rows, offS = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      $('#pg').innerHTML = (sg.problem ? '<div class="error">' + esc(sg.problem) + '</div>' : '') +
        '<div id="pg-extras"></div>' +
        (rows.length ? '<div id="pg-all">' + sugAll(sg) + '</div>' : '') +
        (rows.length ? '<table class="sug"><tr><th>Phrase, as it appears</th><th>Sheet</th><th>Replace with</th><th>Where, and why</th><th></th></tr>' + rows.map(function (r) {
          var cx = (r.context || []).map(function (c) {
            return '<div class="small made-cx">' + esc(c.before) + '<mark>' + esc(c.hit) + '</mark>' + esc(c.after) +
              ' <span class="muted">(' + esc(c.speaker) + ', ' + esc(c.time) + ', ' + esc(c.file) + ')</span></div>';
          }).join('') + (r.places > 3 ? '<div class="small muted">' + r.places + ' places in all; the first three shown.</div>' : '');
          return '<tr data-row="' + r.id + '"><td><b>' + esc(r.term) + '</b><span class="sg-notes">' + sugNotes(r) + '</span>' + cx +
            (r.needs_raw ? '<div><input type="text" data-raw placeholder="The raw wording, as the raw transcript has it"' + offS + '></div>' : '') + '</td>' +
            '<td><select><option value="">(choose)</option>' + sg.sheets.map(function (x) { return '<option' + (x === r.sheet ? ' selected' : '') + '>' + x + '</option>'; }).join('') + '</select></td>' +
            '<td><input type="text" data-sub value="' + esc(r.substitution) + '"' + offS + '></td>' +
            '<td class="small muted">' + (r.context && r.context.length ? '' : esc(r.where) + '<br>') + esc(r.why || '') + '</td>' +
            '<td class="acts"><button type="button" data-sug="accept" data-id="' + r.id + '"' + offS + '>Accept</button> ' +
            '<button type="button" data-sug="reject" data-id="' + r.id + '"' + offS + '>Reject</button></td></tr>';
        }).join('') + '</table>'
          : '<p class="small muted" id="pg-none">' + (sg.exists || st.draft.last ? 'No suggestions are waiting for a decision.' : 'Nothing has been suggested yet: neither by the model on this computer (step 1) nor by an outside second look.') +
            (sg.accepted ? ' ' + sg.accepted + ' accepted so far.' : '') + '</p>') +
        (sg.rejected_before ? '<p class="small muted">' + sg.rejected_before + ' suggestion' + (sg.rejected_before === 1 ? '' : 's') + ' you rejected before ' + (sg.rejected_before === 1 ? 'is' : 'are') + ' not shown again.</p>' : '');
      sugExtras();
    }
    /* Step 2: a correction made on the site that brings in a word the table does not know. The word
       comes from the locked store for this screen; nothing of it is written to the project folder. */
    var madeQ = Promise.resolve(), madeBusy = 0, madeSeen = false;
    function drawMade() {
      var rows = st.made || [], undo = st.undo || [], offS = st.locked_known ? '' : ' disabled';
      if (rows.length || madeBusy) madeSeen = true;        // the section is for rows left by an earlier version, and for the tidying run to come
      if (!madeSeen) undo = [];
      $('#madewrap').hidden = !rows.length && !undo.length && !madeBusy;
      $('#pm').innerHTML = (madeBusy ? '<p class="small muted" id="pm-saving">Writing ' + plural(madeBusy, 'decision') + ' to your table\u2026 carry on; do not close this page until this line has gone.</p>' : '') + (undo.length ? '<p class="small" id="pm-undo">Removed: ' + undo.map(function (u) {
          return '<span class="pill">' + esc(u.term) + ' <button type="button" class="link" data-made="undo" data-id="' + esc(u.id) + '"' + offS + '>Undo</button></span>';
        }).join(' ') + '</p>' : '') +
        (rows.length ? '<p class="small muted">Each is a wording the model judged to be a mishearing of a name your table holds, shown in the sentence it stands in. It is in your table now and step 3 applies it. <b>Reviewed</b> if it is right; <b>Remove</b> if it is not (the last three removes can be undone). Until you have, nothing is written for an outside AI to code.</p>' +
        '<p><button type="button" data-made="review-all"' + offS + '>Mark all ' + rows.length + ' as reviewed</button></p>' +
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
            '<td class="acts"><button type="button" data-made="review"' + offS + '>Reviewed</button> <button type="button" data-made="remove"' + offS + '>Remove</button></td></tr>';
        }).join('') + '</table>' : '');
    }
    /* Step 1: the model on this computer reading the raw transcripts. The page is told how far it has
       got, and counts; nothing from a transcript. */
    var draftTimer = null;
    function drawDraft() {
      var d = st.draft, e = $('#dr-state'), o = $('#dr-out');
      if (!e) return;
      e.textContent = d.running ? (d.stopping ? 'Stopping after this question…' : 'Reading: ' + d.done + ' of ' + d.of + ' (' + (d.what === 'mishearings' ? 'looking for mishearings' : 'finding') + '). You can leave this page; do not close Qualcite.')
        : d.error ? '' : d.last ? 'Last run ' + esc(String(d.last.when).replace('T', ' ').slice(0, 16)) + (d.last.stopped ? ' (stopped part-way)' : '') + '.' : 'Not run yet.';
      var c = d.counts || (d.last && d.last.counts);
      o.innerHTML = (d.error ? '<div class="error" id="dr-err">' + esc(d.error) + '</div>' : '') +
        (c && !d.running ? '<details id="dr-counts"><summary class="small">What the last run counted</summary><table class="small">' + Object.keys(c).sort().map(function (k) { return '<tr><td>' + esc(k) + '</td><td class="num">' + c[k] + '</td></tr>'; }).join('') + '</table></details>' : '');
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
    var PART_NAMES = ['the model', 'mishearings', 'apply', 'tidy', 'twins', 'project', 'qdpx', 'site'];
    function drawRun() {
      var d = st.run, e = $('#run-state'), o = $('#run-out');
      if (!e) return;
      e.textContent = d.running ? (d.stopping ? 'Stopping after the question now being asked\u2026' : 'Part ' + Math.min(d.done + 1, d.of) + ' of ' + d.of + ': ' + d.what + '. You can leave this page; do not close Qualcite.')
        : d.last ? 'Last run ' + when(d.last.when) + (d.last.ok ? ', finished' : d.last.stopped ? ', stopped part-way' : ', not finished') + '.' : 'Not run yet.';
      o.innerHTML = (d.running ? '<ol class="parts" id="run-parts">' + PART_NAMES.map(function (k, i) { return '<li class="' + (i < d.done ? 'done' : i === d.done ? 'doing' : '') + '">' + k + '</li>'; }).join('') + '</ol>' : '') +
        (!d.running && (d.error || (d.last && d.last.why)) ? '<div class="error" id="run-err">' + esc(d.error || d.last.why) + '</div>' : '');
      clearTimeout(runTimer);
      if (d.running) runTimer = setTimeout(function () {
        if (!alive || !$('#run-state')) return;
        api(P('prep/run'), null, true).then(function (r) {
          var was = st.run.running; st.run = r;
          if (was && !r.running) return load(true).then(function () { toast(r.last && r.last.ok && !r.error ? 'The run has finished' : 'The run stopped', !(r.last && r.last.ok)); });
          var b = $('#run-go'); if (b) { b.dataset.run = r.running ? 'stop' : 'start'; b.disabled = !!r.stopping; }
          drawRun(); now();
        }, function () { drawRun(); });
      }, 2500);
    }
    var lookTimer = null;
    function drawLook() {
      var d = st.look, e = $('#look-state'), o = $('#look-out');
      if (!e) return;
      var s = d.state || {}, n = s.twins || 0, done = s['looked at in their present wording'] || 0, left = s['left for you to find in the transcript'] || 0;
      e.textContent = d.running ? (d.stopping ? 'Stopping after this question\u2026' : 'Reading twin ' + Math.min(d.done + 1, d.of) + ' of ' + d.of + '. You can leave this page; do not close Qualcite.')
        : !n ? 'There are no twins yet: the run (step 3) makes them.' : done + ' of ' + n + (n === 1 ? ' twin has' : ' twins have') + ' had a second look in ' + (n === 1 ? 'its' : 'their') + ' present wording.';
      var c = d.last && d.last.counts;
      o.innerHTML = (d.error && !d.running ? '<div class="error" id="look-err">' + esc(d.error) + '</div>' : '') +
        (left && !d.running ? '<div class="notice" id="look-left">' + plural(left, 'wording the model pointed to is', 'wordings the model pointed to are') + ' not in the raw transcript as written, so Qualcite could not make a suggestion of ' + (left === 1 ? 'it' : 'them') + '. ' + (left === 1 ? 'It is' : 'They are') + ' listed, in anonymised wording with the interview and the time, in <code>work/twin/second-look.json</code> in the project folder. Look at each place; if it identifies someone, add the raw wording with <em>A row of your own</em> (step 2).</div>' : '') +
        (c && !d.running ? '<details id="look-counts"><summary class="small">What the last second look counted (' + when(d.last.when) + ')</summary><table class="small">' + rowsOf(c) + '</table></details>' : '');
      clearTimeout(lookTimer);
      if (d.running) lookTimer = setTimeout(function () {
        if (!alive || !$('#look-state')) return;
        api(P('prep/look'), null, true).then(function (r) {
          var was = st.look.running; st.look = r;
          if (was && !r.running) return load(true).then(function () { toast(r.error ? 'The second look stopped' : 'The second look has finished', !!r.error); });
          drawLook();
        }, function () { drawLook(); });
      }, 2500);
    }
    function rowsOf(o) { return Object.keys(o || {}).map(function (k) { var v = o[k]; return '<tr><td>' + esc(k) + '</td><td class="num">' + esc(v !== null && typeof v === 'object' ? JSON.stringify(v) : v) + '</td></tr>'; }).join(''); }
    function drawReport() {
      var L = st.run.last, e = $('#b4');
      if (!e) return;
      if (!L) { e.innerHTML = '<p class="small muted" id="rp-none">There has been no run yet. The report appears here when one ends.</p>'; state(4, false, 'no run yet'); return; }
      var rp = L.report || {}, mins = Math.round((L.seconds || 0) / 60);
      var facts = {}; ['qualcite', 'model file', 'chosen in Phase 0', 'model file sha256', 'server build', 'context', 'server started by Qualcite', 'server started again',
        'server command (the key is read from a file and is not in it)', 'prompts', 'seed', 'temperature', 'piece words', 'bounds'].forEach(function (k) { if (L[k] !== undefined && L[k] !== '') facts[k] = L[k]; });
      e.innerHTML = '<p id="rp-head">The run of <b>' + when(L.when) + '</b> ' + (L.ok ? 'finished' : L.stopped ? 'was stopped' + (L['stopped at'] ? ' at: ' + esc(L['stopped at']) : '') : 'did not finish' + (L['stopped at'] ? ' (at: ' + esc(L['stopped at']) + ')' : '')) + ', after ' + (mins ? plural(mins, 'minute') : plural(L.seconds || 0, 'second')) + '.</p>' +
        (rp[UNREV] ? '<div class="notice" id="rp-review">' + plural(rp[UNREV], 'row the model made for a mishearing is', 'rows the model made for mishearings are') + ' in your table and applied, not yet reviewed by you. Review them in <button type="button" class="link" data-goto="2">step 2</button>. The site did not wait; the export for an outside AI does.</div>' : '') +
        '<table class="small" id="rp-table">' + rowsOf(rp) + '</table>' +
        '<details id="rp-parts"><summary class="small">Everything each part counted</summary>' + PART_NAMES.filter(function (k) { return L.parts && L.parts[k] && Object.keys(L.parts[k]).length; }).map(function (k) {
          return '<h4>' + k + ((L['seconds for each part'] || {})[k] !== undefined ? ' <span class="small muted">(' + L['seconds for each part'][k] + ' s)</span>' : '') + '</h4><table class="small">' + rowsOf(L.parts[k]) + '</table>';
        }).join('') + '</details>' +
        '<details id="rp-made"><summary class="small">What made it (for your methods record)</summary><table class="small">' + rowsOf(facts) + '</table></details>' +
        '<p class="small muted">Numbers and facts about the program only. The same record is kept for every run in the folder <code>run</code> of the locked store. <button type="button" data-open="audit"' + (st.locked_known ? '' : ' disabled') + '>Open the audit folder</button> for what was replaced in each transcript.</p>';
      state(4, L.ok, (L.ok ? 'finished ' : 'not finished ') + when(L.when));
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
            '<td class="acts"><button type="button" data-held="replace">Replace</button> <button type="button" data-held="keep">Keep</button> ' +
            '<button type="button" data-held="ignore">Ignore the correction</button></td></tr>';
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
        ? '<div class="counts" id="pt-all">Every piece of this transcript is saved. <button type="button" id="pt-check">Check the tidied wording</button> Then build it into the project: 4c, below.<span id="pt-checkout"></span></div>'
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
        api(P('prep/tidy-check'), {}).then(function (r) { $('#pt-checkout').textContent = ' ' + (r.counts.errors ? 'There are errors to fix: the list is under 4b. ' : '') + 'Across all transcripts: ' + counts(r.counts); });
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
      state(6, d.exists && !d.pending && !d.error && d.validated !== 'invalid', !d.exists ? 'not written yet' : d.pending ? 'being written' : d.validated === 'valid' ? 'current, valid' : d.validated === 'invalid' ? 'not valid' : 'current');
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
    }
    function loadNvivo() { return api(P('nvivo/status'), null, true).then(showNvivo, function () {}); }
    loadNvivo();
    $('#nv-build').onclick = function () {
      var b = this, label = b.textContent;
      b.disabled = true; b.textContent = 'Writing…';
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
    /* ----- step 5: the site, in its own folder ----- */
    function showSite(d) {
      SI = d;
      var c = d.counts || {}, rs = d.restoring || {}, html = '<div class="locked-line"><code id="si-path">' + esc(d.folder) + '</code></div>';
      if (!d.exists) {
        html += '<p class="muted" id="si-built">Not built yet. The site will be written to the folder above, in the locked store.</p>';
      } else {
        html += '<p id="si-built"><b>Last built:</b> ' + esc(when(d.built)) + ' ' + (d.stale ? '<span class="pill warn" id="si-stale">out of date</span>' : '<span class="pill ok" id="si-fresh">up to date</span>') +
          '<br><span class="small muted">' + (c.pages || 0) + ' pages &middot; ' + (c.interviews || 0) + ' interviews, ' + (c.codes || 0) + ' codes, ' + (c['coded passages'] || 0) + ' coded passages' +
          (c.groups ? ', ' + c.groups + ' groups' : '') + '<br><span id="si-restored">Real wording put back in ' + plural(rs.restored || 0, 'place') +
          (rs['not restored'] ? '; <b>' + plural(rs['not restored'], 'marker') + ' left as ' + (rs['not restored'] === 1 ? 'it is' : 'they are') + '</b>, to check against the recording' : '') +
          (rs['turns edited'] ? '; ' + plural(rs['turns edited'], 'turn') + ' corrected by you' + (rs['corrections held'] ? ' (' + rs['corrections held'] + ' held: step 2)' : '') : '') +
          (rs['corrections set aside'] ? '; <b>' + plural(rs['corrections set aside'], 'correction') + ' set aside</b>: the site marks each' : '') + '</span></span></p>' +
          (d.stale ? '<div class="notice">The project has changed since these pages were written. Opened with <b>Open the site</b>, the site shows the project as it is now all the same; build it again to bring the pages in its folder up to date.</div>' : '');
      }
      if (d.not_built) html += '<p class="small muted">' + plural(d.not_built, 'interview has', 'interviews have') + ' not been built into the project yet (step 3: start the run), so ' + (d.not_built === 1 ? 'it has' : 'they have') + ' no page.</p>';
      if (!d.store) html += '<div class="notice" id="si-nostore">This computer does not know where the locked store is. The site holds real names and is written there, so it cannot be built or opened here until the store is confirmed (Settings).</div>';
      if (d.no_record) html += '<div class="notice" id="si-norecord">' + plural(d.no_record, 'interview was', 'interviews were') + ' anonymised before Qualcite 2 and ' + (d.no_record === 1 ? 'has' : 'have') + ' no record of what was replaced, so ' + (d.no_record === 1 ? 'its' : 'their') + ' real wording cannot be put back yet. Run step 3 (Apply) once: the anonymised transcripts come out the same, and the record is written.</div>';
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
      state(5, d.exists && !d.stale, !d.exists ? 'not built' : d.stale ? 'out of date' : 'built');
      if (st && R) now();
    }
    $('#si-build').onclick = function () {
      var b = this, label = b.textContent;
      b.disabled = true; b.textContent = 'Building…';
      api(P('site/build'), {}).then(function (d) { toast('The site is built'); showSite(d); }, function () {})
        .then(function () { b.disabled = false; b.textContent = label; });
    };
    $('#si-open').onclick = function () {
      api(P('site/open'), {}).then(function () { toast('The site is opening in a window of its own'); }, function () {});
    };
    $('#si-save').onclick = function () {
      api(P('site/text'), { title: $('#si-title').value === S.sum.name ? '' : $('#si-title').value, lede: $('#si-lede').value, ethics: $('#si-ethics').value, about: $('#si-about').value })
        .then(function (d) { siteFilled = false; showSite(d); toast('Saved. Build the site to write it to the pages.'); });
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
        if (keep) $$('pre.out, p.counts', main).forEach(function (p) { if (!p.hidden && p.id) kept[p.id] = [p.textContent, p.className]; });
        st = both[0]; R = both[1];
        draw();
        Object.keys(kept).forEach(function (id) { var p = document.getElementById(id); if (p) { p.hidden = false; p.textContent = kept[id][0]; p.className = kept[id][1]; } });
        return api(P('site/status'), null, true).then(showSite, function () {});
      });
    }
    function say(n, r, line) {
      var pc = $('#sc-' + n), pre = $('#so-' + n);
      if (pc) { pc.hidden = !line; pc.textContent = (r.ok === false ? 'Not finished. ' : '') + line; pc.className = 'counts' + (r.ok === false ? ' bad' : ''); }
      if (pre) { pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim(); }
    }
    function goTo(n) {
      var id = n === 'store' ? 'wf-store' : n === 'side' ? 'st-side' : String(n).length > 1 ? 'job-' + String(n).slice(1) : 'st-' + n, e = document.getElementById(id);
      if (!e) return;
      foldOpen(e);
      e.scrollIntoView({ block: 'start', behavior: 'smooth' });
      e.classList.remove('flash'); void e.offsetWidth; e.classList.add('flash');
    }
    var stepOf = { sort: 0, scan: 1, build: 2, check: 2, add: 2, apply: 3, finish: '4c', 'ai-export': '4d' };
    main.onchange = function (e) {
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
    main.onclick = function (e) {
      var go = e.target.closest('[data-goto]');
      if (go) { goTo(go.dataset.goto); return; }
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
        if (!confirm('Accept ' + nAll + ' of the suggestions still on the list?\n\nEach goes into your table with the sheet and the replacement shown in its row, word for word as the transcript has it, and each is recorded in the locked store. Reject the ones you do not want before doing this.' + (nStay ? '\n\n' + nStay + ' will stay on the list, because ' + (nStay === 1 ? 'it cannot' : 'they cannot') + ' go into your table as ' + (nStay === 1 ? 'it stands' : 'they stand') + '.' : '') + '\n\nNothing more will be asked.' )) return;
        Object.keys(sugTimers).forEach(function (k) { clearTimeout(sugTimers[k]); delete sugTimers[k]; });
        sga.disabled = true; sga.textContent = 'Working…';
        api(P('prep/suggest'), { action: 'accept-all', rows: shown }).then(function (r) {
          return load(true).then(function () {
            var pc = $('#sc-2'), pre = $('#so-2'), done = r.counts['added to the table'] + r.counts['already in the table'];
            pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
            pc.textContent = (r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + (done ? '  ·  Run step 3 again.' : '');
            pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim();
            sugSay((r.ok === false ? 'Stopped part-way. ' : '') + counts(r.counts) + ((r.out || '').trim() ? '. The reasons are at the top of step 2, under its buttons.' : ''), r.ok === false);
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
      var rb = e.target.closest('[data-run]');
      if (rb) {
        if (rb.dataset.run === 'start' && !confirm('Start the run?\n\nIt goes from your table to the built site by itself: mishearings, anonymising, tidying, twins, the project, the site. It can take hours for a whole study; Windows is kept awake, and you can stop it and start it again without losing what was done.\n\nWhere the model finds a mishearing of a name in your table, the row goes into your table at once and is applied; you review those rows afterwards, in step 2.\n\nNothing leaves this computer.')) return;
        rb.disabled = true;
        api(P('prep/run'), { action: rb.dataset.run }).then(function (r) { st.run = r; draw(); }, function () { rb.disabled = false; });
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
        if (db.dataset.draft === 'start' && !confirm('Have the language model on this computer read the raw transcripts?\n\nIt takes a few minutes for each interview and can be stopped. Nothing leaves this computer. Its suggestions come to step 2 for your decision. Nothing goes into your table until you accept it.')) return;
        db.disabled = true;
        api(P('prep/draft'), { action: db.dataset.draft }).then(function (r) { st.draft = r; db.disabled = false; db.dataset.draft = r.running ? 'stop' : 'start'; db.textContent = r.running ? 'Stop the model' : 'Add what the model on this computer finds'; drawDraft(); now(); }, function () { db.disabled = false; });
        return;
      }
      var mb = e.target.closest('[data-made]');
      if (mb) {
        var mtr = mb.closest('tr'), what = mb.dataset.made, mid = mtr ? mtr.dataset.maderow : (mb.dataset.id || '');
        if (what === 'review-all' && !confirm('Mark every row on this list as reviewed?\n\nDo this only when you have read each one. They stay in your table.')) return;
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
          if (r.ok === false) throw new Error('not done');
          st.undo = r.undo; if (r.made) st.made = r.made;
          st.unreviewed = r.made ? r.unreviewed : st.made.length;
        }).catch(function () {
          if (gone) { st.made.splice(Math.min(at, st.made.length), 0, gone); st.unreviewed = st.made.length; }
          toast('Not done: ' + (gone ? '"' + gone.term + '" is back on the list' : 'try again'), true);
        }).then(function () { madeBusy -= 1; drawMade(); now(); });
        return;
      }
      var hb = e.target.closest('[data-held]');
      if (hb) {
        var htr = hb.closest('tr');
        hb.disabled = true;
        api(P('prep/held'), { id: htr.dataset.heldrow, action: hb.dataset.held, sheet: $('select', htr).value, substitution: $('input[data-heldsub]', htr).value }).then(function (r) {
          return load(true).then(function () {
            var pc = $('#sc-2'), pre = $('#so-2'), c = r.counts || {};
            pc.hidden = false; pc.className = 'counts' + (r.ok === false ? ' bad' : '');
            pc.textContent = r.ok === false ? 'Not added. The message below says why.'
              : hb.dataset.held === 'ignore' ? 'The correction stays on the site only.'
              : (hb.dataset.held === 'replace' ? 'Added to the table. Run step 3 again when you have decided the rest. ' : 'Kept as an ordinary word. ') +
                (c['corrections now in the project'] ? plural(c['corrections now in the project'], 'correction is', 'corrections are') + ' now in the anonymised project.' : 'The correction is still held: another word in it waits.');
            pre.hidden = !(r.out || '').trim(); pre.textContent = (r.out || '').trim();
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
        var tr = sgb.closest('tr'), rawBox = $('input[data-raw]', tr);
        var body = { id: sgb.dataset.id, action: sgb.dataset.sug, sheet: $('select', tr).value, substitution: $('input[data-sub]', tr).value, raw_term: rawBox ? rawBox.value : '', quick: true };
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
            if (r.ok === false) { home(); sugSay('Not added. ' + ((r.out || '').trim().split('\n')[0] || 'Your table did not take the row.') + ' The row is back on the list.', true); return; }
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
      b.disabled = true; b.textContent = 'Working…';
      api(P(act === 'ai-export' ? 'ai/export' : 'prep/' + act), body2).then(function (r) {
        var n = stepOf[act], line = counts(r.counts);
        if (act === 'ai-export') line = 'Written to the folder ' + r.folder + ' in the project folder: ' + plural(r.sources, 'interview') + ', ' + plural(r.codes, 'code') + ' in the codebook' +
          (r.not_built_yet ? '; ' + r.not_built_yet + ' left out, not yet built into the project (step 3)' : '');
        if (act !== 'ai-export' && r.sources) line += (line ? '\n' : '') + 'In the project: ' + counts(r.sources) + '  ·  with no group: ' + (r.no_group || 0) + (r.not_identified ? '  ·  of which not matched to a participant: ' + r.not_identified : '');
        if (r.recordings) line += (line ? '\n' : '') + 'Recordings: ' + counts(r.recordings);
        return load(true).then(function () {
          say(n, r, line);
          if (act === 'add' && r.ok) { $('#pa-term').value = ''; $('#pa-sub').value = ''; $('#pa-form').value = ''; }
          if (act === 'tidy-prepare' && T.src) loadPiece(T);
          if (b.isConnected) { b.disabled = false; b.textContent = label; }
        });
      }).catch(function () { b.disabled = false; b.textContent = label; });
    };
    /* Until the first answer comes: say that the project is being read. It is replaced by the line
       "Now: ..." when everything the page shows has arrived. */
    $('#wf-now').innerHTML = '<div class="now loading" id="wf-loading" role="status"><span class="spin" aria-hidden="true"></span> <b>Reading the project\u2026</b> <span class="small muted">A large study takes a little while the first time after Qualcite starts. The steps below fill in when this line has gone.</span></div>';
    load(false).catch(function () {
      var w = $('#wf-loading');
      if (w) w.innerHTML = '<b>The project could not be read.</b> <span class="small">The message at the foot of the page says why. Reload the page to try again.</span>';
    });
  }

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
      '<label>Its web address, if you want a link to it on the side line of the Workflow page (leave empty for none)</label><input type="text" id="st-pasteurl" value="' + esc(s.paste_url) + '">' +
      '<div class="error" id="st-err" hidden></div>' +
      '<p><button class="primary" id="st-go">Save</button></p>' +
      '<p class="small muted" style="margin-bottom:0">Project folder: ' + esc(s.folder) + '<br>A copy of the project file is kept in its <code>backups</code> folder each time Qualcite opens it.</p></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">Participant groups' + info('se-i-groups', 'About participant groups') + '</h2>' +
      '<table class="groups" id="sg"></table><p><button type="button" id="sg-add">Add a group</button> <button class="primary" id="sg-save">Save the groups</button></p>' +
      '<div class="error" id="sg-err" hidden></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">The locked store on this computer' + info('se-i-locked', 'About the locked store') + '</h2><div id="sl"></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">The language model on this computer' + info('se-i-model', 'About the language model on this computer') + '</h2><div id="sm"><p class="small muted">Asking the model server...</p></div></div>' +
      infoDialog('se-i-model', 'The language model on this computer', '<p class="lead">Version 3 of Qualcite will draft your table and tidy the wording with a language model that runs on this computer. Nothing is sent anywhere else: the only place Qualcite will speak to is a model server on this same computer, and it refuses any other address.</p>' +
        '<p>This card is the first part of that to be built. It sets up the connection and says how things stand. No step of the workflow uses the model yet.</p>' +
        '<table><tr><td>Set up</td><td>makes this computer\'s own settings file and a key, in the folder <code>config</code> of the Qualcite folder. They are never shared and never part of an update.</td></tr>' +
        '<tr><td>The key</td><td>a model server started without a key answers any program on this computer, and any web page open in a browser on it. So Qualcite makes a key and sends it with every request, and you start the server with the same key by adding the words this card shows to its start command. The key is in a file the server reads; it is never typed and never shown.</td></tr>' +
        '<tr><td>Answering</td><td>whether a model server is running at the address.</td></tr>' +
        '<tr><td>Takes Qualcite\'s key</td><td>whether the server was started with the key file.</td></tr>' +
        '<tr><td>Refuses a request without the key</td><td>must be <em>yes</em>. If it is <em>NO</em>, the server was started without a key: stop it and start it again with the words shown. Qualcite will not give real wording to a server that answers anyone.</td></tr>' +
        '<tr><td>Model file</td><td>the file the server has loaded, and whether it is the one measured and chosen for Qualcite.</td></tr></table>') +
      infoDialog('se-i-proj', 'This project', '<table><tr><td>Project name</td><td>what appears in the bar at the top and in the list of projects. Changing it does not rename any folder.</td></tr>' +
        '<tr><td>Your name as coder</td><td>recorded on every passage you code from then on.</td></tr>' +
        '<tr><td>Researcher speaker labels</td><td>tells Qualcite which speakers are researchers, beyond the usual labels such as [Researcher 1] or Interviewer. Researchers\' turns are shown in grey and are not coded by an AI.</td></tr></table>') +
      infoDialog('se-i-aiuser', 'The name on Claude\'s codings', '<p class="lead">Codings that Claude writes and you import on the side line of the Workflow page (a first pass at coding) are recorded under this name. It is shown beside each passage, on the site, and as the coder in NVivo.</p>' +
        '<p>It starts as <em>Claude (auto)</em>. An empty box goes back to that. You may put any name here, but if it is exactly your own name as coder, a passage coded by Claude can no longer be told from one you coded by hand. A name such as <em>Claude for</em> followed by your own keeps the two apart.</p>' +
        '<p>Codings already imported keep the name they were imported under. The box beside Import codings on the side line starts with this name and can be changed for one import.</p>') +
      infoDialog('se-i-paste', 'The AI used by copy and paste', '<p class="lead">Step 4 of the workflow offers a second way of giving work to an AI: you copy a piece of anonymised text, paste it into the AI yourself, and paste its reply back. This is the name the page uses for that AI.</p>' +
        '<p>It starts as <em>Spark</em>, the University of Melbourne\'s own AI service. Change it if you use another. It is a name only: Qualcite never contacts the AI. Codings that come back this way are recorded under this name with <em>(auto)</em> after it.</p>' +
        '<p><b>Its web address</b> is optional. If you give one, the side line shows a link, <em>Open</em> and the AI\'s name, that opens it in a new tab. It is a link for you to click: Qualcite never asks that address for anything, and nothing is sent to it but what you paste there yourself. It must begin with <code>https:</code> and two slashes.</p>') +
      infoDialog('se-i-groups', 'Participant groups', '<p class="lead">The groups of this study, if it has any. They are yours to define; nothing is assumed.</p>' +
        '<table><tr><td>Code</td><td>a short word of letters and numbers. It is the choice offered in the Group column in Excel, and it starts the name of each of that group\'s transcripts.</td></tr>' +
        '<tr><td>Label and Set name</td><td>the group in words, and the name of its Set in NVivo and other programs.</td></tr>' +
        '<tr><td>Adding a group</td><td>run step 2 (<em>Build the table</em>) afterwards so the Group column offers it. Existing interviews stay without a group until you enter one in Excel.</td></tr>' +
        '<tr><td>Removing a group</td><td>refused while any interview is still in it. Move those interviews to another group in Excel and anonymise again first.</td></tr></table>') +
      infoDialog('se-i-locked', 'The locked store on this computer', '<p class="lead">Where this project\'s raw transcripts, recordings and Anonymisation Table are. The place is remembered on each computer separately and is never written into the project folder.</p>' +
        '<p>On a computer that has not used this project before, Qualcite does not know where the locked store is. Wait for OneDrive to bring <code>Qualcite-locked</code> down, then click <strong>Confirm the locked store</strong>. Qualcite checks that the folder is this project\'s own before accepting it.</p>' +
        '<p>Until then steps 4 and 6 still work, on the anonymised material in the project folder. Steps 1 to 3, deciding a second-look suggestion, and the site (step 5) wait for the locked store.</p>');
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
    function drawModel(m) {
      var yn = function (v) { return v === true ? 'yes' : v === false ? '<strong>NO</strong>' : 'not known'; };
      var html = '';
      if (!m.set_up) {
        html = '<div class="notice" id="sm-none">Not set up on this computer yet. Setting up makes this computer\'s own settings file and a key for the model server. Nothing is sent anywhere.</div>' +
          '<p style="margin-bottom:0"><button class="primary" id="sm-setup">Set up</button></p>';
      } else {
        html = '<table class="groups" id="sm-table"><tr><td>Address (this computer only)</td><td><code>' + esc(m.address) + '</code></td></tr>' +
          '<tr><td>The server is answering</td><td>' + yn(m.answering) + '</td></tr>' +
          '<tr><td>It takes Qualcite\'s key</td><td>' + (m.answering ? yn(m.key_accepted) : 'not known') + '</td></tr>' +
          '<tr><td>It refuses a request without the key</td><td>' + yn(m.asks_for_key) + '</td></tr>' +
          (m.model_file ? '<tr><td>Model file</td><td>' + esc(m.model_file) + (m.chosen ? ' (the model chosen for Qualcite)' : ' (<strong>not</strong> the model chosen for Qualcite, which is ' + esc(m.chosen_file) + ')') + '</td></tr>' : '') +
          '</table>' + (m.why ? '<div class="notice" id="sm-why">' + esc(m.why) + '</div>' : '') +
          '<h3>So that Qualcite can start the server itself</h3>' +
          '<p class="small muted">For the run (step 3 of the Workflow page), Qualcite starts the model server if none is running and stops it when the run ends. Say where the two files are on this computer. Neither may be in a OneDrive folder.</p>' +
          '<label>The model server\'s program (<code>llama-server.exe</code>)</label><div class="row"><input type="text" id="sm-server" spellcheck="false" value="' + esc(m.server_program || '') + '">' + browse('sm-server', 'file', '.exe') + '</div>' +
          '<label>The model file (<code>.gguf</code>)</label><div class="row"><input type="text" id="sm-model" spellcheck="false" value="' + esc(m.model_path || '') + '">' + browse('sm-model', 'file', '.gguf') + '</div>' +
          '<p><button class="primary" id="sm-paths">Save the two places</button> <span id="sm-start" class="small">' + (m.can_start === '' ? '<span class="pill ok">Qualcite can start the server itself</span>' : '<span class="pill warn">Qualcite cannot start the server itself yet</span> ' + esc(m.can_start || '')) + '</span></p>' +
          (m.start_command ? '<details id="sm-cmd"><summary class="small">The command Qualcite starts it with</summary><div class="locked-line"><code>' + esc(m.start_command) + '</code></div><p class="small muted">The key is read by the server from the file named at the end. It is never on the command line.</p></details>' : '') +
          '<p class="small muted">If you start the model server yourself instead, add these words to its command:</p>' +
          '<div class="locked-line"><code id="sm-words">--api-key-file "' + esc(m.key_file) + '"</code></div>' +
          '<p style="margin-bottom:0"><button id="sm-check">Check again</button></p>';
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
    }
    api('/api/model').then(drawModel, function (e) { $('#sm').innerHTML = '<div class="error">' + esc(e.message) + '</div>'; });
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
     A card that opens with a heading (each step of the workflow among them), and each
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
  window.addEventListener('hashchange', route);
  route();
})();
