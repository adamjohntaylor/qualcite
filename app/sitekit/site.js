/*
 * A Qualcite site's own script, on every page.
 *
 * The pages hold the real wording (since 1.9.0; anonymised before that) and, on an interview's page, the interview's id. They hold no
 * recording, no file name and no key. This script asks the program that is showing the page whether
 * it is the site's own program (siteserve.py, started by Open-site in the site's folder): a request
 * to the page's own address, nothing else. If it is, the answer says where each recording stands and
 * the interview plays against its recording: click a timestamp to play from there, the turn being
 * spoken is marked, and the page follows it. Coding is then offered too (code.js). Opened straight
 * from its folder, or shown by any other program, the page is silent and says why.
 *
 * A read-only copy (a bundle, 3.4.0) carries its recordings in its own folder and a file, bundle.js,
 * loaded before this one, that says which recording goes with which interview. Its pages then play
 * from that folder, wherever they are opened, and ask no program for anything. Nothing is offered
 * there that cannot work: a copy's pages do not load code.js at all.
 *
 * The player and the following of turns were taken from media_sync.py 1.0.1 (AnonTranscripts kit,
 * qdpx-media-sync skill) and from Qualcite's own source page; see app/pipeline/README.md.
 */
(function () {
  'use strict';
  var root = document.documentElement.getAttribute('data-root') || '';
  var box = document.getElementById('player');
  var tx = document.getElementById('tx');
  var turns = tx ? Array.prototype.slice.call(tx.querySelectorAll('.turn[data-t]')) : [];
  var times = turns.map(function (el) { return parseFloat(el.getAttribute('data-t')); });
  var HEARD = 'Real names, in the text and in the recording. Check a passage against the recording before quoting it.';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  function silent(title, why, link) {
    if (!box) return;
    box.textContent = '';
    var d = el('div', 'silent');
    d.appendChild(el('b', '', title));
    d.appendChild(document.createTextNode(why));
    if (link) { d.appendChild(document.createTextNode(' ')); d.appendChild(link); }
    box.appendChild(d);
  }
  function note(text) {
    var n = document.getElementById('qc-note');
    if (n) { n.textContent = text; n.hidden = false; }
  }
  /* 3.5.1 (Adam): a linked passage is centred in the window, not its turn. A long turn centred put its
     opening lines, and a passage among them, above the top of the window. A passage too tall to centre is
     put with its start just below the page's header. */
  function place(el, smooth) {
    if (!el) return;
    var head = document.querySelector('.site-header'), top = head ? head.getBoundingClientRect().bottom : 0;
    var room = window.innerHeight - top, r = el.getBoundingClientRect();
    window.scrollBy({ top: r.height > room * 0.9 ? r.top - top - 16 : r.top + r.height / 2 - (top + room / 2),
                      behavior: smooth ? 'smooth' : 'auto' });
  }
  function flash(target, at) {
    if (!target) return;
    place(at || target);
    target.classList.remove('flash');
    void target.offsetWidth;
    target.classList.add('flash');
  }
  function turnOf(node) { return node && node.closest ? node.closest('.turn') : null; }
  /* Arriving at a turn (#ts-...) or a coded passage (#sel-...) shows where it is, with or without a recording. */
  function arrive() {
    var h = decodeURIComponent(location.hash.slice(1));
    if (!h || /^t=/.test(h)) return null;
    var target = document.getElementById(h);
    if (!target || !tx || !tx.contains(target)) return null;
    var turn = turnOf(target);
    flash(turn, target);                               /* the turn flashes; the passage itself is centred */
    if (document.readyState !== 'complete')            /* the browser's own jump to the link, when the page has
                                                          loaded, would put the passage back at the top */
      window.addEventListener('load', function () { requestAnimationFrame(function () { place(target); }); }, { once: true });
    return turn;
  }

  var B = window.QualciteBundle;
  if (B && B.app === 'Qualcite') {                    /* a read-only copy: play from its own folder */
    if (box) setup(B);
    else { arrive(); window.addEventListener('hashchange', arrive); }
    return;
  }

  if (location.protocol === 'file:') {
    /* Opened straight from the folder: readable and searchable, never played. */
    silent('This recording is silent here',
      'This page was opened straight from its folder, and the recordings are not part of the site. ' +
      'To play the interview, and to code, double-click Open-site in the site\'s folder.');
    arrive();
    window.addEventListener('hashchange', arrive);
    return;
  }

  fetch(root + '_qualcite/state', { credentials: 'same-origin', cache: 'no-store' }).then(function (r) {
    if (!r.ok) throw new Error('not Qualcite');
    return r.json();
  }).then(function (st) {
    if (!st || st.app !== 'Qualcite') throw new Error('not Qualcite');
    window.QualciteSite = st;                          /* code.js takes it from here */
    document.dispatchEvent(new CustomEvent('qualcite-site', { detail: st }));
    if (box) setup(st);
  }).catch(function () {
    silent('This recording is silent here',
      'The page is not being shown by the site\'s own program, and the recordings are not part of the site. ' +
      'To play the interview, and to code, double-click Open-site in the site\'s folder and use the tab it opens.');
    arrive();
    window.addEventListener('hashchange', arrive);
  });

  function setup(st) {
    var sid = box.getAttribute('data-source');
    var md = (st.sources || {})[sid] || { state: 'none' };
    if (md.state !== 'ok' || !turns.length) {
      silent({ nostore: 'No locked store on this computer', online: 'Recording not downloaded to this computer',
        none: 'No recording for this interview', gone: 'Recording not found' }[md.state] || 'No recording', md.why || '');
      arrive();
      window.addEventListener('hashchange', arrive);
      return;
    }
    function store(k, v) {
      try {
        if (v === undefined) return localStorage.getItem('qc-site-' + k);
        localStorage.setItem('qc-site-' + k, v);
      } catch (e) { return null; }
    }
    function clock(t) {
      t = Math.max(0, Math.floor(t));
      function z(n) { return (n < 10 ? '0' : '') + n; }
      return z(Math.floor(t / 3600)) + ':' + z(Math.floor(t / 60) % 60) + ':' + z(t % 60);
    }
    box.textContent = '';
    var bar = el('div', 'bar'), clockEl = el('span', 'clock', '00:00:00');
    var lab = el('label'), follow = el('input'), rate = el('select');
    follow.type = 'checkbox';
    lab.title = 'Keep the turn being spoken in view';
    lab.appendChild(follow);
    lab.appendChild(document.createTextNode(' follow'));
    rate.title = 'Playback speed';
    ['0.75', '1', '1.25', '1.5', '2'].forEach(function (v) { var o = el('option', '', v); rate.appendChild(o); });
    rate.value = store('rate') || '1';
    follow.checked = store('follow') !== '0';
    bar.appendChild(clockEl); bar.appendChild(lab); bar.appendChild(rate);
    /* The floating panel of media_sync.py: a button folds the player away and brings it back. */
    var fold = el('button', 'fold', '\u2013');
    fold.type = 'button';
    fold.title = 'Hide or show the player';
    fold.onclick = function () { box.classList.toggle('folded'); };
    /* The size button of media_sync.py: small, medium, large in turn, kept between pages. */
    if (md.kind !== 'audio') {
      var SIZES = ['s', 'm', 'l'], NAMES = { s: 'small', m: 'medium', l: 'large' };
      var size = SIZES.indexOf(store('size')) >= 0 ? store('size') : 'm';
      var sizer = el('button', 'size', 'size');
      sizer.type = 'button';
      var setSize = function (z) {
        SIZES.forEach(function (k) { box.classList.remove('sz-' + k); });
        box.classList.add('sz-' + z);
        sizer.title = 'Size of the video: ' + NAMES[z] + '. Click for ' + NAMES[SIZES[(SIZES.indexOf(z) + 1) % 3]] + '.';
        size = z;
      };
      setSize(size);
      sizer.onclick = function () {
        var z = SIZES[(SIZES.indexOf(size) + 1) % 3];
        setSize(z);
        store('size', z);
      };
      bar.appendChild(sizer);
    }
    bar.appendChild(fold);
    box.appendChild(bar);
    var media = document.createElement(md.kind === 'audio' ? 'audio' : 'video');
    media.controls = true;
    media.preload = 'metadata';
    media.src = st.files ? root + st.files[sid]                  /* a copy: the file beside its pages */
      : root + st.media + encodeURIComponent(sid);                /* by id: the recording is found in the locked store */
    box.appendChild(media);
    box.appendChild(el('div', 'heard', HEARD));
    document.body.classList.add('qc-plays');
    turns.forEach(function (t) { var a = t.querySelector('.ts'); if (a) a.title = 'Play the recording from here'; });
    media.playbackRate = parseFloat(rate.value) || 1;
    media.addEventListener('loadedmetadata', function () { media.playbackRate = parseFloat(rate.value) || 1; });
    follow.onchange = function () { store('follow', follow.checked ? '1' : '0'); };
    rate.onchange = function () { media.playbackRate = parseFloat(rate.value); store('rate', rate.value); };
    media.addEventListener('error', function () {
      if (box.querySelector('.err')) return;
      box.appendChild(el('div', 'err', st.files ? 'The recording could not be opened. The copy may be incomplete: ' +
        'check that its media folder was unzipped with the rest.' : 'The recording could not be opened. It may not be downloaded from OneDrive to this ' +
        'computer, or the site may have been stopped and started again: close this tab and double-click Open-site in the site\'s folder.'));
    });

    var current = -1;
    function indexAt(t) {
      var lo = 0, hi = times.length - 1, at = -1;
      while (lo <= hi) {
        var mid = (lo + hi) >> 1;
        if (times[mid] <= t + 0.05) { at = mid; lo = mid + 1; } else { hi = mid - 1; }
      }
      return at;
    }
    function show(i, scroll) {
      if (i === current) return;
      if (turns[current]) turns[current].classList.remove('now');
      current = i;
      var t = turns[i];
      if (!t) return;
      t.classList.add('now');
      if (scroll && follow.checked) {
        var r = t.getBoundingClientRect();
        if (r.top < 90 || r.bottom > window.innerHeight * 0.7) place(t, true);   /* a long turn: its start, not its middle */
      }
    }
    media.addEventListener('timeupdate', function () {
      clockEl.textContent = clock(media.currentTime);
      show(indexAt(media.currentTime), !media.paused);
    });
    function seek(t, play) {
      function go() {
        media.currentTime = t;
        show(indexAt(t), false);
        clockEl.textContent = clock(t);
        if (play) { var p = media.play(); if (p && p.catch) p.catch(function () {}); }
      }
      if (media.readyState >= 1) go(); else media.addEventListener('loadedmetadata', go, { once: true });
    }
    tx.addEventListener('click', function (ev) {
      var a = ev.target.closest ? ev.target.closest('a.ts') : null;
      if (!a) return;
      ev.preventDefault();
      seek(parseFloat(a.getAttribute('data-t')), true);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === ' ' && e.ctrlKey) { e.preventDefault(); if (media.paused) media.play(); else media.pause(); }
    });
    /* Arriving with #t=75 or #t=00:01:15 cues the recording there; a turn or a coded passage cues its turn. */
    function fromHash() {
      var h = decodeURIComponent(location.hash.slice(1));
      var m = /^t=([\d:.]+)$/.exec(h);
      if (m) {
        var p = m[1].split(':'), t = p.length === 3 ? (+p[0]) * 3600 + (+p[1]) * 60 + parseFloat(p[2]) : parseFloat(m[1]);
        seek(t, false);
        flash(turns[indexAt(t)]);
        return;
      }
      var turn = arrive();
      if (turn && turn.hasAttribute('data-t')) seek(parseFloat(turn.getAttribute('data-t')), false);
    }
    fromHash();
    window.addEventListener('hashchange', fromHash);
  }
  // In a window of its own (6.1.0: Open-site.cmd opens the site in Edge without its tabs and
  // address bar) a link that opens another window would bring up Edge's ordinary window. So it
  // is handed to the site's program: a website goes to your browser, a page of this site to
  // another window like this one. Not in a package, which has no program.
  if (location.protocol === 'http:' && window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) {
    document.addEventListener('click', function (ev) {
      var a = ev.target && ev.target.closest ? ev.target.closest('a[target="_blank"]') : null;
      if (!a || ev.defaultPrevented || !a.href) return;
      var what, body;
      if (a.protocol === 'https:') { what = 'outside'; body = { href: a.href }; }
      else if (a.origin === location.origin) { what = 'window'; body = { to: a.pathname.replace(/^\//, '') + a.hash }; }
      else return;
      ev.preventDefault();
      var href = a.href;
      fetch('/_qualcite/' + what, { method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json', 'X-From-Site': '1' }, body: JSON.stringify(body) })
        .then(function (r) { return r.json(); })
        .then(function (d) { if (!d || !d.opened) window.open(href, '_blank', 'noopener'); })
        .catch(function () { window.open(href, '_blank', 'noopener'); });
    });
  }
})();
