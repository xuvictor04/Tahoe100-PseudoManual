// Tahoe-100M explorer: shared helpers (DOM, links, number display, readiness, error banner).
// Every file of js/ is joined in name order into app.js by the explorer stage; each adds to the one global object TM.
// The pages show the stored numbers of the run with their definitions (d/docs.js); they compute only what section 7
// of docs/surfaces.md lists as computed on display, and every such value is marked "computed in this page".
'use strict';
var TM = window.TM = window.TM || {};
TM.APP_VERSION = 2;
TM.diag = [];                                  // diagnostics lines (copied by "copy diagnostics")
TM.timings = {};                               // name -> ms (the browser test reads them)
TM.pages = TM.pages || {};                     // route kind -> render(ctx)
TM.state = {short: false};                     // short: numbers rounded for reading (opt-in, announced)

TM.log = function (msg) {
  var line = new Date().toISOString().slice(11, 23) + ' ' + msg;
  TM.diag.push(line);
  if (TM.diag.length > 400) TM.diag.splice(0, TM.diag.length - 400);
};

// ----------------------------------------------------------------------------- DOM
// TM.h('a', {href: '#/', class: 'x', onclick: fn, dataset: {k: v}}, 'text', node, [nodes]) -> element.
TM.h = function (tag, attrs) {
  var el = document.createElement(tag);
  if (attrs) {
    for (var k in attrs) {
      var v = attrs[k];
      if (v === undefined || v === null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
      else if (k === 'dataset') { for (var d in v) el.dataset[d] = v[d]; }
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (v === true) el.setAttribute(k, '');
      else el.setAttribute(k, v);
    }
  }
  for (var i = 2; i < arguments.length; i++) TM.append(el, arguments[i]);
  return el;
};
TM.append = function (el, c) {
  if (c === undefined || c === null || c === false) return el;
  if (Array.isArray(c)) { c.forEach(function (x) { TM.append(el, x); }); return el; }
  el.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
};
TM.clear = function (el) { while (el.firstChild) el.removeChild(el.firstChild); return el; };
TM.isAttrs = function (x) {
  return x !== null && typeof x === 'object' && !Array.isArray(x) && !(x instanceof Node);
};
TM.p = function () {
  var a = [].slice.call(arguments), at = TM.isAttrs(a[0]) ? a.shift() : null;
  return TM.h('p', at, a);
};
TM.note = function () {
  var a = [].slice.call(arguments), at = TM.isAttrs(a[0]) ? Object.assign({}, a.shift()) : {};
  at.class = 'note' + (at.class ? ' ' + at.class : '');
  return TM.h('p', at, a);
};
TM.section = function (title, id, cls) {
  var s = TM.h('section', {class: 'sec' + (cls ? ' ' + cls : ''), id: id || null});
  if (title) s.appendChild(TM.h('h2', null, title));
  return s;
};
TM.details = function (summary, body, open) {
  return TM.h('details', {open: !!open}, TM.h('summary', null, summary), body);
};
// The one fixed form of the vehicle rule on a page (R16): an element of class tm-option.
TM.vehicleLine = function () {
  var v = TM.data && TM.data.meta ? TM.data.meta.vehicle_rule : '';
  return TM.h('p', {class: 'tm-option small'}, 'Vehicle: ' + (v || 'not recorded'));
};

// ----------------------------------------------------------------------------- links (hash routes, real <a href>)
// Routes take a key form (col:<col>, drug:<drug_rank>, line:<line>, module:<module>, plate:<plate>, set:<cset>,
// unit:<geno_unit>; a drug-dose by its dd) or a label, which the page resolves to keys (R7).
TM.enc = function (s) { return encodeURIComponent(String(s)); };
TM.href = {
  home: function () { return '#/'; },
  search: function (q) { return '#/search/' + TM.enc(q); },
  gene: function (col, tab, sub, subArg) {
    var h = '#/gene/' + (typeof col === 'number' ? 'col:' + col : TM.enc(col));
    if (sub) return h + '/' + sub + '/' + TM.enc(subArg);
    return tab ? h + '/' + tab : h;
  },
  drug: function (r, tab) {
    return '#/drug/' + (typeof r === 'number' ? 'drug:' + r : TM.enc(r)) + (tab ? '/' + tab : '');
  },
  dd: function (dd, tab) { return '#/dd/' + dd + (tab ? '/' + tab : ''); },
  line: function (l, tab) {
    return '#/line/' + (typeof l === 'number' ? 'line:' + l : TM.enc(l)) + (tab ? '/' + tab : '');
  },
  module: function (m) { return '#/module/' + (typeof m === 'number' ? 'module:' + m : TM.enc(m)); },
  plate: function (p) { return '#/plate/' + (typeof p === 'number' ? 'plate:' + p : TM.enc(p)); },
  set: function (c) { return '#/set/' + c; },
  unit: function (u) { return '#/unit/' + u; },
  pair: function (a, b) { return '#/pair/col:' + a + '/col:' + b; },
  browse: function (kind) { return '#/browse/' + kind; },
  files: function () { return '#/files'; },
  about: function (tab) { return '#/about' + (tab ? '/' + tab : ''); },
  downloads: function () { return '#/downloads'; },
  doc: function (name) { return '#/doc/' + TM.enc(name); },
  xref: function (kind, key) { return '#/xref/' + kind + '/' + key; },
  list: function (v) { return '#/list/' + v; }
};
TM.a = function (href, text, attrs) {
  var o = Object.assign({href: href}, attrs || {});
  return TM.h('a', o, text);
};
// External link: opens in a new tab.
TM.ext = function (url, text) {
  return TM.h('a', {href: url, target: '_blank', rel: 'noopener', class: 'ext'}, text);
};

// ----------------------------------------------------------------------------- numbers
// A number of a JSON record written by the stages (R15): null is NaN, the strings 'inf' / '-inf' are the infinities.
TM.num = function (x) {
  if (x === null || x === undefined) return NaN;
  if (x === 'inf') return Infinity;
  if (x === '-inf') return -Infinity;
  return typeof x === 'number' ? x : +x;
};
TM.fmt = {};
TM.fmt.int = function (n) {
  if (n === null || n === undefined || (typeof n === 'number' && !isFinite(n))) return '';
  return Number(n).toLocaleString('en-US');
};
// Display of a stored value. kind: 'f32' | 'f16' | 'f64' | 'int'. Exact (the shortest text that reads back to the same
// stored bits) unless the reader turned on "short numbers"; NaN shows as an empty cell.
TM.fmt.num = function (x, kind) {
  if (x === null || x === undefined) return '';
  if (typeof x !== 'number') return String(x);
  if (isNaN(x)) return '';
  if (kind === 'int') return TM.fmt.int(x);
  if (TM.state.short) return TM.fmt.short(x);
  return TM.csv.num(x, kind || 'f64');
};
TM.fmt.short = function (x) {
  if (!isFinite(x)) return x > 0 ? 'inf' : '-inf';
  if (x === 0) return '0';
  var a = Math.abs(x);
  if (a >= 1e5 || a < 1e-3) return x.toExponential(2);
  return String(+x.toPrecision(3));
};
TM.fmt.fold = function (lfc) {               // fold = 2^lfc, computed in the page
  if (lfc === null || lfc === undefined || isNaN(lfc)) return '';
  var f = Math.pow(2, lfc);
  return TM.state.short ? TM.fmt.short(f) : String(+f.toPrecision(6));
};
// A q (or p) value as text from its stored log10 form (R8; common.fmt_q(log10_q=...)): mantissa with `digits`
// decimals and a signed two-digit exponent, so a q below the float32 range prints as its value ('3.16e-52'), never
// as 0. '' for a missing value.
TM.fmt.qlog = function (lq, digits) {
  if (lq === null || lq === undefined || typeof lq !== 'number' || isNaN(lq)) return '';
  if (!isFinite(lq)) return lq > 0 ? '' : '0';
  var d = digits === undefined ? 2 : digits, e = Math.floor(lq), m = Math.pow(10, lq - e), mt = m.toFixed(d);
  if (+mt >= 10) { e += 1; mt = (m / 10).toFixed(d); }
  var ae = Math.abs(e);
  return mt + 'e' + (e < 0 ? '-' : '+') + (ae < 10 ? '0' + ae : String(ae));
};
// TM.q(log10_q): the q text of a stored log10_q (R8; LOOKUPS-EXPLORER-128)
TM.q = TM.fmt.qlog;
TM.fmt.bytes = function (b) {
  if (b === null || b === undefined || isNaN(b)) return '';
  if (b < 1024) return b + ' B';
  if (b < 1048576) return (b / 1024).toFixed(1) + ' KB';
  if (b < 1073741824) return (b / 1048576).toFixed(1) + ' MB';
  return (b / 1073741824).toFixed(2) + ' GB';
};
TM.fmt.plural = function (n, one, many) { return TM.fmt.int(n) + ' ' + (n === 1 ? one : (many || one + 's')); };
// "k of N" (common.k_of_n): 'all 1,132' when k == N, else '15 of 1,132' with the place that holds all N.
TM.kofn = function (k, n, where) {
  if (k >= n) return 'all ' + TM.fmt.int(n);
  return TM.fmt.int(k) + ' of ' + TM.fmt.int(n) + (where ? ' (all: ' + where + ')' : '');
};

// The first k rows of an ordered list with the R4 tie note: the rows beyond k equal to row k on the sort value are
// counted ("+t tied with row k"), and each row gets its competition rank on the sort value ("2=" when shared, the
// group counted over the whole list). rows: the ordered row ids; value(row): the sort value.
TM.topK = function (rows, k, value) {
  var n = rows.length, kk = Math.min(k, n), rank = [], vals = [];
  function same(a, b) { return a === b || (typeof a === 'number' && typeof b === 'number' && isNaN(a) && isNaN(b)); }
  for (var r = 0; r < Math.min(n, kk + 1); r++) vals.push(value(rows[r]));
  for (r = 0; r < kk; r++) {
    var first = r > 0 && same(vals[r], vals[r - 1]) ? rank[r - 1].n : r + 1;
    rank.push({n: first, shared: (r > 0 && same(vals[r], vals[r - 1])) || (r + 1 < vals.length &&
      same(vals[r], vals[r + 1]))});
  }
  var tied = 0;
  if (kk > 0 && kk < n) {
    for (var j = kk; j < n && same(value(rows[j]), vals[kk - 1]); j++) tied++;
  }
  return {rows: rows.slice(0, kk), k: kk, n: n, tied: tied, rank: rank.map(function (x) {
    return String(x.n) + (x.shared ? '=' : ''); })};
};
// the "k of N" line of a top-k list with its tie note (R3, R4)
TM.topKText = function (t, where) {
  return TM.kofn(t.k, t.n, where) + (t.tied ? ' (+' + TM.fmt.int(t.tied) + ' tied with row ' + t.k + ')' : '');
};
// R9 twins: the uncorrected twin of a stored value is its name with one of these suffixes (lfc_W0, z_unscaled,
// median_response_uncorrected, rms_z_unclipped, vector_norm_with_broad); a key 'z@5' (a column per drug-dose) has
// the twin 'z_unscaled@5'.
TM.TWIN_SUFFIXES = ['_W0', '_unscaled', '_uncorrected', '_unclipped', '_with_broad'];
TM.twinKeys = function (key) {
  var s = String(key), at = s.indexOf('@'), base = at >= 0 ? s.slice(0, at) : s, tail = at >= 0 ? s.slice(at) : '';
  return TM.TWIN_SUFFIXES.map(function (x) { return base + x + tail; });
};
// the original of a twin key ('z_unscaled@5' -> 'z@5'), or null
TM.twinOriginal = function (key) {
  var s = String(key), at = s.indexOf('@'), base = at >= 0 ? s.slice(0, at) : s, tail = at >= 0 ? s.slice(at) : '';
  for (var j = 0; j < TM.TWIN_SUFFIXES.length; j++) {
    var x = TM.TWIN_SUFFIXES[j];
    if (base.length > x.length && base.slice(-x.length) === x) return base.slice(0, -x.length) + tail;
  }
  return null;
};
// Marks a hand-drawn table for the twin check of the tests: data-cols = the stored names shown (in order),
// data-avail = every stored name of its source.
TM.markCols = function (el, shown, avail) {
  el.dataset.cols = shown.join('|');
  el.dataset.avail = avail.join('|');
  return el;
};

// ----------------------------------------------------------------------------- statistics computed in the page
// One minimum for every Pearson r of the pages (gene tab corr, pair page pooled r and per-line agreement; 70-surfaces
// 5(d)): r is computed from n >= R_MIN_N pairs with a value on both sides, NaN below (docs/explorer.md section 5).
TM.R_MIN_N = 5;
// r from the sums [n, sx, sy, sxx, syy, sxy]; NaN below R_MIN_N or when one side has no variance
TM.rFromSums = function (s) {
  var n = s[0];
  if (n < TM.R_MIN_N) return NaN;
  var va = s[3] - s[1] * s[1] / n, vb = s[4] - s[2] * s[2] / n;
  return va > 0 && vb > 0 ? (s[5] - s[1] * s[2] / n) / Math.sqrt(va * vb) : NaN;
};
TM.sumsAdd = function (s, u, v) { s[0]++; s[1] += u; s[2] += v; s[3] += u * u; s[4] += v * v; s[5] += u * v; };
// [n, r] of two arrays over the positions where both have a value (and use(k) is true when given)
TM.pearson = function (x, y, use) {
  var s = [0, 0, 0, 0, 0, 0];
  for (var k = 0; k < x.length; k++) {
    if (use && !use(k)) continue;
    if (isNaN(x[k]) || isNaN(y[k])) continue;
    TM.sumsAdd(s, x[k], y[k]);
  }
  return [s[0], TM.rFromSums(s)];
};

// ----------------------------------------------------------------------------- copies of rows
// Rows of decoded table parts copied into plain arrays, so a page that reads many files keeps none of them (the
// page cache alone holds decoded files; LOOKUPS-EXPLORER-133). add(tab, rows) copies the rows (every row when rows
// is null); table() gives an object read like a decoded table ({n, cols, c}).
TM.rowCopy = function () {
  var cols = null, by = {}, n = 0;
  function add(tab, rows) {
    if (!tab) return;
    if (!cols) {
      cols = tab.cols.map(function (c) {
        return {name: c.name, t: c.t, pd: c.pd, na: c.na, kind: c.kind, vals: [], raws: c.rawAt ? [] : null};
      });
      cols.forEach(function (o) { by[o.name] = o; });
    }
    var list = rows || null, m = list ? list.length : tab.n;
    tab.cols.forEach(function (c) {
      var o = by[c.name];
      if (!o) return;
      for (var r = 0; r < m; r++) {
        var i = list ? list[r] : r;
        o.vals.push(c.get(i));
        if (o.raws) o.raws.push(c.rawAt(i));
      }
    });
    n += m;
  }
  function table(name) {
    var out = {name: name || '', n: n, cols: [], c: {}};
    (cols || []).forEach(function (o) {
      var col = {name: o.name, t: o.t, pd: o.pd, na: o.na, kind: o.kind, n: n, get: function (i) { return o.vals[i]; }};
      if (o.raws) col.rawAt = function (i) { return o.raws[i]; };
      out.cols.push(col);
      out.c[o.name] = col;
    });
    return out;
  }
  return {add: add, table: table, n: function () { return n; }};
};

// ----------------------------------------------------------------------------- small helpers
TM.debounce = function (fn, ms) {
  var t = null;
  return function () {
    var a = arguments, self = this;
    clearTimeout(t);
    t = setTimeout(function () { fn.apply(self, a); }, ms);
  };
};
TM.now = function () { return performance.now(); };
TM.time = function (name, ms) {
  TM.timings[name] = Math.round(ms * 10) / 10;
  TM.log('time ' + name + ' ' + ms.toFixed(1) + ' ms');
};
TM.range = function (n) { var a = new Uint32Array(n); for (var i = 0; i < n; i++) a[i] = i; return a; };
TM.split = function (s, sep) {                 // split a joined text field; '' / null -> []
  if (s === null || s === undefined || s === '') return [];
  return String(s).split(sep || ';').map(function (x) { return x.trim(); }).filter(function (x) { return x; });
};
TM.nextFrame = function () {
  return new Promise(function (r) { requestAnimationFrame(function () { setTimeout(r, 0); }); });
};
// min and max of the finite values of an array, by a loop (no apply over G arguments: LOOKUPS-EXPLORER-142)
TM.extent = function (arr, n) {
  var lo = Infinity, hi = -Infinity, len = n === undefined ? arr.length : n;
  for (var i = 0; i < len; i++) {
    var v = arr[i];
    if (v === null || v === undefined || typeof v !== 'number' || !isFinite(v)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  return lo <= hi ? [lo, hi] : [NaN, NaN];
};

// ----------------------------------------------------------------------------- readiness (tests wait on it)
// Each page calls TM.ready(name) when it has drawn everything it draws without user action.
TM.readyState = {name: null, seq: 0, hash: null};
TM.ready = function (name) {
  var r = TM.route && TM.route.cur;
  if (r && r.seq !== TM.route.seq) return;      // a newer route is drawing: this one is stale
  TM.readyState = {name: name, seq: r ? r.seq : 0, hash: location.hash};
  if (TM.timings['ready.' + name] === undefined) TM.timings['ready.' + name] = Math.round(performance.now());
  document.documentElement.setAttribute('data-ready', name);
  document.dispatchEvent(new CustomEvent('tm-ready', {detail: TM.readyState}));
  TM.log('ready ' + name);
};

// ----------------------------------------------------------------------------- the error banner (no blank page)
// The banner lists what failed on the page shown. Another address starts with an empty banner; every failure stays
// in the diagnostics ("copy diagnostics") with the address it happened on.
TM.errors = [];
TM.banner = function (msg, detail) {
  TM.errors.push('[' + (location.hash || '#/') + '] ' + msg + (detail ? ' | ' + detail : ''));
  TM.log('ERROR ' + msg + (detail ? ' | ' + detail : ''));
  var box = document.getElementById('tm-errbanner');
  if (!box) return;
  box.hidden = false;
  var list = box.querySelector('ul');
  list.appendChild(TM.h('li', {dataset: {hash: location.hash || '#/'}}, msg,
    detail ? TM.h('div', {class: 'mono small'}, detail) : null));
};
TM.bannerReset = function () {
  var box = document.getElementById('tm-errbanner');
  if (!box) return;
  var list = box.querySelector('ul');
  if (list) TM.clear(list);
  box.hidden = true;
};
TM.diagnostics = function () {
  var m = TM.data && TM.data.meta;
  return ['Tahoe-100M explorer diagnostics', 'page: ' + location.href, 'agent: ' + navigator.userAgent,
    'run: ' + (m ? m.run : '(core not loaded)'), 'data sources: ' + JSON.stringify(TM.load ? TM.load.status : null),
    'hosts: ' + JSON.stringify(TM.load ? TM.load.getHosts() : null), 'errors:'].concat(TM.errors, ['log:'],
    TM.diag).join('\n');
};
TM.copyText = function (text, btn) {
  function done(ok) {
    if (!btn) return;
    var t = btn.textContent;
    btn.textContent = ok ? 'copied' : 'select and copy below';
    setTimeout(function () { btn.textContent = t; }, 1500);
  }
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
  } else {
    var ta = TM.h('textarea', {class: 'copybox'});
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    done(ok);
  }
};
window.addEventListener('error', function (e) {
  TM.banner('A script error stopped part of this page: ' + (e.message || 'unknown error'),
    (e.filename || '') + ':' + (e.lineno || '') + (e.error && e.error.stack ? '\n' + e.error.stack : ''));
});
window.addEventListener('unhandledrejection', function (e) {
  var r = e.reason;
  TM.banner('A step of this page failed: ' + (r && r.message ? r.message : String(r)), r && r.stack ? r.stack : '');
});

// ----------------------------------------------------------------------------- an error box
// o: {title, volume, path, tried: [[source, error]], works: text, get: text or node, message}
TM.errorBox = function (o) {
  var box = TM.h('div', {class: 'errbox', role: 'alert', dataset: {errbox: o.path || o.id || ''}});
  box.appendChild(TM.h('strong', null, o.title || 'Some data could not be loaded'));
  if (o.message) box.appendChild(TM.p(o.message));
  if (o.path) {
    box.appendChild(TM.p('File: ', TM.h('code', null, o.path), o.volume ? ' (volume ' + o.volume + ')' : ''));
  }
  if (o.tried && o.tried.length) {
    var ul = TM.h('ul', {class: 'small'});
    o.tried.forEach(function (t) { ul.appendChild(TM.h('li', null, TM.h('code', null, t[0]), ': ', t[1])); });
    box.appendChild(TM.h('div', null, 'Where the page looked (all ' + o.tried.length + '):', ul));
  }
  if (o.works) box.appendChild(TM.p('What still works: ', o.works));
  if (o.get) box.appendChild(TM.p('How to get it: ', o.get));
  return box;
};
// A missing constant or record of d/core.js: an error box naming it (no fallback value; LOOKUPS-EXPLORER-154).
TM.missingConstant = function (name, where) {
  return TM.errorBox({title: 'Missing record: ' + name, id: 'const:' + name, message: 'The page needs ' + name +
    ' from ' + (where || 'd/core.js') + ' and does not hold a copy of its own. The explorer data were written ' +
    'without it.', get: 'run the explorer stage again (python -m tahoemap explorer).'});
};
