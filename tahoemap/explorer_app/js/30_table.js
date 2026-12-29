// The table component: one implementation for every list of the explorer.
// - every row is in the list; filters are opt-in and a banner says how many rows they hide ("k of N");
// - a declared order: the sort column (direction stated), empty values last, then the source order, which is the
//   key order of the stored table (A6); a rank column gives rows equal on the sort value the same rank (1, 2, 2, 4),
//   written "2=" (a tie group);
// - pages of 100, 1,000 or 10,000 rows (the page holds only real rows);
// - Simple / All column presets and a column chooser (hidden columns are counted);
// - a row drawer (click a row, or Enter) with every field in full and its definition;
// - CSV of the rows shown and of all rows, with exact numbers (90_csv.js);
// - flag ids in cells of class tm-flag; a row with at least one id carries the one neutral marker tm-flagged.
// State lives in the URL after '?' (keys prefixed '<key>.'), so a view can be shared.
//
// TM.table(opts) -> {el, refresh(), order(), state}
// opts: {key, title, intro, n, cols, sort: [[colKey, 'asc'|'desc'], ...], filters: [{key, label, test(i), doc} |
//        {key, label, kind: 'min', test(i, v)}], csv: 'file label', drawer(i, el), rowClass(i), caption,
//        foot, sizes, size, preset: 'simple' | 'all', id, rank: true (rank column; default true when sorted)}
// column: {key, label, doc, type: 'f32'|'f16'|'f64'|'int'|'str'|'bool'|'json'|'node', get(i), show(i) -> node|string,
//          text(i) -> csv text, sortv(i), simple: true, computed: true, cls, flag: true, xref: true}
TM.table = function (opts) {
  var key = opts.key || '', pre = key ? key + '.' : '', n = opts.n, cols = TM.twinOrder(opts.cols);
  var byKey = {};
  cols.forEach(function (c) { byKey[c.key] = c; });
  var hasSimple = cols.some(function (c) { return c.simple; });
  var filters = opts.filters || [];
  var sizes = opts.sizes || [100, 1000, 10000];
  var st = readState();
  var keyCache = {}, orderCache = null, rankCache = null, drawerOpen = {};
  var root = TM.h('div', {class: 'tbl', id: opts.id || null, dataset: {table: key || 'main', n: n}});
  var flagCols = cols.filter(function (c) { return c.flag; });

  function readState() {
    var P = TM.route ? TM.route.params : new URLSearchParams();
    var s = {sort: opts.sort || [], f: {}, page: 1, size: opts.size || sizes[0],
      cols: opts.preset || (hasSimple ? 'simple' : 'all'), q: ''};
    var v = P.get(pre + 'sort');
    if (v) {
      s.sort = v.split(',').map(function (x) { var p = x.split(':'); return [p[0], p[1] === 'asc' ? 'asc' : 'desc']; })
        .filter(function (x) { return byKey[x[0]]; });
    }
    v = P.get(pre + 'f');
    if (v) {
      v.split(',').forEach(function (x) {
        if (!x) return;
        var i = x.indexOf('='), k = i < 0 ? x : x.slice(0, i), val = i < 0 ? true : decodeURIComponent(x.slice(i + 1));
        if (filters.some(function (f) { return f.key === k; })) s.f[k] = val;
      });
    }
    v = P.get(pre + 'size');
    if (v && sizes.indexOf(+v) >= 0) s.size = +v;
    v = P.get(pre + 'page');
    if (v && +v >= 1) s.page = Math.floor(+v);
    v = P.get(pre + 'cols');
    if (v) s.cols = v;
    v = P.get(pre + 'q');
    if (v) s.q = v;
    return s;
  }
  function writeState() {
    if (!TM.route || !TM.route.setParams) return;
    var o = {};
    var defSort = (opts.sort || []).map(function (x) { return x[0] + ':' + x[1]; }).join(',');
    var cur = st.sort.map(function (x) { return x[0] + ':' + x[1]; }).join(',');
    o[pre + 'sort'] = cur !== defSort ? cur : null;
    var fs = Object.keys(st.f).map(function (k) {
      return st.f[k] === true ? k : k + '=' + encodeURIComponent(st.f[k]);
    });
    o[pre + 'f'] = fs.length ? fs.join(',') : null;
    o[pre + 'page'] = st.page > 1 ? String(st.page) : null;
    o[pre + 'size'] = st.size !== (opts.size || sizes[0]) ? String(st.size) : null;
    o[pre + 'cols'] = st.cols !== (opts.preset || (hasSimple ? 'simple' : 'all')) ? st.cols : null;
    o[pre + 'q'] = st.q || null;
    TM.route.setParams(o);
  }

  // ----------------------------------------------------------------- values
  function rawv(c, i) { return c.get ? c.get(i) : null; }
  function isMissing(v) { return v === null || v === undefined || v === '' || (typeof v === 'number' && isNaN(v)); }
  function textOf(c, i) {                  // exact text (CSV, drawer, text filter)
    if (c.text) return c.text(i);
    var v = rawv(c, i);
    if (isMissing(v)) return '';
    if (typeof v === 'boolean') return v ? 'True' : 'False';
    if (typeof v === 'number') return TM.csv.num(v, c.type === 'int' ? 'int' : c.type || 'f64');
    if (Array.isArray(v)) return JSON.stringify(v);
    return String(v);
  }
  function sortKeys(c) {
    if (keyCache[c.key]) return keyCache[c.key];
    var k, i, v;
    var f = c.sortv || c.get;
    var numeric = ['f32', 'f16', 'f64', 'int', 'bool', 'num'].indexOf(c.type) >= 0 || c.sortNum;
    if (numeric) {
      k = new Float64Array(n);
      for (i = 0; i < n; i++) {
        v = f ? f(i) : NaN;
        k[i] = v === null || v === undefined || v === '' ? NaN : typeof v === 'boolean' ? (v ? 1 : 0) : +v;
      }
      k.numeric = true;
    } else {
      k = new Array(n);
      for (i = 0; i < n; i++) {
        v = f ? f(i) : null;
        k[i] = v === null || v === undefined || v === '' ? null : Array.isArray(v) ? JSON.stringify(v) : String(v);
      }
    }
    keyCache[c.key] = k;
    return k;
  }
  function textMatch(i, q) {
    for (var j = 0; j < cols.length; j++) {
      var t = textOf(cols[j], i);
      if (t && t.toLowerCase().indexOf(q) >= 0) return true;
    }
    return false;
  }
  function activeFilters() {
    return filters.filter(function (f) { return st.f[f.key] !== undefined && st.f[f.key] !== ''; });
  }
  function missingKey(K, v) { return v === null || (K.numeric && isNaN(v)); }
  function order() {
    if (orderCache) return orderCache;
    var t0 = TM.now(), act = activeFilters(), q = st.q.trim().toLowerCase(), idx = [];
    for (var i = 0; i < n; i++) {
      var ok = true;
      for (var j = 0; j < act.length && ok; j++) {
        var f = act[j];
        ok = f.kind === 'min' ? f.test(i, st.f[f.key]) : f.test(i);
      }
      if (ok && q) ok = textMatch(i, q);
      if (ok) idx.push(i);
    }
    var ix = Uint32Array.from(idx);
    var keys = st.sort.filter(function (s) { return byKey[s[0]]; }).map(function (s) {
      return [sortKeys(byKey[s[0]]), s[1] === 'desc' ? -1 : 1];
    });
    if (keys.length) {
      ix.sort(function (a, b) {
        for (var k = 0; k < keys.length; k++) {
          var K = keys[k][0], va = K[a], vb = K[b];
          var ma = missingKey(K, va), mb = missingKey(K, vb);
          if (ma && mb) continue;
          if (ma) return 1;
          if (mb) return -1;
          if (va < vb) return -keys[k][1];
          if (va > vb) return keys[k][1];
        }
        return a - b;                       // the source order: key order of the stored table
      });
    }
    orderCache = ix;
    rankCache = null;
    TM.time('table.order.' + (key || 'main'), TM.now() - t0);
    return ix;
  }
  // competition ranks over the sort keys of the ordered rows: equal values share a rank; tie[r] = group size
  function ranks() {
    if (rankCache) return rankCache;
    var ix = order(), k = ix.length, rk = new Uint32Array(k), tie = new Uint32Array(k);
    var keys = st.sort.filter(function (s) { return byKey[s[0]]; }).map(function (s) { return sortKeys(byKey[s[0]]); });
    function same(a, b) {
      for (var j = 0; j < keys.length; j++) {
        var K = keys[j], va = K[a], vb = K[b], ma = missingKey(K, va), mb = missingKey(K, vb);
        if (ma !== mb) return false;
        if (!ma && va !== vb) return false;
      }
      return true;
    }
    var start = 0;
    for (var r = 0; r < k; r++) {
      if (r > 0 && !(keys.length && same(ix[r - 1], ix[r]))) start = r;
      rk[r] = start + 1;
    }
    for (r = 0; r < k;) {
      var e = r;
      while (e + 1 < k && rk[e + 1] === rk[r]) e++;
      for (var q = r; q <= e; q++) tie[q] = e - r + 1;
      r = e + 1;
    }
    rankCache = {rank: rk, tie: tie};
    return rankCache;
  }
  function visibleCols() {
    if (st.cols === 'all') return cols.slice();
    if (st.cols === 'simple') {             // a preset never drops the twin of a value it shows (R9)
      var want = {};
      cols.forEach(function (c) {
        if (!c.simple && hasSimple) return;
        want[c.key] = 1;
        TM.twinKeys(c.key).forEach(function (k) { if (byKey[k]) want[k] = 1; });
      });
      return cols.filter(function (c) { return want[c.key]; });
    }
    var set = st.cols.split('.');
    var v = cols.filter(function (c) { return set.indexOf(c.key) >= 0; });
    return v.length ? v : cols.slice();
  }
  function flagged(i) {
    for (var j = 0; j < flagCols.length; j++) {
      var v = rawv(flagCols[j], i);
      if (v !== null && v !== undefined && v !== '' && v !== 0 && v !== false) return true;
    }
    return false;
  }

  // ----------------------------------------------------------------- display of one cell
  function cellContent(c, i) {
    if (c.show) {
      var s = c.show(i);
      return s === null || s === undefined ? '' : s;
    }
    var v = rawv(c, i);
    if (isMissing(v)) return '';
    if (typeof v === 'boolean') return v ? 'True' : 'False';
    if (typeof v === 'number') return TM.fmt.num(v, c.type === 'int' ? 'int' : c.type || 'f64');
    if (Array.isArray(v)) return v.join(', ');
    return String(v);
  }

  // ----------------------------------------------------------------- skeleton
  var head = TM.h('div', {class: 'tbl-head'});
  var ctl = TM.h('div', {class: 'tbl-ctl'});
  var chips = TM.h('div', {class: 'tbl-chips'});
  var banner = TM.h('div', {class: 'banner-filter', hidden: true, role: 'status'});
  var colnote = TM.h('div', {class: 'tbl-colnote small'});
  var scroller = TM.h('div', {class: 'tbl-scroll'});
  var table = TM.h('table', {class: 'grid'});
  var thead = TM.h('thead'), tbody = TM.h('tbody');
  table.appendChild(thead);
  table.appendChild(tbody);
  scroller.appendChild(table);
  var pager = TM.h('div', {class: 'pager'});
  var docs = TM.h('details', {class: 'coldocs'});
  if (opts.title) head.appendChild(TM.h('h3', null, opts.title));
  if (opts.intro) head.appendChild(TM.h('div', {class: 'intro'}, opts.intro));
  root.appendChild(head);
  if (opts.caption) root.appendChild(TM.h('div', {class: 'tbl-caption'}, opts.caption));
  root.appendChild(ctl);
  root.appendChild(chips);
  root.appendChild(banner);
  root.appendChild(colnote);
  root.appendChild(scroller);
  root.appendChild(pager);
  if (opts.foot) root.appendChild(TM.h('p', {class: 'tbl-foot small'}, opts.foot));
  root.appendChild(docs);
  var legend = TM.h('div', {class: 'tbl-legend'});
  root.appendChild(legend);

  function buildControls() {
    TM.clear(ctl);
    var sizeSel = TM.h('select', {'aria-label': 'rows per page', onchange: function () {
      st.size = +sizeSel.value; st.page = 1; changed(false);
    }});
    sizes.forEach(function (s) {
      sizeSel.appendChild(TM.h('option', {value: s, selected: s === st.size}, TM.fmt.int(s)));
    });
    ctl.appendChild(TM.h('label', {class: 'ctl'}, 'Rows per page ', sizeSel));
    if (hasSimple) {
      var b1 = TM.h('button', {type: 'button', class: 'seg' + (st.cols === 'simple' ? ' on' : ''),
        onclick: function () { st.cols = 'simple'; changed(false, true); }}, 'Simple columns');
      var b2 = TM.h('button', {type: 'button', class: 'seg' + (st.cols === 'all' ? ' on' : ''),
        onclick: function () { st.cols = 'all'; changed(false, true); }}, 'All columns');
      ctl.appendChild(TM.h('span', {class: 'segs'}, b1, b2));
    }
    var chooser = TM.h('details', {class: 'chooser'}, TM.h('summary', null, 'Choose columns'));
    var box = TM.h('div', {class: 'chooser-box'});
    var vis = visibleCols().map(function (c) { return c.key; });
    cols.forEach(function (c) {
      var cb = TM.h('input', {type: 'checkbox', checked: vis.indexOf(c.key) >= 0, onchange: function () {
        var cur = visibleCols().map(function (x) { return x.key; });
        if (cb.checked && cur.indexOf(c.key) < 0) cur.push(c.key);
        if (!cb.checked) cur = cur.filter(function (k) { return k !== c.key; });
        st.cols = cur.length === cols.length ? 'all' : cols.filter(function (x) { return cur.indexOf(x.key) >= 0; })
          .map(function (x) { return x.key; }).join('.');
        changed(false, true);
      }});
      box.appendChild(TM.h('label', null, cb, ' ', c.label));
    });
    chooser.appendChild(box);
    ctl.appendChild(chooser);
    if (opts.csv) {
      ctl.appendChild(TM.h('button', {type: 'button', class: 'dl', dataset: {csv: 'shown'}, onclick: function () {
        csvShown();
      }}, 'CSV: rows shown'));
      ctl.appendChild(TM.h('button', {type: 'button', class: 'dl', dataset: {csv: 'all'}, onclick: function () {
        csvAll();
      }}, 'CSV: all ' + TM.fmt.int(n) + ' rows (exact)'));
    }
  }
  function buildChips() {
    TM.clear(chips);
    chips.appendChild(TM.h('span', {class: 'small muted'}, 'Filters (off until you choose one): '));
    filters.forEach(function (f) {
      if (f.kind === 'min') {
        var inp = TM.h('input', {type: 'number', step: 'any', class: 'minbox',
          value: st.f[f.key] !== undefined ? st.f[f.key] : '', 'aria-label': f.label, dataset: {filter: f.key},
          onchange: function () {
            if (inp.value === '' || isNaN(+inp.value)) delete st.f[f.key]; else st.f[f.key] = inp.value;
            st.page = 1; changed(true);
          }});
        chips.appendChild(TM.h('label', {class: 'ctl'}, f.label + ' ', inp));
      } else {
        var cnt = 0;
        for (var i = 0; i < n; i++) if (f.test(i)) cnt++;
        var on = st.f[f.key] !== undefined;
        chips.appendChild(TM.h('button', {type: 'button', class: 'chip' + (on ? ' on' : ''),
          'aria-pressed': on ? 'true' : 'false', title: f.doc || '', dataset: {filter: f.key, count: cnt},
          onclick: function () {
            if (st.f[f.key] !== undefined) delete st.f[f.key]; else st.f[f.key] = true;
            st.page = 1; changed(true);
          }}, f.label + ' (' + TM.fmt.int(cnt) + ')'));
      }
    });
    var tq = TM.h('input', {type: 'search', class: 'tq', placeholder: 'text in any column', value: st.q,
      'aria-label': 'show only rows containing this text', dataset: {filter: 'q'}});
    tq.addEventListener('input', TM.debounce(function () {
      st.q = tq.value; st.page = 1; changed(true, false, true);
    }, 200));
    chips.appendChild(tq);
  }
  function showRank() { return opts.rank !== false && st.sort.length > 0; }
  function buildHead() {
    TM.clear(thead);
    var tr = TM.h('tr');
    if (showRank()) {
      tr.appendChild(TM.h('th', {class: 'num rankcol', scope: 'col', title: 'rank in the order shown: rows equal on ' +
        'the sort value share a rank (1, 2, 2, 4), written 2= (computed in this page)'}, 'rank'));
    }
    visibleCols().forEach(function (c) {
      var s = st.sort.length && st.sort[0][0] === c.key ? st.sort[0][1] : null;
      var th = TM.h('th', {class: (c.cls || '') + (s ? ' sorted' : ''), scope: 'col', title: c.doc || c.label,
        'aria-sort': s ? (s === 'desc' ? 'descending' : 'ascending') : null, dataset: {col: c.key}});
      var btn = TM.h('button', {type: 'button', class: 'sortbtn', onclick: function () {
        var cur = st.sort.length && st.sort[0][0] === c.key ? st.sort[0][1] : null;
        var numeric = ['f32', 'f16', 'f64', 'int'].indexOf(c.type) >= 0;
        st.sort = [[c.key, cur ? (cur === 'desc' ? 'asc' : 'desc') : (numeric ? 'desc' : 'asc')]];
        st.page = 1; changed(true, true);
      }}, c.label, c.computed ? TM.h('span', {class: 'computed', title: 'computed in this page'}, ' (computed)') : '',
        s ? (s === 'desc' ? ' (high to low)' : ' (low to high)') : '');
      th.appendChild(btn);
      tr.appendChild(th);
    });
    thead.appendChild(tr);
  }
  function buildDocs() {
    TM.clear(docs);
    docs.appendChild(TM.h('summary', null, 'What each column holds (' + cols.length + ' columns)'));
    var dl = TM.h('dl', {class: 'docs'});
    cols.forEach(function (c) {
      dl.appendChild(TM.h('dt', {dataset: {doc: c.key}}, c.label + (c.computed ? ' (computed in this page)' : '')));
      dl.appendChild(TM.h('dd', {dataset: {doc: c.key}}, c.doc || '(no definition recorded)'));
    });
    docs.appendChild(dl);
  }
  function sortText() {
    if (!st.sort.length) return 'in the stored order (key order)';
    return 'by ' + st.sort.map(function (s) {
      var c = byKey[s[0]];
      return (c ? c.label : s[0]) + (s[1] === 'desc' ? ' descending' : ' ascending');
    }).join(', then ') + '; empty values last; rows equal on it in the stored order (key order)';
  }
  function buildBody() {
    var t0 = TM.now();
    var ix = order(), k = ix.length, pages = Math.max(1, Math.ceil(k / st.size));
    if (st.page > pages) st.page = pages;
    var a = (st.page - 1) * st.size, b = Math.min(k, a + st.size);
    var vc = visibleCols(), rk = showRank() ? ranks() : null, shownIds = {};
    TM.clear(tbody);
    var frag = document.createDocumentFragment();
    for (var r = a; r < b; r++) {
      var i = ix[r], fl = flagCols.length && flagged(i);
      var cls = [opts.rowClass ? opts.rowClass(i) || '' : '', fl ? 'tm-flagged' : ''].join(' ').trim();
      var tr = TM.h('tr', {tabindex: 0, dataset: {i: i}, class: cls || null});
      if (rk) {
        tr.appendChild(TM.h('td', {class: 'num rankcol', dataset: {tie: rk.tie[r]}},
          String(rk.rank[r]) + (rk.tie[r] > 1 ? '=' : '')));
      }
      for (var j = 0; j < vc.length; j++) {
        var c = vc[j];
        tr.appendChild(TM.h('td', {class: c.cls || null}, cellContent(c, i)));
        if (c.flag) TM.split(rawv(c, i)).forEach(function (id) { shownIds[id] = 1; });
      }
      frag.appendChild(tr);
      if (drawerOpen[i]) frag.appendChild(drawerRow(i, vc.length + (rk ? 1 : 0)));
    }
    tbody.appendChild(frag);
    var act = activeFilters(), hid = n - k;
    if (act.length || st.q) {
      banner.hidden = false;
      TM.clear(banner);
      var names = act.map(function (f) { return f.kind === 'min' ? f.label + ' ' + st.f[f.key] : f.label; });
      if (st.q) names.push('text "' + st.q + '"');
      banner.appendChild(TM.h('span', {dataset: {shown: k, hidden: hid}}, 'Showing ' + TM.fmt.int(k) + ' of ' +
        TM.fmt.int(n) + ' rows; ' + TM.fmt.int(hid) + ' of ' + TM.fmt.int(n) + ' rows hidden by: ' +
        names.join(', ') + ' '));
      banner.appendChild(TM.h('button', {type: 'button', class: 'linkbtn', onclick: function () {
        st.f = {}; st.q = ''; st.page = 1; changed(true, true);
      }}, 'clear filters'));
    } else {
      banner.hidden = true;
    }
    var nh = cols.length - vc.length;
    TM.clear(colnote);
    colnote.appendChild(TM.h('span', {class: 'kofn-all', dataset: {shown: k, n: n}}, (k === n ? 'All ' +
      TM.fmt.int(n) + ' rows' : TM.fmt.int(k) + ' of ' + TM.fmt.int(n) + ' rows') + ', ' + sortText() + '. '));
    if (nh > 0) {
      colnote.appendChild(TM.h('span', {dataset: {hiddenCols: nh}}, nh + ' of ' + cols.length +
        ' columns hidden ('));
      colnote.appendChild(TM.h('button', {type: 'button', class: 'linkbtn', onclick: function () {
        st.cols = 'all'; changed(false, true);
      }}, 'show all columns'));
      colnote.appendChild(TM.h('span', null, '; every column is in the row drawer and the CSV).'));
    }
    if (TM.state.short) {
      colnote.appendChild(TM.h('span', {class: 'shortnote'}, ' Numbers are rounded to 3 significant digits for ' +
        'reading; the row drawer and the CSV hold the exact stored values.'));
    }
    TM.clear(pager);
    pager.appendChild(TM.h('span', {class: 'pg-info', dataset: {from: k ? a + 1 : 0, to: b, of: k}},
      k ? 'Rows ' + TM.fmt.int(a + 1) + '-' + TM.fmt.int(b) + ' of ' + TM.fmt.int(k) +
        (k !== n ? ' (' + TM.fmt.int(n) + ' in all)' : '') : 'No rows' + (n ? ' pass the filters (' + TM.fmt.int(n) +
        ' in all)' : ' in this list')));
    if (pages > 1) {
      var go = function (p) { return function () { st.page = p; changed(false); }; };
      pager.appendChild(TM.h('button', {type: 'button', disabled: st.page === 1, onclick: go(1)}, 'first'));
      pager.appendChild(TM.h('button', {type: 'button', disabled: st.page === 1, onclick: go(st.page - 1)},
        'previous'));
      var pin = TM.h('input', {type: 'number', min: 1, max: pages, value: st.page, class: 'pgbox',
        'aria-label': 'page number', onchange: function () {
          var p = Math.min(pages, Math.max(1, Math.floor(+pin.value || 1))); st.page = p; changed(false);
        }});
      pager.appendChild(TM.h('span', null, ' page ', pin, ' of ' + TM.fmt.int(pages) + ' '));
      pager.appendChild(TM.h('button', {type: 'button', disabled: st.page === pages, onclick: go(st.page + 1)},
        'next'));
      pager.appendChild(TM.h('button', {type: 'button', disabled: st.page === pages, onclick: go(pages),
        dataset: {last: 1}}, 'last'));
    }
    TM.clear(legend);
    var ids = Object.keys(shownIds).sort();
    if (ids.length) legend.appendChild(TM.flagLegend(ids));
    TM.markCols(root, vc.map(function (c) { return c.key; }), cols.map(function (c) { return c.key; }));
    root.dataset.shown = k;
    root.dataset.page = st.page;
    root.dataset.pages = pages;
    root.dataset.size = st.size;
    root.dataset.rowsInDom = b - a;
    root.dataset.sort = st.sort.map(function (s) { return s[0] + ':' + s[1]; }).join(',');
    TM.time('table.render.' + (key || 'main'), TM.now() - t0);
  }
  function drawerRow(i, span) {
    var td = TM.h('td', {colspan: span});
    var tr = TM.h('tr', {class: 'drawer', dataset: {drawer: i}}, td);
    var dl = TM.h('dl', {class: 'fields'});
    cols.forEach(function (c) {
      var full = c.show ? c.show(i) : textOf(c, i);
      dl.appendChild(TM.h('dt', null, c.label, c.computed ? ' (computed in this page)' : ''));
      var exact = c.show && typeof rawv(c, i) === 'number' ? TM.h('span', {class: 'mono small'}, ' stored: ' +
        textOf(c, i)) : null;
      dl.appendChild(TM.h('dd', {class: c.flag || c.flagRole ? 'tm-flag' : null}, full === '' || full === null ||
        full === undefined ? TM.h('span', {class: 'na'}, '(empty)') : full, exact,
        c.doc ? TM.h('div', {class: 'doc'}, c.doc) : null));
    });
    td.appendChild(TM.h('div', {class: 'drawer-head'}, TM.h('strong', null, 'Every field of this row'),
      TM.h('button', {type: 'button', class: 'linkbtn', onclick: function () { delete drawerOpen[i]; buildBody(); }},
        'close')));
    if (opts.drawer) {
      var extra = TM.h('div', {class: 'drawer-extra'});
      td.appendChild(extra);
      opts.drawer(i, extra);
    }
    td.appendChild(dl);
    return tr;
  }
  tbody.addEventListener('click', function (e) {
    if (e.target.closest('a, button, input, select, summary')) return;
    var tr = e.target.closest('tr[data-i]');
    if (!tr) return;
    var i = +tr.dataset.i;
    if (drawerOpen[i]) delete drawerOpen[i]; else drawerOpen[i] = 1;
    buildBody();
  });
  tbody.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return;
    var tr = e.target.closest('tr[data-i]');
    if (!tr || e.target !== tr) return;
    var i = +tr.dataset.i;
    if (drawerOpen[i]) delete drawerOpen[i]; else drawerOpen[i] = 1;
    buildBody();
    var again = tbody.querySelector('tr[data-i="' + i + '"]');
    if (again) again.focus();
  });

  // ----------------------------------------------------------------- CSV
  function csvAll() {
    var cs = cols.filter(function (c) { return c.csv !== false; });
    TM.csv.download(TM.csv.fname([opts.csv]), cs.map(function (c) { return c.key; }), n, function (i) {
      return cs.map(function (c) { return textOf(c, i); });
    });
  }
  function csvShown() {
    var ix = order(), cs = visibleCols().filter(function (c) { return c.csv !== false; });
    TM.csv.download(TM.csv.fname([opts.csv, 'shown']), cs.map(function (c) { return c.key; }), ix.length,
      function (r) { return cs.map(function (c) { return textOf(c, ix[r]); }); });
  }

  function changed(resort, rebuildControls, keepChips) {
    if (resort) { orderCache = null; rankCache = null; }
    writeState();
    if (rebuildControls) { buildControls(); buildHead(); }
    if (!keepChips) buildChips();
    buildHead();
    buildBody();
  }
  buildControls();
  buildChips();
  buildHead();
  buildDocs();
  buildBody();
  return {el: root, order: order, ranks: ranks, state: st, cols: cols, textOf: textOf, csvAll: csvAll,
    csvShown: csvShown, refresh: function () { orderCache = null; rankCache = null; keyCache = {}; buildBody(); }};
};

