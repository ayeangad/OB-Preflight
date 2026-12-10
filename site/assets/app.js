/* Theme, the hero sheet, the vendor-by-arm board and the grader demo. No network. */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var DATA = window.OB || [];
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var ARMS = [
    { k: 'cs', name: 'Codex, search', a: 'Codex', b: 'search' },
    { k: 'ks', name: 'Claude Code, search', a: 'Claude', b: 'search' },
    { k: 'kn', name: 'Claude Code, no search', a: 'Claude', b: 'no search' },
    { k: 'cn', name: 'Codex, no search', a: 'Codex', b: 'no search' }
  ];
  var VENDORS = ['ServiceNow', 'UKG', 'Veeva', 'Genesys', 'SAP SuccessFactors', 'Workday'];
  var HARD = { 'SAP SuccessFactors': 1, 'Workday': 1 };
  var SPLIT = DATA.filter(function (t) { return !HARD[t.vendor]; }).length; // 21

  function el(name, attrs, parent) {
    var n = document.createElementNS(NS, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function txt(s, attrs, parent) { var n = el('text', attrs, parent); n.textContent = s; return n; }
  function sum(arr) { return arr.reduce(function (a, b) { return a + b; }, 0); }
  function passes(arm, filter) {
    var p = 0, n = 0;
    DATA.forEach(function (t) { if (!filter || filter(t)) { p += sum(t.a[arm]); n += 3; } });
    return [p, n];
  }
  // deterministic jitter so the marks look hand-filled but render identically every time
  function jit(i) { var x = Math.sin(i * 12.9898) * 43758.5453; return x - Math.floor(x); }

  function bubble(g, cx, cy, rx, ry, filled, idx) {
    el('ellipse', { cx: cx, cy: cy, rx: rx, ry: ry, 'class': 'bub' }, g);
    if (filled) {
      var r = (jit(idx) - 0.5) * 9;
      var rot = el('g', { transform: 'rotate(' + r.toFixed(1) + ' ' + cx + ' ' + cy + ')' }, g);
      return el('ellipse', {
        cx: cx, cy: cy, rx: (rx * (0.8 + jit(idx + 7) * 0.1)).toFixed(2), ry: (ry * (0.74 + jit(idx + 3) * 0.12)).toFixed(2),
        'class': 'mark'
      }, rot);
    }
    return null;
  }

  /* ---------- theme ---------- */
  var root = document.documentElement;
  var tbtn = document.getElementById('theme'), tlbl = document.getElementById('theme-lbl');
  function syncTheme() {
    var dark = root.getAttribute('data-theme') === 'dark';
    tlbl.textContent = dark ? 'Light' : 'Dark';
    tbtn.setAttribute('aria-pressed', dark ? 'true' : 'false');
    tbtn.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
  }
  tbtn.addEventListener('click', function () {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('obsite-theme', next); } catch (e) {}
    syncTheme();
  });
  syncTheme();

  /* ---------- hero sheet: Codex built-in search, 30 tickets x 3 repeats ---------- */
  (function hero() {
    var svg = document.getElementById('hero-sheet');
    if (!svg || !DATA.length) return;
    var px = 24, py = 19, gap = 14, rx = 8, ry = 5.8, padX = rx + 2, padY = ry + 2;
    var w = padX * 2 + px * 29 + gap, h = padY * 2 + py * 2;
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    var marks = [];
    DATA.forEach(function (t, i) {
      var x = padX + i * px + (i >= SPLIT ? gap : 0);
      for (var r = 0; r < 3; r++) {
        var m = bubble(svg, x, padY + r * py, rx, ry, t.a.cs[r], i * 3 + r);
        if (m) { m.style.transitionDelay = (i * 26 + r * 70) + 'ms'; marks.push(m); }
      }
    });
    if (!reduce) {
      root.classList.add('pre');
      var go = function () { requestAnimationFrame(function () { requestAnimationFrame(function () { root.classList.remove('pre'); }); }); };
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(go); else go();
    }
  })();

  /* ---------- board ---------- */
  var board = document.getElementById('board');
  var boardFig = board ? board.parentNode : null;
  var cap = document.getElementById('board-cap');
  var current = -1, hls = [];
  var CAP0 = cap ? cap.innerHTML : '';

  function showTicket(i) {
    hls.forEach(function (h, j) { h.classList.toggle('on', j === i); });
    current = i;
    if (i < 0) { cap.innerHTML = CAP0; return; }
    var t = DATA[i];
    cap.innerHTML = '<b>' + t.id + '</b> (' + t.vendor + '): ' + ARMS.map(function (a) {
      return a.name + ' ' + sum(t.a[a.k]) + '/3';
    }).join(', ') + '.';
  }

  function drawBoard() {
    if (!board) return;
    board.innerHTML = '';
    hls = [];
    var W = board.clientWidth || 1000;
    var svg = el('svg', { role: 'img', 'aria-label': 'Pass marks for 30 tickets, 3 repeats, 4 arms, grouped by docs vendor. The table below has the same totals.' }, board);
    if (W >= 760) horizontal(svg, W); else vertical(svg, W);
    if (current >= 0) showTicket(current);
  }

  function horizontal(svg, W) {
    var L = 158, R = 210, g = 30;
    var p = Math.max(16, Math.min(30, (W - L - R - g) / 29.6));
    var rx = Math.min(p * 0.36, 8.5), ry = rx * 0.72;
    var py = ry * 2 + 6, blockGap = 20, top = 92;
    var colX = function (i) { return L + rx + 2 + i * p + (i >= SPLIT ? g : 0); };
    var gridR = colX(DATA.length - 1) + rx + 2;
    var H = top + ARMS.length * (py * 3) + (ARMS.length - 1) * blockGap - 6 + 8;
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);

    // group brackets and vendor labels
    var groups = [[0, SPLIT - 1, '21 tickets'], [SPLIT, DATA.length - 1, '9 tickets, SAP and Workday']];
    groups.forEach(function (gr) {
      var x0 = colX(gr[0]) - rx, x1 = colX(gr[1]) + rx;
      el('path', { d: 'M' + x0 + ' 30 V22 H' + x1 + ' V30', 'class': 'bracket' }, svg);
      txt(gr[2], { x: x0, y: 13, 'class': 'grp-big' }, svg);
    });
    VENDORS.forEach(function (v) {
      var idx = []; DATA.forEach(function (t, i) { if (t.vendor === v) idx.push(i); });
      if (!idx.length) return;
      var x0 = colX(idx[0]) - rx;
      el('line', { x1: x0, x2: x0, y1: 44, y2: top - ry - 8, 'class': 'rule' }, svg);
      txt(v, { x: x0 + 4, y: 56, 'class': 'grp-lbl' }, svg);
      txt(String(idx.length), { x: x0 + 4, y: 72, 'class': 'tot-h' }, svg);
    });

    // totals header
    var tx = [gridR + 58, gridR + 122, W - 2];
    ['21', '9', 'All 30'].forEach(function (s, j) { txt(s, { x: tx[j], y: 72, 'class': 'tot-h', 'text-anchor': 'end' }, svg); });

    // column highlight + hit targets (drawn first so marks sit on top)
    var hlLayer = el('g', {}, svg);
    DATA.forEach(function (t, i) {
      var x = colX(i);
      hls.push(el('rect', { x: x - p / 2, y: top - ry - 6, width: p, height: H - top + ry + 4, rx: 3, 'class': 'col-hl' }, hlLayer));
    });

    ARMS.forEach(function (a, ai) {
      var g0 = el('g', { 'class': 'arm-g', 'data-arm': a.k }, svg);
      var y0 = top + ai * (py * 3 + blockGap);
      txt(a.name, { x: 0, y: y0 + py + 4.5, 'class': 'row-lbl' }, g0);
      DATA.forEach(function (t, i) {
        for (var r = 0; r < 3; r++) bubble(g0, colX(i), y0 + r * py, rx, ry, t.a[a.k][r], ai * 1000 + i * 3 + r);
      });
      var e = passes(a.k, function (t) { return !HARD[t.vendor]; }), h = passes(a.k, function (t) { return HARD[t.vendor]; }), all = passes(a.k);
      txt(e[0] + '/' + e[1], { x: tx[0], y: y0 + py + 6, 'class': 'tot-s', 'text-anchor': 'end' }, g0);
      txt(h[0] + '/' + h[1], { x: tx[1], y: y0 + py + 6, 'class': 'tot-s', 'text-anchor': 'end' }, g0);
      txt(all[0] + '/' + all[1], { x: tx[2], y: y0 + py + 7, 'class': 'tot', 'text-anchor': 'end' }, g0);
    });

    var hit = el('g', {}, svg);
    DATA.forEach(function (t, i) {
      var r = el('rect', { x: colX(i) - p / 2, y: 0, width: p, height: H, 'class': 'col-hit' }, hit);
      bindHit(r, i);
    });
  }

  function vertical(svg, W) {
    var L = Math.min(170, Math.max(120, W * 0.4));
    var avail = W - L;
    var p = Math.max(11, Math.min(17, (avail - 3 * 10) / 12));
    var rx = Math.min(p * 0.4, 6.5), ry = rx * 0.74;
    var armW = p * 3, armGap = (avail - armW * 4) / 3;
    var colX = function (ai, r) { return L + ai * (armW + armGap) + p / 2 + r * p; };
    var rowH = ry * 2 + 7, vendGap = 26, splitGap = 18, top = 40;
    var rows = [], y = top, lastV = null;
    DATA.forEach(function (t, i) {
      if (t.vendor !== lastV) { if (i === SPLIT) y += splitGap; y += (lastV ? vendGap : 8); rows.push({ vendor: t.vendor, y: y - rowH + 2 }); lastV = t.vendor; }
      rows.push({ i: i, y: y }); y += rowH;
    });
    var H = y + 70;
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);

    ARMS.forEach(function (a, ai) {
      var cx = L + ai * (armW + armGap) + armW / 2;
      var hg = el('g', { 'class': 'arm-g', 'data-arm': a.k }, svg);
      txt(a.a, { x: cx, y: 12, 'class': 'grp-lbl', 'text-anchor': 'middle' }, hg);
      txt(a.b, { x: cx, y: 26, 'class': 'grp-lbl', 'text-anchor': 'middle' }, hg);
    });
    var hlLayer = el('g', {}, svg);
    var groups = ARMS.map(function (a) { return el('g', { 'class': 'arm-g', 'data-arm': a.k }, svg); });
    var hit = el('g', {}, svg);
    rows.forEach(function (row) {
      if (row.vendor) {
        txt(row.vendor + (row.vendor === 'SAP SuccessFactors' || row.vendor === 'ServiceNow' ? '' : ''), { x: 0, y: row.y, 'class': 'grp-lbl' }, svg);
        el('line', { x1: 0, x2: W, y1: row.y + 6, y2: row.y + 6, 'class': 'rule' }, svg);
        return;
      }
      var t = DATA[row.i];
      hls[row.i] = el('rect', { x: -4, y: row.y - rowH / 2, width: W + 8, height: rowH, rx: 3, 'class': 'col-hl' }, hlLayer);
      var label = t.id.replace(/^[a-z]+_/, '').replace(/_/g, ' ');
      var tn = txt(label, { x: 0, y: row.y + 4, 'class': 'tot-s tk' }, svg);
      var full = label;
      while (tn.getComputedTextLength() > L - 10 && label.length > 4) {
        label = label.slice(0, -1); tn.textContent = label.replace(/\s+$/, '') + '…';
      }
      if (label !== full) el('title', {}, tn).textContent = t.id;
      ARMS.forEach(function (a, ai) {
        for (var r = 0; r < 3; r++) bubble(groups[ai], colX(ai, r), row.y, rx, ry, t.a[a.k][r], ai * 1000 + row.i * 3 + r);
      });
      bindHit(el('rect', { x: 0, y: row.y - rowH / 2, width: W, height: rowH, 'class': 'col-hit' }, hit), row.i);
    });
    // totals
    var ty = y + 14;
    el('line', { x1: 0, x2: W, y1: ty - 2, y2: ty - 2, 'class': 'rule' }, svg);
    [['21 tickets', function (t) { return !HARD[t.vendor]; }, 'tot-s'], ['SAP and Workday', function (t) { return HARD[t.vendor]; }, 'tot-s'], ['All 30', null, 'tot']].forEach(function (row, j) {
      var yy = ty + 16 + j * 18;
      txt(row[0], { x: 0, y: yy, 'class': 'tot-h' }, svg);
      ARMS.forEach(function (a, ai) {
        var v = passes(a.k, row[1]);
        txt(v[0] + '/' + v[1], { x: L + ai * (armW + armGap) + armW / 2, y: yy, 'class': row[2] === 'tot' ? 'tot-s' : 'tot-s', 'text-anchor': 'middle', 'font-weight': row[2] === 'tot' ? 700 : 400 }, groups[ai]);
      });
    });
  }

  function bindHit(r, i) {
    r.addEventListener('mouseenter', function () { showTicket(i); });
    r.addEventListener('click', function () { showTicket(i); });
  }

  if (board) {
    board.setAttribute('tabindex', '0');
    board.setAttribute('role', 'group');
    board.setAttribute('aria-label', 'Tickets. Use the arrow keys to read each ticket.');
    board.addEventListener('mouseleave', function () { showTicket(-1); });
    board.addEventListener('keydown', function (e) {
      var k = e.key, n = DATA.length;
      if (k === 'ArrowRight' || k === 'ArrowDown') { showTicket((current + 1) % n); e.preventDefault(); }
      else if (k === 'ArrowLeft' || k === 'ArrowUp') { showTicket(current <= 0 ? n - 1 : current - 1); e.preventDefault(); }
      else if (k === 'Escape') showTicket(-1);
    });
    board.addEventListener('blur', function () { showTicket(-1); });
    drawBoard();
    var lastW = board.clientWidth;
    var rt;
    window.addEventListener('resize', function () {
      clearTimeout(rt);
      rt = setTimeout(function () { if (board.clientWidth !== lastW) { lastW = board.clientWidth; drawBoard(); } }, 80);
    });
  }

  // arm switch
  var armBtns = document.querySelectorAll('.arm-btn');
  Array.prototype.forEach.call(armBtns, function (b) {
    b.addEventListener('click', function () {
      var k = b.getAttribute('data-arm');
      Array.prototype.forEach.call(armBtns, function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
      boardFig.classList.toggle('focus', k !== 'all');
      Array.prototype.forEach.call(board.querySelectorAll('.arm-g'), function (g) { g.classList.toggle('on', g.getAttribute('data-arm') === k); });
    });
  });
  // keep the highlight after a redraw
  if (board) new MutationObserver(function () {
    var on = document.querySelector('.arm-btn[aria-pressed="true"]');
    var k = on ? on.getAttribute('data-arm') : 'all';
    Array.prototype.forEach.call(board.querySelectorAll('.arm-g'), function (g) { g.classList.toggle('on', g.getAttribute('data-arm') === k); });
  }).observe(board, { childList: true });

  /* ---------- grader demo ---------- */
  var KEY = { method: 'GET', address: '/odata/v2/FormPMReviewContentDetail(formContentId={formcontent},formDataId={formdata})', match: 'exact', require_query: null };
  var TAIL = '/FormPMReviewContentDetail(formContentId={formContentId},formDataId={formDataId})';
  var input = document.getElementById('demo-in');
  var chips = document.querySelectorAll('.chip');
  function judge() {
    var call = { method: 'GET', path: input.value.trim() };
    var o = window.OBGrader.restMatchesNoFields(call, KEY, false);
    var n = window.OBGrader.restMatchesNoFields(call, KEY, true);
    document.getElementById('v-old-out').textContent = o ? 'Accepted' : 'Rejected';
    document.getElementById('v-new-out').textContent = n ? 'Accepted' : 'Rejected';
    document.getElementById('v-old').classList.toggle('wrong', o && !n);
    var seg = (input.value.split('/')[2] || '');
    Array.prototype.forEach.call(chips, function (c) {
      c.setAttribute('aria-pressed', c.getAttribute('data-v') === seg && input.value.trim() === '/odata/' + seg + TAIL ? 'true' : 'false');
    });
  }
  if (input && window.OBGrader) {
    input.addEventListener('input', judge);
    Array.prototype.forEach.call(chips, function (c) {
      c.addEventListener('click', function () { input.value = '/odata/' + c.getAttribute('data-v') + TAIL; judge(); });
    });
    judge();
  }
})();
