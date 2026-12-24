/* Gatehouse's page. Plain JavaScript, no build step, nothing fetched from anywhere but Gatehouse itself. */
(function () {
  'use strict';
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  var main = $('#main');
  /* Drawn once: the cards that are drawn again sit in #top-cards; the dialogue has its own card,
     drawn once, whose parts are filled in place, so that nothing being typed is ever swept away. */
  /* 6.4.0: the page is given this run's key only at an address with a ticket, good once. It is kept in this
     window's own session storage (kept apart for each port, as a cookie is not) and the ticket is taken out
     of the address, so that a reload finds the key. With no key the page says how Gatehouse is opened. */
  var KEY = (document.querySelector('meta[name="qualcite-key"]') || {}).content || '';
  try {
    if (KEY) sessionStorage.setItem('qualcite-gate-key', KEY); else KEY = sessionStorage.getItem('qualcite-gate-key') || '';
  } catch (e) {}
  if (location.pathname !== '/') history.replaceState(null, '', '/' + location.hash);
  if (!KEY) {
    document.getElementById('not-let-in').hidden = false;
    main.hidden = true;
    return;
  }
  main.innerHTML = '<div id="top-cards"></div><div id="talk-card"></div>';
  var top = $('#top-cards');
  var S = null;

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
  /* Every request carries the key this run of Gatehouse gave the page. */
  function api(path, body) {
    var opt = body === undefined ? { headers: { 'X-Qualcite-Key': KEY } } : {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Qualcite': '1', 'X-Qualcite-Key': KEY }, body: JSON.stringify(body)
    };
    return fetch(path, opt).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) throw new Error(j.error || r.statusText);
        return j;
      });
    });
  }
  /* A box as tall as its text, so all of it shows and its scroll bar remains hidden (3.3.4). */
  function grow(el) {
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = (el.scrollHeight + el.offsetHeight - el.clientHeight) + 'px';
  }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
  function when(seconds) {
    return new Date(seconds * 1000).toLocaleString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
  }
  function info(id, label) {
    return '<button type="button" class="info" data-dialog="' + id + '" title="' + label + '" aria-label="' + label + '">i</button>';
  }
  function dialog(id, title, body) {
    return '<dialog id="' + id + '" class="say"><div class="say-head"><strong>' + title +
      '</strong><button type="button" class="close" data-close aria-label="Close">&times;</button></div>' + body + '</dialog>';
  }
  document.addEventListener('click', function (e) {
    var d = e.target.closest('[data-dialog]');
    if (d) { e.preventDefault(); document.getElementById(d.dataset.dialog).showModal(); return; }
    var c = e.target.closest('[data-close]');
    if (c) { c.closest('dialog').close(); return; }
    if (e.target.tagName === 'DIALOG') e.target.close();
  });

  var DIALOGS =
    dialog('i-set', 'The outside AI',
      '<p>Gatehouse is the only part of Qualcite that can reach an outside AI. This card says which one, and whether an API key is kept.</p>' +
      '<p>Gatehouse reaches that address and no other. Everything else is refused by the program itself.</p>' +
      '<p>To change the provider, the address or the model, or to save, check or forget the key, go to Qualcite\'s Settings page, card <em>Gatehouse: the outside AI</em>. A change made there is used here from the next call; reload this page (F5) to see it.</p>') +
    dialog('i-seen', 'What Gatehouse can see',
      '<p>Gatehouse is given two folders of the project and nothing else.</p>' +
      '<p><strong>The AI export</strong>: the anonymised copies and the codebook that <em>Write the AI export</em> makes in Qualcite. Gatehouse reads it and never changes it.</p>' +
      '<p><strong>Its own folder</strong>, <code>gatehouse</code>, in the project folder: the only place in the project it writes.</p>' +
      '<p>It cannot read the locked store, the table of names or the site. If it tried, the program would refuse, and the count on this card would go up.</p>') +
    dialog('i-talk', 'The dialogue',
      '<p>The dialogue is where you and the outside AI work out a prompt. Its only product is the prompt: you copy that into your own AI subscription, which does the work on the anonymised interviews.</p>' +
      '<p>Every turn sends Gatehouse\'s instructions, the study\'s description below, the codebook, numbers about the interviews, and the dialogue so far. Interview text goes only when you add it.</p>' +
      '<p>Each dialogue is kept, dated, in Gatehouse\'s own folder in the project, with what it cost.</p>') +
    dialog('i-study', 'The study, in a few sentences',
      '<p>Sent with every turn of every dialogue, so that the outside AI knows what the study is about: its aim, its questions, who was interviewed and how.</p>' +
      '<p>What you type is sent as typed. It is not checked for real names: write it as you would for a stranger.</p>' +
      '<p>It is kept in Gatehouse\'s own folder in the project, as <code>study.md</code>.</p>') +
    dialog('i-kind', 'Kind of prompt',
      '<p><strong>Theme development</strong>: a prompt asking your AI to develop themes, with memos and notes, each grounded in quoted passages. Its answer pastes back into Qualcite and appears on the site.</p>' +
      '<p><strong>A question of the data</strong>: a prompt asking one question of the interviews. Its answer comes back as memos or notes, in the same form as themes.</p>' +
      '<p><strong>Reorganising the codebook</strong>: a prompt asking for changes to the codebook. Its answer is a list of changes Qualcite applies, after keeping a copy you can go back to.</p>' +
      '<p><strong>Improving the coding prompt</strong>: a better version of the instructions for coding. Its answer comes back as codings, imported as now.</p>') +
    dialog('i-add', 'Adding interview text',
      '<p>Interview text is sent only when you add it here: a whole interview, or the passages already coded to one code. The number of words is shown before you send.</p>' +
      '<p>It comes from the AI export, which holds anonymised text only. Once sent it is part of the dialogue, and goes again with each later turn (the provider charges much less for text it has just been sent).</p>' +
      '<p>It cannot be sent while a row the local model added waits for checking, or a suggestion waits for a decision, in step 3 of Qualcite. A dialogue that sends no interview text can go on.</p>') +
    dialog('i-send', 'Send',
      '<p>Sends what you typed, with any interview text you added, to the outside AI at the address set on Qualcite\'s Settings page, and shows its answer.</p>' +
      '<p>What you type is sent as typed. It is not checked for real names.</p>' +
      '<p>After each answer the page shows the numbers the provider charged by and what that cost, in US dollars.</p>') +
    dialog('i-prompt', 'Write the prompt',
      '<p>Asks the outside AI to write the prompt from the dialogue so far. It appears in the box below, where you can edit it.</p>' +
      '<p>Qualcite adds a fixed return form to the end of every prompt, so that the answer can be pasted back into Qualcite. Editing the prompt does not touch it, and <em>Copy</em> copies both.</p>' +
      '<p>You can write the prompt more than once; each is kept.</p>') +
    dialog('i-copy', 'Copy, and Save my edits',
      '<p><strong>Copy</strong> puts the whole prompt, with Qualcite\'s return form, on the clipboard. Paste it into your own AI, with the AI export attached or its folder connected.</p>' +
      '<p><strong>Save my edits</strong> keeps the prompt as you have edited it. The return form is added again, unchanged.</p>' +
      '<p>When your AI has answered, paste its answer into Qualcite: on the Workflow page, in the card <em>AI Coding</em>, <em>Answers from your AI</em>.</p>');

  var seenOpen = false, setOpen = false;     /* What Gatehouse can see, and The outside AI: closed when the page opens (3.3.2) */
  function draw() {
    var s = S;
    var seen = s.seen;
    top.innerHTML =
      '<details class="card fold" id="c-set"' + (setOpen ? ' open' : '') + '><summary><h2>The outside AI' + info('i-set', 'About the outside AI') + '</h2></summary>' +
        '<table class="facts">' +
        '<tr><td>Provider</td><td id="s-provider">' + esc(s.label) + '</td></tr>' +
        '<tr><td>Address</td><td id="s-address"><code>' + esc(s.address) + '</code></td></tr>' +
        '<tr><td>Model</td><td id="s-model">' + esc(s.model) + '</td></tr>' +
        '<tr><td>API key</td><td><span class="pill ' + (s.has_key ? 'ok' : 'warn') + '" id="k-state">' + (s.has_key ? 'A key is kept' : 'No key is kept yet') + '</span></td></tr>' +
        '</table>' +
        '<p class="small muted" style="margin-bottom:0">These are set on Qualcite\'s Settings page, card <em>Gatehouse: the outside AI</em>.</p>' +
      '</details>' +
      '<details class="card fold" id="c-seen"' + (seenOpen ? ' open' : '') + '><summary><h2>What Gatehouse can see' + info('i-seen', 'About what Gatehouse can see') + '</h2></summary>' +
        '<table class="facts">' +
        '<tr><td>The AI export</td><td id="n-export">' + (seen.interviews || seen.codebook
          ? plural(seen.interviews, 'interview') + (seen.codebook ? ' and the codebook, written ' + esc(when(seen.written)) : ', and no codebook')
          : 'None yet. In Qualcite, in the card <em>AI Coding</em>, click <em>Write the AI export</em>.') + '</td></tr>' +
        '<tr><td>Kept in Gatehouse\'s own folder</td><td id="n-kept">' + plural(seen.dialogues, 'dialogue') + ' and ' + plural(seen.prompts, 'prompt') + ' (' + plural(seen.kept, 'file') + ')</td></tr>' +
        '<tr><td>Refused by the wall since Gatehouse was started</td><td id="n-refused">' + s.refused + '</td></tr>' +
        '</table></details>';
    $('#c-seen').addEventListener('toggle', function () { seenOpen = this.open; });
    $('#c-set').addEventListener('toggle', function () { setOpen = this.open; });
  }

  /* ---------------------------------------------------------------------------------------
     The dialogue (step 2). Its card is drawn once; each part is filled in its own box, so
     what is being typed in the study's box, the message box or the prompt is never redrawn.
     --------------------------------------------------------------------------------------- */
  function money(x) { return x == null ? 'not known for this model' : 'US$' + Number(x).toFixed(x < 0.01 ? 4 : 2); }
  function kindName(k) { return (T.kinds.filter(function (x) { return x.id === k; })[0] || { label: k }).label; }
  function usageLine(u, cost) {
    if (!u) return '';
    return 'Tokens: ' + u.input_tokens + ' sent afresh, ' + u.cache_creation_input_tokens + ' sent and kept for the next turn, ' +
      u.cache_read_input_tokens + ' read back at the lower rate, ' + u.output_tokens + ' written by the AI. Cost: ' + money(cost) + '.';
  }
  var T = { kinds: [], interviews: [], codes: [], dialogues: [], held: '', now: null, prompt: null, priced: true };
  var Talk = {
    start: function () {
      $('#talk-card').innerHTML =
        '<div class="card" id="c-talk"><h2>The dialogue' + info('i-talk', 'About the dialogue') + '</h2>' +
          '<label for="f-study">The study, in a few sentences' + info('i-study', 'About the study\'s description') + '</label>' +
          '<textarea id="f-study" rows="4" spellcheck="true" placeholder="The study\'s aim, its questions, who was interviewed and how."></textarea>' +
          '<p class="small muted">What you type is sent as typed. <button type="button" id="b-study">Save the description</button></p>' +
          '<h3>Kept dialogues</h3><div id="d-list"></div>' +
          '<h3 id="h-new">New dialogue' + info('i-kind', 'About the kinds of prompt') + '</h3>' +       /* as Kept dialogues above it (3.3.6) */
          '<div class="row"><select id="f-kind" aria-labelledby="h-new" title="Kind of prompt"></select><button type="button" class="primary" id="b-new">Start a dialogue</button></div>' +
        '</div>' +
        '<div id="d-hold" hidden><div id="d-now" hidden>' +    /* an opened dialogue sits under its own row of Kept dialogues (3.3.5) */
          '<div id="d-body">' +
          '<div id="d-msgs"></div>' +
          '<h3>Add interview text' + info('i-add', 'About adding interview text') + '</h3>' +
          '<div class="row"><select id="f-int"></select><button type="button" id="b-add-int">Add the interview</button></div>' +
          '<div class="row"><select id="f-code"></select><button type="button" id="b-add-code">Add the coded passages</button></div>' +
          '<div id="d-pending"></div><div id="d-held"></div>' +
          '<label for="f-say">Your turn</label>' +
          '<textarea id="f-say" rows="5" spellcheck="true" placeholder="What you want the prompt to do, or your answer to the AI\'s question."></textarea>' +
          '<p class="small muted">What you type is sent as typed. <span id="d-words"></span></p>' +
          '<p><button type="button" class="primary" id="b-send">Send</button>' + info('i-send', 'About sending') +
          ' &nbsp; <button type="button" id="b-prompt">Write the prompt</button>' + info('i-prompt', 'About writing the prompt') + '</p>' +
          '<div id="d-said"></div><div id="d-total" class="small muted"></div>' +
          '<div id="d-prompt" hidden><h3>The prompt' + info('i-copy', 'About copying and saving the prompt') + '</h3>' +
            '<p class="small muted" id="d-prompt-when"></p>' +
            '<textarea id="f-prompt" rows="16" spellcheck="true"></textarea>' +
            '<p class="small muted">Added by Qualcite to the end of the prompt, and not changed by editing:</p>' +
            '<pre id="d-form"></pre>' +
            '<p><button type="button" class="primary" id="b-copy">Copy</button> &nbsp; <button type="button" id="b-psave">Save my edits</button></p>' +
          '</div>' +
          '<div class="d-foot"><button type="button" id="b-close2" title="Close this dialogue; it stays in the list">Close</button></div>' +
          '</div>' +
        '</div></div>';
      $('#b-close2').onclick = function () {    /* the same as Close on its row; then the row is brought into view */
        var id = T.now && T.now.id;
        Talk.close();
        var row = id && $('#d-list [data-open="' + id + '"]');
        if (row) row.scrollIntoView({ block: 'nearest' });
      };
      $('#f-study').oninput = function () { grow(this); };
      window.addEventListener('resize', function () { grow($('#f-study')); });
      $('#b-study').onclick = function () {
        api('/api/study', { text: $('#f-study').value }).then(function () { toast('Description saved'); }, function (e) { toast(e.message, true); });
      };
      $('#b-new').onclick = function () {
        api('/api/dialogue/new', { kind: $('#f-kind').value }).then(function (d) { return Talk.refresh().then(function () { Talk.open(d); }); }, function (e) { toast(e.message, true); });
      };
      $('#b-add-int').onclick = function () { Talk.add('interview', $('#f-int').value); };
      $('#b-add-code').onclick = function () { Talk.add('code', $('#f-code').value); };
      $('#f-say').oninput = function () { Talk.words(); };
      $('#b-send').onclick = function () { Talk.send(); };
      $('#b-prompt').onclick = function () { Talk.write(); };
      $('#b-copy').onclick = function () {
        copyText($('#f-prompt').value.replace(/\s+$/, '') + '\n\n' + $('#d-form').textContent + '\n', 'Prompt copied');
      };
      $('#b-psave').onclick = function () {
        if (!T.now || !T.prompt) return;
        api('/api/prompt/save', { id: T.now.id, stamp: T.prompt.stamp, body: $('#f-prompt').value })
          .then(function (p) { T.prompt = p; toast('Your edits are kept'); }, function (e) { toast(e.message, true); });
      };
      $('#d-list').addEventListener('click', function (e) {
        var b = e.target.closest('[data-open]');
        if (b && T.now && T.now.id === b.dataset.open) { Talk.close(); return; }
        if (b) api('/api/dialogue?id=' + encodeURIComponent(b.dataset.open)).then(function (d) { Talk.open(d); }, function (e2) { toast(e2.message, true); });
      });
      $('#d-pending').addEventListener('click', function (e) {
        var b = e.target.closest('[data-drop]');
        if (b) api('/api/dialogue/drop', { id: T.now.id, index: Number(b.dataset.drop) }).then(function (d) { T.now = d; Talk.pending(); }, function (e2) { toast(e2.message, true); });
      });
      $('#d-msgs').addEventListener('click', function (e) {
        var b = e.target.closest('[data-prompt]');
        if (b) api('/api/prompt?id=' + encodeURIComponent(T.now.id) + '&stamp=' + encodeURIComponent(b.dataset.prompt)).then(function (p) { Talk.showPrompt(p); }, function (e2) { toast(e2.message, true); });
      });
      return Talk.refresh(true);
    },
    refresh: function (first) {
      return api('/api/talk').then(function (r) {
        T.kinds = r.kinds; T.interviews = r.interviews; T.codes = r.codes; T.dialogues = r.dialogues; T.held = r.held; T.priced = r.priced;
        if (first) {
          $('#f-study').value = r.study || '';
          grow($('#f-study'));
          $('#f-kind').innerHTML = r.kinds.map(function (k) { return '<option value="' + esc(k.id) + '">' + esc(k.label) + '</option>'; }).join('');
        }
        $('#f-int').innerHTML = r.interviews.length ? r.interviews.map(function (x) {
          return '<option value="' + esc(x.name) + '">' + esc(x.name) + (x.group ? ' (' + esc(x.group) + ')' : '') + ': ' + plural(x.words, 'word') + '</option>';
        }).join('') : '<option value="">No interviews in the AI export yet</option>';
        $('#f-code').innerHTML = r.codes.length ? r.codes.map(function (c) {
          return '<option value="' + esc(c.code) + '">' + esc(c.code) + ': ' + plural(c.passages, 'passage') + ', ' + plural(c.words, 'word') + '</option>';
        }).join('') : '<option value="">No coded passages in the AI export yet</option>';
        $('#b-add-int').disabled = !r.interviews.length;
        $('#b-add-code').disabled = !r.codes.length;
        $('#d-hold').appendChild($('#d-now'));    /* kept safe while the list is drawn again */
        $('#d-list').innerHTML = r.dialogues.length ? '<table class="facts" id="d-table">' + r.dialogues.map(function (d) {
          var on = T.now && T.now.id === d.id;
          return '<tr' + (on ? ' class="on"' : '') + '><td>' + esc(when(d.started)) + '</td><td>' + esc(kindName(d.kind)) + ', ' + plural(d.turns, 'turn') + ', ' +
            plural(d.prompts, 'prompt') + ', ' + money(d.cost) + '</td><td><button type="button" data-open="' + esc(d.id) + '" aria-expanded="' + (on ? 'true' : 'false') + '">' + (on ? 'Close' : 'Open') + '</button></td></tr>';
        }).join('') + '</table>' : '<p class="muted" id="d-none">None yet. Choose a kind of prompt and start one.</p>';
        Talk.place();
        if (T.now) Talk.pending();
      });
    },
    place: function () {                      /* the opened dialogue goes in a row of its own under its row in the list */
      var b = T.now && $('#d-list [data-open="' + T.now.id + '"]');
      $$('#d-list [data-open]').forEach(function (x) {
        var on = !!b && x === b;
        x.textContent = on ? 'Close' : 'Open';
        x.setAttribute('aria-expanded', on ? 'true' : 'false');
        x.closest('tr').classList.toggle('on', on);
      });
      var old = $('#d-open-row');
      if (!b) { $('#d-hold').appendChild($('#d-now')); $('#d-now').hidden = true; if (old) old.remove(); return; }
      var tr = old || document.createElement('tr');
      tr.id = 'd-open-row';
      if (!old) { var td = document.createElement('td'); td.colSpan = 3; tr.appendChild(td); }
      b.closest('tr').after(tr);
      tr.firstChild.appendChild($('#d-now'));
      $('#d-now').hidden = false;
    },
    close: function () {                      /* Close: the dialogue folds back into its row, which stays in the list */
      T.now = null; T.prompt = null;
      Talk.place();
    },
    open: function (d) {
      T.now = d; T.prompt = null;
      Talk.place();
      $('#d-prompt').hidden = true;
      $('#d-said').innerHTML = '';
      Talk.messages(); Talk.pending();
      if (d.prompts && d.prompts.length) {
        var last = d.prompts[d.prompts.length - 1];
        api('/api/prompt?id=' + encodeURIComponent(d.id) + '&stamp=' + encodeURIComponent(last.stamp)).then(Talk.showPrompt, function () {});
      }
      var row = $('#d-list [data-open="' + d.id + '"]');
      (row ? row.closest('tr') : $('#d-now')).scrollIntoView({ behavior: 'smooth', block: 'start' });
    },
    messages: function () {
      var d = T.now, prompts = d.prompts || [];
      $('#d-msgs').innerHTML = (d.messages.length ? d.messages.map(function (m) {
        if (m.role === 'user') {
          var added = (m.added || []).map(function (a) { return (a.what === 'code' ? 'passages coded to ' : 'interview ') + a.name + ' (' + plural(a.words, 'word') + ')'; });
          return '<div class="turn you"><div class="who">You, ' + esc(when(m.sent)) + '</div>' +
            (added.length ? '<div class="small muted">Added: ' + esc(added.join('; ')) + '</div>' : '') +
            '<div class="said">' + esc(m.said || '') + '</div></div>';
        }
        return '<div class="turn ai"><div class="who">The outside AI (' + esc(m.model) + ')</div><div class="said">' + esc(m.content) + '</div>' +
          '<div class="small muted">' + esc(usageLine(m.usage, m.cost)) + (m.stop === 'max_tokens' ? ' The answer was cut off at its length limit.' : '') + '</div></div>';
      }).join('') : '<p class="muted" id="d-empty">Nothing sent yet. Say what you want the prompt to do.</p>') +
        (prompts.length ? '<p class="small">Prompts written from this dialogue: ' + prompts.map(function (p) {
          return '<button type="button" data-prompt="' + esc(p.stamp) + '">' + esc(when(p.written)) + (p.edited ? ' (edited)' : '') + '</button>';
        }).join(' ') + '</p>' : '');
      var u = d.usage || {};
      $('#d-total').textContent = d.messages.length ? 'This dialogue so far: ' + money(d.cost) + ' (' +
        ((u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0)) + ' tokens sent, ' + (u.output_tokens || 0) + ' written).' : '';
    },
    pending: function () {
      var d = T.now;
      $('#d-pending').innerHTML = d.pending.length ? '<table class="facts">' + d.pending.map(function (p, i) {
        return '<tr><td>' + esc(p.what === 'code' ? 'Passages coded to ' + p.name : 'Interview ' + p.name) + '</td><td>' + plural(p.words, 'word') +
          ' <button type="button" data-drop="' + i + '">Remove</button></td></tr>';
      }).join('') + '</table>' : '';
      $('#d-held').innerHTML = d.pending.length && T.held ? '<div class="notice" id="d-held-why">' + esc(T.held) + '</div>' : '';
      Talk.words();
    },
    words: function () {
      if (!T.now) return;
      var typed = ($('#f-say').value.match(/\S+/g) || []).length;
      var added = T.now.pending.reduce(function (n, p) { return n + p.words; }, 0);
      var before = T.now.messages.reduce(function (n, m) { return n + (m.transcript_words || 0); }, 0);
      $('#d-words').textContent = 'This send: ' + plural(typed, 'word') + ' you typed, ' + plural(added, 'word') + ' of interview text added now' +
        (before ? ', and ' + plural(before, 'word') + ' of interview text sent earlier in this dialogue, which goes again.' : '.');
    },
    add: function (what, name) {
      if (!T.now || !name) return;
      api('/api/dialogue/add', { id: T.now.id, what: what, name: name }).then(function (d) { T.now = d; Talk.pending(); }, function (e) { toast(e.message, true); });
    },
    busy: function (on, label) {
      $('#b-send').disabled = on; $('#b-prompt').disabled = on;
      $('#d-said').innerHTML = on ? '<p class="muted" id="d-busy">' + esc(label) + '</p>' : '';
    },
    send: function () {
      var say = $('#f-say').value;
      Talk.busy(true, 'Sent. Waiting for the outside AI. A long answer can take a minute or two.');
      api('/api/dialogue/send', { id: T.now.id, say: say }).then(function (d) {
        T.now = d; $('#f-say').value = '';
        Talk.busy(false); Talk.messages(); Talk.pending(); Talk.refresh(); refreshTop();
      }, function (e) {
        Talk.busy(false);
        $('#d-said').innerHTML = '<div class="error" id="d-error">' + esc(e.message) + '</div>';
      });
    },
    write: function () {
      Talk.busy(true, 'Asked for the prompt. Waiting for the outside AI.');
      api('/api/dialogue/prompt', { id: T.now.id }).then(function (r) {
        T.now = r.dialogue; Talk.busy(false); Talk.messages(); Talk.showPrompt(r.prompt); Talk.refresh(); refreshTop();
      }, function (e) {
        Talk.busy(false);
        $('#d-said').innerHTML = '<div class="error" id="d-error">' + esc(e.message) + '</div>';
      });
    },
    showPrompt: function (p) {
      T.prompt = p;
      $('#d-prompt').hidden = false;
      $('#d-prompt-when').textContent = 'Written ' + when(p.written) + (p.edited ? ', and edited by you.' : '.');
      $('#f-prompt').value = p.body;
      $('#d-form').textContent = p.form;
    }
  };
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

  function refreshTop() { return api('/api/state').then(function (r) { S = r; draw(); }); }
  document.body.insertAdjacentHTML('beforeend', DIALOGS);
  refreshTop().then(function () { Talk.start(); }, function (e) {
    main.innerHTML = '<div class="error">' + esc(e.message) + '</div>';
  });
})();