// Columns in their given order, each R9 twin moved to follow its original (z, z_unscaled; lfc, lfc_W0): the twin is
// in the next column of every table (70-surfaces R9)
TM.twinOrder = function (cols) {
  var by = {}, placed = {}, out = [];
  cols.forEach(function (c) { by[c.key] = c; });
  function put(c) {
    if (placed[c.key]) return;
    placed[c.key] = 1;
    out.push(c);
    TM.twinKeys(c.key).forEach(function (k) { if (by[k]) put(by[k]); });
  }
  cols.forEach(function (c) {
    var o = TM.twinOriginal(c.key);
    if (o !== null && by[o] && !placed[o]) return;    // placed after its original
    put(c);
  });
  cols.forEach(function (c) { put(c); });
  return out;
};

// A record (one row, every field) as a definition list; fields: [[label, value(node|text), doc, cls]]
TM.record = function (fields, cls) {
  var dl = TM.h('dl', {class: 'fields ' + (cls || '')});
  fields.forEach(function (f) {
    var v = f[1];
    var empty = v === null || v === undefined || v === '' || (typeof v === 'number' && isNaN(v));
    dl.appendChild(TM.h('dt', null, f[0]));
    dl.appendChild(TM.h('dd', {class: f[3] || null}, empty ? TM.h('span', {class: 'na'}, '(empty)') : v,
      f[2] ? TM.h('div', {class: 'doc'}, f[2]) : null));
  });
  return dl;
};

