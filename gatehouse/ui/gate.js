/* The Gatehouse's page. Plain JavaScript, no build step, nothing fetched from anywhere but the Gatehouse itself. */
(function () {
  'use strict';
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var main = $('#main');
  var KEY = (document.querySelector('meta[name="qualcite-key"]') || {}).content || '';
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
  /* Every request carries the key this run of the Gatehouse gave the page. */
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
      '<p>The Gatehouse is the only part of Qualcite that can reach an outside AI. These three settings say which one.</p>' +
      '<p>The Gatehouse reaches the address below and no other. Everything else is refused by the program itself.</p>') +
    dialog('i-provider', 'Provider',
      '<p>Whose AI the Gatehouse speaks to. Anthropic (Claude) is the only one built so far.</p>') +
    dialog('i-address', 'Address',
      '<p>The one address the Gatehouse may reach. It must begin <code>https://</code>.</p>' +
      '<p>Leave it as it is unless the provider gives you a different one. A changed address is used from the next call.</p>') +
    dialog('i-model', 'Model',
      '<p>Which of the provider\'s models answers. Type the name the provider gives it, or choose one from the list.</p>' +
      '<p>A larger model costs more for the same words. The provider\'s own pricing page gives the price of each.</p>' +
      '<p><em>Check the key</em> says whether the provider lists the model you have named.</p>') +
    dialog('i-key', 'Your API key',
      '<p>The key is how the provider knows whose account to charge. You make it in the provider\'s console and type or paste it here.</p>' +
      '<p>It is kept in one file on this computer, outside Qualcite\'s folder and outside every project folder. It is sent only to the address above.</p>' +
      '<p>It is never shown on this page again, never written into a record, and never printed. To change it, save a new one over it.</p>') +
    dialog('i-check', 'Check the key',
      '<p>Asks the provider for its list of models. The key is sent. Nothing from any project is sent.</p>' +
      '<p>It says whether the provider accepted the key, and whether the model named above is on its list.</p>') +
    dialog('i-forget', 'Forget the key',
      '<p>Deletes the key from this computer. The Gatehouse can then call nothing until you save a key again.</p>' +
      '<p>The key itself still works at the provider. To end it altogether, delete it in the provider\'s console as well.</p>') +
    dialog('i-seen', 'What the Gatehouse can see',
      '<p>The Gatehouse is given two folders of the project and nothing else.</p>' +
      '<p><strong>The AI export</strong>: the anonymised copies and the codebook that <em>Write the AI export</em> makes in Qualcite. The Gatehouse reads it and never changes it.</p>' +
      '<p><strong>Its own folder</strong>, <code>gatehouse</code>, in the project folder: the only place in the project it writes.</p>' +
      '<p>It cannot read the locked store, the table of names or the site. If it tried, the program would refuse, and the count on this card would go up.</p>') +
    dialog('i-talk', 'The dialogue',
      '<p>The dialogue is where you and the outside AI work out a prompt. It is not built yet.</p>' +
      '<p>Until it is, the Gatehouse sends nothing from a project to anyone.</p>');

  function draw() {
    var s = S, p = s.providers.filter(function (x) { return x.id === s.provider; })[0] || s.providers[0];
    var seen = s.seen;
    main.innerHTML =
      '<div class="card" id="c-set"><h2>Settings: the outside AI' + info('i-set', 'About these settings') + '</h2>' +
        '<label for="f-provider">Provider' + info('i-provider', 'About the provider') + '</label>' +
        '<select id="f-provider">' + s.providers.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x.id === s.provider ? ' selected' : '') + '>' + esc(x.label) + '</option>'; }).join('') + '</select>' +
        '<label for="f-address">Address' + info('i-address', 'About the address') + '</label>' +
        '<input type="text" id="f-address" spellcheck="false" autocomplete="off" value="' + esc(s.address) + '">' +
        '<label for="f-model">Model' + info('i-model', 'About the model') + '</label>' +
        '<input type="text" id="f-model" spellcheck="false" autocomplete="off" list="f-models" value="' + esc(s.model) + '">' +
        '<datalist id="f-models">' + p.models.map(function (m) { return '<option value="' + esc(m) + '">'; }).join('') + '</datalist>' +
        '<p><button type="button" class="primary" id="b-save">Save the settings</button></p>' +
        '<div class="error" id="e-set" hidden></div>' +
        '<h3>Your API key' + info('i-key', 'About the API key') + '<span class="pill ' + (s.has_key ? 'ok' : 'warn') + '" id="k-state">' + (s.has_key ? 'A key is kept on this computer' : 'No key is kept yet') + '</span></h3>' +
        '<div class="row"><input type="password" id="f-key" autocomplete="off" spellcheck="false" placeholder="' + (s.has_key ? 'Type or paste a new key to replace the one kept' : 'Type or paste your API key') + '">' +
        '<button type="button" class="primary" id="b-key">Save the key</button></div>' +
        '<p><button type="button" id="b-check"' + (s.has_key ? '' : ' disabled') + '>Check the key</button>' + info('i-check', 'About checking the key') +
        ' &nbsp; <button type="button" id="b-forget"' + (s.has_key ? '' : ' disabled') + '>Forget the key</button>' + info('i-forget', 'About forgetting the key') + '</p>' +
        '<div id="o-key"></div>' +
        '<p class="small muted">The settings and the key are kept on this computer in:</p><div class="kept"><code id="k-place">' + esc(s.kept_in) + '</code></div>' +
      '</div>' +
      '<div class="card" id="c-seen"><h2>What the Gatehouse can see' + info('i-seen', 'About what the Gatehouse can see') + '</h2>' +
        '<table class="facts">' +
        '<tr><td>The AI export</td><td id="n-export">' + (seen.interviews || seen.codebook
          ? plural(seen.interviews, 'interview') + (seen.codebook ? ' and the codebook, written ' + esc(when(seen.written)) : ', and no codebook')
          : 'None yet. In Qualcite, under <em>Coding by an outside AI</em>, click <em>Write the AI export</em>.') + '</td></tr>' +
        '<tr><td>Kept in the Gatehouse\'s own folder</td><td id="n-kept">' + plural(seen.kept, 'file') + '</td></tr>' +
        '<tr><td>Refused by the wall since the Gatehouse was started</td><td id="n-refused">' + s.refused + '</td></tr>' +
        '</table></div>' +
      '<div class="card" id="c-talk"><h2>The dialogue' + info('i-talk', 'About the dialogue') + '</h2>' +
        '<p id="talk-none">Not built yet. This version of the Gatehouse has its settings and its wall. It sends nothing from the project to anyone.</p></div>' +
      DIALOGS;

    function fail(box, e) { var b = $(box); b.hidden = false; b.textContent = e.message; }
    $('#f-provider').onchange = function () {
      var q = s.providers.filter(function (x) { return x.id === $('#f-provider').value; })[0];
      if (q) $('#f-address').value = q.address;
    };
    $('#b-save').onclick = function () {
      $('#e-set').hidden = true;
      api('/api/settings', { provider: $('#f-provider').value, address: $('#f-address').value, model: $('#f-model').value })
        .then(function (r) { S = r; draw(); toast('Settings saved'); }, function (e) { fail('#e-set', e); });
    };
    function out(kind, text) { $('#o-key').innerHTML = '<div class="' + kind + '" id="o-key-said">' + esc(text) + '</div>'; }
    $('#b-key').onclick = function () {
      var typed = $('#f-key').value;
      $('#f-key').value = '';
      api('/api/key', { key: typed }).then(function (r) { S = r; draw(); toast('Key saved on this computer'); }, function (e) { out('error', e.message); });
    };
    $('#f-key').onkeydown = function (e) { if (e.key === 'Enter') $('#b-key').click(); };
    $('#b-forget').onclick = function () {
      api('/api/key/forget', {}).then(function (r) { S = r; draw(); toast('Key forgotten'); }, function (e) { out('error', e.message); });
    };
    $('#b-check').onclick = function () {
      var b = $('#b-check');
      b.disabled = true; b.textContent = 'Checking';
      api('/api/check', {}).then(function (r) {
        out(r.has_model ? 'good' : 'notice', 'The provider accepted the key. It lists ' + plural(r.models, 'model') + '. ' +
          (r.has_model ? 'The model named above is on the list.' : 'The model named above is not on its list: check the name.'));
      }, function (e) { out('error', e.message); }).then(function () {
        b.disabled = false; b.textContent = 'Check the key';
        api('/api/state').then(function (r) { $('#n-refused').textContent = r.refused; }, function () {});
      });
    };
  }

  api('/api/state').then(function (r) { S = r; draw(); }, function (e) {
    main.innerHTML = '<div class="error">' + esc(e.message) + '</div>';
  });
})();
