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
        '. Everything stays on this computer.</p>' +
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
          '<p>Most steps also need the locked store of the project. If this computer has not been told where it is, Qualcite says so and offers <strong>Confirm the locked store</strong> on the Settings page.</p>' +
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
  /* A question before something long is started (2.9.39). The browser's own box has a fixed size and
     put a long message behind a scroll bar; this one is as tall as its words. Resolves true or false. */
  function ask(title, body, yes) {
    return new Promise(function (done) {
      var d = document.createElement('dialog');
      d.className = 'syntax ask'; d.id = 'ask';
      d.innerHTML = '<div class="syntax-head"><strong>' + title + '</strong></div>' + body +
        '<p class="ask-go"><button type="button" class="primary" id="ask-ok">' + yes + '</button> <button type="button" id="ask-no">Cancel</button></p>';
      document.body.appendChild(d);
      function end(v) { d.close(); d.remove(); done(v); }
      d.querySelector('#ask-ok').onclick = function () { end(true); };
      d.querySelector('#ask-no').onclick = function () { end(false); };
      d.addEventListener('cancel', function (e) { e.preventDefault(); end(false); });      /* Esc */
      d.showModal();
      d.querySelector('#ask-ok').focus();
    });
  }
  function infoDialog(id, title, body) {
    return '<dialog id="' + id + '" class="syntax"><div class="syntax-head"><strong>' + title +
      '</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' + body + '</dialog>';
  }
  /* Gatehouse's icon. The same drawing as gatehouse/ui/gatehouse.svg, kept here as well because the two
     programs share no file (tests/test_gatehouse.py holds the two alike). */
  var GATE_ICON = '<svg class="gate-icon" viewBox="0 0 32 32" width="18" height="18" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M3 28V6h2v2h1.5V6h2v2H10V6h2v7h1.5v-2H15v2h2v-2h1.5v2H20V6h2v2h1.5V6h2v2H27V6h2v22zM13 28v-7a3 3 0 0 1 6 0v7zM6.75 13h1.5v5h-1.5zM23.75 13h1.5v5h-1.5z"/>' +
    '<path fill="none" stroke="currentColor" stroke-width="1" d="M15 18.2V28M17 18.2V28M13 23h6M13 25.5h6"/></svg>';
  /* 3.5.4 (Adam): on its card of the Workflow page the icon is as large as the numbered circle of the card
     above it, 26 pixels, with the castle filling the box. */
  var GATE_ICON_CARD = GATE_ICON.replace('class="gate-icon" viewBox="0 0 32 32" width="18" height="18"', 'class="gate-icon card-size" viewBox="3 4 26 26" width="26" height="26"');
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
  /* ---------- the workflow: three steps, then what they made (2.9.37) ----------
     Main line, on this computer, with real names: Zoom files, 1 Draft the table, 2 Check the table,
     3 The run, which ends with the project, the .qdpx file and the site built. The report of the run
     is the last segment of that bar, and the site (open it, build it again, its words) is under the
     site segment, and the NVivo files under the qdpx segment (2.9.41). Then the optional cards, each in
     its own colour with what it is at the right of its heading (3.5.3): coding by an outside AI and
     Gatehouse, on anonymised copies only; and the bundle, with real names.
     The skeleton is drawn once. What changes is drawn into its own boxes, so what the researcher has
     typed (a reply being pasted, the words of the site, a file's path) is never swept away. */
  function workPage() {
    chrome('');
    var st = null, R = null, SI = null, ai = S.sum.paste_ai;
    var T = { kind: 'tidy', box: 'pt', src: '', piece: null, last: null }, C = { kind: 'code', box: 'pc', src: '', piece: null, last: null };
    var sugTimers = {}, siteFilled = false, alive = true, nowAt = null, opened = false;
    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
    function when(iso) {
      var d = new Date(iso);
      return isNaN(d) ? iso : d.toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function card(n, name, title, id, body) {
      /* 3.5.5 (Adam): the card's name is in a span of its own (wf-name), so that app.css can stand it and the words
         after it (wf-what) on the same line of writing; each was centred by itself, and the smaller words sat higher.
         3.1.0 (Adam): Zoom files is step 1, so the number shown is one more than the card's own (st-1 is step 2).
         3.5.4 (Adam): the four numbered cards are shaded light green (main-step), as the optional ones are yellow and pink. */
      return '<div class="card wf main-step" id="st-' + n + '"><h2 style="margin-top:0"><span class="num">' + (n + 1) + '</span><span class="wf-name">' + name + '</span><span class="wf-what">' + title + '</span>' + info(id, 'About this step') +
        '<span class="state" id="ss-' + n + '"></span></h2><div class="body">' + body + '</div></div>';
    }
    function outs(n) { return '<p class="counts" id="sc-' + n + '" hidden></p><details class="raw" id="sd-' + n + '" hidden><summary>What the program printed</summary><pre class="out" id="so-' + n + '"></pre></details>'; }
    function printed(n, text, open) {
      var d = $('#sd-' + n), pre = $('#so-' + n), t = (text || '').trim();
      if (!d || !pre) return;
      pre.textContent = t; d.hidden = !t; d.open = !!(t && open);
    }
    function job(k, title, id, box) {
      return '<div class="job" id="job-' + k + '"><h3>' + title + info(id, 'About this job') + '<span class="state" id="ss-4' + k + '"></span></h3>' +
        '<div id="jr-' + k + '" class="routesw"></div><div id="jb-' + k + '"></div>' + outs('4' + k) +
        (box ? '<div class="pastebox" id="' + box + '-wrap" hidden><h4>By copy and paste</h4><div id="' + box + '"></div></div>' : '') + '</div>';
    }
    /* The eight parts of the run, in order: the name the run and the bar give each, what it does, and
       the words on the button that does it by itself (2.9.37). */
    var PARTS = [['the model', 'Starts the local model if it is not running, and stops it when the run ends. Its two places are on the Settings page.', 'Check that the model starts'],
      ['mishearings', 'Looks for misheard versions of the names in the table and adds them to it, for you to check in step 3.', 'Look for mishearings'],
      ['apply', 'Anonymises every transcript from the table.', 'Anonymise the transcripts'],
      ['tidy', 'Tidies the wording a short passage at a time. A change is kept only if it passes every check.', 'Tidy the wording'],
      ['twins', 'Makes the anonymised copy of each interview from its tidied wording.', 'Make the anonymised copies'],
      ['project', 'Updates the text of each interview in the project. Your coding is kept.', 'Build into the project'],
      ['qdpx', 'Writes the anonymised <code>.qdpx</code> file. Qualcite also rewrites it by itself after any change. The NVivo file with recordings, and the way back from NVivo, are here too.', 'Write the .qdpx file again'],
      ['site', 'Builds the site. When this is green the site is ready: open it here, or build it again by itself.', 'Build the site']];
    var PART_NAMES = PARTS.map(function (k) { return k[0]; });
    var selPart = null;                       /* the segment of the bar that is open: 0 to 7, 'all', or none */
    function zone(cls, text) { return '<div class="zone ' + cls + '">' + text + '</div>'; }
    /* 3.5.3 (Adam): the two 'Optional' banners are gone. Each card under them is coloured as its banner
       was, and the banner's words stand at the right of the card's own heading, after its state. */
    function opt(cls, id, text) {
      return '<span class="wf-end">' + (id ? '<span class="state" id="' + id + '"></span>' : '') +
        '<span class="wf-opt ' + cls + '"><span class="padlock" aria-hidden="true">&#128274;</span>' + text + '</span></span>';
    }
    var OPT_LOCK = 'Optional &middot; anonymised copies only', OPT_REAL = 'Optional &middot; real names and recordings, for a co-researcher';

    main.innerHTML = '<h1>' + esc(S.sum.name) + '</h1><p class="lede">Four steps take a study from Zoom files to a finished site. The <b>Now</b> line says what to do next.</p>' +
      '<div id="wf-now"></div><div id="wf-need"></div>' +
      zone('yours', 'Main workflow &middot; on this computer') +
      '<div class="card wf main-step" id="wf-store"><h2 style="margin-top:0"><span class="num">1</span><span class="wf-name">Zoom files</span><span class="wf-what">Bring in the transcripts and recordings</span>' + info('p-0', 'About Zoom files and the locked store') +
        '<span class="state" id="ss-0"></span></h2><div class="body"><div id="b0"></div>' +
        /* 3.1.0 (Adam): files are copied into the inbox from this page. Static, so a copy under way is not redrawn. */
        '<input type="file" id="up-files" multiple hidden accept=".vtt,.txt,.mp4,.m4v,.mov,.webm,.m4a,.mp3,.wav,.ogg,.aac,.flac"><div id="up-out"></div>' + outs(0) + '</div></div>' +
      card(1, 'Draft the table', 'List the names in the transcripts', 'p-1', '<div id="b1"></div>' + outs(1) +
        '<details class="opt" id="opt-1"><summary>Optional: ask the local model for names the scan missed</summary><div id="b1m"></div></details>') +
      card(2, 'Check the table', 'Decide what replaces each name', 'p-2', '<div id="b2"></div>' + outs(2) +
        '<details class="opt" id="opt-2"><summary>Add a row of your own' + info('p-2row', 'About a row of your own') + '</summary><p class="small muted">Add a term you have found yourself. Then start the run again.</p>' +
        '<div class="row"><div><label>Sheet</label><input type="text" id="pa-sheet" list="pa-sheets" value="Organisations"><datalist id="pa-sheets">' +
        ['Organisations', 'Places', 'Third parties', 'Roles and descriptions', 'Dates', 'Contacts', 'Retained verbatim'].map(function (x) { return '<option value="' + x + '">'; }).join('') + '</datalist></div>' +
        '<div><label>Term, exactly as it appears</label><input type="text" id="pa-term"></div>' +
        '<div><label>Replace with</label><input type="text" id="pa-sub" placeholder="[community network A]"></div>' +
        '<div><label>Note (optional)</label><input type="text" id="pa-form"></div><button data-act="add" id="pa-add">Add to the table</button></div></details>' +
        '<div id="madewrap" hidden><h3>Rows the local model added during the run: check each one' + info('p-2made', 'About these rows') + '</h3><div id="pm"></div></div>' +
        '<div id="sugwrap"><h3>Suggestions from the local model' + info('p-2sug', 'About the suggestions') + '</h3><div id="pg"></div>' +
        '<p class="small muted" id="pg-rec">Every decision is recorded in the locked store: <span id="pg-recn"></span> <button type="button" class="link" data-open="decisions" id="pg-open">Open the record of decisions</button></p></div>' +
        '<div id="heldwrap" hidden><h3>Corrections that need a decision' + info('p-2held', 'About these corrections') + '</h3><div id="ph"></div></div>') +
      card(3, 'The run', 'Anonymise, tidy and build everything', 'p-3', '<div id="b3run"></div><div id="run-out"></div><div id="b3note"></div>' +
        '<div id="stages">' + PARTS.map(function (k, i) {
          var own = k[0] === 'apply' ? '<div id="b3"></div>' + outs(3) : k[0] === 'project' ? job('c', 'The interviews in the project', 'p-4c')
            : k[0] === 'qdpx' ? '<div id="qx-status"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><a id="qx-dl" href="' + keyed(P('export.qdpx')) + '"><button class="primary">Download .qdpx</button></a> <button data-open="qdpx">Open the folder it is kept in</button> <button type="button" data-only="qdpx" id="only-6">Write the .qdpx file again</button></p>' +
              '<p class="small muted">The anonymised project, for NVivo, ATLAS.ti or MAXQDA. It is kept in the project folder.</p>' +
              '<details class="opt" id="opt-nv"><summary>The NVivo file with recordings: real names' + info('i-nv', 'About the NVivo file with recordings') + '<span class="state" id="ss-nv"></span></summary>' +
              '<p class="small muted">A second file, with real names and each interview linked to its recording. The run does not write it: it is written when you click, into the <code>nvivo</code> folder of the locked store. Never show it to an AI.</p>' +
              '<div id="nv-status"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><button id="nv-build">Write the NVivo file with recordings</button> <button data-open="nvivo" id="nv-folder">Open the folder it is kept in</button></p></details>' +
              '<details class="opt" id="opt-qin"><summary>Bring codes and codings back from a <code>.qdpx</code>' + info('i-qin', 'About bringing codes and codings back') + '</summary>' +
              '<p class="small muted">For a .qdpx you have coded in NVivo or another program. Only its codes and codings are imported, and only for interviews whose text has not changed.</p>' +
              '<div class="row"><input type="text" id="qi-path" spellcheck="false" placeholder="The .qdpx file">' + browse('qi-path', 'file', '.qdpx') + '<button id="qi-check">Check the file</button></div><div id="qi-out"></div></details>'
            : k[0] === 'site' ? '<div id="b5"><p class="muted small">Looking&hellip;</p></div>' +
              '<p><button class="primary" id="si-open">Open the site</button> <button type="button" data-only="site" id="only-7">Build the site</button></p>' +
              '<p class="small muted" id="si-where">The site is where you read, play, code and correct the interviews. It shows the tidied wording with real names, and is kept in the <code>web</code> folder of the locked store. Never show it to an AI.</p>' +
              '<details class="opt" id="opt-site"><summary>The words on the site, and its folder' + info('si-i-words', 'About the words on the site') + '</summary>' +
              '<p class="small muted">The title, introduction, Ethics page and About page of the site. They are written to its pages when the site is next built: by a run, or by <em>Build the site again</em> above.</p>' +
              '<p><button data-open="site" id="si-folder">Open the site\'s folder</button></p>' +
              '<div id="si-ph"></div>' +
              '<label>Title of the site</label><input type="text" id="si-title">' +
              '<label>Introduction on the Overview page</label><textarea id="si-lede" rows="2"></textarea>' +
              '<label>Ethics page</label><textarea id="si-ethics" class="tall" spellcheck="true"></textarea>' +
              '<label>About page</label><textarea id="si-about" class="tall" spellcheck="true"></textarea>' +
              '<p style="margin-bottom:0"><button class="primary" id="si-save">Save the words</button> <button id="si-reset">Put the template back</button></p></details>'
            : '<p><button type="button" data-only="' + k[0] + '" id="only-' + i + '">' + k[2] + '</button></p>';
          return '<div class="stage" id="part-' + i + '" hidden><h4><span class="pnum">' + (i + 1) + '</span>' + k[0] + (k[0] === 'site' ? info('p-5', 'About the site') : k[0] === 'qdpx' ? info('p-6', 'About the two NVivo files') : '') + '<span class="state" id="ps-' + i + '"></span>' +
            '<button type="button" class="link small" data-part="shut">close</button></h4>' +
            '<p class="small muted">' + k[1] + '</p><div id="pn-' + i + '"></div>' + own + '<div id="po-' + i + '"></div></div>';
        }).join('') +
        '<div class="stage" id="part-all" hidden><h4>The report of the whole run' + info('p-report', 'About the report') + '<button type="button" class="link small" data-part="shut">close</button></h4><div id="b4"></div></div></div>') +
      '<div class="card wf opt-lock" id="st-side"><h2 style="margin-top:0"><span class="num">+</span><span class="wf-name">Coding by an outside AI</span><span class="wf-what">Export the anonymised copies, import the codings</span>' + info('p-4', 'About coding by an outside AI') + opt('lock', '', OPT_LOCK) + '</h2><div class="body"><div id="bside"></div>' + job('d', 'A first pass at coding', 'p-4d', 'pc') + '<div id="side-site"></div>' +
        '<details class="opt" id="opt-look"><summary>Optional: have the local model check the anonymised copies first' + info('p-look', 'About the optional check') + '<span class="state" id="ss-look"></span></summary>' +
        '<div id="blook"></div><p><span id="look-state" class="small muted"></span></p><div id="look-out"></div></details>' +
        '<details class="opt" id="opt-ans"><summary>Answers from your AI' + info('p-ans', 'About answers from your AI') + '<span class="state" id="ss-ans"></span></summary>' +
        '<p class="small muted">Paste here the answer your own AI gave to a prompt written in Gatehouse. Qualcite reads it in the return form the prompt ends with, and keeps it beside the prompt.</p>' +
        '<label for="ans-prompt">The prompt it answers</label><select id="ans-prompt"></select>' +
        '<label for="ans-text">The answer</label><textarea id="ans-text" rows="8" spellcheck="false" placeholder="Paste the whole answer here, as your AI gave it."></textarea>' +
        '<p><button type="button" class="primary" id="ans-read">Read the answer</button>' + info('p-ans-read', 'About reading the answer') + '</p>' +
        '<div id="ans-out"></div>' +
        '<details class="opt" id="opt-rb"><summary>Roll back the codebook' + info('p-rb', 'About rolling back the codebook') + '<span class="state" id="ss-rb"></span></summary>' +
        '<div id="rb-list"></div></details></details></div></div>' +
      /* 3.3.7 (Adam): Gatehouse is a card of its own under the outside coding card, its heading set as that card's. */
      '<div class="card wf opt-lock" id="st-gate"><h2 style="margin-top:0">' + GATE_ICON_CARD + 'Gatehouse' + info('p-gate', 'About Gatehouse') + opt('lock', 'ss-gate', OPT_LOCK) + '</h2>' +
        '<div class="body"><div id="bgate"></div><div class="error" id="gate-err" hidden style="margin-top:10px"></div></div></div>' +
      /* 3.4.0 (Adam): a read-only copy of the site, with its recordings, for a co-researcher. A card of its own,
         at the bottom of the page, closed. Real names: so in another colour than the two cards above, which
         are anonymised only. Headed 'Export project as single package' since 3.5.3 (Adam). */
      '<div class="card wf opt-real" id="st-bundle"><h2 style="margin-top:0"><span class="num">+</span><span class="wf-name">Export project as single package</span><span class="wf-what">A read-only copy of the site, with its recordings</span>' + info('p-bundle', 'About exporting the project as a single package') + opt('real', 'ss-bundle', OPT_REAL) + '</h2>' +
        '<div class="body"><details class="opt" id="opt-bundle"><summary>Write a bundle</summary>' +
        '<p class="small muted">A folder, and a zip of it, that a co-researcher unzips on their own Windows computer and opens with LAUNCH. It holds the site, with real names, and the recording of every interview. Nothing in it can be changed, and nothing else of the study is in it.</p>' +
        '<label for="bd-approval">Ethics approval reference' + info('p-bundle-ref', 'About the ethics approval reference') + '</label><input type="text" id="bd-approval" maxlength="300" placeholder="For example: HREC 2026-12345">' +
        '<label for="bd-holders">Who may hold this copy</label><input type="text" id="bd-holders" maxlength="300" placeholder="The co-researchers\' names">' +
        '<label for="bd-folder">The folder to write it into</label><div class="row"><input type="text" id="bd-folder" spellcheck="false">' + browse('bd-folder', 'dir') + '</div>' +
        '<label class="check"><input type="checkbox" id="bd-zip" checked> Also make a zip of it, to send</label>' +
        '<p><button type="button" class="primary" id="bd-write">Write the bundle</button>' + info('p-bundle-write', 'About writing the bundle') + '</p>' +
        '</details><div id="bd-out"></div><div id="bd-list"></div></div></div>' +   /* the bar shows with Write a bundle closed too */
      DIALOGS();

    /* ----- what each i button says ----- */
    function DIALOGS() {
      var g = S.sum.groups.length;
      return infoDialog('p-bundle', 'Export project as single package', '<p class="lead">A read-only copy of the site, with its recordings, that a co-researcher opens on their own computer. It needs no Qualcite and installs nothing. Qualcite calls this copy a bundle.</p><table>' +
          '<tr><td>What is in it</td><td>The site as it stands now: every interview with real names, the codebook, every coded passage, Groups, Themes and Search, and the recording of each interview, video or audio only, at full size.</td></tr>' +
          '<tr><td>What is not</td><td>Anything that could change something: no coding, no correcting, no Archive or Restore. And nothing else of the study: not the project folder, the raw transcripts, the table, the review workbook, the local model or Gatehouse.</td></tr>' +
          '<tr><td>How it is opened</td><td>The co-researcher unzips it and double-clicks <b>LAUNCH</b>. The site opens in their browser. The first time, LAUNCH also makes a shortcut beside itself with Qualcite\'s icon. The README in the bundle says all of this.</td></tr>' +
          '<tr><td>It is the study as it stands today</td><td>A bundle is never changed afterwards. After new coding or new interviews, write a new one: each has its own dated folder.</td></tr>' +
          '<tr><td>Real names leave your hands</td><td>A bundle puts real wording and recordings on another person\'s computer, and it cannot be called back. Only give it to people your ethics approval allows, on storage it allows.</td></tr></table>') +
        infoDialog('p-bundle-ref', 'The ethics approval reference', '<p class="lead">The reference of the approval that allows this copy to be given to the people named below it.</p><p>Both are asked for every time. They are written on every page of the bundle, in its README and in its <code>bundle.json</code>, and in the record of bundles kept in the locked store.</p>') +
        infoDialog('p-bundle-write', 'Writing the bundle', '<p class="lead">Qualcite makes the pages afresh from the project as it is now, copies every recording, and writes the bundle into a new folder named after the project and today\'s date.</p><table>' +
          '<tr><td>How long</td><td>Copying the recordings takes the time: for a study of many video interviews, several minutes. A bar under the button shows how far it has got: the pages, the recordings and the zip, each filling as it goes, with how much has been copied. You can go on working meanwhile.</td></tr>' +
          '<tr><td>The zip</td><td>Made beside the folder, for sending. It is as large as the recordings. Send it through a shared institutional folder, not by email.</td></tr>' +
          '<tr><td>Where it may go</td><td>Anywhere on this computer except the project folder, the site\'s own folder and Qualcite\'s folder.</td></tr>' +
          '<tr><td>Nothing is written over</td><td>A second bundle on the same day gets a folder of its own.</td></tr></table>') +
        infoDialog('p-ans', 'Answers from your AI', '<p class="lead">Where the answer to a Gatehouse prompt comes back into Qualcite. Every prompt Gatehouse writes ends with a return form; this box reads that form.</p><table>' +
          '<tr><td>Themes, memos and notes</td><td>Kept beside the prompt, and shown on the Themes page of the site. The words quoted are not checked: check them yourself against the interview.</td></tr>' +
          '<tr><td>Codebook changes</td><td>New codes, new names, new descriptions, codes moved, two codes made one. Applied at once, all or none. Before they are applied Qualcite keeps a dated copy of the codebook and its codings, which <em>Roll back the codebook</em> can restore. No change removes a coding.</td></tr>' +
          '<tr><td>Codings</td><td>Imported as <em>Import codings</em> imports them, and recorded under the name set for an AI\'s codings.</td></tr>' +
          '<tr><td>What is refused</td><td>An answer that is not in the form its prompt asked for. Qualcite says why, and changes and keeps nothing.</td></tr></table>') +
        infoDialog('p-ans-read', 'Read the answer', '<p class="lead">Reads what you pasted, for the prompt chosen above.</p><p>If it fits the return form, it is acted on at once (see the i button beside <em>Answers from your AI</em>) and kept in the project, in the prompt\'s folder under <code>gatehouse/dialogues</code>. If it does not fit, nothing is changed and the reason is shown.</p><p>Paste the whole answer. Qualcite takes the one block of JSON in it.</p>') +
        infoDialog('p-rb', 'Roll back the codebook', '<p class="lead">Every time codebook changes are pasted, Qualcite first keeps a dated copy of the codebook and its codings. They are listed here and never deleted.</p><table>' +
          '<tr><td>Restore</td><td>Puts the codebook and codings back as they were in that copy.</td></tr>' +
          '<tr><td>Coding done since</td><td>A coding made after the copy was kept is carried over if its code is in the copy. One on a code the copy does not have is not carried over: the page says how many.</td></tr>' +
          '<tr><td>Nothing is lost</td><td>Before restoring, Qualcite keeps a copy of the present, which appears in this list. So a roll back can itself be undone.</td></tr></table>') +
        infoDialog('p-0', 'Step 1: Zoom files', '<p class="lead">Everything from Zoom can identify people. It is kept in the locked store in OneDrive, never in the project folder.</p><table><tr><td>Add Zoom files from this computer</td><td>Choose the files you downloaded from Zoom: transcripts (<code>.vtt</code>), recordings and chat files, as many at once as you like. Qualcite copies each into the <code>inbox</code>. A file of a kind Zoom does not make, or with the name of one already stored, is not copied, and you are told why. The files you chose stay where they were: delete them there once they are counted here.</td></tr><tr><td><code>inbox</code></td><td>Where new Zoom files wait to be sorted. You can also put files there yourself in File Explorer (<em>Open the inbox</em>).</td></tr><tr><td>Sort the inbox</td><td>Moves each file to the folder for its kind. Nothing is copied or overwritten. A file that clashes with one already stored stays in the inbox.</td></tr><tr><td><code>raw</code></td><td>Transcripts (<code>.vtt</code>). Only <code>.vtt</code> is read. For a Word transcript, or a video with no transcript, see <a href="#/help/word">Help</a>.</td></tr><tr><td><code>recordings</code></td><td>Video (<code>.mp4</code>). The site plays each interview from this.</td></tr><tr><td><code>audio</code></td><td>Audio-only files (<code>.m4a</code>). Used only for an interview with no video.</td></tr><tr><td><code>chat</code></td><td>Zoom chat files. Kept, never read.</td></tr><tr><td>Count again</td><td>Use after adding files.</td></tr><tr><td>Interviews in the project have a recording</td><td>Counts the interviews already in the project, not the files in <code>raw</code>. A new transcript is counted after steps 2 to 4.</td></tr></table><p>The numbers need not be equal. Zoom may keep two videos of one meeting, and a video may have no transcript. To see what goes with what, run <code>tools\\recordings_check.py</code> (see Help, <em>If something goes wrong</em>).</p><p>Do not rename Zoom files. A recording is matched to its transcript by the start of its name.</p><p>To play recordings on the site, download them first: in File Explorer, right-click <code>Qualcite-locked</code> and choose <em>Always keep on this device</em>.</p>') +
        infoDialog('p-1', 'Step 2: Draft the table', '<p class="lead">Qualcite reads the raw transcripts and lists every speaker and every likely identifier (names, places, organisations, emails, phone numbers, dates) in a review workbook. You decide each one in Excel.</p>' +
          '<table><tr><td>Find the names</td><td>Writes or refreshes the workbook. Decisions you have already made are kept.</td></tr>' +
          '<tr><td>Open the review workbook</td><td>On <b>Speakers</b>, set each person as participant or researcher' + (g ? ', and choose the <b>Group</b> of each participant' : '') + '. On <b>Candidates</b>, mark each row replace, keep or ignore. Save and close Excel.</td></tr>' +
          '<tr><td>Check every role</td><td>The scan only suggests a role, and it can be wrong. Mark as researcher only the people who ran the interviews. A participant marked as researcher gets no participant code.</td></tr></table>' +
          '<h3>Add what the local model finds (optional)</h3><p>The local model reads the transcripts and suggests what a simple scan misses: names without capitals, phone numbers spoken as words, misheard names. Its suggestions appear in step 3. Nothing enters the table until you accept it, and nothing leaves this computer.</p>' +
          '<p>It takes a few minutes for each interview. You can stop it and carry on later. It is not a guarantee: still read the anonymised transcripts yourself.</p>') +
        infoDialog('p-2', 'Step 3: Check the table', '<p class="lead">The table lists every name and what replaces it. It is the audit key for the study and stays in the locked store.</p><table><tr><td>Build the table from my decisions</td><td>Copies your decisions from the review workbook into the table, puts every sheet in alphabetical order, and checks for clashes.</td></tr><tr><td>Open the table</td><td>Opens the table in Excel. Close Excel before you build or start the run.</td></tr><tr><td>Open the table check</td><td>Lists what the check found, such as one name with two replacements.</td></tr><tr><td>A row of your own</td><td>Adds one term and its replacement directly.</td></tr><tr><td>Suggestions</td><td>Terms the local model found. Accept or reject each one.</td></tr></table><p>A table from an earlier study can be reused: put it in the locked store before you build.</p>') +
        infoDialog('p-2row', 'A row of your own', '<p class="lead">Adds one row to the table: the sheet, the term exactly as the transcript has it, and its replacement.</p><p>Start the run again afterwards, so the change is applied to every interview.</p>') +
        infoDialog('p-2held', 'Corrections that need a decision', '<p class="lead">You can correct a turn on the site. If the correction contains a name, email address, web address or phone number that is not in the table, Qualcite holds it back from the anonymised project until you decide about that word.</p><table><tr><td>Replace</td><td>The word identifies someone or something. Choose a sheet and a replacement. The word is added to the table and the correction goes through.</td></tr><tr><td>Keep</td><td>It is an ordinary word. The correction goes through unchanged.</td></tr><tr><td>Ignore the correction</td><td>The correction stays on the site only.</td></tr></table><p>Not caught: a name typed without a capital letter. Read your corrections carefully.</p><p>This shows real wording. Do not paste it into an AI or show an AI a picture of it.</p>') +
        infoDialog('p-2made', 'Rows the local model added during the run', '<p class="lead">During the run the local model looks for misheard versions of names already in the table. Each one it finds is added to the table and applied straight away, so the run does not have to stop. Check them here afterwards. Expect some to be wrong.</p><table><tr><td>What you see</td><td>The wording Zoom wrote, in its sentence; the name it was taken to mean; and what replaces it.</td></tr><tr><td>Reviewed</td><td>The row is right. It stays in the table.</td></tr><tr><td>Remove</td><td>The row is wrong. It is taken out of the table and will not be added again. The last three removals can be undone.</td></tr><tr><td>To change a row</td><td>Edit it in the table (its <em>Source</em> column says <em>local model</em>), then type <em>yes</em> in its <em>Reviewed</em> column.</td></tr><tr><td>Replaced only at some places</td><td>A wording that is also an ordinary word is replaced only where the model found it.</td></tr><tr><td>When you have finished</td><td>If you removed or changed any row, start the run again. It redoes only the passages affected.</td></tr><tr><td>Until every row is reviewed</td><td>Nothing is exported for an outside AI. The site is not held up.</td></tr></table><p>This shows real wording. Do not paste it into an AI or show an AI a picture of it.</p>') +
        infoDialog('p-2sug', 'Suggestions', '<p class="lead">Terms the local model found in the transcripts that are not yet in the table. Each is shown in its sentence, with the sheet it belongs on and a proposed replacement. Nothing enters the table until you accept it.</p><table><tr><td>Accept</td><td>Adds the row to the table. You can change the sheet or the replacement first.</td></tr><tr><td>Reject</td><td>Takes the row off the list. It is not suggested again.</td></tr><tr><td>Undo</td><td>The last three decisions can be undone.</td></tr><tr><td>Accept all</td><td>Accepts every row still on the list. Reject the ones you do not want first.</td></tr><tr><td>Replacements</td><td>Qualcite writes a marker for each person or thing, such as [third party 4] or [council A], and uses the same marker for every spelling. Type over it if you prefer your own.</td></tr><tr><td>Misheard names</td><td>A wording Zoom got wrong is listed beside the name it stands for and takes the replacement of that name. Check these carefully. Some are wrong.</td></tr><tr><td>Ordinary words</td><td>A term that is also an everyday word (Bill, Star) would be replaced everywhere it appears. The row says how often, and <em>Accept</em> asks you to confirm.</td></tr><tr><td>Rows that cannot be accepted</td><td>The row says why. Usually the term is already in the table with a different replacement (reject the row), or it is not the exact wording of the transcript (type the exact wording in the box).</td></tr><tr><td>Record of decisions</td><td>Every decision is written to <code>second_look.csv</code> in the <code>audit</code> folder of the locked store. Keep that file closed in Excel while you work here.</td></tr></table><p>This shows real wording. Do not paste it into an AI or show an AI a picture of it.</p>') +
        infoDialog('p-3', 'Step 4: The run', '<p class="lead">One click takes the study from the checked table to the finished site. It runs on this computer and needs no attention.</p><table><tr><td>What it does</td><td>1. Starts the local model if it is not running.<br>2. Looks for misheard names and adds them to the table, for you to review afterwards in step 3.<br>3. Anonymises every transcript.<br>4. Tidies the wording a short passage at a time. A change is kept only if it passes every check.<br>5. Makes the anonymised copy (the twin) of each interview.<br>6. Builds the project, the anonymised <code>.qdpx</code> file and the site.</td></tr><tr><td>When it ends</td><td>The site is ready: click the green <em>site</em> segment to open it. The bar stays in this step: click a segment to see what its part did, <em>qdpx</em> for the NVivo files, or the last one, <em>report</em>, for the report.</td></tr><tr><td>How long</td><td>About 25 minutes for each hour of interview on this laptop. A whole study can take a day.</td></tr><tr><td>While it runs</td><td>Keep the laptop plugged in with the lid open, and keep Excel closed. You can use other pages. Do not close Qualcite.</td></tr><tr><td>Stop and start again</td><td>Stopping loses nothing. Starting again carries on from where it stopped and redoes only what has changed.</td></tr><tr><td>If the model stops</td><td>Qualcite restarts a model that it started itself. If you started the model yourself, the run stops and says so.</td></tr></table>') +
        infoDialog('p-4', 'Coding by an outside AI (optional)', '<p class="lead">The main workflow uses no outside AI. This optional part gives the anonymised copies of the interviews to an AI, which suggests coded passages. Its suggestions are then brought back.</p><table><tr><td>With Claude</td><td>Qualcite writes the interviews, your codebook and instructions into the project folder. You connect that folder to Claude and give it one sentence.</td></tr><tr><td>By copy and paste</td><td>For an AI that cannot be given a folder. You paste each section in and paste the reply back.</td></tr><tr><td>No AI</td><td>You code by hand on the site.</td></tr><tr><td>Afterwards</td><td>Imported codings show on the site the next time you open it. The card says where to build the site, to rewrite the pages in its folder as well.</td></tr><tr><td>What the AI may see</td><td>The project folder only. It holds anonymised material. <strong>Never connect</strong> the OneDrive folder, a drive letter that stands for it, or <code>Qualcite-locked</code>.</td></tr><tr><td>Before anything is exported</td><td>Two things must be true. Qualcite checks them when you click <em>Write the AI export</em> and says which one is holding it up.<br>1. Every row the local model added has been checked (step 3).<br>2. Every suggestion in step 3 has been accepted or rejected.</td></tr><tr><td>An optional check</td><td>You can have the local model read the anonymised copies first. It is your choice: the export does not wait for it. See its own <span class="i">i</span> box.</td></tr></table><p>Anonymised does not mean unidentifiable. Check that your ethics approval allows anonymised text to go to the AI you use.</p>') +
        infoDialog('p-report', 'The bar of the run, and the report', '<p class="lead">The run does eight things in order. The bar in step 4 has a segment for each, and a ninth for the report. It stays on the page after the run, and each segment is a button.</p><table><tr><td>The colours</td><td>Green: the part finished in the last run. Amber: the part being done now. Red: the run stopped there. Grey: not reached.</td></tr><tr><td>The second bar</td><td>While a part is being done, a thinner bar under the first shows how far that part has got: one segment for each interview, each transcript, or each step of the part. The line above it says which. It goes when the part ends. A short part may show it only for a moment.</td></tr><tr><td>Click a segment</td><td>It opens under the bar: what the part does, how long it took and what it counted in the last run, and a button to do that part again by itself.</td></tr><tr><td>site</td><td>Open the site, build it again, and its details and words.</td></tr><tr><td>qdpx</td><td>The anonymised <code>.qdpx</code> file, the NVivo file with recordings, and the way back from NVivo.</td></tr><tr><td>Doing one part by itself</td><td>Rarely needed: the run does them all, and redoes only what has changed. One part by itself is not a run, so the report is not changed by it.</td></tr><tr><td>The last segment: report</td><td>Green once a run has ended. Click it for the totals of the last run, and the model, prompts and settings used, for your methods section. It does not open by itself. The same record is kept in the <code>run</code> folder of the locked store.</td></tr><tr><td>Kept and reverted (tidy)</td><td>A tidied passage is kept only if it passes every check. Otherwise the original wording stays, and the counts say which check failed.</td></tr><tr><td>transcripts not written (apply)</td><td>A speaker is not in the table. Find the names again (step 2), fill in the new speaker, and build the table.</td></tr><tr><td>ambiguous (apply)</td><td>A first name shared by a researcher and a participant. Qualcite decided by who was speaking. Check the audit file.</td></tr><tr><td>possible leftovers (apply)</td><td>A term from the table still appears in another form, often as an ordinary word. Check the audit file.</td></tr><tr><td>interviewee not identified (apply)</td><td>No speaker in the transcript matches a participant in the table. The note in step 4 says how to fix it.</td></tr></table><p>The numbers contain no wording from any interview. They describe the run at the moment it ended; work you have done since, such as reviewing rows, is shown in step 3. The audit folder holds real names: never show it to an AI.</p>') +
        infoDialog('p-look', 'The optional check of the anonymised copies', '<p class="lead">The local model reads each anonymised copy and lists anything that could still identify someone. Nothing leaves this computer. It is a choice, not a requirement: the export is written whether or not you take it.</p><table><tr><td>Why you might</td><td>It is the only check that reads the text an outside AI will be given, after tidying and after your corrections. It can find a name typed without a capital, or a detail left beside a replacement.</td></tr><tr><td>Why you might not</td><td>The same model has already read the transcripts for names, in step 2 and in the run. A first check of a whole study can take hours. Most of what it lists is not a real find.</td></tr><tr><td>What it finds</td><td>Appears as suggestions in step 3. The export waits until each is accepted or rejected. If you accept any, start the run again, then write the export again.</td></tr><tr><td>What it cannot place</td><td>Sometimes the model points to wording that tidying has changed. Those places are counted, and listed in <code>work/twin/second-look.json</code> in the project folder for you to check.</td></tr><tr><td>Only what has changed</td><td>A copy already checked in its present wording is not read again.</td></tr><tr><td>For your records</td><td>Each export notes, in numbers, how many copies had been checked. The note is in the <code>records</code> folder of the project.</td></tr></table><p>It is a safeguard, not a guarantee. Read the anonymised transcripts yourself as well.</p>') +
        infoDialog('p-gate', 'Gatehouse', '<p class="lead">A separate program from Qualcite, for working out prompts with an outside AI. It is the only part of Qualcite that can reach an outside AI. Qualcite itself still never does.</p><table><tr><td>What it is for</td><td>A dialogue with an outside AI that ends in a prompt. You copy the prompt into your own AI subscription, which does the work on the anonymised copies. On its page you start a dialogue of one of four kinds (theme development, a question of the data, reorganising the codebook, improving the coding prompt), then <em>Write the prompt</em>. Interview text is sent only when you add it there, with its words counted first, and never while step 3 has rows or suggestions waiting. Each dialogue is kept, dated, with what it cost.</td></tr><tr><td>What it needs from here</td><td><em>Write the AI export</em> first. The export holds what Gatehouse reads: the anonymised interviews, the codebook, each interview\'s group and the passages coded to each code. Write it again after coding changes, so Gatehouse sees them.</td></tr><tr><td>What it can read</td><td>Two folders of this project: the AI export, and a folder of its own, <code>gatehouse</code>. It cannot read the locked store, the table of names or the site.</td></tr><tr><td>Where it can reach</td><td>One address: the one set on the Settings page, card <em>Gatehouse: the outside AI</em>. The program refuses every other.</td></tr><tr><td>Your API key</td><td>You type it on the Settings page, card <em>Gatehouse: the outside AI</em>. It is kept in <code>O:\\Qualcite-gatehouse</code>, outside Qualcite\'s folder and outside the project.</td></tr><tr><td>Start and stop</td><td><em>Start Gatehouse</em> starts it for this project. <em>Open Gatehouse</em> shows its page in a new tab. <em>Stop Gatehouse</em> stops it. It also stops when Qualcite is closed.</td></tr></table>') +
        infoDialog('p-4c', 'Build into the project', '<p class="lead">Updates the text of each interview in the project from its anonymised copy. The run does this for you.</p><table><tr><td>Your coding</td><td>Is kept and moved onto the new wording. Coding that cannot be placed is listed in the <code>backups</code> folder of the project.</td></tr><tr><td>Safe to repeat</td><td>Building again changes nothing unless a transcript has changed.</td></tr></table>') +
        infoDialog('p-4d', 'A first pass at coding', '<p class="lead">An AI reads the anonymised interviews and your codebook and suggests coded passages. Treat the result as a draft.</p>' +
          '<table><tr><td>Write the AI export</td><td>Writes the interviews, your codebook and the instructions into the project folder. Do it again whenever the transcripts or the codebook change.</td></tr>' +
          '<tr><td>Import codings</td><td>Adds the codings the AI wrote. A coding whose words cannot be found is listed and left out. Turns spoken by a researcher are never coded.</td></tr>' +
          '<tr><td>Recorded under</td><td>A separate name (<em>' + esc(S.sum.ai_user) + '</em> for Claude, <em>' + esc(ai) + ' (auto)</em> by copy and paste), so AI coding can be told from yours. Set the names on the Settings page.</td></tr>' +
          '<tr><td>Waiting</td><td>An interview in the project with no coding yet.</td></tr></table>') +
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
        infoDialog('p-5', 'The site', '<p class="lead">A set of pages for reading the study: each interview with its recording, the codebook, every passage for each code, and a search. It shows real names, so it is kept in the locked store.</p><table><tr><td>Who builds it</td><td>The run (step 4) builds the site as its last part. You do not need to build it yourself.</td></tr><tr><td>Open the site</td><td>Opens it in a window of its own. You can play an interview from any turn, code passages, and correct a turn against the recording. Opened this way, it always shows the project as it is now.</td></tr><tr><td>Where it is</td><td>In step 4, click the green <em>site</em> segment of the bar. Everything about the site is there.</td></tr><tr><td>Build the site again</td><td> It rewrites the pages in the site&rsquo;s folder from the project as it is now, without a run. Use it after you change the words of the site, or when you want the pages in the folder to match coding or corrections made since.</td></tr><tr><td>Pages older than the project</td><td>Coding and corrections made since the pages were written. They already show when you open the site with the button.</td></tr><tr><td>Its folder</td><td>The <code>web</code> folder of the locked store. Do not keep files of your own there.</td></tr></table><p><strong>The site shows real names and plays the recordings.</strong> It is for the research team, on this computer. Do not share it, and never show it to an AI.</p>') +
        infoDialog('si-i-words', 'The words on the site', '<p class="lead">The title, the introduction on the Overview page, and the Ethics and About pages are yours to write. Qualcite starts each project with a neutral text; at the least, replace the two paragraphs in square brackets on the Ethics page.</p>' +
          '<table><tr><td>Plain text</td><td>type as you would in an email. A blank line starts a new paragraph.</td></tr>' +
          '<tr><td>Headings</td><td>a line that begins with <code>##</code> is a heading.</td></tr>' +
          '<tr><td>Lists</td><td>lines that begin with a hyphen and a space are a list.</td></tr>' +
          '<tr><td>Save / template</td><td>a box left empty goes back to the template. <em>Put the template back</em> does so for all four.</td></tr></table>' +
          '<p>Write nothing here that names a participant.</p>') +
        infoDialog('p-6', 'The two NVivo files', '<p class="lead">Qualcite writes two files for NVivo. They are different, and only the first is written by the run. Both are under the <em>qdpx</em> segment of the bar in step 4.</p><table><tr><td>The <code>.qdpx</code> file</td><td>The anonymised project, which NVivo, ATLAS.ti and MAXQDA can open. The run writes it, and Qualcite keeps it up to date by itself. It is in the project folder.</td></tr><tr><td>The NVivo file with recordings</td><td>Real names, each interview linked to its recording. Written only when you click its button, into the locked store.</td></tr></table><h3>The <code>.qdpx</code> file</h3><table><tr><td>Contains</td><td>The anonymised text of every interview, the codebook, every coding with its coder, and a Set for each participant group.</td></tr><tr><td>Does not contain</td><td>Recordings, raw transcripts or the table.</td></tr><tr><td>Checked</td><td><b>valid</b>: the file meets the REFI-QDA standard. <b>not validated</b>: the checker is not installed; the file is still written. <b>not valid</b>: Qualcite lists what is wrong.</td></tr><tr><td>Download</td><td>Gives you the same file, brought up to date first.</td></tr></table>') +
        infoDialog('i-nv', 'NVivo file with recordings', '<p class="lead">A second file, for working in NVivo against the recordings. It holds real names, so it is written to the <code>nvivo</code> folder of the locked store.</p><table><tr><td>Contains</td><td>Each interview as its recording with the transcript beside it, one row for each turn, in the same wording as the site. Also your coding, the codebook, a Case for each interview and a Set for each group.</td></tr><tr><td>Recordings</td><td>Linked from the locked store, not copied into the file.</td></tr><tr><td>One way only</td><td>Qualcite never reads this file back. To bring coding done in NVivo into Qualcite, use the anonymised <code>.qdpx</code> file.</td></tr><tr><td>Replaced each time</td><td>Save your NVivo project under a name of its own.</td></tr><tr><td>Not yet confirmed</td><td>Whether NVivo opens it without complaint. Please report what you find.</td></tr></table>') +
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
        (n ? ' <button type="button" class="go" data-goto="' + n + '">Go to ' + (n === 'store' ? 'step 1' : n === 'side' ? 'outside coding' : n === 'site' || n === 'sitepart' ? 'the site' : 'step ' + (n + 1)) + '</button>'
          : SI && SI.exists ? ' <button type="button" class="go" data-goto="sitepart">Go to the site</button>' : '') + '</div>';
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
      uploading = true; draw();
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
        uploading = false; $('#up-files').value = '';
        return load(true);
      });
    }

    function stale() { var t = st.tidied || {}; return Math.max(0, (t['raw transcripts'] || 0) - (t['tidied and current'] || 0)); }
    function draw() {
      var off = st.locked_known ? '' : ' disabled title="Needs the locked store on this computer"';
      var fs = st.files, nAnon = fs.length, nTidied = fs.filter(function (f) { return f.tidied; }).length;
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
        '<p style="margin-bottom:0"><button id="up-go"' + (st.inbox || st.misplaced ? '' : ' class="primary"') + (uploading ? ' disabled' : '') + '>Add Zoom files from this computer</button> ' +
        '<button class="' + (st.inbox || st.misplaced ? 'primary' : '') + '" data-act="sort"' + (uploading ? ' disabled' : '') + '>Sort the inbox</button> <button data-open="inbox">Open the inbox</button> ' +
        '<button data-open="locked">Open the locked store</button> <button class="link" data-reload>Count again</button></p>'
        : '<p class="small muted" style="margin:0">' + esc(st.why) + '</p>';
      state(0, !!st.raw && !st.inbox && !st.misplaced, !st.locked_known ? 'not available here' : st.inbox ? st.inbox + ' to sort' : st.misplaced ? st.misplaced + ' in the wrong folder' : st.raw ? plural(st.raw, 'transcript') : 'no files yet');
      /* 1 to 3 */
      $('#b1').innerHTML = '<p class="small muted">Qualcite lists every speaker and every likely name in an Excel workbook. In it you say who is a participant' + (st.groups.length ? ', which group each belongs to,' : '') + ' and what should be replaced.</p>' +
        '<p><button class="primary" data-act="scan"' + off + '>Find the names</button> <button data-open="review"' + off + '>Open the review workbook</button></p>';
      $('#b1m').innerHTML = '<p class="small muted">The local model reads the transcripts and suggests names the scan missed. Its suggestions appear in step 3. Nothing leaves this computer.</p>' +
        '<p><button id="dr-go" data-draft="' + (st.draft.running ? 'stop' : 'start') + '"' + off + (st.draft.stopping ? ' disabled' : '') + '>' + (st.draft.running ? 'Stop the model' : 'Add what the local model finds') + '</button> <span id="dr-state" class="small muted"></span></p><div id="dr-out"></div>';
      if (st.draft.running || st.draft.error) $('#opt-1').open = true;
      drawDraft();
      state(1, st.review || st.table, st.review ? 'workbook written' : st.table ? 'done' : st.locked_known ? 'not started' : 'not available here');
      $('#b2').innerHTML = '<p class="small muted">The table lists every name and what replaces it. Build it from the review workbook, decide the suggestions below, and read it through. When it is correct, go to step 4.</p>' +
        '<p><button class="primary" data-act="build"' + off + '>Build the table from my decisions</button> <button data-open="table"' + off + '>Open the table</button> <button data-open="check"' + off + '>Open the table check</button></p>' +
        '<p class="small muted">Close Excel before you build. The table and the table check show real names.</p>';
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
      $('#b3run').innerHTML = '<p class="small muted">Start this when the table is correct. Qualcite anonymises and tidies every transcript, then builds the project, the <code>.qdpx</code> file and the site. It can take a day for a whole study.</p>' +
        '<p><button class="primary" id="run-go" data-run="' + (run.running ? 'stop' : 'start') + '"' + (canRun || run.running ? '' : ' disabled title="Needs the locked store and a table"') + (run.stopping ? ' disabled' : '') + '>' + (run.running ? 'Stop the run' : run.last && !run.last.ok ? 'Start the run again' : 'Start the run') + '</button> <span id="run-state" class="small muted"></span></p>';
      drawRun();
      $('#b3').innerHTML = '<p><button data-act="apply"' + off + (st.run.running ? ' disabled' : '') + '>Anonymise the transcripts</button></p>' +
        '<p class="small">Open: <button class="link" data-open="audit"' + off + '>the audit folder</button> &middot; <button class="link" data-open="anonymised">the anonymised transcripts</button> &middot; <button class="link" data-open="candidates">the list of phrases worth a look</button></p>';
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
        '<div class="row"><div class="locked-line" style="flex:1"><code id="ho-path">' + esc(S.sum.folder) + '</code></div>' + copyBtn('ho-path', 'Copy the path') + '</div>' +
        (st.unreviewed ? '<div class="notice" id="side-waits">' + plural(st.unreviewed, 'row the local model added still needs', 'rows the local model added still need') + ' checking in step 3. Nothing is exported for an outside AI until then.</div>' : '');
      drawLook();
      /* 4c */
      var gone = S.sum.sources.filter(function (x) { return x.missing; });
      $('#jr-c').innerHTML = '';
      $('#jb-c').innerHTML = '<p><button data-act="finish"' + (st.run.running ? ' disabled' : '') + '>Build into the project</button></p>' +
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
      $('#jb-d').innerHTML = rt.code === 'none' ? '<p class="small muted">No AI is used. Code by hand on the site: in step 4, click the green <em>site</em> segment and open it, then select words in an interview and click a code.</p>'
        : codedNames + (rt.code === 'claude' ? '<ol class="steps"><li><button type="button" class="primary" data-act="ai-export"' + (st.look.running ? ' disabled title="The local model is checking the copies"' : '') + '>Write the AI export</button> ' +
            pill(R.code.ready, 'ready', R.code['export'] === 'behind' ? 'the export is behind the project' : 'not written', 'ready-code') +
            '<div id="ex-out"></div></li>' + CONNECT +
            '<li>' + sentence('code', R.code.ready || R.code['export'] === 'behind', 'The sentence to give Claude appears here once the export is written.') + '</li>' +
            '<li>Claude writes a file of codings (<code>ai_export/codings.json</code>)' + (R.code.returned ? ': <b>one is there now</b>' : '') + '. Import it: ' +
            '<span class="row" style="margin-top:6px"><input type="text" id="ai-user" value="' + esc(S.sum.ai_user) + '" title="The name these codings are recorded under" style="max-width:200px"> <button type="button" class="primary" id="ai-im">Import codings</button></span><div id="ai-imo"></div></li></ol>'
            : '<ol class="steps">' +
            '<li>' + (S.sum.paste_url ? '<a href="' + esc(S.sum.paste_url) + '" target="_blank" rel="noopener noreferrer">Open ' + esc(ai) + '</a> in a new tab, and k' : 'K') + 'eep one conversation for one interview.</li>' +
            '<li>Choose the interview below, and carry each section across. Each paste carries your codebook with it.</li><li>When every section has its codings, import them below.</li></ol>') +
          '<p class="small muted">Coding by hand and the codebook are on the site (step 4: the <em>site</em> segment).</p>';
      $('#pc-wrap').hidden = rt.code !== 'paste';
      $('#opt-look').hidden = rt.code === 'none';
      var canLook = (st.locked_known && st.look.state.twins && !st.run.running && !st.draft.running) || st.look.running;
      $('#blook').innerHTML = '<p class="small muted">Your choice. The export does not wait for this. The local model reads each anonymised copy and lists anything that could still identify someone; what it finds appears as suggestions in step 3. A first check of a whole study can take hours.</p>' +
        '<p><button type="button" id="look-go" data-look="' + (st.look.running ? 'stop' : 'start') + '"' + (canLook ? '' : ' disabled title="Start the run (step 4) first"') + (st.look.stopping ? ' disabled' : '') + '>' + (st.look.running ? 'Stop' : 'Check the anonymised copies') + '</button></p>';
      if (st.look.running) $('#opt-look').open = true;
      drawLook();
      state('4d', rt.code !== 'none' && nIn && !R.code.n, rt.code === 'none' ? 'by hand' : R.code.n ? R.code.n + ' waiting' : nIn ? 'nothing waiting' : 'nothing yet');
      /* the copy-and-paste box keeps what is in it */
      fillSelect(C, R.paste.code.filter(function (x) { return x.stage !== 'notbuilt'; }), function (x) {
        return x.name + ' (' + (x.stage === 'imported' ? 'imported' : x.saved.length + ' of ' + x.sections + ' sections kept') + '; ' + plural(x.codings, 'coding') + ' in the project)';
      }, 'No interview is built into the project yet: start the run (step 4).');
    }
    /* Step 4: Claude's suggestions. Each row carries what Qualcite found when it judged the row
       on this computer: not raw wording (needs_raw), cannot be accepted as it stands (block),
       a replacement in use for another phrase (ask), an ordinary or very short word (check). */
    function sugNotes(r) {
      return (r.origin === 'local' ? ' <span class="pill ok" title="Found by the local model in the transcripts">local model</span>' : '') +
        (r.certain ? '' : ' <span class="pill">judgement call</span>') +
        (r.group > 1 ? ' <span class="pill" title="These rows were marked as one person or thing">same ' + (r.origin === 'local' ? 'person or thing' : 'person') + ': ' + r.group + ' rows</span>' : '') +
        (r.normal && r.normal !== r.term ? '<div class="small muted sg-normal">Normal form: <b>' + esc(r.normal) + '</b></div>' : '') +
        (r.only ? '<div class="small sg-check sg-only">Also an ordinary word or name, so it is replaced only where it was found: ' + plural(r.only.split(';').length, 'cue') + '.</div>' : '') +
        (r.needs_raw === 'marker' ? ' <span class="pill warn">contains a replacement</span>'
          : r.needs_raw === 'pseudonym' ? ' <span class="pill warn">contains the pseudonym ' + esc(r.pseudonym) + '</span>'
          : r.found_in || r.origin === 'local' ? '' : ' <span class="pill warn">not found in the transcripts now</span>') +
        (r.needs_raw ? '<div class="small sg-ask">Not the wording of the raw transcript. Type the raw wording below, then Accept; or reject the row.</div>' : '') +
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
      return '<button type="button" data-sugall' + (can && st.locked_known ? '' : ' disabled title="' + (st.locked_known ? 'No row on the list can go into the table as it stands' : 'Needs the locked store on this computer') + '"') + '>Accept all (' + can + ')</button> ' +
        ((sg.stay || {}).table && st.locked_known ? '<button type="button" data-sugintable id="pg-intable">Reject the ' + sg.stay.table + ' already in the table</button> ' : '') +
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
          : '<p class="small muted" id="pg-none">' + (sg.exists || st.draft.last ? 'No suggestions need a decision.' : 'No suggestions yet. The local model makes them in step 2.') +
            (sg.accepted ? ' ' + sg.accepted + ' accepted so far.' : '') + '</p>') +
        (sg.rejected_before ? '<p class="small muted">' + sg.rejected_before + ' suggestion' + (sg.rejected_before === 1 ? '' : 's') + ' you rejected before ' + (sg.rejected_before === 1 ? 'is' : 'are') + ' not shown again.</p>' : '');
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
          return '<span class="pill">' + esc(u.term) + ' <button type="button" class="link" data-made="undo" data-id="' + esc(u.id) + '"' + offS + '>Undo</button></span>';
        }).join(' ') + '</p>' : '') +
        (rows.length ? '<p class="small muted">The local model took each wording below to be a misheard version of a name in the table, and has already replaced it. Click <b>Reviewed</b> if it is right or <b>Remove</b> if it is wrong. If you remove any, start the run again afterwards.</p>' +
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
    }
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
      var WORD = { done: 'finished', doing: 'being done now', failed: 'the run stopped here', '': 'not done' };
      /* 3.0.1 (Adam): no line of instructions under the bar; what a click on each segment gives is said when the
         pointer rests on it. */
      var TIP = { 'the model': 'Click to check that the local model starts.',
        mishearings: 'Click to see how many misheard names it found, or to look for them again by itself.',
        apply: 'Click to see what it counted, to anonymise the transcripts again by itself, or to open the audit folder.',
        tidy: 'Click to see how many passages were kept, or to tidy the wording again by itself.',
        twins: 'Click to see what it made, or to make the anonymised copies again by itself.',
        project: 'Click for the list of interviews in the project, or to build into the project again by itself.',
        qdpx: 'Click for the NVivo files: the .qdpx file to download, the NVivo file with recordings, and bringing codes back from NVivo.',
        site: SI && SI.exists ? 'Click to open the site, or to build it again.' : 'Click to build the site by itself. It can be opened once it is built.' };
      var bars = '<ol class="segs pick" id="run-parts" aria-label="The eight parts of the run, then its report">' + PART_NAMES.map(function (k, i) {
        return seg(how[i] + (String(selPart) === String(i) ? ' sel' : ''), how[i] === 'done' || how[i] === 'failed' ? 1 : how[i] === 'doing' ? share : 0, k, k + ': ' + WORD[how[i]] + '. ' + TIP[k], i);
      }).join('') +
        /* 2.9.41 (Adam): the report is the last segment. Green once a run has ended and its report is
           written; only then is it a button. It never opens by itself. */
        (function () {
          var ready = !!d.last && !(d.running && !d.only);
          return seg('report' + (ready ? ' done' : '') + (selPart === 'all' ? ' sel' : ''), ready ? 1 : 0, 'report',
            ready ? 'report: written. Click to read the report of the last whole run.' : 'report: not written yet. It is written when a run ends; click it then to read it.', ready ? 'all' : undefined).replace('<li ', '<li id="run-report" ');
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
      o.innerHTML = (d.error && !d.running ? '<div class="' + (held ? 'notice' : 'error') + '" id="look-err">' + esc(d.error) + (held ? ' <button type="button" class="link" data-goto="2">Go to step 3</button>' : '') + '</div>' : '') +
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
        '<details class="raw" id="rp-made"><summary>Model and settings used (for your methods section)</summary><table class="small">' + rowsOf(facts) + '</table></details>' +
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
        ? '<div class="counts" id="pt-all">Every piece of this transcript is saved. <button type="button" id="pt-check">Check the tidied wording</button> Then build it into the project (step 4).<span id="pt-checkout"></span></div>'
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
      var ob7 = $('#only-7'); if (ob7) ob7.textContent = d.exists ? 'Build the site again' : 'Build the site';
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
        ? '<p class="small muted">Gatehouse is running for this project, as a separate program. Its page has its settings and the dialogue that writes prompts.</p>' +
          '<p><a class="btn" id="gate-open" href="http://localhost:' + w.port + '/" target="_blank" rel="noopener">Open Gatehouse</a> <button type="button" id="gate-stop" data-gate="stop">Stop Gatehouse</button></p>'
        : '<p class="small muted">A separate program for working out prompts with an outside AI. It can read this project\'s AI export and a folder of its own, and nothing else. On its page you hold a dialogue with an outside AI that ends in a prompt for your own AI.</p>' +
          '<p><button type="button" id="gate-start" data-gate="start">Start Gatehouse</button></p>';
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
      return '<ol class="segs" id="bd-bar" aria-label="Writing the bundle: ' + esc(BUNDLE_STAGE[d.stages[d.stage]] || '') + '">' + d.stages.map(function (k, i) {
        var cls = i < d.stage ? 'done' : i > d.stage ? '' : d.error ? 'failed' : 'doing';
        var fill = i < d.stage ? 1 : i > d.stage ? 0 : d.error ? 1 : d.fill;
        return '<li class="' + cls + '"><span class="seg"><i style="width:' + Math.round(fill * 100) + '%"></i></span><span class="lab">' + esc(k) + '</span></li>';
      }).join('') + '</ol>';
    }
    function bundleLine(d) {
      var k = d.stages[d.stage], s = 'Writing the bundle: ' + esc(d.what);
      if ((k === 'recordings' || k === 'zip') && d.of_bytes) s += ', ' + sizeOf(d.bytes) + ' of ' + sizeOf(d.of_bytes) + ' (' + Math.round(100 * d.bytes / d.of_bytes) + '%)';
      return s + '. You can go on working meanwhile.';
    }
    function drawBundle(d) {
      if (!$('#bd-list')) return;
      var w = d.written || [];
      $('#ss-bundle').textContent = d.running ? 'writing' : w.length ? plural(w.length, 'bundle') + ' written' : '';
      $('#bd-write').disabled = !!d.running || !d.store;
      $('#bd-out').innerHTML = !d.store ? '<p class="small muted" id="bd-said">Qualcite does not know where this project\'s locked store is on this computer. Confirm it on the Settings page.</p>'
        : d.running ? bundleBar(d) + '<p class="counts" id="bd-said">' + bundleLine(d) + '</p>'
        : d.error ? (d.stages.length ? bundleBar(d) : '') + '<div class="error" id="bd-said">' + esc(d.error) + '</div>'
        : d.last ? '<div class="good" id="bd-said">The bundle is written: ' + plural(d.last.counts.interviews, 'interview') + ', ' + d.last.counts['with a recording'] + ' with a recording (' + d.last.counts.video + ' video, ' + d.last.counts.audio + ' audio only), ' + sizeOf(d.last.bytes) + '.' +
            (d.last.counts['without a recording'] ? ' ' + plural(d.last.counts['without a recording'], 'interview') + ' had no recording to copy.' : '') + '</div>' : '';
      $('#bd-list').innerHTML = w.length ? '<h3>Bundles written</h3><table class="plain" id="bd-table">' + w.map(function (b, i) {
        return '<tr><td>' + esc(when(b.made)) + '</td><td>For ' + esc(b.holders) + '<br><span class="small muted">Approval ' + esc(b.approval) + ' &middot; ' + plural(b.counts.interviews, 'interview') + ', ' + b.counts['with a recording'] + ' with a recording &middot; ' + sizeOf(b.bytes) +
          (b.zip ? (b.zip_there ? ' &middot; zip made' : ' &middot; zip no longer there') : '') + (b.folder_there ? '' : ' &middot; folder no longer there') + '</span></td>' +
          '<td><button type="button" data-bundle="' + i + '" data-what="folder"' + (b.folder_there ? '' : ' disabled') + '>Open the folder</button></td></tr>';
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
          '<td><button type="button" data-rb="' + esc(c.name) + '">Restore</button></td></tr>';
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
      var named = { store: 'wf-store', side: 'st-side', gate: 'st-gate', site: 'st-3', report: 'st-3', sitepart: 'st-3' };
      var id = named[n] || (String(n).length > 1 ? 'job-' + String(n).slice(1) : 'st-' + n), e = document.getElementById(id);
      if (!e) return;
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
      if (li) { e.preventDefault(); selectPart(li.dataset.part === 'all' ? 'all' : +li.dataset.part); }
    };
    main.onclick = function (e) {
      var go = e.target.closest('[data-goto]');
      if (go) { goTo(go.dataset.goto); return; }
      if (e.target.closest('#up-go')) { $('#up-files').click(); return; }      /* the browser's own box for choosing files */
      var pt = e.target.closest('[data-part]');
      if (pt) { selectPart(pt.dataset.part === 'shut' || pt.dataset.part === 'all' ? pt.dataset.part : +pt.dataset.part); return; }
      var ob = e.target.closest('[data-only]');
      if (ob) {
        var slow = { mishearings: 1, tidy: 1 }[ob.dataset.only];
        (slow ? ask('Do this part by itself?', '<p>It uses the local model and can take hours for a whole study.</p><p>It redoes only what has changed, and you can stop it.</p><p>Keep Excel closed and the laptop plugged in.</p>', 'Start') : Promise.resolve(true)).then(function (go) {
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
        sga.disabled = true; sga.textContent = 'Working…';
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
        (rb.dataset.run === 'start' ? ask('Start the run?', '<p>It anonymises and tidies every transcript and builds the project, the <code>.qdpx</code> file and the site.</p><p>A whole study can take a day. You can stop it and start it again without losing anything.</p><p><b>Before you start:</b> close Excel, plug the laptop in, and leave its lid open.</p><p>Misheard names the local model finds are added to the table and applied straight away. You check them afterwards in step 3.</p>', 'Start the run') : Promise.resolve(true)).then(function (go) {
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
        api(P('bundle/write'), { approval: $('#bd-approval').value, holders: $('#bd-holders').value, folder: $('#bd-folder').value, zip: $('#bd-zip').checked }, true)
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
        api(P('prep/draft'), { action: db.dataset.draft }).then(function (r) { st.draft = r; db.disabled = false; db.dataset.draft = r.running ? 'stop' : 'start'; db.textContent = r.running ? 'Stop the model' : 'Add what the local model finds'; drawDraft(); now(); }, function () { db.disabled = false; });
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
      b.disabled = true; b.textContent = 'Working…';
      api(P(act === 'ai-export' ? 'ai/export' : 'prep/' + act), body2).then(function (r) {
        var n = stepOf[act], line = counts(r.counts);
        if (act === 'ai-export') line = 'Written to the folder ' + r.folder + ' in the project folder: ' + plural(r.sources, 'interview') + ', ' + plural(r.codes, 'code') + ' in the codebook' +
          (r.not_built_yet ? '; ' + r.not_built_yet + ' left out, not yet built into the project (step 4)' : '') +
          (r.second_look && r.second_look.copies ? '. The optional check by the local model: ' + (r.second_look.checked === r.second_look.copies ? 'taken for every copy' : r.second_look.checked ? 'taken for ' + r.second_look.checked + ' of ' + r.second_look.copies + ' copies' : 'not taken') : '');
        if (act !== 'ai-export' && r.sources) line += (line ? '\n' : '') + 'In the project: ' + counts(r.sources) + '  ·  with no group: ' + (r.no_group || 0) + (r.not_identified ? '  ·  of which not matched to a participant: ' + r.not_identified : '');
        if (r.recordings) line += (line ? '\n' : '') + 'Recordings: ' + counts(r.recordings);
        return load(true).then(function () {
          say(n, r, line);
          if (act === 'add' && r.ok) { $('#pa-term').value = ''; $('#pa-sub').value = ''; $('#pa-form').value = ''; }
          if (act === 'tidy-prepare' && T.src) loadPiece(T);
          if (b.isConnected) { b.disabled = false; b.textContent = label; }
        });
      }).catch(function (err) {
        b.disabled = false; b.textContent = label;
        /* why the export was not written stays on the page, beside its button, until it is tried again */
        var o = $('#ex-out');
        if (act === 'ai-export' && o && err && err.message) o.innerHTML = '<div class="notice" id="ex-why">' + esc(err.message) + ' <button type="button" class="link" data-goto="2">Go to step 3</button></div>';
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
      '<label>Its web address, if you want a link to it on the Workflow page (leave empty for none)</label><input type="text" id="st-pasteurl" value="' + esc(s.paste_url) + '">' +
      '<div class="error" id="st-err" hidden></div>' +
      '<p><button class="primary" id="st-go">Save</button></p>' +
      '<p class="small muted" style="margin-bottom:0">Project folder: ' + esc(s.folder) + '<br>A copy of the project file is kept in its <code>backups</code> folder each time Qualcite opens it.</p></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">Participant groups' + info('se-i-groups', 'About participant groups') + '</h2>' +
      '<table class="groups" id="sg"></table><p><button type="button" id="sg-add">Add a group</button> <button class="primary" id="sg-save">Save the groups</button></p>' +
      '<div class="error" id="sg-err" hidden></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">The locked store on this computer' + info('se-i-locked', 'About the locked store') + '</h2><div id="sl"></div></div>' +
      '<div class="card" style="max-width:760px"><h2 style="margin-top:0">The local model' + info('se-i-model', 'About the local model') + '</h2><div id="sm"><p class="small muted">Asking the model server...</p></div></div>' +
      '<div class="card" style="max-width:760px" id="sgh-card"><h2 style="margin-top:0">' + GATE_ICON + 'Gatehouse: the outside AI' + info('se-i-gate', 'About Gatehouse\'s settings') + '</h2><div id="sgh"><p class="small muted">Asking Gatehouse...</p></div></div>' +
      infoDialog('se-i-gate', 'Gatehouse: the outside AI', '<p class="lead">Gatehouse is the only part of Qualcite that can reach an outside AI. This card says which one, and keeps the API key it uses. The same settings serve every project, on both computers.</p>' +
        '<table><tr><td>Who does the work</td><td>Qualcite itself still reaches no outside AI and never reads the key file. Each button on this card runs Gatehouse for a moment, behind its wall, and Gatehouse reads or writes its settings and answers. Gatehouse need not be running for a project.</td></tr>' +
        '<tr><td>Provider</td><td>whose AI Gatehouse speaks to. Anthropic (Claude) is the only one built so far.</td></tr>' +
        '<tr><td>Address</td><td>the one address Gatehouse may reach. It must begin <code>https://</code>. Leave it as it is unless the provider gives you a different one.</td></tr>' +
        '<tr><td>Model</td><td>which of the provider\'s models answers. Type the name the provider gives it, or choose one from the list. A larger model costs more for the same words; Gatehouse\'s page shows the cost of each answer. Claude Fable 5.2 is refused unless 30-day data retention is turned on in your console.</td></tr>' +
        '<tr><td>Your API key</td><td>how the provider knows whose account to charge. You make it in the provider\'s console. It is kept in one file in <code>O:\\Qualcite-gatehouse</code>, at the root of OneDrive beside <code>Qualcite-locked</code>, so that both computers use the same key; outside Qualcite\'s folder and every project folder. OneDrive synchronises it like any other file. It is sent only to the address above. It is never shown again, never written into a record and never printed. To change it, save a new one over it.</td></tr>' +
        '<tr><td>Check the key</td><td>asks the provider for its list of models. The key is sent; nothing from any project is. It says whether the provider accepted the key, and whether the model named above is on its list.</td></tr>' +
        '<tr><td>Forget the key</td><td>deletes the key from that folder, so from both computers once OneDrive has synchronised. Gatehouse can then call nothing until you save a key again. The key still works at the provider: to end it, delete it in the provider\'s console too.</td></tr>' +
        '<tr><td>Changes</td><td>are used from Gatehouse\'s next call, even if it is running. Reload Gatehouse\'s page (F5) to see them there.</td></tr></table>' +
        '<p>API use is billed apart from a Claude plan, from credits in the provider\'s console. A plan that includes API credits has them claimed once, on claude.ai under Settings, Billing. Help (Gatehouse) has what Anthropic says about charges and about how long what is sent is kept.</p>') +
      infoDialog('se-i-model', 'The local model', '<p class="lead">Qualcite uses a language model that runs on this computer to find misheard names and to tidy the wording. Nothing is sent anywhere else: Qualcite connects only to a model server on this same computer.</p>' +
        '<p>This card sets up that connection and shows whether it is working.</p>' +
        '<table><tr><td>Set up</td><td>makes this computer\'s own settings file and a key, in the folder <code>config</code> of the Qualcite folder. They are never shared and never part of an update.</td></tr>' +
        '<tr><td>The key</td><td>a model server started without a key answers any program on this computer, and any web page open in a browser on it. So Qualcite makes a key and sends it with every request, and you start the server with the same key by adding the words this card shows to its start command. The key is in a file the server reads; it is never typed and never shown.</td></tr>' +
        '<tr><td>Answering</td><td>whether a model server is running at the address.</td></tr>' +
        '<tr><td>Takes Qualcite\'s key</td><td>whether the server was started with the key file.</td></tr>' +
        '<tr><td>Refuses a request without the key</td><td>must be <em>yes</em>. If it is <em>NO</em>, the server was started without a key: stop it and start it again with the words shown. Qualcite will not give real wording to a server that answers anyone.</td></tr>' +
        '<tr><td>Model file</td><td>the file the server has loaded, and whether it is the one measured and chosen for Qualcite.</td></tr></table>') +
      infoDialog('se-i-proj', 'This project', '<table><tr><td>Project name</td><td>what appears in the bar at the top and in the list of projects. Changing it does not rename any folder.</td></tr>' +
        '<tr><td>Your name as coder</td><td>recorded on every passage you code from then on.</td></tr>' +
        '<tr><td>Researcher speaker labels</td><td>tells Qualcite which speakers are researchers, beyond the usual labels such as [Researcher 1] or Interviewer. Researchers\' turns are shown in grey and are not coded by an AI.</td></tr></table>') +
      infoDialog('se-i-aiuser', 'The name on Claude\'s codings', '<p class="lead">Codings that Claude writes and you import on the Workflow page (coding by an outside AI) are recorded under this name. It is shown beside each passage, on the site, and as the coder in NVivo.</p>' +
        '<p>It starts as <em>Claude (auto)</em>. An empty box goes back to that. You may put any name here, but if it is exactly your own name as coder, a passage coded by Claude can no longer be told from one you coded by hand. A name such as <em>Claude for</em> followed by your own keeps the two apart.</p>' +
        '<p>Codings already imported keep the name they were imported under. The box beside <em>Import codings</em> starts with this name and can be changed for one import.</p>') +
      infoDialog('se-i-paste', 'The AI used by copy and paste', '<p class="lead">Coding by an outside AI can also be done by copy and paste: you copy a piece of anonymised text, paste it into the AI yourself, and paste its reply back. This is the name the page uses for that AI.</p>' +
        '<p>It starts as <em>Spark</em>, the University of Melbourne\'s own AI service. Change it if you use another. It is a name only: Qualcite never contacts the AI. Codings that come back this way are recorded under this name with <em>(auto)</em> after it.</p>' +
        '<p><b>Its web address</b> is optional. If you give one, the Workflow page shows a link, <em>Open</em> and the AI\'s name, that opens it in a new tab. It is a link for you to click: Qualcite never asks that address for anything, and nothing is sent to it but what you paste there yourself. It must begin with <code>https:</code> and two slashes.</p>') +
      infoDialog('se-i-groups', 'Participant groups', '<p class="lead">The groups of this study, if it has any. They are yours to define; nothing is assumed.</p>' +
        '<table><tr><td>Code</td><td>a short word of letters and numbers. It is the choice offered in the Group column in Excel, and it starts the name of each of that group\'s transcripts.</td></tr>' +
        '<tr><td>Label and Set name</td><td>the group in words, and the name of its Set in NVivo and other programs.</td></tr>' +
        '<tr><td>Adding a group</td><td>run step 3 (<em>Build the table</em>) afterwards so the Group column offers it. Existing interviews stay without a group until you enter one in Excel.</td></tr>' +
        '<tr><td>Removing a group</td><td>refused while any interview is still in it. Move those interviews to another group in Excel and anonymise again first.</td></tr></table>') +
      infoDialog('se-i-locked', 'The locked store on this computer', '<p class="lead">Where this project\'s raw transcripts, recordings and Anonymisation Table are. The place is remembered on each computer separately and is never written into the project folder.</p>' +
        '<p>On a computer that has not used this project before, Qualcite does not know where the locked store is. Wait for OneDrive to bring <code>Qualcite-locked</code> down, then click <strong>Confirm the locked store</strong>. Qualcite checks that the folder is this project\'s own before accepting it.</p>' +
        '<p>Until then only the anonymised <code>.qdpx</code> file and coding by an outside AI can be used. Everything else needs the locked store.</p>');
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
          '<p id="sm-start" class="small">' + (m.can_start === '' ? '<span class="pill ok">Qualcite can start the server itself</span>' : '<span class="pill warn">Qualcite cannot start the server itself yet</span> ' + esc(m.can_start || '')) + '</p>' +
          '<p><button id="sm-check">Check again</button></p>' +
          '<details class="opt" id="sm-more"' + (m.can_start === '' ? '' : ' open') + '><summary>Where the model\'s files are, and how the server is started</summary>' +
          '<p class="small muted">For the run (step 4 of the Workflow page), Qualcite starts the model server if none is running and stops it when the run ends. Say where the two files are on this computer. Neither may be in a OneDrive folder.</p>' +
          '<label>The model server\'s program (<code>llama-server.exe</code>)</label><div class="row"><input type="text" id="sm-server" spellcheck="false" value="' + esc(m.server_program || '') + '">' + browse('sm-server', 'file', '.exe') + '</div>' +
          '<label>The model file (<code>.gguf</code>)</label><div class="row"><input type="text" id="sm-model" spellcheck="false" value="' + esc(m.model_path || '') + '">' + browse('sm-model', 'file', '.gguf') + '</div>' +
          '<p><button class="primary" id="sm-paths">Save the two places</button></p>' +
          (m.start_command ? '<details id="sm-cmd"><summary class="small">The command Qualcite starts it with</summary><div class="locked-line"><code>' + esc(m.start_command) + '</code></div><p class="small muted">The key is read by the server from the file named at the end. It is never on the command line.</p></details>' : '') +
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
    }
    api('/api/model').then(drawModel, function (e) { $('#sm').innerHTML = '<div class="error">' + esc(e.message) + '</div>'; });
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
        '<p><button type="button" class="primary" id="sgh-save">Save the settings</button></p>' +
        '<div class="error" id="sgh-err" hidden></div>' +
        '<h3>Your API key <span class="pill ' + (g.has_key ? 'ok' : 'warn') + '" id="sgh-state">' + (g.has_key ? 'A key is kept on this computer' : 'No key is kept yet') + '</span></h3>' +
        '<div class="row"><input type="password" id="sgh-key" autocomplete="off" spellcheck="false" placeholder="' + (g.has_key ? 'Type or paste a new key to replace the one kept' : 'Type or paste your API key') + '">' +
        '<button type="button" class="primary" id="sgh-keygo">Save the key</button></div>' +
        '<p><button type="button" id="sgh-check"' + (g.has_key ? '' : ' disabled') + '>Check the key</button> &nbsp; ' +
        '<button type="button" id="sgh-forget"' + (g.has_key ? '' : ' disabled') + '>Forget the key</button></p>' +
        '<div id="sgh-out"></div>' +
        '<p class="small muted" style="margin-bottom:0">Kept in:</p><div class="locked-line"><code id="sgh-place">' + esc(g.kept_in) + '</code></div>';
      function out(kind, text) { $('#sgh-out').innerHTML = '<div class="' + kind + '" id="sgh-said">' + esc(text) + '</div>'; }
      function ask(body) { return api('/api/gatehouse/settings', body, true); }
      $('#sgh-provider').onchange = function () {
        var q = g.providers.filter(function (x) { return x.id === $('#sgh-provider').value; })[0];
        if (q) $('#sgh-address').value = q.address;
      };
      $('#sgh-save').onclick = function () {
        $('#sgh-err').hidden = true;
        ask({ do: 'save', provider: $('#sgh-provider').value, address: $('#sgh-address').value, model: $('#sgh-model').value })
          .then(function (r) { drawGate(r); toast('Gatehouse\'s settings saved'); }, function (e) { $('#sgh-err').hidden = false; $('#sgh-err').textContent = e.message; });
      };
      $('#sgh-keygo').onclick = function () {
        var typed = $('#sgh-key').value;
        $('#sgh-key').value = '';
        ask({ do: 'key', key: typed }).then(function (r) { drawGate(r); toast('Key saved on this computer'); }, function (e) { out('error', e.message); });
      };
      $('#sgh-key').onkeydown = function (e) { if (e.key === 'Enter') $('#sgh-keygo').click(); };
      $('#sgh-forget').onclick = function () {
        ask({ do: 'forget' }).then(function (r) { drawGate(r); toast('Key forgotten'); }, function (e) { out('error', e.message); });
      };
      $('#sgh-check').onclick = function () {
        var b = $('#sgh-check');
        b.disabled = true; b.textContent = 'Checking';
        ask({ do: 'check' }).then(function (r) {
          out(r.has_model ? 'good' : 'notice', 'The provider accepted the key. It lists ' + r.models + (r.models === 1 ? ' model. ' : ' models. ') +
            (r.has_model ? 'The model named above is on the list.' : 'The model named above is not on its list: check the name.'));
        }, function (e) { out('error', e.message); }).then(function () { b.disabled = false; b.textContent = 'Check the key'; });
      };
    }
    api('/api/gatehouse/settings').then(drawGate, function (e) { $('#sgh').innerHTML = '<div class="error">' + esc(e.message) + '</div>'; });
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
        if (map[name] || FOLD_FIRST[name]) c.classList.add('folded');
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