// ----------------------------------------------------------------------------- flags (R5)
// Flags are shown as ids (elements of class tm-flag); the text of an id is the registry template filled with the
// record fields of the set position and the thresholds in effect (flags.render), or the id alone. No colour or symbol
// depends on the id.
TM.flagEntry = function (id) { return (TM.data.flags || {})[id] || null; };
// Python's str.format of one number (flags.render fills templates with str.format): repr of a float ('3.0',
// '1e-05'), str of an int, and the specs the registry uses ('.3f', '+.2f', '.6g').
TM.pyNum = function (v, isInt, spec) {
  if (typeof v === 'boolean') return v ? 'True' : 'False';
  if (v === null || v === undefined) return 'None';
  if (typeof v !== 'number') return String(v);
  if (isNaN(v)) return 'nan';
  if (!isFinite(v)) return (v < 0 ? '-' : '') + 'inf';
  var m = /^([+ ]?)\.(\d+)([fge])$/.exec(spec || ''), sign = m ? m[1] : '';
  function withSign(t, x) { return (sign === '+' && !(x < 0 || (x === 0 && 1 / x < 0)) ? '+' : '') + t; }
  if (m && m[3] === 'f') return withSign(TM.pyFixed(v, +m[2]), v);
  if (m && m[3] === 'e') return withSign(TM.pyExp(v, +m[2]), v);
  if (m && m[3] === 'g') {
    var P = Math.max(1, +m[2]);
    if (v === 0) return withSign(1 / v < 0 ? '-0' : '0', v);
    var ex = +v.toExponential(P - 1).split('e')[1];
    var t = ex < -4 || ex >= P ? TM.pyExp(v, P - 1) : TM.pyFixed(v, Math.max(0, P - 1 - ex));
    if (t.indexOf('e') >= 0) {
      var parts = t.split('e');
      t = (parts[0].indexOf('.') >= 0 ? parts[0].replace(/0+$/, '').replace(/\.$/, '') : parts[0]) + 'e' + parts[1];
    } else if (t.indexOf('.') >= 0) t = t.replace(/0+$/, '').replace(/\.$/, '');
    return withSign(t, v);
  }
  if (isInt) return String(Math.round(v));
  if (Number.isInteger(v) && Math.abs(v) < 1e16) return v.toFixed(0) + '.0';
  var e = +v.toExponential().split('e')[1];
  if (e < -4 || e >= 16) {
    var s2 = v.toExponential().split('e');
    var ee = +s2[1];
    return s2[0] + 'e' + (ee < 0 ? '-' : '+') + (Math.abs(ee) < 10 ? '0' : '') + Math.abs(ee);
  }
  return String(v);
};
// fixed notation with d decimals, ties of the exact binary value to even (Python's rounding)
TM.pyFixed = function (v, d) {
  var t = v.toFixed(d), f = Math.pow(10, d), x = v * f;
  if (Math.abs(x) < 9e15 && x - Math.floor(x) === 0.5) {
    var lo = Math.floor(x), even = lo % 2 === 0 ? lo : lo + 1;
    t = (even / f).toFixed(d);
  }
  return t;
};
TM.pyExp = function (v, d) {
  var s = v.toExponential(d).split('e'), e = +s[1];
  return s[0] + 'e' + (e < 0 ? '-' : '+') + (Math.abs(e) < 10 ? '0' : '') + Math.abs(e);
};
// flags.render: the registry template filled with the record fields (ints marked in intFields) and the thresholds
// in effect (floats); the id alone where the entry has no template
TM.flagRender = function (id, fields, intFields) {
  var e = TM.flagEntry(id);
  if (!e || !e.template) return id;
  var th = e.thresholds || {}, f = fields || {}, ints = intFields || {};
  return e.template.replace(/\{([A-Za-z_][A-Za-z0-9_]*)(?::([^}]*))?\}/g, function (all, name, spec) {
    if (Object.prototype.hasOwnProperty.call(f, name)) return TM.pyNum(f[name], !!ints[name], spec);
    if (Object.prototype.hasOwnProperty.call(th, name)) return TM.pyNum(+th[name], false, spec);
    return '{' + name + '}';
  });
};
TM.flagRule = function (id) {
  var e = TM.flagEntry(id);
  if (!e) return id + ': not in d/flags.js';
  var th = e.thresholds ? Object.keys(e.thresholds).sort().map(function (k) {
    return k + ' = ' + TM.csv.num(+e.thresholds[k], 'f64');
  }).join(', ') : '';
  return e.rule + (th ? ' (thresholds in effect: ' + th + ')' : '') + '; level ' + (e.level || []).join(' x ') +
    '; stage ' + e.stage + '; source ' + e.source;
};
// a cell of ids ("a;b"): one element of class tm-flag per id, its rule as the title
TM.flagCell = function (s) {
  var ids = TM.split(s);
  if (!ids.length) return '';
  var span = TM.h('span', {class: 'tm-flag flagids'});
  ids.forEach(function (id, j) {
    if (j) span.appendChild(document.createTextNode('; '));
    span.appendChild(TM.h('span', {class: 'tm-flag flagid', title: TM.flagRule(id), dataset: {flag: id}}, id));
  });
  return span;
};
// the legend of the ids shown: id, rule with the thresholds in effect, level, stage (one element of class tm-flag)
TM.flagLegend = function (ids) {
  var box = TM.h('div', {class: 'tm-flag flaglegend'});
  box.appendChild(TM.h('div', {class: 'small'}, 'Flags: ' + ids.length + ' flag ids in the rows shown'));
  var dl = TM.h('dl', {class: 'docs'});
  ids.forEach(function (id) {
    dl.appendChild(TM.h('dt', null, id));
    dl.appendChild(TM.h('dd', null, TM.flagRule(id)));
  });
  box.appendChild(dl);
  return box;
};

// ----------------------------------------------------------------------------- parts of the data files
// Each explorer data file holds parts: the rows or the slice of one source file of the run for the keys of the file
// (meta.parts: part -> source path; meta.keys: the keys of a file of several keys). A part is shown with the
// definitions of its source columns (d/docs.js), as stored.
TM.parts = (function () {
  var XREF_TOP = ['reference/', 'xref/', 'validation/'];
  // the roles of flag-derived units (contract 5.3): shown in elements of class tm-flag, so their text is flag text
  var FLAG_ROLES = ['flag', 'flag_text', 'flag_tally', 'flag_record'];
  function src(sh, part) { return (sh.meta && sh.meta.parts && sh.meta.parts[part]) || part; }
  function isXref(path) { return XREF_TOP.some(function (p) { return String(path).indexOf(p) === 0; }); }
  function isFlag(path) { return /(^|\/)flags\//.test(String(path)); }
  // a suite list (brief 3.6; R2): its source FileSpec definition starts "suite list"
  function isSuite(path) {
    var d = TM.data.fileDocs && TM.data.fileDocs[path];
    return !!(d && /^suite list/.test(String(d.definition || '')));
  }
  // the entity a key column names (by its stored name; R7 labels are joined at display time)
  function entityOfCol(name, role) {
    if (role && role !== 'key' && role !== 'key_ref') return null;
    var n = String(name);
    if (/^(col|col_[a-z]+|gene_b|rep_col|node_col|five_prime_col|.*_cols?)$/.test(n)) return 'gene';
    if (/(^|_)dd(_[a-z0-9]+)?$/.test(n) || /^dd_/.test(n) || /_dd_/.test(n) || /^other_dd$/.test(n)) return 'dd';
    if (/^drug_rank$/.test(n)) return 'drug';
    if (/^(line|lines?_.*keys.*|line_[ab]|alt_lines|cmp_lines|lines_(low|other|between))$/.test(n)) return 'line';
    if (/^plate(_[a-z]+)?$/.test(n)) return 'plate';
    if (/^module$/.test(n)) return 'module';
    if (/^cset(_best)?$/.test(n) || /_cset_/.test(n)) return 'set';
    if (/^geno_unit$/.test(n)) return 'unit';
    if (/^vlist(_[ab])?$/.test(n)) return 'list';
    if (/^w(_[ab])?$/.test(n)) return 'well';
    return null;
  }
  function link(ent, k) {
    if (k === null || k === undefined || (typeof k === 'number' && (isNaN(k) || k < 0))) return '';
    k = +k;
    if (ent === 'gene') return TM.geneLink(k, TM.geneLabel(k) + ' (col:' + k + ')');
    if (ent === 'dd') return TM.ddLink(k, TM.ddLabel(k) + ' (dd:' + k + ')');
    if (ent === 'drug') return TM.drugLink(k, TM.drugLabel(k) + ' (drug:' + k + ')');
    if (ent === 'line') return TM.lineLink(k, TM.lineLabel(k) + ' (line:' + k + ')');
    if (ent === 'plate') return TM.plateLink(k, TM.plateLabel(k) + ' (plate:' + k + ')');
    if (ent === 'module') return TM.moduleLink(k, 'M' + k);
    if (ent === 'set') return TM.a(TM.href.set(k), 'set ' + k);
    if (ent === 'unit') return TM.a(TM.href.unit(k), 'unit ' + k);
    if (ent === 'list') return TM.a(TM.href.list(k), 'vlist ' + k);
    if (ent === 'well') {
      var p = TM.data.well.plate[k];
      return TM.a(TM.href.plate(p) + '?w=' + k, (TM.data.well.sample[k] || 'w') + ' (w:' + k + ')');
    }
    return String(k);
  }
  // the stored log10 twin of a q or p column ('q_up' -> 'log10_q_up'), when the table has it
  function log10Twin(tab, name) {
    if (!/(^|_)[qp](_|$)/.test(name) || /^log10_/.test(name)) return null;
    var t = 'log10_' + name;
    return tab.c[t] ? tab.c[t] : null;
  }
  function colType(c) {
    return c.kind === 'str' ? 'str' : c.kind === 'bool' ? 'bool' : c.kind === 'json' ? 'json' :
      c.kind === 'int' ? 'int' : c.t;
  }
  // Column definitions for every column of a decoded table; rows: index list (a view) or null (every row).
  function cols(tab, path, rows, o) {
    o = o || {};
    var out = [];
    function at(i) { return rows ? rows[i] : i; }
    tab.cols.forEach(function (c) {
      var role = TM.colRole(path, c.name), type = colType(c), ent = entityOfCol(c.name, role || 'key');
      var col = {key: c.name, label: c.name, doc: TM.colDoc(path, c.name), type: type,
        get: function (i) { return c.get(at(i)); }, simple: o.simple ? o.simple.indexOf(c.name) >= 0 : false,
        cls: ['f32', 'f16', 'f64', 'int'].indexOf(type) >= 0 ? 'num' : null, role: role};
      if (c.t === 'f16') {
        col.text = function (i) { var v = c.get(at(i)); return isNaN(v) ? '' : TM.csv.f16(v, c.rawAt(at(i))); };
      }
      if (role === 'flag' && type === 'str') {
        col.flag = true;
        col.show = function (i) { return TM.flagCell(c.get(at(i))); };
        col.cls = 'tm-flag';
      } else if (FLAG_ROLES.indexOf(role) >= 0 || (o.flagCols && o.flagCols.indexOf(c.name) >= 0)) {
        col.cls = (col.cls ? col.cls + ' ' : '') + 'tm-flag';      // a flag-derived value (tally, record, mark)
        col.flagRole = true;
      } else if (ent && (role === 'key' || role === 'key_ref' || !role)) {
        col.show = function (i) {
          var v = c.get(at(i));
          if (Array.isArray(v)) {
            return TM.h('span', null, v.map(function (k, j) { return [j ? ', ' : '', link(ent, k)]; }));
          }
          return link(ent, v);
        };
      } else {
        var tw = log10Twin(tab, c.name);
        if (tw) {
          col.show = function (i) {
            var v = c.get(at(i));
            if (v === null || isNaN(v)) return '';
            return TM.h('span', {title: 'stored float32 ' + TM.csv.f32(v) + '; text from ' + tw.name + ' (R8)'},
              TM.fmt.qlog(tw.get(at(i))));
          };
        }
      }
      if (role === 'label' && !col.show) {           // a label (R7): marked, so a comparison can map it
        col.show = function (i) {
          var v = c.get(at(i));
          return v === null || v === undefined || v === '' ? '' : TM.h('span', {class: c.name === 'token_id' ?
            'tm-token' : 'tm-label'}, typeof v ===
            'number' ? TM.fmt.num(v, type === 'int' ? 'int' : type) : String(v));
        };
      }
      if (role === 'xref') col.xref = true;
      // a run fact (file sizes and digests: they follow every byte of the file, contract 5.3) is marked tm-runfact
      if (role === 'run_fact' || (o.runFact && o.runFact.indexOf(c.name) >= 0)) {
        col.cls = (col.cls ? col.cls + ' ' : '') + 'tm-runfact';
      }
      out.push(col);
    });
    return out;
  }
  // A table part as a sortable table (k of N rows of the part; rows = indices of the rows of one key, or null)
  function tableView(sh, part, rows, o) {
    o = o || {};
    var tab = sh.t[part], path = src(sh, part), n = rows ? rows.length : tab.n;
    var t = TM.table({key: o.key || part.replace(/[^A-Za-z0-9]/g, '_'), n: n, cols: cols(tab, path, rows, o),
      sort: o.sort || [], csv: o.csv || (part + (o.keyText ? '_' + o.keyText : '')), size: o.size || 100,
      filters: o.filters, rank: o.rank});
    return t;
  }
  function slice1(v, shape, axis, pos) {        // the slice of a 2-D array at index pos of axis
    var a = shape[0], b = shape[1], out = new v.constructor(axis === 0 ? b : a);
    if (axis === 0) for (var j = 0; j < b; j++) out[j] = v[pos * b + j];
    else for (var i = 0; i < a; i++) out[i] = v[i * b + pos];
    return out;
  }
  // the axis of a shape that is the block axis of a file of nKeys keys (the first axis of that length), or -1
  function blockAxis(shape, nKeys) {
    if (nKeys <= 1) return -1;
    for (var i = 0; i < shape.length; i++) if (shape[i] === nKeys) return i;
    return -1;
  }
  // the entity of an axis by its length (dims of d/core.js); null when the length matches none or several
  function axisEntity(len, sh) {
    var D = TM.data, c = [];
    [['gene', D.G], ['dd', D.D], ['line', D.L], ['well', D.N], ['drug', D.DR], ['plate', D.P],
      ['module_all', D.modules.length + 1]].forEach(function (x) { if (x[1] === len) c.push(x[0]); });
    if (sh && sh.meta && sh.meta.wells && sh.meta.wells.length === len) c.push('plate_well');
    return c.length === 1 ? c[0] : null;
  }
  function axisLabel(ent, i, sh) {
    if (ent === 'plate_well') { var w = sh.meta.wells[i]; return link('well', w); }
    if (ent === 'module_all') return 'M' + i;
    if (ent) return link(ent, i);
    return String(i);
  }
  // An array part (already sliced to one key): 1-D as a table index -> value; 2-D as a long table (row, column,
  // value) with every cell, read per page
  function arrayView(name, arr, path, sh, o) {
    o = o || {};
    var shape = arr.shape, v = arr.v, t = arr.t, kind = t === 'f16' ? 'f16' : t === 'f32' ? 'f32' :
      t === 'f64' ? 'f64' : 'int';
    var doc = TM.colDoc(path, 'value');
    function valText(i) {
      var x = v[i];
      if (t === 'f16' && arr.raw) return isNaN(x) ? '' : TM.csv.f16(x, arr.raw[i]);
      return TM.csv.num(x, kind);
    }
    if (shape.length <= 1) {
      var n = shape.length ? shape[0] : 1, ent = axisEntity(n, sh);
      return TM.table({key: o.key || name.replace(/[^A-Za-z0-9]/g, '_'), n: n, csv: name, size: o.size || 100,
        cols: [{key: 'index', label: ent ? ent.replace('_all', '').replace('plate_', '') : 'index', type: 'int',
          get: function (i) { return i; }, show: function (i) { return axisLabel(ent, i, sh); }},
        {key: 'value', label: name, type: kind, doc: doc, cls: 'num', get: function (i) { return v[i]; },
          text: valText, flag: o.flagArray}]});
    }
    var a = shape[0], b = shape.slice(1).reduce(function (x, y) { return x * y; }, 1);
    var ea = axisEntity(a, sh), eb = shape.length === 2 ? axisEntity(b, sh) : null;
    return TM.table({key: o.key || name.replace(/[^A-Za-z0-9]/g, '_'), n: a * b, csv: name, size: o.size || 100,
      cols: [{key: 'i', label: ea || 'axis 0', type: 'int', get: function (k) { return Math.floor(k / b); },
        show: function (k) { return axisLabel(ea, Math.floor(k / b), sh); }},
      {key: 'j', label: eb || 'axis 1', type: 'int', get: function (k) { return k % b; },
        show: function (k) { return axisLabel(eb, k % b, sh); }},
      {key: 'value', label: name, type: kind, doc: doc, cls: 'num', get: function (k) { return v[k]; },
        text: valText}]});
  }
  // A part slice of one key of a block file: {name, shape, v, raw, t}
  function keySlice(arr, sh, pos) {
    var nk = (sh.meta && sh.meta.keys) ? sh.meta.keys.length : 1, ax = blockAxis(arr.shape, nk);
    if (pos === null || pos === undefined || ax < 0 || arr.shape.length > 2) return arr;
    if (arr.shape.length === 1) {
      return {name: arr.name, t: arr.t, shape: [], v: arr.v.subarray(pos, pos + 1),
        raw: arr.raw ? arr.raw.subarray(pos, pos + 1) : null};
    }
    return {name: arr.name, t: arr.t, shape: [arr.shape[1 - ax]], v: slice1(arr.v, arr.shape, ax, pos),
      raw: arr.raw ? slice1(arr.raw, arr.shape, ax, pos) : null};
  }
  // the rows of a table part that belong to a key: the column of the file's entity (key column of the part)
  function keyRows(tab, colName, key) {
    var names = Array.isArray(colName) ? colName : [colName];
    var cs = names.map(function (n) { return tab.c[n]; }).filter(function (c) { return c; }), out = [];
    if (!cs.length) return null;
    for (var i = 0; i < tab.n; i++) {
      for (var j = 0; j < cs.length; j++) if (cs[j].get(i) === key) { out.push(i); break; }
    }
    return out;
  }
  // The whole content of a file for one key: every part (tables: the key's rows; arrays: the key's slice), each in a
  // section with its source path, definition and "k of N" line. o: {key, keyCols: [names], pos, only(part, path),
  // open(part, path), xref: true (cross-reference marking), title(part, path)}
  function fileView(sh, o) {
    o = o || {};
    var box = TM.h('div', {class: 'parts' + (o.xref ? ' tm-xref' : ''), dataset: {file: sh.path || sh.id}});
    var names = Object.keys(sh.t).concat(Object.keys(sh.a)).filter(function (p) {
      return !o.only || o.only(p, src(sh, p));
    });
    names.sort(function (x, y) {
      var fx = isFlag(src(sh, x)) ? 1 : 0, fy = isFlag(src(sh, y)) ? 1 : 0;
      return fx - fy || (x < y ? -1 : x > y ? 1 : 0);
    });
    var shown = 0;
    names.forEach(function (p) {
      var path = src(sh, p), fd = TM.data.fileDocs[path], body = TM.h('div', {class: 'part', dataset: {part: p}});
      var suite = isSuite(path), build;
      var head = [suite ? TM.h('strong', null, 'suite_list:' + p + ' ') : '', TM.h('code', null, p), ' ',
        TM.h('span', {class: 'muted small'}, 'from ' + path)];
      if (sh.t[p]) {
        var tab = sh.t[p], rows = null;
        if (o.key !== undefined && o.keyCols) rows = keyRows(tab, o.keyCols, o.key);
        var n = rows ? rows.length : tab.n;
        head.push(' ', TM.h('span', {class: 'kofn small'}, TM.fmt.int(n) + ' rows' + (rows ? ' of this key (' +
          TM.fmt.int(tab.n) + ' in the file)' : '')));
        build = function () {
          if (fd) body.appendChild(TM.p({class: 'small'}, fd.definition));
          if (isFlag(path) && /_record$/.test(p) && n) body.appendChild(flagTexts(p, tab, rows));
          body.appendChild(tableView(sh, p, rows, {key: (o.prefix || '') + p.replace(/[^A-Za-z0-9]/g, '_'),
            keyText: o.keyText}).el);
        };
      } else {
        var arr = keySlice(sh.a[p], sh, o.pos);
        head.push(' ', TM.h('span', {class: 'kofn small'}, 'array ' + (arr.shape.length ? arr.shape.join(' x ') :
          'one value') + ' (' + arr.t + ')'));
        build = function () {
          if (fd) body.appendChild(TM.p({class: 'small'}, fd.definition));
          body.appendChild(arrayView(p, arr, path, sh, {key: (o.prefix || '') + p.replace(/[^A-Za-z0-9]/g, '_'),
            flagArray: isFlag(path)}).el);
        };
      }
      var open = o.open ? !!o.open(p, path) : false;
      var d = TM.h('details', {class: 'partbox' + (isFlag(path) ? ' tm-flag' : '') + (isXref(path) ? ' tm-xref' : '') +
        (suite ? ' tm-suite' : ''), open: open, dataset: {part: p, src: path}}, TM.h('summary', null, head), body);
      // a closed part is drawn when it is opened (one click away; the page stays light at real width)
      if (open) build();
      else {
        d.addEventListener('toggle', function () {
          if (d.open && !body.dataset.built) { body.dataset.built = 1; build(); }
        });
      }
      box.appendChild(d);
      shown++;
    });
    box.dataset.parts = shown;
    return box;
  }
  // flag record rows as texts: the registry template filled with the record fields (flags.render; R5)
  function flagTexts(part, tab, rows) {
    var id = part.replace(/^.*flags\./, '').replace(/_record$/, ''), n = rows ? rows.length : tab.n;
    var ul = TM.h('ul', {class: 'tm-flag flagtexts small'});
    var lim = Math.min(n, 20);
    for (var r = 0; r < lim; r++) {
      var i = rows ? rows[r] : r, f = {}, ints = {};
      tab.cols.forEach(function (c) { f[c.name] = c.get(i); ints[c.name] = c.kind === 'int'; });
      ul.appendChild(TM.h('li', null, id + ': ' + TM.flagRender(id, f, ints)));
    }
    return TM.h('div', {class: 'tm-flag'}, TM.p({class: 'small'}, 'Flags: ' + id + ', texts of the first ' +
      TM.kofn(lim, n, 'the table below') + ' set positions (' + TM.flagRule(id) + ')'), ul);
  }
  // "0 of 0 rows" of a part the file does not hold (its stage did not run, R10); null when the part is there
  function absent(sh, part, what) {
    if (sh && (sh.t[part] || sh.a[part])) return null;
    return TM.p({class: 'absent', dataset: {absent: part}}, '0 of 0 rows: ' + (what || part) + ' is not in this ' +
      'run (its stage did not run or wrote no such file)');
  }
  // one row of a table part as a record (every column, with its definition)
  function record(sh, part, i) {
    var tab = sh.t[part], path = src(sh, part), cs = cols(tab, path, null);
    return TM.record(cs.map(function (c) {
      var v = c.get(i), t = c.show ? c.show(i) : v === null || v === undefined || (typeof v === 'number' && isNaN(v)) ?
        '' : typeof v === 'number' ? TM.fmt.num(v, c.type === 'int' ? 'int' : c.type) : Array.isArray(v) ?
          v.join(', ') : typeof v === 'boolean' ? (v ? 'True' : 'False') : String(v);
      return [c.key, t, c.doc, c.flag || c.flagRole ? 'tm-flag' : null];
    }), 'rec');
  }
  return {src: src, isXref: isXref, isFlag: isFlag, isSuite: isSuite, cols: cols, tableView: tableView,
    arrayView: arrayView, record: record, absent: absent,
    fileView: fileView, keySlice: keySlice, keyRows: keyRows, link: link, entityOfCol: entityOfCol,
    axisEntity: axisEntity, log10Twin: log10Twin};
})();
